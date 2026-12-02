"""Align supported SQL plans before applying finite counterexample bounds."""

import argparse
from dataclasses import replace
from itertools import product
import json
from math import isfinite
from pathlib import Path

from decision import Node, decide, fields, normalize, scalar_key, shape, validate_expr, validate_node
from frontend_sql import Parser, UnsupportedSQL, conjuncts
from probe import Col, Join, Select, interpret


INTEGER = object()


def references(expr):
    if isinstance(expr, Col):
        return {expr.name}
    if isinstance(expr, tuple):
        return set().union(*(references(term) for term in expr[1:]))
    return set()


def scalar_outcomes(expr, padded, kinds):
    """Overapproximate values under NULL padding, independently per operand."""
    if isinstance(expr, Col):
        if expr.name in padded:
            return {None}
        return {None, True, False} if kinds[expr.name] == "bool" else {None, INTEGER}
    if not isinstance(expr, tuple):
        return {INTEGER if type(expr) is int else expr}
    op, *terms = expr
    if op == "COALESCE":
        result = set()
        for term in terms:
            values = scalar_outcomes(term, padded, kinds)
            result.update(values - {None})
            if None not in values:
                return result
        return result | {None}

    result = set()
    arguments = (scalar_outcomes(term, padded, kinds) for term in terms)
    for values in product(*arguments):
        if op == "IS NULL":
            result.add(values[0] is None)
        elif op == "IS NOT DISTINCT FROM" and None in values:
            result.add(all(value is None for value in values))
        elif INTEGER in values:
            if None in values:
                result.add(None)
            else:
                result.update((False, True))
        else:
            result.add(interpret((op, *values), {}))
    return result


def join(left, right, on, outer, filters=()):
    return Node(left.tables + right.tables, filters, left, right, on, outer)


def inner_regions(node):
    if node.left is None:
        return node
    if node.outer:
        return join(inner_regions(node.left), inner_regions(node.right),
                    node.on, True, node.filters)

    operands, conditions = [], []

    def collect(current):
        for condition in current.filters:
            conditions.extend(part for part in conjuncts(condition) if part is not True)
        if current.left is None or current.outer:
            operands.append(inner_regions(replace(current, filters=())))
            return
        conditions.extend(part for part in conjuncts(current.on) if part is not True)
        collect(current.left)
        collect(current.right)

    collect(node)
    operands.sort(key=lambda child: tuple(sorted(table.name for table in child.tables)))
    conditions.sort(key=lambda condition: repr(scalar_key(condition)))
    result = operands[0]
    for operand in operands[1:]:
        result = join(result, operand, True, False)
    return replace(result, filters=tuple(conditions))


def rotate_first(node, kinds):
    if node.left is None:
        return node, False
    left = node.left
    if node.outer and left.outer:
        a, b, c = left.left, left.right, node.right
        b_columns = {field.name for table in b.tables for field in fields(table)}
        c_columns = {field.name for table in c.tables for field in fields(table)}
        if (references(node.on) <= b_columns | c_columns
                and True not in scalar_outcomes(node.on, b_columns, kinds)):
            return join(a, join(b, c, node.on, True), left.on, True,
                        left.filters + node.filters), True
    new_left, changed = rotate_first(left, kinds)
    if changed:
        return join(new_left, node.right, node.on, node.outer, node.filters), True
    new_right, changed = rotate_first(node.right, kinds)
    return join(left, new_right, node.on, node.outer, node.filters), changed


def normal_form(node, kinds):
    node = inner_regions(node)
    rotations = 0
    while True:
        node, changed = rotate_first(node, kinds)
        if not changed:
            return inner_regions(node), rotations
        rotations += 1


def to_plan(node):
    plan = node.tables[0] if node.left is None else Join(
        to_plan(node.left), to_plan(node.right), node.on, "LEFT" if node.outer else "INNER")
    for condition in reversed(node.filters):
        plan = Select(plan, condition)
    return plan


def signature(node):
    conditions = tuple(sorted(repr(scalar_key(f)) for f in node.filters))
    if node.left is None:
        return node.tables[0].name, conditions
    return node.outer, scalar_key(node.on), conditions, signature(node.left), signature(node.right)


def load_aligned(sql, name="sql-pair"):
    raw, names = Parser(sql).parse_pair(name)
    originals = normalize(raw.original), normalize(raw.rewrite)
    kinds = {field.name: field.kind for table in raw.tables for field in fields(table)}
    try:
        for plan in originals:
            validate_node(plan)
        for expr in raw.projection:
            validate_expr(expr, kinds)
    except ValueError as error:
        raise UnsupportedSQL(str(error)) from error
    (first, first_rotations), (second, second_rotations) = (
        normal_form(plan, kinds) for plan in originals)
    if shape(first) == shape(second):
        route = "normalized"
    elif shape(originals[0]) == shape(originals[1]):
        first, second = originals
        route = "already-aligned"
    else:
        raise UnsupportedSQL("The checked rewrites did not produce a common ordered tree")
    pair = replace(raw, original=to_plan(first), rewrite=to_plan(second))
    return raw, pair, names, {
        "route": route,
        "left_rotations": [first_rotations, second_rotations],
        "identical": signature(first) == signature(second),
    }


def verify_sql(sql, *, max_supports=100_000, seconds=10):
    _, pair, names, alignment = load_aligned(sql)
    if alignment["identical"]:
        status, visited, witness = "equivalent", 0, None
    else:
        status, visited, witness = decide(pair, max_supports=max_supports, seconds=seconds)
    result = {"status": status, "supports": visited, "alignment": alignment}
    if witness is not None:
        data, first, second = witness
        result["witness"] = {names[name]: rows for name, rows in data.items()}
        result["original_bag"] = list(first.items())
        result["rewritten_bag"] = list(second.items())
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql", type=Path)
    parser.add_argument("--max-supports", type=int, default=100_000)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.max_supports <= 0 or not isfinite(args.seconds) or args.seconds <= 0:
        parser.error("budgets must be finite and positive")
    try:
        result = verify_sql(args.sql.read_text(encoding="utf-8"),
                            max_supports=args.max_supports, seconds=args.seconds)
    except (UnsupportedSQL, RecursionError) as error:
        print(json.dumps({"status": "unsupported", "reason": str(error)}))
        return 2
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

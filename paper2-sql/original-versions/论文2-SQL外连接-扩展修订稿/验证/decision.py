"""Origin-level decision and restriction, using the probe's plan and scalar AST."""

from collections import Counter
from dataclasses import dataclass
from itertools import combinations, product
from math import prod
from time import monotonic

from probe import Col, Join, Select, Table, interpret
from typed_relation import Relation, cells, fields


MIN_BIGINT, MAX_BIGINT = -(2 ** 63), 2 ** 63 - 1


@dataclass(frozen=True)
class Node:
    tables: tuple
    filters: tuple
    left: object = None
    right: object = None
    on: object = None
    outer: bool = False


def normalize(plan):
    filters = []
    while isinstance(plan, Select):
        filters.append(plan.pred)
        plan = plan.base
    if isinstance(plan, (Table, Relation)):
        return Node((plan,), tuple(filters))
    if not isinstance(plan, Join) or plan.kind not in {"INNER", "LEFT", "RIGHT"}:
        raise ValueError("A scan, selection or supported join is required")
    left, right = normalize(plan.left), normalize(plan.right)
    if plan.kind == "RIGHT":
        left, right = right, left
    return Node(left.tables + right.tables, tuple(filters), left, right,
                plan.pred, plan.kind != "INNER")


def shape(node):
    if node.left is None:
        return node.tables[0]
    return shape(node.left), shape(node.right)


def row(node, origin):
    result = {}
    for table, cell in zip(node.tables, origin, strict=True):
        values = (None,) * len(table.columns) if cell is None else cells(table, cell[0])
        result.update(zip(table.columns, values, strict=True))
    return result


def matches(node, left, right):
    return interpret(node.on, row(node, left + right)) is True


def origins(node, supports):
    if node.left is None:
        candidates = [((value,),) for value in supports[node.tables[0].name]]
    else:
        candidates = []
        left = origins(node.left, supports)
        right = origins(node.right, supports)
        padding = (None,) * len(node.right.tables)
        for l_origin in left:
            found = [l_origin + r_origin for r_origin in right
                     if matches(node, l_origin, r_origin)]
            candidates.extend(found or ([l_origin + padding] if node.outer else []))
    return tuple(origin for origin in candidates
                 if all(interpret(f, row(node, origin)) is True for f in node.filters))


def support_bounds(a, b, k=1, *, scan_left=False):
    if k == 0 or a.left is None:
        return dict.fromkeys((table.name for table in a.tables), k)
    left = support_bounds(a.left, b.left, k, scan_left=scan_left)
    left_versions = a.outer + b.outer
    if scan_left and a.left.left is None:
        right_budget = 2 * k if left_versions else k
    else:
        right_budget = k + left_versions * prod(max(1, limit) for limit in left.values())
    return left | support_bounds(a.right, b.right, right_budget, scan_left=scan_left)


def scalar_key(expr):
    if isinstance(expr, tuple):
        return tuple(scalar_key(term) for term in expr)
    # Python compares Boolean and integer values as equal, even in AST tuples.
    return type(expr), expr


def one_join_bound(a, b):
    """Recognize the one-block bound on a normalized, aligned tree."""
    join_edits = []
    filter_edits = {}
    safe_joins = set()

    def inspect(old, new, path, safe):
        old_filters = Counter(map(scalar_key, old.filters))
        new_filters = Counter(map(scalar_key, new.filters))
        if old_filters != new_filters:
            filter_edits[path] = old_filters - new_filters, new_filters - old_filters
        if old.left is None:
            return
        if safe:
            safe_joins.add(path)
        if old.outer != new.outer or scalar_key(old.on) != scalar_key(new.on):
            join_edits.append(path)
        inspect(old.left, new.left, path + (0,), safe)
        inspect(old.right, new.right, path + (1,), safe and not (old.outer or new.outer))

    inspect(a, b, (), True)
    if join_edits:
        # The unchanged selections can include arbitrary common output filters.
        return len(join_edits) == 1 and not filter_edits and join_edits[0] in safe_joins
    if len(filter_edits) == 1:
        (path,) = filter_edits
        return path in safe_joins or bool(path and path[:-1] in safe_joins)
    if len(filter_edits) == 2:
        upper, lower = sorted(filter_edits, key=len)
        if upper in safe_joins and lower[:-1] == upper:
            removed, added = filter_edits[upper]
            lower_removed, lower_added = filter_edits[lower]
            # Only a single identical conjunct moves between a join and an input.
            return (removed == lower_added and added == lower_removed
                    and sum(removed.values()) + sum(added.values()) == 1)
    return False


def restrict(a, b, supports, demands):
    """Preserve specified origins and prevent new origins in both versions."""
    if not any(demands):
        return {table.name: () for table in a.tables}
    if a.left is None:
        name = a.tables[0].name
        required = {origin[0][0] for group in demands for origin in group}
        return {name: tuple(value for value in supports[name] if value in required)}

    left_width = len(a.left.tables)
    left_demands = tuple({origin[:left_width] for origin in group} for group in demands)
    left = restrict(a.left, b.left, supports, left_demands)
    right_demands = []
    padding = (None,) * len(a.right.tables)
    for node, group in zip((a, b), demands, strict=True):
        needed = {origin[left_width:] for origin in group if origin[left_width:] != padding}
        if node.outer:
            original_right = origins(node.right, supports)
            for l_origin in origins(node.left, left):
                witness = next((r_origin for r_origin in original_right
                                if matches(node, l_origin, r_origin)), None)
                if witness is not None:
                    needed.add(witness)
        right_demands.append(needed)
    return left | restrict(a.right, b.right, supports, right_demands)


def projected(node, sources, projection, bags):
    frequencies = {name: Counter(bag) for name, bag in bags.items()}
    output = Counter()
    for source in sources:
        weight = prod(frequencies[table.name][cell[0]]
                      for table, cell in zip(node.tables, source, strict=True) if cell is not None)
        output[tuple(interpret(expr, row(node, source)) for expr in projection)] += weight
    return output


def multiplicity_witness(a, b, projection, supports, sources):
    choices = [(support,) + tuple(support + (value,) for value in support)
               for support in supports.values()]
    for selected in product(*choices):
        bags = dict(zip(supports, selected, strict=True))
        old = projected(a, sources[0], projection, bags)
        new = projected(b, sources[1], projection, bags)
        if old != new:
            return bags, old, new
    raise AssertionError("Different origins must admit a multiplicity witness")


def constants(expr):
    if type(expr) is int:
        return {expr}
    if isinstance(expr, tuple):
        return set().union(*(constants(arg) for arg in expr[1:]))
    return set()


def plan_constants(node):
    values = set().union(*(constants(expr) for expr in node.filters))
    if node.left is not None:
        values |= constants(node.on) | plan_constants(node.left) | plan_constants(node.right)
    return values


def representatives(cuts, width):
    cuts = sorted(cuts)
    if not cuts:
        start = max(MIN_BIGINT, min(0, MAX_BIGINT + 1 - width))
        return tuple(range(start, min(MAX_BIGINT + 1, start + width)))
    values = list(range(max(MIN_BIGINT, cuts[0] - width), cuts[0]))
    for low, high in zip(cuts, cuts[1:]):
        values.extend(range(low, min(low + width + 1, high)))
    values.extend(range(cuts[-1], min(MAX_BIGINT, cuts[-1] + width) + 1))
    return tuple(values)


def support_grid(tables, sizes, domain):
    values = []
    limits = []
    for table in tables:
        column_domains = []
        for field in fields(table):
            choices = domain if field.kind == "int" else (False, True)
            column_domains.append(choices if field.not_null else (None,) + choices)
        rows = tuple(product(*column_domains))
        values.append(tuple(value[0] for value in rows) if isinstance(table, Table) else rows)
        limits.append(min(sizes[table.name], len(rows)))

    def options(index, remaining):
        if index == len(tables):
            if remaining == 0:
                yield {}
            return
        lower = max(0, remaining - sum(limits[index + 1:]))
        for count in range(lower, min(remaining, limits[index]) + 1):
            for chosen in combinations(values[index], count):
                for tail in options(index + 1, remaining - count):
                    yield {tables[index].name: chosen} | tail
    for total in range(sum(limits) + 1):
        yield from options(0, total)


def validate_expr(expr, columns):
    if isinstance(expr, Col):
        if expr.name not in columns:
            raise ValueError(f"Unavailable column {expr.name}")
        return columns[expr.name]
    if expr is None:
        return None
    if type(expr) is bool:
        return "bool"
    if type(expr) is int:
        if not MIN_BIGINT <= expr <= MAX_BIGINT:
            raise ValueError("Integer constant is outside signed 64-bit range")
        return "int"
    if type(expr) is str:
        return "text-literal"
    if not isinstance(expr, tuple) or len(expr) < 2:
        raise ValueError("Only integer or Boolean scalar expressions are supported")
    op, *terms = expr
    types = {validate_expr(term, columns) for term in terms} - {None}
    if len(types) > 1:
        raise ValueError("Mixed scalar types")
    if op == "COALESCE" and len(terms) >= 2:
        return next(iter(types), None)
    if op == "IS NULL" and len(terms) == 1:
        return "bool"
    if (op == "NOT" and len(terms) == 1 or op in {"AND", "OR"} and len(terms) == 2):
        if types <= {"bool"}:
            return "bool"
    if op in {"=", "<>", "<", "<=", ">", ">=", "IS NOT DISTINCT FROM"} and len(terms) == 2:
        return "bool"
    raise ValueError(f"Unsupported scalar expression: {expr!r}")


def validate_node(node):
    columns = {field.name: field.kind for table in node.tables for field in fields(table)}
    conditions = node.filters
    if node.left is not None:
        conditions += (node.on,)
        validate_node(node.left)
        validate_node(node.right)
    for condition in conditions:
        if validate_expr(condition, columns) not in {None, "bool"}:
            raise ValueError("A Boolean condition is required")


def prepare(pair):
    a, b = normalize(pair.original), normalize(pair.rewrite)
    names = {table.name for table in a.tables}
    columns = {field.name: field.kind for table in a.tables for field in fields(table)}
    if (shape(a) != shape(b) or len(names) != len(a.tables)
            or len(columns) != sum(len(table.columns) for table in a.tables)
            or set(pair.tables) != set(a.tables)):
        raise ValueError("Aligned distinct tables and unique column names are required")
    if any(kind not in {"int", "bool"} for kind in columns.values()):
        raise ValueError("Only signed integers and Booleans are supported as input columns")
    for node in (a, b):
        validate_node(node)
    for expr in pair.projection:
        validate_expr(expr, columns)
    return a, b


def decide(pair, *, max_supports=None, seconds=None, optimize_bounds=True):
    """Decide on trusted input representing one in-scope local edit."""
    a, b = prepare(pair)
    deadline = monotonic() + seconds if seconds is not None else float('inf')
    bounds = dict.fromkeys((table.name for table in a.tables), 1) if (
        optimize_bounds and one_join_bound(a, b)
    ) else support_bounds(a, b, scan_left=optimize_bounds)
    cuts = plan_constants(a) | plan_constants(b) | set().union(*(constants(e) for e in pair.projection))
    width = sum(bounds[table.name] * sum(field.kind == 'int' for field in fields(table))
                for table in a.tables)
    if max_supports is not None:
        # The optional search budget also caps materializing the finite row domains.
        upper_domain_size = (len(cuts) + 1) * width + len(cuts)
        for table in a.tables:
            row_options = prod((upper_domain_size if f.kind == 'int' else 2) + (not f.not_null)
                               for f in fields(table))
            if row_options > max_supports:
                return "unknown", 0, None
    domain = representatives(cuts, width)
    tested = 0
    for support in support_grid(a.tables, bounds, domain):
        if (max_supports is not None and tested >= max_supports) or monotonic() >= deadline:
            return "unknown", tested, None
        tested += 1
        sources = tuple(set(origins(plan, support)) for plan in (a, b))
        if sources[0] != sources[1]:
            return "not-equivalent", tested, multiplicity_witness(a, b, pair.projection, support, sources)
    return "equivalent", tested, None


def compress_instance(pair, data):
    a, b = prepare(pair)
    if set(data) != {table.name for table in a.tables}:
        raise ValueError("Input must supply exactly the schema tables")
    for table in a.tables:
        for record in data[table.name]:
            for field, value in zip(fields(table), cells(table, record), strict=True):
                valid = ((value is None and not field.not_null)
                         or (field.kind == 'bool' and type(value) is bool)
                         or (field.kind == 'int' and type(value) is int and MIN_BIGINT <= value <= MAX_BIGINT))
                if not valid:
                    raise ValueError(f"Invalid input for {table.name}.{field.name}: {value!r}")
    supports = {name: tuple(dict.fromkeys(bag)) for name, bag in data.items()}
    source_lists = tuple(origins(node, supports) for node in (a, b))
    source_sets = tuple(set(source) for source in source_lists)
    for side in (0, 1):
        different = next((source for source in source_lists[side] if source not in source_sets[1 - side]), None)
        if different is not None:
            demands = [set(), set()]
            demands[side].add(different)
            reduced = restrict(a, b, supports, demands)
            after = tuple(set(origins(node, reduced)) for node in (a, b))
            assert different in after[side] and different not in after[1 - side]
            bounds = support_bounds(a, b)
            assert all(len(values) <= bounds[name] for name, values in reduced.items())
            return multiplicity_witness(a, b, pair.projection, reduced, after)
    return None

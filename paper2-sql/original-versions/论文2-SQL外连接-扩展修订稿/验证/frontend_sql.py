"""Read a deliberately narrow pair of SQL queries into the paper verifier.

Input consists of CREATE TABLE declarations, followed by exactly two SELECTs.
No SQL execution or engine-specific type coercion is performed by the loader.
"""

import argparse
from collections import Counter
from dataclasses import dataclass
import json
from math import isfinite
from pathlib import Path
import re

from decision import MAX_BIGINT, MIN_BIGINT, decide, prepare, scalar_key
from probe import Col, Join, Pair, Select
from typed_relation import Field, Relation


class UnsupportedSQL(ValueError):
    """The input is not unambiguously inside the loader's fragment."""


KEYWORDS = frozenset("""
    all and as bigint boolean by cast case check coalesce create cross default
    distinct else end exists false foreign from full group having in inner int
    integer intersect into is join left like limit natural not null offset on
    or order outer over primary recursive references right select table then
    true union unique using values when where window with except
""".split())

TOKEN = re.compile(
    r"(?P<skip>\s+|--[^\r\n]*|/\*[\s\S]*?\*/)"
    r"|(?P<word>[A-Za-z_][A-Za-z0-9_]*)"
    r"|(?P<int>-?[0-9]+)"
    r"|(?P<symbol><=|>=|<>|!=|[=<>(),;.*])"
)


@dataclass(frozen=True)
class Token:
    text: str
    kind: str
    offset: int


def tokenize(sql):
    i = 0
    while i < len(sql):
        match = TOKEN.match(sql, i)
        if match is None:
            raise UnsupportedSQL(f"Unsupported token at character {i+1}: {sql[i:i+20]!r}")
        if match.lastgroup != "skip":
            text = match.group()
            yield Token(text.lower() if match.lastgroup == "word" else text, match.lastgroup, i)
        i = match.end()
    yield Token("", "eof", len(sql))


@dataclass(frozen=True)
class Reference:
    column: str
    qualifier: str | None = None


@dataclass(frozen=True)
class Star:
    qualifier: str | None = None


@dataclass(frozen=True)
class Binding:
    qualifier: str
    name: str
    column: Col


@dataclass(frozen=True)
class Scope:
    bindings: tuple

    @property
    def qualifiers(self):
        return {item.qualifier for item in self.bindings}

    def merged(self, other):
        repeated = self.qualifiers & other.qualifiers
        if repeated:
            raise UnsupportedSQL(f"Repeated table qualifier: {sorted(repeated)[0]}")
        return Scope(self.bindings + other.bindings)

    def resolve(self, expr):
        if isinstance(expr, Reference):
            matches = [item.column for item in self.bindings
                       if item.name == expr.column
                       and (expr.qualifier is None or expr.qualifier == item.qualifier)]
            name = expr.column if expr.qualifier is None else f"{expr.qualifier}.{expr.column}"
            if len(matches) != 1:
                condition = "Ambiguous" if matches else "Unavailable"
                raise UnsupportedSQL(f"{condition} column: {name}")
            return matches[0]
        if isinstance(expr, tuple):
            return (expr[0], *(self.resolve(term) for term in expr[1:]))
        return expr

    def expand(self, star):
        matches = [item for item in self.bindings
                   if star.qualifier is None or star.qualifier == item.qualifier]
        if not matches:
            raise UnsupportedSQL(f"Unavailable table qualifier: {star.qualifier}")
        return tuple((item.name, item.column) for item in matches)


@dataclass(frozen=True)
class TableSpec:
    relation: Relation
    external_columns: tuple

    def exposed(self, qualifier):
        return Scope(tuple(Binding(qualifier, column, Col(field.name))
                           for column, field in zip(self.external_columns, self.relation.fields, strict=True)))


def conjuncts(expr):
    if not isinstance(expr, tuple) or expr[0] != "AND":
        return (expr,)
    return conjuncts(expr[1]) + conjuncts(expr[2])


class Parser:
    def __init__(self, sql):
        self.tokens = tuple(tokenize(sql))
        self.index = 0
        self.schema = {}
        self.used = set()

    def look(self, ahead=0):
        return self.tokens[min(self.index + ahead, len(self.tokens) - 1)]

    def take(self, text):
        if self.look().text == text:
            self.index += 1
            return True
        return False

    def fail(self, message):
        token = self.look()
        context = "end of input" if token.kind == "eof" else repr(token.text)
        raise UnsupportedSQL(f"{message} at character {token.offset+1} near {context}")

    def require(self, text):
        if not self.take(text):
            self.fail(f"Expected {text.upper()}")

    def has_identifier(self):
        token = self.look()
        return token.kind == "word" and token.text not in KEYWORDS

    def identifier(self):
        if not self.has_identifier():
            self.fail("Expected an unquoted identifier")
        result = self.look().text
        self.index += 1
        return result

    def alias(self, default=None):
        if self.take("as") or self.has_identifier():
            return self.identifier()
        return default

    def declare(self):
        self.require("create")
        self.require("table")
        name = self.identifier()
        if name in self.schema:
            self.fail(f"Duplicate schema declaration for {name}")
        self.require("(")
        columns = {}
        while True:
            column = self.identifier()
            if column in columns:
                self.fail(f"Duplicate column {column} in {name}")
            if self.take("boolean"):
                kind = "bool"
            elif any(self.take(word) for word in ("integer", "int", "bigint")):
                kind = "int"
            else:
                self.fail("Expected INTEGER, BIGINT, or BOOLEAN")
            not_null = self.take("not")
            if not_null:
                self.require("null")
            canonical = f"col_{len(self.schema)}_{len(columns)}"
            columns[column] = Field(canonical, kind, not_null)
            if not self.take(","):
                break
        self.require(")")
        self.require(";")
        relation = Relation(f"rel_{len(self.schema)}", tuple(columns.values()))
        self.schema[name] = TableSpec(relation, tuple(columns))

    def atom(self):
        if self.take("("):
            expr = self.expression()
            self.require(")")
            return expr
        if self.take("null"):
            return None
        if self.take("true"):
            return True
        if self.take("false"):
            return False
        if self.take("coalesce"):
            self.require("(")
            args = [self.expression()]
            while self.take(","):
                args.append(self.expression())
            self.require(")")
            return ("COALESCE", *args)
        token = self.look()
        if token.kind == "int":
            digits = token.text.lstrip("-").lstrip("0") or "0"
            if len(digits) > 19:
                self.fail("Integer literal is outside signed 64-bit range")
            value = int(("-" if token.text.startswith("-") else "") + digits)
            if not MIN_BIGINT <= value <= MAX_BIGINT:
                self.fail("Integer literal is outside signed 64-bit range")
            self.index += 1
            return value
        name = self.identifier()
        return Reference(self.identifier(), name) if self.take(".") else Reference(name)

    def comparison(self):
        left = self.atom()
        if self.take("is"):
            negative = self.take("not")
            if self.take("null"):
                result = ("IS NULL", left)
                return ("NOT", result) if negative else result
            self.require("distinct")
            self.require("from")
            result = ("IS NOT DISTINCT FROM", left, self.atom())
            return result if negative else ("NOT", result)
        op = self.look().text
        if op in {"=", "<>", "!=", "<", ">", "<=", ">="}:
            self.index += 1
            return ("<>" if op == "!=" else op, left, self.atom())
        return left

    def negation(self):
        if self.take("not"):
            return ("NOT", self.negation())
        return self.comparison()

    def conjunction(self):
        expr = self.negation()
        while self.take("and"):
            expr = ("AND", expr, self.negation())
        return expr

    def expression(self):
        expr = self.conjunction()
        while self.take("or"):
            expr = ("OR", expr, self.conjunction())
        return expr

    def source(self):
        if self.take("("):
            if self.look().text == "select":
                plan, output = self.select()
                self.require(")")
                alias = self.alias()
                if alias is None:
                    self.fail("A derived SELECT needs an alias")
                names = [name for name, _ in output]
                if any(not isinstance(expr, Col) for _, expr in output):
                    self.fail("A derived SELECT may project only columns")
                if len(names) != len(set(names)):
                    self.fail("A derived SELECT must expose unambiguous column names")
                return plan, Scope(tuple(Binding(alias, name, expr) for name, expr in output))
            result = self.joins()
            self.require(")")
            # A grouped join retains its base qualifiers. A wrapper SELECT can introduce an alias.
            return result
        name = self.identifier()
        if name not in self.schema:
            self.fail(f"No schema for table {name}")
        if name in self.used:
            self.fail(f"Repeated base table {name}")
        self.used.add(name)
        spec = self.schema[name]
        return spec.relation, spec.exposed(self.alias(name))

    def joins(self):
        plan, scope = self.source()
        while self.look().text in {"join", "inner", "left", "right"}:
            token = self.look().text
            kind = "INNER" if token == "join" else token.upper()
            if token != "join":
                self.index += 1
                if kind != "INNER":
                    self.take("outer")
            self.require("join")
            right, right_scope = self.source()
            scope = scope.merged(right_scope)
            self.require("on")
            plan = Join(plan, right, scope.resolve(self.expression()), kind)
        return plan, scope

    def select_item(self):
        if self.take("*"):
            return Star(), None
        if self.has_identifier() and (self.look(1).text, self.look(2).text) == (".", "*"):
            qualifier = self.identifier()
            self.index += 2
            return Star(qualifier), None
        expr = self.expression()
        alias = self.identifier() if self.take("as") else None
        return expr, alias

    def select(self):
        self.require("select")
        items = [self.select_item()]
        while self.take(","):
            items.append(self.select_item())
        self.require("from")
        plan, scope = self.joins()
        if self.take("where"):
            condition = scope.resolve(self.expression())
            for atom in conjuncts(condition):
                plan = Select(plan, atom)
        output = []
        for expr, alias in items:
            if isinstance(expr, Star):
                output.extend(scope.expand(expr))
            else:
                name = alias if alias is not None else (expr.column if isinstance(expr, Reference) else None)
                output.append((name, scope.resolve(expr)))
        return plan, tuple(output)

    def statement(self):
        self.used = set()
        plan, outputs = self.select()
        return plan, tuple(expr for _, expr in outputs), frozenset(self.used)

    def parse_pair(self, name):
        while self.look().text == "create":
            self.declare()
        first, projection, used = self.statement()
        self.require(";")
        second, new_projection, used_new = self.statement()
        self.take(";")
        if self.look().kind != "eof":
            self.fail("Expected end of input after two SELECTs")
        if used != used_new:
            raise UnsupportedSQL("The two queries must use the same base relations")
        if tuple(map(scalar_key, projection)) != tuple(map(scalar_key, new_projection)):
            raise UnsupportedSQL("The two queries must have the same positional root projection")
        tables = tuple(spec.relation for tbl, spec in self.schema.items() if tbl in used)
        pair = Pair(name, first, second, projection, tables, None, None)
        external_names = {spec.relation.name: tbl for tbl, spec in self.schema.items() if tbl in used}
        return pair, external_names

    def pair(self, name):
        pair, external_names = self.parse_pair(name)
        try:
            a, b = prepare(pair)
        except ValueError as error:
            raise UnsupportedSQL(str(error)) from error
        edit = one_edit(a, b)
        return pair, edit, external_names


def one_edit(before, after):
    """Conservative syntactic admission after alignment and type checking."""
    joins = []
    filters = {}

    def compare(a, b, path):
        old = Counter(map(scalar_key, a.filters))
        new = Counter(map(scalar_key, b.filters))
        if old != new:
            filters[path] = old - new, new - old
        if a.left is None:
            return
        if a.outer != b.outer:
            joins.append("join-type-edit")
        if scalar_key(a.on) != scalar_key(b.on):
            joins.append("on-edit")
        compare(a.left, b.left, (*path, 0))
        compare(a.right, b.right, (*path, 1))

    compare(before, after, ())
    if not joins and not filters:
        return "normalized-identical"
    if len(joins) == 1 and not filters:
        return joins[0]
    if not joins and len(filters) == 1:
        removed, added = next(iter(filters.values()))
        if removed.total() <= 1 and added.total() <= 1:
            return "selection-edit"
    if not joins and len(filters) == 2:
        upper, lower = sorted(filters, key=len)
        removed, added = filters[upper]
        lower_removed, lower_added = filters[lower]
        if (lower[:-1] == upper and removed == lower_added and added == lower_removed
                and removed.total() + added.total() == 1):
            return "adjacent-selection-move"
    raise UnsupportedSQL("The normalized queries do not exhibit one admitted local edit")


def load_pair(sql, name="sql-pair"):
    return Parser(sql).pair(name)


def decide_loaded(pair, edit, *, max_supports=100_000, seconds=10):
    if edit == "normalized-identical":
        return "equivalent", 0, None
    return decide(pair, max_supports=max_supports, seconds=seconds)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sql_file", type=Path)
    parser.add_argument("--max-supports", type=int, default=100_000)
    parser.add_argument("--seconds", type=float, default=10)
    args = parser.parse_args()
    if args.max_supports <= 0 or not isfinite(args.seconds) or args.seconds <= 0:
        parser.error("budgets must be finite and positive")
    try:
        pair, edit, names = load_pair(args.sql_file.read_text(encoding="utf-8"), args.sql_file.stem)
        status, visited, witness = decide_loaded(pair, edit, max_supports=args.max_supports, seconds=args.seconds)
    except (UnsupportedSQL, RecursionError) as error:
        print(json.dumps({"status": "unsupported", "reason": str(error)}))
        return 2
    result = {"status": status, "edit": edit, "visited_supports": visited}
    if witness:
        data, first, second = witness
        result["witness"] = {names[table]: rows for table, rows in data.items()}
        result["original_bag"] = list(first.items())
        result["rewritten_bag"] = list(second.items())
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

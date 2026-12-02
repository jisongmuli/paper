"""Independent row interpreter and SQL compiler for the probe's small cases."""
from collections import Counter
from dataclasses import dataclass
from itertools import product
import operator
import sqlite3


COMPARE = {"=": operator.eq, "<>": operator.ne, "<": operator.lt,
           "<=": operator.le, ">": operator.gt, ">=": operator.ge}


@dataclass(frozen=True)
class Col:
    name: str


def interpret(expr, row):
    if isinstance(expr, Col):
        return row[expr.name]
    if not isinstance(expr, tuple):
        return expr
    op, *terms = expr
    args = [interpret(term, row) for term in terms]
    if op == "COALESCE":
        return next((value for value in args if value is not None), None)
    if op == "IS NULL":
        return args[0] is None
    if op == "IS NOT DISTINCT FROM":
        return args[0] == args[1]
    if op == "NOT":
        return None if args[0] is None else not args[0]
    if op == "AND":
        return False if False in args else (None if None in args else True)
    if op == "OR":
        return True if True in args else (None if None in args else False)
    return None if None in args else COMPARE[op](*args)


def scalar_sql(expr):
    if isinstance(expr, Col):
        return expr.name
    if expr is None:
        return "NULL"
    if isinstance(expr, bool):
        return "TRUE" if expr else "FALSE"
    if isinstance(expr, str):
        return "'" + expr.replace("'", "''") + "'"
    if isinstance(expr, int):
        return str(expr)
    op, *terms = expr
    args = [scalar_sql(term) for term in terms]
    if op == "COALESCE":
        return f"COALESCE({', '.join(args)})"
    if op == "IS NULL":
        return f"({args[0]} IS NULL)"
    if op == "NOT":
        return f"(NOT {args[0]})"
    return f"({args[0]} {op} {args[1]})"


@dataclass(frozen=True)
class Table:
    name: str
    column: str
    not_null: bool = False

    @property
    def columns(self):
        return (self.column,)

    def rows(self, data):
        return [{self.column: value} for value in data[self.name]]

    def sql(self):
        return f"SELECT {self.column} FROM {self.name}"


@dataclass(frozen=True)
class Select:
    base: object
    pred: object

    @property
    def columns(self):
        return self.base.columns

    def rows(self, data):
        return [row for row in self.base.rows(data) if interpret(self.pred, row) is True]

    def sql(self):
        return f"SELECT * FROM ({self.base.sql()}) f WHERE {scalar_sql(self.pred)}"


@dataclass(frozen=True)
class Join:
    left: object
    right: object
    pred: object
    kind: str = "LEFT"

    @property
    def columns(self):
        return self.left.columns + self.right.columns

    def rows(self, data):
        if self.kind == "RIGHT":
            return Join(self.right, self.left, self.pred).rows(data)
        rows = []
        right_rows = self.right.rows(data)
        padding = dict.fromkeys(self.right.columns)
        for left in self.left.rows(data):
            candidates = [left | right for right in right_rows]
            matches = [row for row in candidates if interpret(self.pred, row) is True]
            rows.extend(matches or ([left | padding] if self.kind == "LEFT" else []))
        return rows

    def sql(self):
        return (f"SELECT * FROM ({self.left.sql()}) l {self.kind} JOIN "
                f"({self.right.sql()}) r ON {scalar_sql(self.pred)}")


@dataclass(frozen=True)
class Pair:
    name: str
    original: object
    rewrite: object
    projection: tuple
    tables: tuple
    witness_bound: int
    equivalent: bool

    def sql(self, plan):
        output = ", ".join(f"{scalar_sql(expr)} AS out{i}" for i, expr in enumerate(self.projection))
        return f"SELECT {output} FROM ({plan.sql()}) src"

    def evaluate(self, plan, data):
        return Counter(tuple(interpret(expr, row) for expr in self.projection)
                       for row in plan.rows(data))


A, B, C, D = (Table(name, name + "_x") for name in "abcd")
B_NOT_NULL = Table(B.name, B.column, not_null=True)
X, Y, Z, W = (Col(table.column) for table in (A, B, C, D))
EQ = ("=", X, Y)
NE = ("<>", Y, Z)
NULLZ = ("IS NULL", Z)
NULLY = ("IS NULL", Y)
SAMEZ = ("IS NOT DISTINCT FROM", Y, Z)

duck_lower = Join(B, C, NE)
duck_outer = lambda right: Join(A, right, ("<>", X, Y))
pg_lower = Join(B, C, ("=", Y, 1))
pg_outer = lambda right: Join(D, Join(A, right, ("=", Y, 1)), True, "INNER")
two_outer = lambda pred: Select(Join(A, Join(B_NOT_NULL, C, pred),
                                    ("OR", NULLZ, ("=", Z, 1))), NULLY)
mask = lambda p: Join(p, C, ("AND", EQ, ("=", X, Z)), "INNER")
mirror = lambda p: Select(Join(p, C, ("=", Y, Z), "RIGHT"), ("IS NULL", X))
patched_outer = lambda r: Join(A, r, ("AND", EQ, NULLZ))

PAIRS = (
    Pair("duck-second-padding", Select(duck_outer(duck_lower), NULLZ),
         duck_outer(Select(duck_lower, NULLZ)), (X, Y, Z), (A, B, C), 1, False),
    Pair("postgres-second-padding", Select(pg_outer(pg_lower), NULLZ),
         pg_outer(Select(pg_lower, NULLZ)), (W,), (A, B, C, D), 1, False),
    Pair("upper-inner-hides-local-change", mask(Join(A, B, EQ)),
         mask(Join(A, B, True)), (X, ("COALESCE", Z, 0)), (A, B, C), 1, True),
    Pair("upper-on-implies-right-filter", Select(patched_outer(duck_lower), NULLZ),
         patched_outer(Select(duck_lower, NULLZ)), (X, Y), (A, B, C), 1, True),
    Pair("one-duplicate-is-necessary", Join(A, B, True), Join(A, B, False),
         (X, ), (A, B), 1, False),
    Pair("mirror-right-null-padding", mirror(Join(A, B, EQ)),
         mirror(Join(A, B, False)), (X, Y, Z), (A, B, C), 2, False),
    Pair("two-distinct-right-values-are-necessary", two_outer(("=", Z, 0)),
         two_outer(("OR", ("=", Z, 0), ("=", Z, 1))), (X,), (A, B_NOT_NULL, C), 2, False),
    Pair("sqlite-null-rejection", Select(Join(A, C, True), ("NOT", ("AND", False, ("=", Z, 1)))),
         Select(Join(A, C, True, "INNER"), ("NOT", ("AND", False, ("=", Z, 1)))),
         (X, Z), (A, C), 1, False),
    Pair("null-safe-equality-is-observable", Join(B, C, SAMEZ), Join(B, C, ("=", Y, Z)),
         (Z,), (B, C), 1, False),
    Pair("synthetic-null-rejected-above", Select(Join(A, C, ("=", X, Z)), ("<", X, Z)),
         Select(Join(A, C, ("=", X, Z), "INNER"), ("<", X, Z)), (X, Z), (A, C), 1, True),
)
DATABASES = (
    {name: () for name in "abcd"},
    {"a": (1, None), "b": (2,), "c": (1,), "d": (1, 1)},
    {"a": (2, 2), "b": (1, 2), "c": (0, 1, 1), "d": (1, 1)},
    {"a": (0, None, None), "b": (1, 1), "c": (None, 2), "d": (0,)},
)


def sql_pair(pair, data):
    with sqlite3.connect(":memory:") as connection:
        for table in pair.tables:
            constraint = " NOT NULL" if table.not_null else ""
            connection.execute(f"CREATE TABLE {table.name}({table.column} INT{constraint})")
            connection.executemany(f"INSERT INTO {table.name} VALUES (?)",
                                   [(value,) for value in data[table.name]])
        return tuple(Counter(connection.execute(pair.sql(plan)))
                     for plan in (pair.original, pair.rewrite))


def python_pair(pair, data):
    return tuple(pair.evaluate(plan, data) for plan in (pair.original, pair.rewrite))


def assignments(tables, maximum_distinct, duplicate, domain=(None, 0, 1, 2)):
    """Representative finite grids used as regression checks for the proof."""
    from itertools import combinations

    options = []
    for table in tables:
        values = tuple(value for value in domain if value is not None or not table.not_null)
        bags = []
        for count in range(maximum_distinct + 1):
            for support in combinations(values, count):
                bags.append(support)
                if duplicate:
                    bags.extend(support + (value,) for value in support)
        options.append(bags)
    for chosen in product(*options):
        yield dict(zip((table.name for table in tables), chosen, strict=True))


def first_difference(pair, maximum_distinct, duplicate):
    for index, data in enumerate(assignments(pair.tables, maximum_distinct, duplicate), 1):
        old, new = python_pair(pair, data)
        if old != new:
            assert sql_pair(pair, data) == (old, new)
            return index, data, dict(old), dict(new)
    return None


if __name__ == "__main__":
    print("SQLite", sqlite3.sqlite_version)
    for pair in PAIRS:
        for instance, data in enumerate(DATABASES, 1):
            expected = python_pair(pair, data)
            actual = sql_pair(pair, data)
            assert expected == actual, (pair.name, instance, expected, actual)
            print(pair.name, instance, *(dict(rows) for rows in expected))
    print(f"{len(PAIRS) * len(DATABASES)} paired instances, "
          f"{2 * len(PAIRS) * len(DATABASES)} query output comparisons, 0 disagreements")
    for pair in PAIRS:
        witness = first_difference(pair, pair.witness_bound, True)
        assert (witness is None) == pair.equivalent, pair.name
        print("GRID", pair.name, witness)
    assert first_difference(PAIRS[4], 1, False) is None
    assert first_difference(PAIRS[6], 1, True) is None
    print("Both lower-bound examples checked on their smaller grids.")

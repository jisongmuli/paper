"""Check SQL normalization independently with SQLite bag arithmetic."""

from collections import Counter
from itertools import combinations_with_replacement, product
import json
from pathlib import Path
import sqlite3

from align_sql import UnsupportedSQL, load_aligned, verify_sql
from frontend_sql import Parser, load_pair


HERE = Path(__file__).resolve().parent
OUTCOMES = (None, False, True)
BAGS = [()] + [(v,) for v in OUTCOMES] + list(combinations_with_replacement(OUTCOMES, 2))
THREE = "CREATE TABLE a (x BOOLEAN); CREATE TABLE b (y BOOLEAN); CREATE TABLE c (z BOOLEAN);"
FOUR = THREE + " CREATE TABLE d (w BOOLEAN);"
READ = "SELECT a.x, b.y, c.z FROM "
PG_SCHEMA = ";".join(f"CREATE TABLE t{i} (x{i} BOOLEAN)" for i in range(1, 5)) + ";"
PG_ORIGINAL = (HERE / "postgres-original-sql.txt").read_text(encoding="utf-8")
PG_SAFE, PG_UNSAFE = [
    sql for sql in (HERE / "postgres-9df8f903eb67.sql").read_text(encoding="utf-8").split(";")
    if sql.lstrip().startswith("SELECT")
]


def project(connection, sql):
    return Counter(connection.execute(sql))


def raw_statements(sql):
    return [text for text in sql.split(";") if text.strip()]


def check_family(schema, first, second, expected, rotation_counts, tables, check_legacy=False):
    sql = ";".join((schema.rstrip(";"), first, second)) + ";"
    if check_legacy:
        expect_unsupported(load_pair, sql)
    raw, normal, names, alignment = load_aligned(sql)
    assert alignment["left_rotations"] == rotation_counts, alignment
    verdict = verify_sql(sql)
    assert verdict["status"] == expected, verdict
    statements = raw_statements(sql)
    native_sql = statements[-2:]
    normalized_sql = [normal.sql(plan) for plan in (normal.original, normal.rewrite)]
    assert names == {f"rel_{i}": name for i, name in enumerate(tables)}
    assert raw.projection == normal.projection
    differences = 0
    with sqlite3.connect(":memory:") as db, sqlite3.connect(":memory:") as canonical:
        db.executescript(";".join(statements[:-2]) + ";")
        for table in normal.tables:
            fields = ", ".join(f"{field.name} {'INTEGER' if field.kind == 'int' else 'BOOLEAN'}"
                               for field in table.fields)
            canonical.execute(f"CREATE TABLE {table.name} ({fields})")
        for bags in product(BAGS, repeat=len(tables)):
            for name, table, bag in zip(tables, normal.tables, bags, strict=True):
                db.execute(f"DELETE FROM {name}")
                db.executemany(f"INSERT INTO {name} VALUES (?)", [(value,) for value in bag])
                canonical.execute(f"DELETE FROM {table.name}")
                canonical.executemany(f"INSERT INTO {table.name} VALUES (?)", [(value,) for value in bag])
            actual = [project(db, query) for query in native_sql]
            normalized = [project(canonical, query) for query in normalized_sql]
            assert actual == normalized, (bags, actual, normalized, sql)
            differences += actual[0] != actual[1]
        if "witness" in verdict:
            load_native(db, tables, verdict["witness"])
            assert project(db, native_sql[0]) != project(db, native_sql[1])
        if tables[0] == "t1":
            load_native(db, tables, {name: [(True,), (True,)] for name in tables})
            result_sizes = [project(db, query).total() for query in native_sql]
            assert result_sizes == ([0, 0] if expected == "equivalent" else [0, 4])
            verdict["upstream_all_true_row_counts"] = result_sizes
    assert (differences == 0) == (expected == "equivalent")
    verdict["databases"] = len(BAGS) ** len(tables)
    verdict["differing_databases"] = differences
    return verdict


def load_native(db, tables, relation_rows):
    for table in tables:
        db.execute(f"DELETE FROM {table}")
        db.executemany(f"INSERT INTO {table} VALUES (?)", relation_rows[table])


def expect_unsupported(checker, sql):
    try:
        checker(sql)
    except UnsupportedSQL:
        return
    raise AssertionError("Pair should have been rejected")


def main():
    results = {}
    sample = (
        ("postgres-safe", PG_SCHEMA, PG_ORIGINAL, PG_SAFE,
         "equivalent", [1, 0], ("t1", "t2", "t3", "t4")),
        ("postgres-unsafe", PG_SCHEMA, PG_ORIGINAL, PG_UNSAFE,
         "not-equivalent", [1, 0], ("t1", "t2", "t3", "t4")),
        ("mixed-inner-reorder", FOUR,
         "SELECT a.x,b.y,c.z,d.w FROM ((a LEFT JOIN b ON a.x=b.y) "
         "INNER JOIN c ON a.x=c.z) INNER JOIN d ON c.z=d.w WHERE b.y IS NULL",
         "SELECT r.x,r.y,c.z,d.w FROM d INNER JOIN "
         "(c INNER JOIN (SELECT a.x,b.y FROM a LEFT JOIN b ON a.x=b.y "
         "WHERE b.y IS NULL) AS r ON r.x=c.z) ON c.z=d.w",
         "equivalent", [0, 0], ("a", "b", "c", "d")),
        ("mixed-inner-on-edit", FOUR,
         "SELECT a.x,b.y,c.z,d.w FROM ((a LEFT JOIN b ON a.x=b.y) "
         "INNER JOIN c ON a.x=c.z) INNER JOIN d ON c.z=d.w",
         "SELECT a.x,b.y,c.z,d.w FROM d INNER JOIN "
         "(c INNER JOIN (a LEFT JOIN b ON a.x=b.y) ON a.x=c.z) ON c.z<>d.w",
         "not-equivalent", [0, 0], ("a", "b", "c", "d")),
        ("two-rotations", FOUR,
         "SELECT a.x,b.y,c.z,d.w FROM a LEFT JOIN b ON a.x=b.y "
         "LEFT JOIN c ON b.y=c.z LEFT JOIN d ON c.z=d.w",
         "SELECT a.x,b.y,c.z,d.w FROM a LEFT JOIN "
         "(b LEFT JOIN (c LEFT JOIN d ON c.z=d.w) ON b.y=c.z) ON a.x=b.y",
         "equivalent", [2, 0], ("a", "b", "c", "d")),
        ("null-safe-with-explicit-guard", THREE,
         READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c "
         "ON b.y IS NOT NULL AND b.y IS NOT DISTINCT FROM c.z",
         READ + "a LEFT JOIN (b LEFT JOIN c "
         "ON b.y IS NOT NULL AND b.y IS NOT DISTINCT FROM c.z) ON TRUE",
         "equivalent", [1, 0], ("a", "b", "c")),
        ("integer-comparison-after-padding", THREE.replace("BOOLEAN", "INTEGER"),
         READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c ON b.y < c.z",
         READ + "a LEFT JOIN (b LEFT JOIN c ON b.y < c.z) ON TRUE",
         "equivalent", [1, 0], ("a", "b", "c")),
        ("intermediate-output-filter", THREE,
         "SELECT r.x,r.y,c.z FROM (SELECT a.x,b.y FROM a LEFT JOIN b ON TRUE "
         "WHERE b.y IS NULL) AS r LEFT JOIN c ON r.y=c.z",
         READ + "a LEFT JOIN (b LEFT JOIN c ON b.y=c.z) ON TRUE WHERE b.y IS NULL",
         "equivalent", [1, 0], ("a", "b", "c")),
    )
    for name, schema, old, new, verdict, rotations, tables in sample:
        results[name] = check_family(schema, old, new, verdict, rotations, tables, True)
    blocked = [
        (READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c ON b.y IS NULL",
         READ + "a LEFT JOIN (b LEFT JOIN c ON b.y IS NULL) ON TRUE"),
        (READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c ON a.x=c.z",
         READ + "a LEFT JOIN (b LEFT JOIN c ON b.y=c.z) ON TRUE"),
        (READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c ON COALESCE(b.y,TRUE)",
         READ + "a LEFT JOIN (b LEFT JOIN c ON COALESCE(b.y,TRUE)) ON TRUE"),
        (READ + "(a LEFT JOIN b ON TRUE) LEFT JOIN c ON b.y IS NOT DISTINCT FROM c.z",
         READ + "a LEFT JOIN (b LEFT JOIN c ON b.y IS NOT DISTINCT FROM c.z) ON TRUE"),
    ]
    for old, new in blocked:
        sql = ";".join((THREE.rstrip(";"), old, new))
        Parser(sql).parse_pair("boundary")
        expect_unsupported(load_aligned, sql)
    old, new = blocked[0]
    with sqlite3.connect(":memory:") as db:
        db.executescript(THREE + "INSERT INTO a VALUES (1); INSERT INTO c VALUES (1),(1);")
        assert [project(db, query).total() for query in (old, new)] == [2, 1]
    print(json.dumps({"sqlite": sqlite3.sqlite_version, "families": results,
                      "unsupported_checks": len(blocked), "guard_necessity_counts": [2, 1]}, indent=2))


if __name__ == "__main__":
    main()

"""Typed multi-column scans for normalized plans and SQLite replay."""

from collections import Counter
from dataclasses import dataclass
import sqlite3

from probe import Table


@dataclass(frozen=True)
class Field:
    name: str
    kind: str = "int"
    not_null: bool = False


@dataclass(frozen=True)
class Relation:
    name: str
    fields: tuple

    @property
    def columns(self):
        return tuple(field.name for field in self.fields)

    def rows(self, data):
        return [dict(zip(self.columns, values, strict=True)) for values in data[self.name]]

    def sql(self):
        return f"SELECT {', '.join(self.columns)} FROM {self.name}"


def fields(table):
    if isinstance(table, Table):
        return (Field(table.column, not_null=table.not_null),)
    return table.fields


def cells(table, value):
    return (value,) if isinstance(table, Table) else value


def sql_pair(pair, data):
    with sqlite3.connect(":memory:") as connection:
        for table in pair.tables:
            declarations = []
            for field in fields(table):
                dtype = "INTEGER" if field.kind == "int" else "BOOLEAN"
                required = " NOT NULL" if field.not_null else ""
                declarations.append(f"{field.name} {dtype}{required}")
            connection.execute(f"CREATE TABLE {table.name}({', '.join(declarations)})")
            placeholders = ", ".join("?" for _ in declarations)
            connection.executemany(f"INSERT INTO {table.name} VALUES ({placeholders})",
                                   [cells(table, value) for value in data[table.name]])
        return tuple(Counter(connection.execute(pair.sql(plan)))
                     for plan in (pair.original, pair.rewrite))

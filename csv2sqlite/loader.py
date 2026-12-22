"""Write parsed tables into a SQLite database."""

from __future__ import annotations

import os
import sqlite3
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence

from .table import CsvError, Table


class LoadError(ValueError):
    """The database could not be written the way you asked."""


@dataclass
class LoadResult:
    """What happened to one table."""

    table: str
    source: str
    rows: int
    columns: int
    statements: List[str] = field(default_factory=list)
    created: bool = False
    appended: bool = False
    dry_run: bool = False


def table_exists(connection: sqlite3.Connection, name: str) -> bool:
    row = connection.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def load_tables(
    db_path: str,
    tables: Sequence[Table],
    indexes: Sequence[str] = (),
    append: bool = False,
    drop: bool = False,
    dry_run: bool = False,
) -> List[LoadResult]:
    """Create (or append to) one table per parsed CSV."""

    if append and drop:
        raise LoadError("--append and --drop cannot be used together")
    if not tables:
        raise LoadError("no tables to load")

    connection: Optional[sqlite3.Connection] = None
    if not dry_run:
        directory = os.path.dirname(os.path.abspath(db_path))
        if not os.path.isdir(directory):
            raise LoadError(f"cannot write {db_path}: the directory does not exist")
        try:
            connection = sqlite3.connect(db_path)
        except sqlite3.Error as exc:
            raise LoadError(f"cannot open {db_path}: {exc}") from None

    results: List[LoadResult] = []
    try:
        for table in tables:
            result = LoadResult(
                table=table.name,
                source=table.source,
                rows=len(table.rows),
                columns=table.width,
                dry_run=dry_run,
            )
            exists = bool(connection) and table_exists(connection, table.name)
            if exists and not append and not drop:
                raise LoadError(
                    f"{db_path}: table {table.name!r} already exists; pass --append to add rows or --drop to replace it"
                )
            if drop:
                result.statements.append(f'DROP TABLE IF EXISTS "{table.name}"')
                if connection:
                    connection.execute(f'DROP TABLE IF EXISTS "{table.name}"')
            if not exists or drop:
                result.statements.append(table.create_sql())
                result.created = True
                if connection:
                    connection.execute(table.create_sql())
            else:
                result.appended = True

            placeholders = ", ".join("?" for _ in range(table.width))
            insert = f'INSERT INTO "{table.name}" VALUES ({placeholders})'
            if connection and table.rows:
                connection.executemany(insert, table.rows)

            for index_column in indexes:
                statement = table.index_sql([index_column])
                result.statements.append(statement)
                if connection:
                    connection.execute(statement)

            results.append(result)
        if connection:
            connection.commit()
    except sqlite3.Error as exc:
        if connection:
            connection.rollback()
        raise LoadError(f"{db_path}: {exc}") from None
    finally:
        if connection:
            connection.close()
    return results


def database_size(db_path: str) -> int:
    try:
        return os.path.getsize(db_path)
    except OSError:
        return 0

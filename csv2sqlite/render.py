"""The text summary printed after a load."""

from __future__ import annotations

from typing import Sequence

from . import __version__
from .loader import LoadResult, database_size
from .table import Table


def human_bytes(value: float) -> str:
    units = ("B", "KB", "MB", "GB", "TB")
    size = float(value)
    for unit in units:
        if size < 1024 or unit == units[-1]:
            return f"{int(size)} B" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"  # pragma: no cover


def render_summary(db_path: str, results: Sequence[LoadResult], tables: Sequence[Table], dry_run: bool = False) -> str:
    lines = [f"csv2sqlite {__version__}"]
    lines.append(f"database: {db_path}" + (" (dry run, nothing written)" if dry_run else ""))
    by_name = {table.name: table for table in tables}
    for result in results:
        table = by_name.get(result.table)
        action = "created" if result.created else ("appended" if result.appended else "unchanged")
        lines.append("")
        lines.append(f'table "{result.table}"  {action}  {result.rows} rows x {result.columns} cols  from {result.source}')
        if table is not None:
            widths = max((len(column.name) for column in table.columns), default=0)
            for column in table.columns:
                blanks = f"  {column.blanks} empty" if column.blanks else ""
                lines.append(f"  {column.name.ljust(widths)}  {column.kind}{blanks}")
    if dry_run:
        lines.append("")
        lines.append("sql")
        for result in results:
            for statement in result.statements:
                lines.append(f"  {statement};")
    else:
        lines.append("")
        lines.append(f"file size: {human_bytes(database_size(db_path))}")
    return "\n".join(lines)

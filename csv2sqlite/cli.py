"""Command line entry point for csv2sqlite."""

from __future__ import annotations

import argparse
import sys
from typing import Optional, Sequence

from . import __version__
from .loader import LoadError, load_tables
from .render import render_summary
from .table import CsvError, read_csv

PROG = "csv2sqlite"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog=PROG,
        description="Load CSV files into SQLite: type inference, safe column names, indexes.",
        epilog="Example: csv2sqlite shop.db examples/claims.csv examples/payers.csv",
    )
    parser.add_argument("--version", action="version", version=f"{PROG} {__version__}")
    parser.add_argument("database", help="SQLite file to create or add to")
    parser.add_argument("files", nargs="+", help="CSV files, one table each")
    parser.add_argument("--table", default=None, metavar="NAME",
                        help="table name (only with a single CSV; default: the file name)")
    parser.add_argument("--index", action="append", default=[], metavar="COLUMN",
                        help="create an index on this column of every table (repeatable)")
    parser.add_argument("--append", action="store_true", help="add rows to an existing table")
    parser.add_argument("--drop", action="store_true", help="replace an existing table")
    parser.add_argument("--all-text", action="store_true", help="store every column as TEXT")
    parser.add_argument("--dry-run", action="store_true", help="print the SQL, write nothing")
    parser.add_argument("--quiet", action="store_true", help="print nothing on success")
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = build_parser()
    args = parser.parse_args(list(sys.argv[1:] if argv is None else argv))

    if args.table and len(args.files) > 1:
        print("error: --table needs exactly one CSV", file=sys.stderr)
        return 2
    if args.append and args.drop:
        print("error: --append and --drop cannot be used together", file=sys.stderr)
        return 2

    try:
        tables = [
            read_csv(path, name=args.table if len(args.files) == 1 else None, all_text=args.all_text)
            for path in args.files
        ]
    except CsvError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    seen = set()
    for table in tables:
        if table.name in seen:
            print(f"error: two CSVs would create the same table {table.name!r}; rename one", file=sys.stderr)
            return 2
        seen.add(table.name)

    try:
        results = load_tables(
            args.database,
            tables,
            indexes=args.index,
            append=args.append,
            drop=args.drop,
            dry_run=args.dry_run,
        )
    except (LoadError, CsvError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if not args.quiet:
        print(render_summary(args.database, results, tables, dry_run=args.dry_run))
    return 0

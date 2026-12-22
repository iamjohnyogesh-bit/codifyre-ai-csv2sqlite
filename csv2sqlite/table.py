"""Read a CSV, infer its column types, and shape it into a SQLite table."""

from __future__ import annotations

import csv
import io
import re
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Sequence, Tuple

INTEGER = "INTEGER"
REAL = "REAL"
TEXT = "TEXT"

SAMPLE_ROWS = 500

_UNSAFE = re.compile(r"[^0-9a-zA-Z_]+")


class CsvError(ValueError):
    """The CSV could not be read, or cannot become a table."""


@dataclass
class Column:
    """One column: its original header, its SQL name and its inferred type."""

    header: str
    name: str
    kind: str = TEXT
    blanks: int = 0

    @property
    def definition(self) -> str:
        return f'"{self.name}" {self.kind}'


@dataclass
class Table:
    """A parsed CSV, ready to load."""

    source: str
    name: str
    columns: List[Column] = field(default_factory=list)
    rows: List[List[Optional[object]]] = field(default_factory=list)
    delimiter: str = ","

    @property
    def width(self) -> int:
        return len(self.columns)

    def create_sql(self) -> str:
        body = ", ".join(column.definition for column in self.columns)
        return f'CREATE TABLE "{self.name}" ({body})'

    def index_sql(self, columns: Sequence[str]) -> str:
        wanted = [_column_for(self, name) for name in columns]
        suffix = "_".join(column.name for column in wanted)
        joined = ", ".join(f'"{column.name}"' for column in wanted)
        return f'CREATE INDEX IF NOT EXISTS "idx_{self.name}_{suffix}" ON "{self.name}" ({joined})'


def _column_for(table: Table, name: str) -> Column:
    for column in table.columns:
        if column.name == name or column.header == name:
            return column
    for column in table.columns:
        if column.name.lower() == name.strip().lower():
            return column
    known = ", ".join(column.name for column in table.columns)
    raise CsvError(f"{table.source}: no column named {name!r}; the columns are: {known}")


def table_name_for(path: str) -> str:
    """A safe table name from a file name."""

    stem = re.split(r"[\\/]", path)[-1]
    stem = re.sub(r"\.[^.]+$", "", stem)
    cleaned = _UNSAFE.sub("_", stem).strip("_").lower()
    if not cleaned or cleaned[0].isdigit():
        cleaned = "t_" + cleaned if cleaned else "t_data"
    return cleaned


def column_names(headers: Sequence[str]) -> List[str]:
    """Lowercase, underscore-separated, unique names that SQLite will not fight over."""

    names: List[str] = []
    seen: Dict[str, int] = {}
    for position, header in enumerate(headers, start=1):
        raw = (header or "").strip()
        cleaned = _UNSAFE.sub("_", raw).strip("_").lower()
        if not cleaned:
            cleaned = f"column_{position}"
        if cleaned[0].isdigit():
            cleaned = "c_" + cleaned
        if cleaned in seen:
            seen[cleaned] += 1
            cleaned = f"{cleaned}_{seen[cleaned]}"
        else:
            seen[cleaned] = 0
        names.append(cleaned)
    return names


def looks_like_int(value: str) -> bool:
    text = value.strip()
    if not text:
        return False
    if text.startswith(("+", "-")):
        text = text[1:]
    return text.isdigit()


def looks_like_real(value: str) -> bool:
    try:
        float(value.strip())
        return True
    except (TypeError, ValueError):
        return False


def infer_kind(values: Iterable[str]) -> str:
    """INTEGER if every value is a whole number, REAL if every value is a number, else TEXT."""

    saw_value = False
    integer = True
    real = True
    for value in values:
        text = value.strip()
        if not text:
            continue
        saw_value = True
        if integer and not looks_like_int(text):
            integer = False
        if real and not looks_like_real(text):
            real = False
        if not integer and not real:
            return TEXT
    if not saw_value:
        return TEXT
    if integer:
        return INTEGER
    if real:
        return REAL
    return TEXT


def convert(value: str, kind: str) -> Optional[object]:
    """Turn a CSV cell into the value SQLite should store."""

    text = value.strip()
    if text == "":
        return None
    if kind == INTEGER:
        return int(text)
    if kind == REAL:
        return float(text)
    return value


def sniff_delimiter(sample: str, path: str) -> str:
    if path.lower().endswith((".tsv", ".tab")):
        return "\t"
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def read_csv(path: str, name: Optional[str] = None, all_text: bool = False) -> Table:
    """Parse a CSV file into columns and typed rows."""

    try:
        with open(path, "r", encoding="utf-8-sig", newline="") as handle:
            text = handle.read()
    except FileNotFoundError:
        raise CsvError(f"{path}: file not found") from None
    except IsADirectoryError:
        raise CsvError(f"{path}: is a directory") from None
    except UnicodeDecodeError:
        raise CsvError(f"{path}: not valid UTF-8 text") from None
    if not text.strip():
        raise CsvError(f"{path}: file is empty")

    delimiter = sniff_delimiter(text[:8192], path)
    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    try:
        headers = next(reader)
    except StopIteration:
        raise CsvError(f"{path}: file is empty") from None
    if not any(header.strip() for header in headers):
        raise CsvError(f"{path}: the header row is empty")
    names = column_names(headers)
    columns = [Column(header=header.strip(), name=names[index]) for index, header in enumerate(headers)]

    raw_rows: List[List[str]] = []
    for number, row in enumerate(reader, start=2):
        if not any(cell.strip() for cell in row):
            continue
        if len(row) > len(headers):
            raise CsvError(f"{path}: row {number} has {len(row)} cells but the header has {len(headers)}")
        raw_rows.append(list(row) + [""] * (len(headers) - len(row)))

    sample = raw_rows[:SAMPLE_ROWS]
    if not all_text:
        for index, column in enumerate(columns):
            column.kind = infer_kind(row[index] for row in sample)

    rows: List[List[Optional[object]]] = []
    for row in raw_rows:
        converted: List[Optional[object]] = []
        for index, column in enumerate(columns):
            value = convert(row[index], column.kind)
            if value is None:
                column.blanks += 1
            converted.append(value)
        rows.append(converted)

    return Table(source=path, name=name or table_name_for(path), columns=columns, rows=rows, delimiter=delimiter)

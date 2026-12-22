# csv2sqlite

**Codifyre AI** · load CSV files into SQLite so you can query them.

`csv2sqlite` takes one or more CSV files and a database path, infers each
column's type, gives the columns names SQLite will not fight over, and loads the
rows into a table per file. Then you can `GROUP BY`, `JOIN` and `EXPLAIN` your
spreadsheet exports instead of squinting at them.

Pure Python standard library. No dependencies, no server, no ORM.

## Quickstart

```bash
git clone https://github.com/iamjohnyogesh-bit/codifyre-ai-csv2sqlite.git
cd codifyre-ai-csv2sqlite

python3 examples/make_examples.py
python3 -m csv2sqlite shop.db examples/claims.csv examples/payers.csv --index payer
```

Real output:

```
csv2sqlite 0.1.0
database: shop.db

table "claims"  created  5 rows x 6 cols  from examples/claims.csv
  claim_id      TEXT
  payer         TEXT
  service_date  TEXT
  billed        REAL
  paid          REAL  2 empty
  denied        INTEGER

table "payers"  created  3 rows x 3 cols  from examples/payers.csv
  payer        TEXT
  filing_days  INTEGER
  basis        TEXT

file size: 20.0 KB
```

Now it is a database:

```bash
sqlite3 shop.db 'select payer, count(*), sum(billed) from claims group by payer order by 2 desc'
```

```
Aetna|2|5120.0
Medicare|2|3350.5
Cigna|1|980.0
```

## How it decides

- **Table name**: the file name, lowercased and cleaned (`Claims Export.csv` to
  `claims_export`). `--table` overrides it for a single file.
- **Column names**: lowercased, spaces and punctuation to underscores, a leading
  digit gets a `c_` prefix, empty headers become `column_N`, and duplicates get a
  numeric suffix. Nothing is ever silently dropped.
- **Types**, from the first 500 rows: `INTEGER` if every value is a whole number,
  `REAL` if every value is a number, otherwise `TEXT`. An empty cell becomes
  `NULL`. `--all-text` keeps everything as text, which is what you want for ZIP
  codes, claim numbers and anything with a leading zero you care about.
- **Delimiter**: sniffed from the first lines, so comma, semicolon, tab and pipe
  all work; `.tsv` is always a tab.
- **Rows**: a row shorter than the header is padded with `NULL`; a row longer
  than the header stops the load with the row number, because that usually means
  an unquoted comma, and guessing there would corrupt the data.

## Options

| Option | What it does |
| --- | --- |
| `--table NAME` | table name (single CSV only; default: the file name) |
| `--index COLUMN` | create an index on this column in every table (repeatable) |
| `--append` | add rows to an existing table |
| `--drop` | replace an existing table |
| `--all-text` | store every column as TEXT |
| `--dry-run` | print the SQL and write nothing |
| `--quiet` | print nothing on success |

Exit codes: `0` loaded (or a clean dry run), `2` a file or the database could not
be read, or an argument was invalid. Loading into an existing table without
`--append` or `--drop` is an error, never a silent merge.

## What is checked

- **Naming**: spaces, punctuation, leading digits, empty headers, duplicate
  headers, and a file name that is all punctuation.
- **Types**: integers, reals, mixed columns, blanks ignored, all-blank columns,
  leading zeros, and `--all-text`.
- **Reading**: quoted values with commas and newlines, semicolon and tab
  delimiters, short rows padded, a ragged row refused with its row number, an
  empty file, a missing file.
- **Loading**: table and rows created, types that reach SQLite, an existing table
  refused, `--append`, `--drop`, an index created, a dry run that writes nothing,
  a missing directory, and `--append` with `--drop` refused.

## Install

```bash
python3 -m pip install -e .
csv2sqlite shop.db examples/claims.csv
```

Python 3.9 or newer.

## Tests

```bash
python3 -m unittest discover -s tests -t .
```

50 tests cover the CSV reader, the type inference, the SQLite writer and every
CLI exit code. They load into real SQLite files and query them back, so the
types are checked against the database, not against a string.

## License

MIT, Copyright (c) 2026 Yogesh Ramasubbu. See [LICENSE](LICENSE).

Built by [Codifyre AI](https://github.com/iamjohnyogesh-bit).

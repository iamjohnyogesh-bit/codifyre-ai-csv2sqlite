"""Tests for reading a CSV and inferring its columns."""

import os
import tempfile
import unittest

from csv2sqlite.table import (
    INTEGER,
    REAL,
    TEXT,
    CsvError,
    column_names,
    convert,
    infer_kind,
    read_csv,
    table_name_for,
)


class NamingTests(unittest.TestCase):
    def test_column_names(self):
        self.assertEqual(
            column_names(["Claim ID", "Payer", "2026 total", ""]),
            ["claim_id", "payer", "c_2026_total", "column_4"],
        )

    def test_duplicate_headers_get_suffixes(self):
        self.assertEqual(column_names(["id", "id", "ID"]), ["id", "id_1", "id_2"])

    def test_table_name(self):
        self.assertEqual(table_name_for("examples/Claims Export.csv"), "claims_export")
        self.assertEqual(table_name_for("2026.csv"), "t_2026")
        self.assertEqual(table_name_for("---.csv"), "t_data")


class InferenceTests(unittest.TestCase):
    def test_integers(self):
        self.assertEqual(infer_kind(["1", "2", "-3"]), INTEGER)

    def test_reals(self):
        self.assertEqual(infer_kind(["1", "2.5"]), REAL)

    def test_text(self):
        self.assertEqual(infer_kind(["1", "two"]), TEXT)

    def test_blanks_are_ignored(self):
        self.assertEqual(infer_kind(["", "7", ""]), INTEGER)

    def test_all_blank_is_text(self):
        self.assertEqual(infer_kind(["", ""]), TEXT)

    def test_leading_zero_is_still_an_integer(self):
        self.assertEqual(infer_kind(["007"]), INTEGER)

    def test_convert(self):
        self.assertEqual(convert(" 12 ", INTEGER), 12)
        self.assertEqual(convert("1.5", REAL), 1.5)
        self.assertEqual(convert("abc", TEXT), "abc")
        self.assertIsNone(convert("", TEXT))


class ReadCsvTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, name, text):
        path = os.path.join(self.tmp.name, name)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)
        return path

    def test_columns_and_types(self):
        path = self.write("claims.csv", "claim_id,payer,billed\nC-1,Aetna,4800.50\nC-2,Medicare,\n")
        table = read_csv(path)
        self.assertEqual(table.name, "claims")
        self.assertEqual([column.kind for column in table.columns], [TEXT, TEXT, REAL])
        self.assertEqual(table.rows[0], ["C-1", "Aetna", 4800.5])
        self.assertEqual(table.rows[1], ["C-2", "Medicare", None])

    def test_blank_count(self):
        path = self.write("t.csv", "a,b\n1,\n2,\n")
        table = read_csv(path)
        self.assertEqual(table.columns[1].blanks, 2)

    def test_all_text(self):
        path = self.write("t.csv", "a,b\n1,2\n")
        table = read_csv(path, all_text=True)
        self.assertEqual([column.kind for column in table.columns], [TEXT, TEXT])
        self.assertEqual(table.rows[0], ["1", "2"])

    def test_quoted_values_survive(self):
        path = self.write("t.csv", 'id,name\n1,"Smith, Ada"\n2,"line one\nline two"\n')
        table = read_csv(path)
        self.assertEqual(table.rows[0][1], "Smith, Ada")
        self.assertEqual(table.rows[1][1], "line one\nline two")

    def test_semicolon_delimiter(self):
        path = self.write("t.csv", "a;b\n1;2\n")
        table = read_csv(path)
        self.assertEqual(table.delimiter, ";")
        self.assertEqual(table.rows[0], [1, 2])

    def test_tsv(self):
        path = self.write("t.tsv", "a\tb\n1\t2\n")
        table = read_csv(path)
        self.assertEqual(table.delimiter, "\t")
        self.assertEqual(table.width, 2)

    def test_short_rows_are_padded(self):
        path = self.write("t.csv", "a,b,c\n1\n")
        table = read_csv(path)
        self.assertEqual(table.rows[0], [1, None, None])

    def test_ragged_row_is_an_error(self):
        path = self.write("t.csv", "a,b\n1,2,3\n")
        with self.assertRaises(CsvError) as caught:
            read_csv(path)
        self.assertIn("row 2 has 3 cells", str(caught.exception))

    def test_empty_file(self):
        path = self.write("t.csv", "")
        with self.assertRaises(CsvError) as caught:
            read_csv(path)
        self.assertIn("file is empty", str(caught.exception))

    def test_missing_file(self):
        with self.assertRaises(CsvError) as caught:
            read_csv(os.path.join(self.tmp.name, "nope.csv"))
        self.assertIn("file not found", str(caught.exception))

    def test_explicit_name(self):
        path = self.write("t.csv", "a\n1\n")
        self.assertEqual(read_csv(path, name="custom").name, "custom")

    def test_create_sql(self):
        path = self.write("t.csv", "Claim ID,billed\nC-1,1.5\n")
        table = read_csv(path)
        self.assertEqual(table.create_sql(), 'CREATE TABLE "t" ("claim_id" TEXT, "billed" REAL)')

    def test_index_sql(self):
        path = self.write("t.csv", "id,payer\n1,Aetna\n")
        table = read_csv(path)
        self.assertEqual(
            table.index_sql(["payer"]),
            'CREATE INDEX IF NOT EXISTS "idx_t_payer" ON "t" ("payer")',
        )

    def test_index_on_unknown_column(self):
        path = self.write("t.csv", "id\n1\n")
        table = read_csv(path)
        with self.assertRaises(CsvError) as caught:
            table.index_sql(["nope"])
        self.assertIn("no column named", str(caught.exception))


if __name__ == "__main__":
    unittest.main()

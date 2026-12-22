"""Tests for the command line interface."""

import contextlib
import io
import os
import sqlite3
import tempfile
import unittest

from csv2sqlite.cli import main


class CliTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = os.path.join(self.tmp.name, "shop.db")
        self.claims = os.path.join(self.tmp.name, "claims.csv")
        self.payers = os.path.join(self.tmp.name, "payers.csv")
        with open(self.claims, "w", encoding="utf-8") as handle:
            handle.write("claim_id,payer,billed\nC-1,Aetna,4800.5\nC-2,Medicare,\n")
        with open(self.payers, "w", encoding="utf-8") as handle:
            handle.write("payer,filing_days\nAetna,120\n")

    def run_cli(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = main(list(argv))
        return code, out.getvalue(), err.getvalue()

    def count(self, table):
        connection = sqlite3.connect(self.db)
        try:
            return connection.execute(f'SELECT count(*) FROM "{table}"').fetchone()[0]
        finally:
            connection.close()

    def test_loads_one_file(self):
        code, out, err = self.run_cli(self.db, self.claims)
        self.assertEqual(code, 0)
        self.assertIn('table "claims"  created  2 rows x 3 cols', out)
        self.assertIn("billed    REAL  1 empty", out)
        self.assertEqual(err, "")
        self.assertEqual(self.count("claims"), 2)

    def test_loads_two_files(self):
        code, out, _ = self.run_cli(self.db, self.claims, self.payers)
        self.assertEqual(code, 0)
        self.assertEqual(self.count("claims"), 2)
        self.assertEqual(self.count("payers"), 1)

    def test_table_name(self):
        code, out, _ = self.run_cli(self.db, self.claims, "--table", "billing")
        self.assertEqual(code, 0)
        self.assertIn('table "billing"', out)
        self.assertEqual(self.count("billing"), 2)

    def test_table_name_with_two_files(self):
        code, _, err = self.run_cli(self.db, self.claims, self.payers, "--table", "x")
        self.assertEqual(code, 2)
        self.assertIn("needs exactly one CSV", err)

    def test_dry_run(self):
        code, out, _ = self.run_cli(self.db, self.claims, "--dry-run")
        self.assertEqual(code, 0)
        self.assertIn("dry run", out)
        self.assertIn('CREATE TABLE "claims"', out)
        self.assertFalse(os.path.exists(self.db))

    def test_all_text(self):
        code, out, _ = self.run_cli(self.db, self.claims, "--all-text")
        self.assertEqual(code, 0)
        self.assertIn("billed    TEXT", out)

    def test_index(self):
        code, _, _ = self.run_cli(self.db, self.claims, "--index", "payer")
        self.assertEqual(code, 0)
        connection = sqlite3.connect(self.db)
        try:
            names = [row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type='index'")]
        finally:
            connection.close()
        self.assertIn("idx_claims_payer", names)

    def test_append_and_drop_conflict(self):
        code, _, err = self.run_cli(self.db, self.claims, "--append", "--drop")
        self.assertEqual(code, 2)
        self.assertIn("cannot be used together", err)

    def test_second_load_needs_a_flag(self):
        self.run_cli(self.db, self.claims)
        code, _, err = self.run_cli(self.db, self.claims)
        self.assertEqual(code, 2)
        self.assertIn("already exists", err)

    def test_append(self):
        self.run_cli(self.db, self.claims)
        code, _, _ = self.run_cli(self.db, self.claims, "--append")
        self.assertEqual(code, 0)
        self.assertEqual(self.count("claims"), 4)

    def test_drop(self):
        self.run_cli(self.db, self.claims)
        code, out, _ = self.run_cli(self.db, self.claims, "--drop")
        self.assertEqual(code, 0)
        self.assertIn("created", out)
        self.assertEqual(self.count("claims"), 2)

    def test_missing_file(self):
        code, _, err = self.run_cli(self.db, os.path.join(self.tmp.name, "nope.csv"))
        self.assertEqual(code, 2)
        self.assertIn("file not found", err)

    def test_same_table_name_twice(self):
        twin = os.path.join(self.tmp.name, "sub")
        os.makedirs(twin)
        other = os.path.join(twin, "claims.csv")
        with open(other, "w", encoding="utf-8") as handle:
            handle.write("a\n1\n")
        code, _, err = self.run_cli(self.db, self.claims, other)
        self.assertEqual(code, 2)
        self.assertIn("same table", err)

    def test_quiet(self):
        code, out, _ = self.run_cli(self.db, self.claims, "--quiet")
        self.assertEqual(code, 0)
        self.assertEqual(out, "")


if __name__ == "__main__":
    unittest.main()

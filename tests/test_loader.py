"""Tests for writing tables into SQLite."""

import os
import sqlite3
import tempfile
import unittest

from csv2sqlite.loader import LoadError, database_size, load_tables, table_exists
from csv2sqlite.table import read_csv


class LoaderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.db = os.path.join(self.tmp.name, "shop.db")
        self.csv = os.path.join(self.tmp.name, "claims.csv")
        with open(self.csv, "w", encoding="utf-8") as handle:
            handle.write("claim_id,payer,billed\nC-1,Aetna,4800.5\nC-2,Medicare,\n")
        self.table = read_csv(self.csv)

    def query(self, sql, params=()):
        connection = sqlite3.connect(self.db)
        try:
            return connection.execute(sql, params).fetchall()
        finally:
            connection.close()

    def test_creates_table_and_rows(self):
        results = load_tables(self.db, [self.table])
        self.assertEqual(len(results), 1)
        self.assertTrue(results[0].created)
        self.assertEqual(results[0].rows, 2)
        self.assertEqual(self.query("SELECT count(*) FROM claims"), [(2,)])
        self.assertEqual(
            self.query("SELECT claim_id, payer, billed FROM claims ORDER BY claim_id"),
            [("C-1", "Aetna", 4800.5), ("C-2", "Medicare", None)],
        )

    def test_types_reach_sqlite(self):
        load_tables(self.db, [self.table])
        kinds = dict(self.query("SELECT name, type FROM pragma_table_info('claims')"))
        self.assertEqual(kinds["claim_id"], "TEXT")
        self.assertEqual(kinds["billed"], "REAL")

    def test_existing_table_is_refused(self):
        load_tables(self.db, [self.table])
        with self.assertRaises(LoadError) as caught:
            load_tables(self.db, [self.table])
        self.assertIn("already exists", str(caught.exception))

    def test_append(self):
        load_tables(self.db, [self.table])
        load_tables(self.db, [self.table], append=True)
        self.assertEqual(self.query("SELECT count(*) FROM claims"), [(4,)])

    def test_drop_replaces(self):
        load_tables(self.db, [self.table])
        load_tables(self.db, [self.table], drop=True)
        self.assertEqual(self.query("SELECT count(*) FROM claims"), [(2,)])

    def test_append_and_drop_together(self):
        with self.assertRaises(LoadError):
            load_tables(self.db, [self.table], append=True, drop=True)

    def test_index_created(self):
        load_tables(self.db, [self.table], indexes=["payer"])
        names = [row[0] for row in self.query("SELECT name FROM sqlite_master WHERE type='index'")]
        self.assertIn("idx_claims_payer", names)

    def test_dry_run_writes_nothing(self):
        results = load_tables(self.db, [self.table], dry_run=True)
        self.assertFalse(os.path.exists(self.db))
        self.assertTrue(results[0].dry_run)
        self.assertIn('CREATE TABLE "claims"', results[0].statements[0])

    def test_missing_directory(self):
        with self.assertRaises(LoadError) as caught:
            load_tables(os.path.join(self.tmp.name, "nope", "x.db"), [self.table])
        self.assertIn("directory does not exist", str(caught.exception))

    def test_table_exists_helper(self):
        connection = sqlite3.connect(self.db)
        try:
            self.assertFalse(table_exists(connection, "claims"))
            connection.execute('CREATE TABLE "claims" (a TEXT)')
            self.assertTrue(table_exists(connection, "claims"))
        finally:
            connection.close()

    def test_database_size(self):
        load_tables(self.db, [self.table])
        self.assertGreater(database_size(self.db), 0)
        self.assertEqual(database_size(os.path.join(self.tmp.name, "nope.db")), 0)

    def test_no_tables(self):
        with self.assertRaises(LoadError):
            load_tables(self.db, [])


if __name__ == "__main__":
    unittest.main()

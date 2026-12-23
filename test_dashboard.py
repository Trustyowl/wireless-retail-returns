"""Regression checks for the SQLite export and browser data snapshot."""
import csv
import json
import re
import tempfile
import unittest
from pathlib import Path

from export_dashboard import export_dashboard

ROOT = Path(__file__).resolve().parent
EXPECTED = {"All stores": (16, 5), "Cedar Point": (8, 3), "West Park": (8, 2)}


class DashboardTests(unittest.TestCase):
    def setUp(self):
        with tempfile.TemporaryDirectory() as directory:
            out = Path(directory) / "dashboard.csv"
            self.assertEqual(export_dashboard(ROOT, out), 16)
            with out.open(newline="", encoding="utf-8") as source:
                self.rows = list(csv.DictReader(source))

    def test_sale_grain_and_return_fields(self):
        self.assertEqual(len({row["sale_id"] for row in self.rows}), len(self.rows))
        for row in self.rows:
            self.assertIn(row["is_returned"], {"0", "1"})
            returned = row["is_returned"] == "1"
            self.assertEqual(bool(row["return_reason"]), returned)
            self.assertEqual(bool(row["return_date"]), returned)
            if returned:
                self.assertGreaterEqual(row["return_date"], row["sale_date"])

    def test_expected_store_totals(self):
        for store, expected in EXPECTED.items():
            with self.subTest(store=store):
                rows = [row for row in self.rows if store == "All stores" or row["store"] == store]
                self.assertEqual((len(rows), sum(int(row["is_returned"]) for row in rows)), expected)

    def test_dashboard_snapshot_matches_export(self):
        html = (ROOT / "dashboard.html").read_text(encoding="utf-8")
        match = re.search(r'<script type="application/json" id="sales-data">(.*?)</script>', html, re.S)
        self.assertIsNotNone(match)
        actual = json.loads(match.group(1))
        expected = [[int(row["sale_id"]), row["store"], row["phone_model"], row["return_reason"] or None]
                    for row in self.rows]
        self.assertEqual(actual, expected)


if __name__ == "__main__":
    unittest.main()

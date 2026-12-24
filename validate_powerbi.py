"""Compare Power BI DAX query results to independently aggregated SQLite data.

Usage:
  python validate_powerbi.py --write-expected powerbi_build/expected_slicers.csv
  python validate_powerbi.py --results powerbi_build/actual_slicers.csv
  python validate_powerbi.py --self-test
"""
import argparse
import csv
import io
import math
import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path

from export_dashboard import export_dashboard
from prepare_powerbi import MEASURES, build_package, build_tmdl, build_dax_query, m_text, scenarios

ROOT = Path(__file__).resolve().parent
FIELDS = ("Scenario", *(measure[0] for measure in MEASURES))
SQL = """
SELECT COUNT(*),
       COALESCE(SUM(is_returned), 0),
       CAST(SUM(is_returned) AS REAL) / NULLIF(COUNT(*), 0),
       COALESCE(SUM(sale_price_usd), 0),
       COALESCE(SUM(CASE WHEN is_returned = 1 THEN sale_price_usd ELSE 0 END), 0),
       AVG(CASE WHEN is_returned = 1 THEN julianday(return_date) - julianday(sale_date) END)
FROM exported_sales
"""


def expected_rows(project_dir):
    # Reuse the export's sale grain but calculate all measures independently in SQL.
    with tempfile.TemporaryDirectory() as temporary:
        output = Path(temporary) / "sales.csv"
        export_dashboard(project_dir, output)
        with output.open(newline="", encoding="utf-8") as file:
            rows = list(csv.DictReader(file))
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("""CREATE TABLE exported_sales (
           sale_date TEXT, store TEXT, phone_model TEXT, sale_price_usd INTEGER,
           is_returned INTEGER, return_date TEXT)""")
        db.executemany("INSERT INTO exported_sales VALUES (?, ?, ?, ?, ?, ?)", [
            (r["sale_date"], r["store"], r["phone_model"], int(r["sale_price_usd"]),
             int(r["is_returned"]), r["return_date"] or None) for r in rows
        ])
        result = []
        for label, filters in scenarios(rows):
            where = " AND ".join(field + " = ?" for field, _ in filters)
            values = db.execute(SQL + (" WHERE " + where if where else ""),
                                [value for _, value in filters]).fetchone()
            result.append(dict(zip(FIELDS, (label, *values))))
        return sorted(result, key=lambda row: row["Scenario"])


def write_expected(rows, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as target:
        writer = csv.DictWriter(target, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)


def parse_number(value):
    if value is None:
        raise ValueError("missing cell")
    text = value.strip()
    if text.lower() in ("", "(blank)", "blank", "null"):
        return None
    percent = text.endswith("%")
    cleaned = text.rstrip("%").replace("$", "").replace(",", "").strip()
    number = float(cleaned) / (100 if percent else 1)
    if not math.isfinite(number):
        raise ValueError("non-finite numeric result")
    return number


def read_actual(path):
    raw = path.read_text(encoding="utf-8-sig")
    if not raw.strip():
        raise ValueError("Result file is empty")
    delimiter = "\t" if "\t" in raw.splitlines()[0] else ","
    reader = csv.reader(io.StringIO(raw), delimiter=delimiter)
    headers = next(reader, [])
    headers = [name.strip().removeprefix("[").removesuffix("]") for name in headers]
    if len(headers) != len(set(headers)) or set(headers) != set(FIELDS):
        raise ValueError(f"Unexpected result columns: {headers}. Expected {list(FIELDS)}")
    rows = []
    for cells in reader:
        if not cells or not any(cells):
            continue
        if len(cells) != len(headers):
            raise ValueError(f"Wrong number of cells: {cells}")
        row = dict(zip(headers, cells))
        rows.append({key: value.strip() if key == "Scenario" else parse_number(value)
                     for key, value in row.items()})
    return rows


def compare(expected, actual):
    def indexed(rows):
        values = {}
        for row in rows:
            key = row["Scenario"]
            if key in values:
                raise ValueError(f"Duplicate scenario: {key}")
            values[key] = row
        return values
    left, right = indexed(expected), indexed(actual)
    errors = []
    for missing in sorted(left.keys() - right.keys()):
        errors.append(f"Missing scenario: {missing}")
    for extra in sorted(right.keys() - left.keys()):
        errors.append(f"Unexpected scenario: {extra}")
    for scenario in sorted(left.keys() & right.keys()):
        for column in FIELDS[1:]:
            want, got = left[scenario][column], right[scenario][column]
            # DAX query view shows unformatted values; a small tolerance covers display rounding.
            tolerance = {"Return Rate": 0.000051, "Avg Days to Return": 0.0051}.get(column, 0.0001)
            match = (want is got if want is None or got is None
                     else math.isclose(want, got, rel_tol=0, abs_tol=tolerance))
            if not match:
                errors.append(f"{scenario}: {column}: expected {want}, got {got}")
    return errors


class PowerBiPackageTests(unittest.TestCase):
    def test_package_is_generated_from_export(self):
        with tempfile.TemporaryDirectory() as directory:
            folder = Path(directory)
            self.assertEqual(build_package(ROOT, folder), 16)
            with (folder / "dashboard_sales.csv").open(newline="", encoding="utf-8") as file:
                rows = list(csv.DictReader(file))
            tmdl = (folder / "dashboard-sales.tmdl").read_text(encoding="utf-8")
            dax = (folder / "check_slicers.dax").read_text(encoding="utf-8")
            self.assertEqual(tmdl, build_tmdl(rows))
            self.assertEqual(tmdl.count("\t\t\t\t\t\t{"), 16)
            self.assertIn('nullable date', tmdl)
            self.assertIn('null, null}', tmdl)
            self.assertNotIn("File.Contents", tmdl)
            self.assertEqual(dax, build_dax_query(rows))
            self.assertEqual(dax.count("ROW("), 12)
            self.assertEqual((folder / "power-bi-theme.json").read_bytes(),
                             (ROOT / "power-bi-theme.json").read_bytes())

    def test_expected_metrics(self):
        rows = {r["Scenario"]: r for r in expected_rows(ROOT)}
        self.assertEqual(len(rows), 12)
        all_rows = rows["All stores and models"]
        self.assertEqual([all_rows[k] for k in FIELDS[1:]], [16, 5, .3125, 10884, 4295, 4.4])
        self.assertEqual(rows["Store: Cedar Point"]["Returned Sales Value"], 2497)
        self.assertEqual(rows["Store: West Park"]["Returned Sales Value"], 1798)
        self.assertEqual(rows["Cedar Point / Ridge Fold"]["Return Rate"], .5)
        self.assertIsNone(rows["Cedar Point / Meadow A"]["Avg Days to Return"])
        self.assertEqual(rows["Cedar Point / Meadow A"]["Return Rate"], 0)

    def test_compare_detects_mismatch(self):
        expected = expected_rows(ROOT)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "expected.csv"
            write_expected(expected, path)
            actual = read_actual(path)
            self.assertEqual(compare(expected, actual), [])
            actual[0]["Units Sold"] += 1
            self.assertEqual(len(compare(expected, actual)), 1)
            self.assertTrue(compare(expected, actual[1:]))
            with self.assertRaisesRegex(ValueError, "Duplicate scenario"):
                compare(expected, actual + [actual[0]])
            path.write_text("", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "empty"):
                read_actual(path)
        self.assertEqual(parse_number("31.25%"), .3125)
        self.assertEqual(parse_number("$4,295.00"), 4295)
        self.assertIsNone(parse_number("(Blank)"))
        self.assertEqual(m_text('quote "#(lf)'), '"quote ""#(#)(lf)"')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--write-expected", type=Path)
    actions.add_argument("--results", type=Path)
    actions.add_argument("--self-test", action="store_true")
    args = parser.parse_args()
    if args.self_test:
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(PowerBiPackageTests)
        result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() else 1
    expected = expected_rows(ROOT)
    if args.write_expected:
        write_expected(expected, args.write_expected)
        print(f"Wrote {len(expected)} expected scenarios to {args.write_expected}")
        return 0
    try:
        errors = compare(expected, read_actual(args.results))
    except (OSError, ValueError) as exc:
        parser.exit(1, f"Validation failed: {exc}\n")
    if errors:
        print("\n".join(errors))
        return 1
    print(f"Validated {len(expected)} scenarios against independent SQLite totals.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

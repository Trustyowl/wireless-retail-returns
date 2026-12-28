"""Regression checks for the checked-in Power BI project and its generator.

The tests verify source files, bindings, and reference metrics; none pretends to
run DAX or render the native Power BI report on a non-Windows host.
Set POWERBI_REPORT_AUTHOR to a Microsoft powerbi-report-author executable to
also run the official local PBIR validator.
"""
import csv
import itertools
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

from build_powerbi_project import (
    COLUMNS, HEIGHT, MEASURES, MODEL, NAME, PAGE, REPORT, ROOT, TABLE_NAME,
    WIDTH, build_project, identifier, row_expression,
)
from validate_powerbi import compare, expected_rows, read_actual

CHECKED_IN = ROOT / "powerbi"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def snapshot(folder):
    return {p.relative_to(folder).as_posix(): p.read_bytes()
            for p in folder.rglob("*") if p.is_file() and ".pbi" not in p.parts}


def get_visuals(folder):
    page = folder / REPORT / "definition" / "pages" / PAGE
    visuals = {p.parent.name: read_json(p) for p in (page / "visuals").glob("*/visual.json")}
    return read_json(page / "page.json"), visuals


def projections(visual, role):
    return visual["visual"]["query"]["queryState"][role]["projections"]


class NativeProjectTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory()
        cls.target = Path(cls.temp.name) / "project"
        cls.pbip = build_project(ROOT, cls.target)
        cls.page, cls.visuals = get_visuals(cls.target)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_checked_in_project_is_reproducible(self):
        # Desktop caches are ignored; tracked source files must match a
        # fresh generation exactly, even when built in a different directory.
        self.assertTrue(CHECKED_IN.is_dir(), "Run build_powerbi_project.py --output-dir powerbi")
        generated = snapshot(self.target)
        checked = snapshot(CHECKED_IN)
        self.assertEqual(set(generated), set(checked))
        for path, data in generated.items():
            self.assertEqual(checked[path], data, f"Stale Power BI artifact: {path}")

    def test_output_folder_is_never_overwritten(self):
        sentinel = self.target / "keep.txt"
        sentinel.write_text("existing work")
        try:
            with self.assertRaises(FileExistsError):
                build_project(ROOT, self.target)
            self.assertEqual(sentinel.read_text(), "existing work")
        finally:
            sentinel.unlink()

    def test_report_and_model_reference_local_files(self):
        pbip = read_json(self.pbip)
        self.assertEqual(pbip["artifacts"], [{"report": {"path": REPORT}}])
        pbir = read_json(self.target / REPORT / "definition.pbir")
        self.assertEqual(pbir["datasetReference"], {"byPath": {"path": "../" + MODEL}})
        self.assertTrue((self.target / MODEL / "definition.pbism").is_file())
        platforms = [read_json(self.target / directory / ".platform")
                     for directory in (REPORT, MODEL)]
        self.assertEqual([p["metadata"]["type"] for p in platforms], ["Report", "SemanticModel"])
        self.assertNotEqual(platforms[0]["config"]["logicalId"], platforms[1]["config"]["logicalId"])
        report = read_json(self.target / REPORT / "definition" / "report.json")
        for package in report["resourcePackages"]:
            for resource in package["items"]:
                self.assertTrue((self.target / REPORT / "StaticResources" /
                                 package["name"] / resource["path"]).is_file())
        self.assertNotIn("filterConfig", report)

    def test_model_embeds_export_and_six_measures(self):
        model = read_json(self.target / MODEL / "model.bim")["model"]
        self.assertEqual(len(model["tables"]), 1)
        table = model["tables"][0]
        self.assertEqual(table["name"], TABLE_NAME)
        self.assertEqual([(c["name"], c["dataType"]) for c in table["columns"]],
                         [(n, t) for n, t, _ in COLUMNS])
        self.assertEqual([(m["name"], m["expression"], m["formatString"]) for m in table["measures"]],
                         list(MEASURES))
        self.assertEqual(len(table["partitions"]), 1)
        partition = table["partitions"][0]
        self.assertEqual(partition["mode"], "import")
        self.assertEqual(partition["source"]["type"], "m")
        expression = partition["source"]["expression"]
        self.assertNotIn("File.Contents", "\n".join(expression))
        with (self.target / "validation" / "dashboard_sales.csv").open(newline="", encoding="utf-8") as source:
            rows = list(csv.DictReader(source))
        self.assertEqual(len(rows), 16)
        embedded = [line.strip().removesuffix(",") for line in expression if line.startswith("        {")]
        self.assertEqual(embedded, [row_expression(row) for row in rows])
        self.assertEqual(sum(int(r["is_returned"]) for r in rows), 5)
        self.assertEqual(sum(int(r["sale_price_usd"]) for r in rows), 10884)

    def test_all_visual_bindings_and_interactions(self):
        model_columns = {n for n, _, _ in COLUMNS}
        model_measures = {n for n, _, _ in MEASURES}
        self.assertEqual(len(self.visuals), 15)
        for name, v in self.visuals.items():
            self.assertEqual(name, v["name"])
            for role in v["visual"].get("query", {}).get("queryState", {}).values():
                for binding in role["projections"]:
                    kind, expression = next(iter(binding["field"].items()))
                    self.assertEqual(expression["Expression"]["SourceRef"], {"Entity": TABLE_NAME})
                    self.assertIn(expression["Property"], model_columns if kind == "Column" else model_measures)
                    self.assertEqual(binding["queryRef"], TABLE_NAME + "." + expression["Property"])
        card_measures = {projections(v, "Data")[0]["nativeQueryRef"] for v in self.visuals.values()
                         if v["visual"]["visualType"] == "cardVisual"}
        self.assertEqual(card_measures, model_measures)
        chart = self.visuals[identifier("model-rates")]
        self.assertEqual(projections(chart, "Category")[0]["nativeQueryRef"], "phone_model")
        self.assertEqual(projections(chart, "Y")[0]["nativeQueryRef"], "Return Rate")
        reasons = self.visuals[identifier("reasons")]
        self.assertEqual(projections(reasons, "Series")[0]["nativeQueryRef"], "store")
        self.assertEqual(projections(reasons, "Y")[0]["nativeQueryRef"], "Units Returned")
        self.assertEqual(projections(reasons, "Category")[0]["nativeQueryRef"], "return_reason")
        self.assertNotIn("filterConfig", self.page)
        self.assertEqual([k for k, v in self.visuals.items() if "filterConfig" in v],
                         [identifier("reasons")])
        reason_filter = reasons["filterConfig"]["filters"][0]
        self.assertEqual(reason_filter["field"]["Column"]["Property"], "is_returned")
        condition = reason_filter["filter"]["Where"][0]["Condition"]["In"]
        self.assertEqual(condition["Values"], [[{"Literal": {"Value": "1L"}}]])
        self.assertEqual(condition["Expressions"][0]["Column"]["Expression"]["SourceRef"], {"Source": "s"})
        data_visuals = {n for n,v in self.visuals.items() if v["visual"]["visualType"] != "textbox"}
        for field in ("store", "phone_model"):
            source = identifier(field)
            self.assertEqual(projections(self.visuals[source], "Values")[0]["nativeQueryRef"], field)
            targets = {i["target"] for i in self.page["visualInteractions"]
                       if i["source"] == source and i["type"] == "DataFilter"}
            self.assertEqual(targets, data_visuals - {source})

    def test_layout_and_reference_metrics(self):
        self.assertEqual((self.page["width"], self.page["height"]), (WIDTH, HEIGHT))
        positions = {n: v["position"] for n, v in self.visuals.items()}
        self.assertEqual(len({p["tabOrder"] for p in positions.values()}), len(positions))
        for n, p in positions.items():
            self.assertGreater(p["width"], 0)
            self.assertGreater(p["height"], 0)
            self.assertGreaterEqual(p["x"], 0)
            self.assertGreaterEqual(p["y"], 0)
            self.assertLessEqual(p["x"] + p["width"], WIDTH)
            self.assertLessEqual(p["y"] + p["height"], HEIGHT)
        for (a, p), (b, q) in itertools.combinations(positions.items(), 2):
            overlap = (p["x"] < q["x"] + q["width"] and q["x"] < p["x"] + p["width"] and
                       p["y"] < q["y"] + q["height"] and q["y"] < p["y"] + p["height"])
            self.assertFalse(overlap, f"Overlapping visuals: {a}, {b}")
        actual = read_actual(self.target / "validation" / "expected_slicers.csv")
        self.assertEqual(len(actual), 12)
        self.assertEqual(compare(expected_rows(ROOT), actual), [])
        self.assertEqual(next(r for r in actual if r["Scenario"] == "All stores and models")["Return Rate"], .3125)

    @unittest.skipUnless(os.getenv("POWERBI_REPORT_AUTHOR"),
                         "Set POWERBI_REPORT_AUTHOR for optional Microsoft PBIR validation")
    def test_microsoft_report_author_validator(self):
        result = subprocess.run([os.environ["POWERBI_REPORT_AUTHOR"], "validate",
                                 str(self.target / REPORT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        data = json.loads(result.stdout)["data"]
        self.assertEqual((data["errorCount"], data["warningCount"]), (0, 0), data)


if __name__ == "__main__":
    unittest.main()

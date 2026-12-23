"""Tests for portfolio report, snapshot refresh and optional browser behavior."""
import csv
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from return_analysis import build_report, summarize
from sync_dashboard import regenerate

ROOT = Path(__file__).resolve().parent

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    sync_playwright = None


class ReportTests(unittest.TestCase):
    def test_financial_totals_and_split(self):
        report = build_report(ROOT)
        overall = report["overall"]
        self.assertEqual(overall["gross_sales_usd"], 10884)
        self.assertEqual(overall["returned_sales_value_usd"], 4295)
        self.assertEqual(overall["average_days_to_return"], 4.4)
        for field in ("by_store", "by_phone_model"):
            for metric in ("units_sold", "units_returned", "gross_sales_usd", "returned_sales_value_usd"):
                self.assertEqual(sum(group[metric] for group in report[field].values()), overall[metric])
        self.assertIsNone(report["by_phone_model"]["Meadow A"]["average_days_to_return"])
        self.assertIsNone(summarize([])["return_rate_pct"])

    def test_refresh_detects_stale_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            copy = Path(directory)
            for name in ("data", "sql"):
                shutil.copytree(ROOT / name, copy / name)
            shutil.copyfile(ROOT / "dashboard.html", copy / "dashboard.html")
            self.assertTrue(regenerate(copy, check=True))
            with (copy / "data" / "sales.csv").open("a", encoding="utf-8") as f:
                f.write("17,2026-11-14,West Park,Meadow A,399\n")
            self.assertFalse(regenerate(copy, check=True))
            self.assertTrue(regenerate(copy))
            self.assertTrue(regenerate(copy, check=True))


class JavascriptTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "Install Node.js for JavaScript logic checks")
    def test_dashboard_dom_harness(self):
        """Exercise dashboard event handlers without requiring Chromium."""
        script = r"""const fs = require('fs'), vm = require('vm'), assert = require('assert');
const html = fs.readFileSync('dashboard.html', 'utf8');
const elements = {};
class Element {
 constructor(){ this.children=[]; this.value=''; this.handlers={}; this.textContent=''; }
 append(...nodes){this.children.push(...nodes);}
 replaceChildren(...nodes){this.children=nodes;}
 setAttribute(){}
 addEventListener(event, fn){this.handlers[event]=fn;}
 click(){if(this.handlers.click)this.handlers.click();}
 remove(){}
}
const doc = {getElementById(id){if(!elements[id])elements[id]=new Element();return elements[id]}, createElement(){return new Element()}, body:new Element()};
doc.getElementById('sales-data').textContent=html.match(/<script type="application\/json" id="sales-data">([\s\S]*?)<\/script>/)[1];
let blob;
vm.runInNewContext(html.match(/<script>([\s\S]*?)<\/script>/)[1],{document:doc,Intl,Blob,URL:{createObjectURL(b){blob=b;return 'blob:fake'},revokeObjectURL(){}},setTimeout(fn){fn()}});
const select=(field,value)=>{elements[field].value=value;elements[field].handlers.change()};
const totals=(sold,returned,rate)=>{assert.equal(elements['units-sold'].textContent,sold);assert.equal(elements['units-returned'].textContent,returned);assert.equal(elements['return-rate'].textContent,rate)};
(async()=>{totals(16,5,'31.25%');select('store','Cedar Point');totals(8,3,'37.50%');select('model','Ridge Fold');totals(2,1,'50.00%');elements.download.click();let csv=await blob.text();assert.equal(csv.trim().split('\r\n').length,3);assert(csv.includes('"Cedar Point","Ridge Fold","1","Battery life"'));select('model','Meadow A');totals(3,0,'0.00%');assert(elements['returns-chart'].children[0].textContent.includes('No matching returns'));elements.reset.click();totals(16,5,'31.25%');select('store','West Park');totals(8,2,'25.00%');console.log('Dashboard JavaScript behavior passed DOM harness')})().catch(e=>{console.error(e);process.exitCode=1});
"""
        result = subprocess.run(["node", "-e", script], cwd=ROOT, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


@unittest.skipUnless(sync_playwright is not None and os.environ.get("RUN_BROWSER_TESTS") == "1",
                     "Set RUN_BROWSER_TESTS=1 after installing Playwright and Chromium")
class BrowserTests(unittest.TestCase):
    def test_model_store_filters_reset_and_download(self):
        with sync_playwright() as p:
            executable = os.environ.get("CHROMIUM_PATH")
            browser = p.chromium.launch(**({"executable_path": executable} if executable else {}))
            try:
                page = browser.new_page(accept_downloads=True, viewport={"width": 375, "height": 812})
                errors = []
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.goto((ROOT / "dashboard.html").as_uri())

                def totals(sold, returned, rate):
                    self.assertEqual(page.locator("#units-sold").inner_text(), str(sold))
                    self.assertEqual(page.locator("#units-returned").inner_text(), str(returned))
                    self.assertEqual(page.locator("#return-rate").inner_text(), rate)

                totals(16, 5, "31.25%")
                page.select_option("#store", "Cedar Point")
                totals(8, 3, "37.50%")
                page.select_option("#model", "Ridge Fold")
                totals(2, 1, "50.00%")
                with page.expect_download() as pending:
                    page.click("#download")
                with pending.value.path().open(newline="", encoding="utf-8") as source:
                    rows = list(csv.DictReader(source))
                self.assertEqual(len(rows), 2)
                self.assertEqual({row["store"] for row in rows}, {"Cedar Point"})
                self.assertEqual({row["phone_model"] for row in rows}, {"Ridge Fold"})
                self.assertEqual(sum(int(row["is_returned"]) for row in rows), 1)
                page.select_option("#model", "Meadow A")
                totals(3, 0, "0.00%")
                self.assertIn("No matching returns", page.locator("#returns-chart").inner_text())
                page.click("#reset")
                totals(16, 5, "31.25%")
                page.select_option("#store", "West Park")
                totals(8, 2, "25.00%")
                self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
                self.assertEqual(errors, [])
            finally:
                browser.close()


if __name__ == "__main__":
    unittest.main()

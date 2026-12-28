# Wireless Retail Returns

Which phone models have the highest return rates, and what reasons do customers give when they return them? This portfolio project is inspired by my experience in wireless retail.

## Quick start

- **Power BI:** download or clone the repository, extract it to a short local path on Windows, and open [Wireless Retail Returns.pbip](powerbi/Wireless%20Retail%20Returns.pbip) in a current Power BI Desktop installation. Keep the report and semantic-model folders beside the PBIP file. Refresh the model, then follow the acceptance checks below.
- **Browser:** open [dashboard.html](dashboard.html) locally; filters and filtered CSV export work without a server.
- **Source:** the reproducible SQL, Python, DAX, TMSL and PBIR definitions are included. No customer data, external account or hardcoded source-file path is required.

![Browser dashboard overview, simulated data](portfolio/browser-overview.png)

*Actual browser-dashboard screenshot, not a Power BI Desktop screenshot. See the [filtered example](portfolio/browser-filtered.png) for Cedar Point / Ridge Fold.*

## Project overview

This repository starts with 16 simulated phone sales and 5 simulated returns across two fictional stores. The sample contains no customer or employer data. The numbers are for practicing analysis and should not be used to draw conclusions about real stores or phones.

| File | What it contains |
| --- | --- |
| `data/sales.csv` | One row per phone sold, with a sale ID, date, store, model, and price in USD |
| `data/returns.csv` | One row per returned phone, with the original sale ID, return date, and recorded reason |
| `sql/schema.sql` | Two SQLite tables linked by sale ID |

## Load the data

From the repository root, run `sqlite3 :memory:` in a terminal with the SQLite command-line tool installed. Paste these commands into the SQLite prompt.

```sql
.read sql/schema.sql
.import --csv --skip 1 data/sales.csv sales
.import --csv --skip 1 data/returns.csv returns
PRAGMA foreign_key_check;
SELECT COUNT(*) AS phones_sold FROM sales;
SELECT COUNT(*) AS phones_returned FROM returns;
```

The foreign-key check should return no rows, and the counts should be 16 sales and 5 returns. The database lives in memory and closes when you leave SQLite.

## Return rates by phone model

After loading the data, run `.read sql/return_rates_by_model.sql` in the same SQLite session. The query divides returned units by all sold units for each model. The left join keeps models with zero returns in the results.

| Phone model | Units sold | Units returned | Return rate |
| --- | ---: | ---: | ---: |
| Ridge Fold | 3 | 2 | 66.67% |
| Harbor X | 8 | 3 | 37.50% |
| Meadow A | 5 | 0 | 0.00% |

Harbor X had the most returns in the sample. Ridge Fold had the highest return rate, with two returns out of three sales.

## Return reasons by model and store

After loading the data, run `.read sql/return_reasons_by_model_and_store.sql`. The query links each return to its original sale and counts returns by the store that sold the phone, phone model, and recorded reason.

| Selling store | Phone model | Return reason | Units returned |
| --- | --- | --- | ---: |
| Cedar Point | Harbor X | Activation issue | 1 |
| Cedar Point | Harbor X | Changed mind | 1 |
| Cedar Point | Ridge Fold | Battery life | 1 |
| West Park | Harbor X | Changed mind | 1 |
| West Park | Ridge Fold | Size and weight | 1 |

Changed mind was the only reason recorded at both stores, and both of those returns were for the Harbor X.

## Power BI dashboard dataset

Run these commands in the same SQLite session after loading the sample data. They write `dashboard_sales.csv` in the repository root.

```text
.headers on
.mode csv
.once dashboard_sales.csv
.read sql/dashboard_sales.sql
```

The export has one row per sale. The `is_returned` column is 1 for returned units and 0 for all other sales. Return dates and reasons are blank when there is no matching return.

Import the CSV as a table named `Dashboard Sales` and use these measures. Format `Return Rate` as a percentage.

```dax
Units Sold = COUNTROWS('Dashboard Sales')
Units Returned = SUM('Dashboard Sales'[is_returned])
Return Rate = DIVIDE([Units Returned], [Units Sold])
```

The unfiltered report should show **16 units sold**, **5 units returned**, and a **31.25% return rate**.

## Native Power BI project

The checked-in [Power BI project folder](powerbi/) contains an editable PBIP report with an embedded TMSL semantic model and an enhanced PBIR report definition. It includes one 1280 × 720 overview page, six KPI cards, two dropdown slicers, two bar charts, a store/model summary table, and the simulated-data and returned-value caveats. The browser version remains a separate interactive preview.

### Open the report

1. Download the entire repository using GitHub **Code → Download ZIP** or clone it. Extract the files to a short local path such as `C:\WirelessReturns`.
2. Open `powerbi/Wireless Retail Returns.pbip` in the current Windows Power BI Desktop release (or use File → Open). Do not move the .pbip separately from its .Report and .SemanticModel folders. See [Microsoft's PBIP documentation](https://learn.microsoft.com/en-us/power-bi/developer/projects/projects-overview).
3. Select **Home → Refresh** to populate the embedded 16 simulated sales. Confirm there are 16 rows and six listed measures. Use the store/model slicers and check the values below.
4. Run the DAX query and verify the report in Desktop. If it passes, use **File → Save as** to export a native `.pbix` copy and capture an actual Desktop screenshot. A PBIP is the source project; this repository does not claim to contain a Desktop-generated PBIX.

### Report content

| Visual | Fields and settings |
| --- | --- |
| Store/model slicers | `store`, `phone_model`; both filter all data visuals |
| Six KPI cards | Units Sold, Units Returned, Return Rate, Gross Sales Value, Returned Sales Value, Avg Days to Return |
| Model comparison | Bar chart, `phone_model` axis, Return Rate value, sold and returned counts in tooltips |
| Return reasons | Stacked bar chart, `return_reason` axis, `store` legend, Units Returned value |
| Store/model summary | Flat table, all store/model combinations, unit counts, return rate, sales values and days |
| Report note | Returned sales value is original sale price, not refunds, loss or profit. No-return average is blank. |

Only the return-reasons chart is scoped to `is_returned = 1`; the page and other visuals continue to use all sales so the denominator is correct.

### Reproduce from source

With Python 3.10 or newer, generate a fresh project in a **new** output folder (the generator refuses to overwrite existing reports):

```bash
python build_powerbi_project.py --output-dir wireless_powerbi
python -m unittest discover -v
python validate_powerbi.py --self-test
```

The generated project includes the same embedded rows and six DAX measures as the checked-in project. The [validation folder](powerbi/validation/) contains:

| File | Purpose |
| --- | --- |
| `dashboard-sales.tmdl` | Standalone typed model script (alternative model-only setup for a blank Desktop report) |
| `dashboard_sales.csv` | Full SQL-derived export |
| `check_slicers.dax` | Query for all 12 current filter scenarios |
| `expected_slicers.csv` | Independent SQLite reference results, not an actual DAX result |
| `power-bi-theme.json` | Custom color theme |

The supplied base-theme resource was produced by Microsoft's `powerbi-report-author` 0.5.0 scaffold, and the report uses the custom project palette. The PBIR definitions reference [Microsoft's public schemas](https://github.com/microsoft/json-schemas/tree/main/fabric/item/report). If the input sales/returns change, generate a new project and refresh the browser snapshot instead of editing the embedded rows manually.

### Validation

The checked-in PBIP report source was checked against the public JSON schemas (24 documents), and the Microsoft report-authoring CLI reported zero errors and zero warnings. The semantic model passed deserialization and serialization round-trip through Microsoft's Tabular Object Model (TOM), and the Microsoft Power Query parser accepted the embedded M expression. The Python suite, optional real Chromium browser test, optional Microsoft PBIR validation test and independent SQL checks all passed (17 tests total across the two unittest commands). The Open/Refresh and DAX engine checks inside Power BI Desktop remain required because Desktop was not available in the authoring environment.

To repeat the optional report- and model-metadata checks:

```bash
# Node.js 22+, public package, no Fabric account or workspace required
npx --package @microsoft/powerbi-report-authoring-cli@0.5.0 powerbi-report-author validate "powerbi/Wireless Retail Returns.Report"
# .NET 8 SDK, Microsoft TOM metadata serialization only
dotnet run --project tools/modelcheck -- "powerbi/Wireless Retail Returns.SemanticModel/model.bim"
# Node.js 22+, Power Query/M syntax (not runtime)
npm install --prefix tools/powerquery-check
node tools/powerquery-check/check.cjs "powerbi/Wireless Retail Returns.SemanticModel/model.bim"
```

In Power BI's [DAX query view](https://learn.microsoft.com/en-us/power-bi/transform-model/dax-query-view), paste `powerbi/validation/check_slicers.dax`, run it, and copy or export the result grid with headers to a CSV or tab-delimited file. Compare it against the independent SQL results:

```bash
python validate_powerbi.py --results powerbi/validation/actual_slicers.csv
```

The verifier reports missing, extra, duplicated or incorrect scenarios. It returns a nonzero exit code on mismatch; Return Rate is represented as a decimal fraction in raw output (0.3125 = 31.25%). Check these visual interactions separately:

| Filter | Sold | Returned | Return rate | Returned sales value | Avg days |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 16 | 5 | 31.25% | $4,295 | 4.40 |
| Cedar Point | 8 | 3 | 37.50% | $2,497 | 4.33 |
| West Park | 8 | 2 | 25.00% | $1,798 | 4.50 |
| Cedar Point / Ridge Fold | 2 | 1 | 50.00% | $1,099 | 5.00 |
| Cedar Point / Meadow A | 3 | 0 | 0.00% | $0 | blank |

No actual DAX engine result or Power BI Desktop screenshot is represented as verified. The browser preview was genuinely rendered and tested; the [portfolio screenshots](portfolio/) show its overall and filtered states.

## Interactive preview and repeatable workflow

Download or clone the repository, then open `dashboard.html` in a browser. The preview works offline with the embedded simulated dataset. Filter by store and phone model, reset or download the selected sales as a CSV. The browser CSV excludes price and dates; use the Python export for the full Power BI dataset.

From the repository root, using Python 3.10 or newer:

```bash
python export_dashboard.py --output dashboard_sales.csv
python sync_dashboard.py
python sync_dashboard.py --check
python return_analysis.py --output returns_summary.json
python -m unittest discover -v
```

The refresh script regenerates the embedded snapshot from SQLite instead of maintaining the rows by hand. The checks compare the export, browser data, and store totals, verify that stale data is detected, and reconcile financial metrics. Node.js is optional for the dashboard JavaScript logic checks. To run the optional real-browser smoke test, install Playwright and its Chromium browser, then set `RUN_BROWSER_TESTS=1` before running the test suite. If using an existing Chromium installation, set `CHROMIUM_PATH` to its executable.

## Business findings from the simulated sample

| Metric | Result |
| --- | ---: |
| Gross recorded sales | $10,884 |
| Original sale value of returned units | $4,295 |
| Average time to return | 4.4 days |

The original sale value of returned units measures exposure, not actual refunds, losses or profit. Cedar Point recorded 3 returns out of 8 sales; West Park recorded 2 out of 8. Harbor X generated the most returns, but Ridge Fold recorded the highest return rate. Ridge Fold also accounted for $2,198 in returned sales value against Harbor X's $2,097.

If a real dataset showed this pattern, I would investigate phone-specific return reasons before changing inventory or training. I would collect a larger sample, add return disposition and verified refund amounts, and compare results across dates and stores. This tiny fictional dataset demonstrates the workflow and does not establish real commercial trends.

## Completion and handoff

The analytics workflow, browser dashboard, editable native Power BI project source, generated reference data, validation tools, documentation and browser screenshots are complete and available in this repository. The remaining Windows-only acceptance step is to open and refresh the PBIP, run the DAX query, check slicer rendering and save a PBIX if needed. Do not treat file/schema checks as proof that Power BI Desktop has rendered or refreshed the report.

# Wireless Retail Returns

Which phone models have the highest return rates, and what reasons do customers give when they return them? This portfolio project is inspired by my experience in wireless retail.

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

## Build the native Power BI report

The browser dashboard is an interactive preview, not a PBIX file. The next step is to build a native report in Power BI Desktop on Windows. A portable semantic-model package is now generated from the same SQL export; it requires no hardcoded CSV file path or external account.

### Generate the package

From the repository root:

```bash
python prepare_powerbi.py --output-dir powerbi_build
python validate_powerbi.py --write-expected powerbi_build/expected_slicers.csv
python validate_powerbi.py --self-test
```

| Generated file | Purpose |
| --- | --- |
| `dashboard-sales.tmdl` | Typed model definition, embedded simulated sales, and six DAX measures |
| `dashboard_sales.csv` | Full export for manual import or separate analysis |
| `check_slicers.dax` | DAX query covering the overall sample, each store/model, and each store × model combination |
| `expected_slicers.csv` | Independent SQLite results for the 12 current scenarios |
| `power-bi-theme.json` | Color theme for the report |

The embedded data is a reproducible snapshot. If the source CSV files change, rerun the generator and expected-results command.

### Load the model in Power BI Desktop

1. Start a **new blank** Power BI Desktop document; do not apply this script to an unrelated existing model.
2. Open TMDL view, open or copy the generated `dashboard-sales.tmdl` into a new script tab, review it, and apply it. The script uses `createOrReplace` for the Dashboard Sales table, so it replaces that table if it exists.
3. On the Home ribbon, refresh to load the embedded data. Verify that Dashboard Sales contains 16 rows and that the model has the six measures below. The source is simulated and does not require a connection to a retailer.
4. Import the included theme using the View ribbon's theme browser.

The TMDL workflow is described in [Microsoft's TMDL view documentation](https://learn.microsoft.com/en-us/power-bi/transform-model/desktop-tmdl-view). If the installed Desktop version has no TMDL view, import the generated CSV as Dashboard Sales, set the date, whole-number, fixed-decimal and text fields to their matching types, and create the measures from `prepare_powerbi.py` individually instead.

### One-page report design

Use a 16:9 canvas and reserve the top row for a clear title and a note that the data is fictional. Keep both slicers visible near the top, followed by cards and the charts. Use large labels and two decimal places for return rates.

| Visual | Fields and settings |
| --- | --- |
| Store/model slicers | `store`, `phone_model`; use both independently and together |
| Six KPI cards | Units Sold, Units Returned, Return Rate, Gross Sales Value, Returned Sales Value, Avg Days to Return |
| Model comparison | Bar chart, `phone_model` axis, Return Rate value, descending; add Units Sold and Units Returned to tooltips |
| Return reasons | Stacked bar chart, `return_reason` axis, `store` legend, Units Returned value; filter `is_returned = 1` on **that chart only** |
| Store/model summary | Matrix with store and model rows, unit counts, rate, returned sales value and average days |
| Report note | Returned sales value is original sale price, not refunds, loss or profit. No-return average is blank. |

Set the slicers to interact with all visuals. Do not apply the return-only filter to the entire page, since it would distort the sold denominator.

### Acceptance checks before saving

Open Power BI's [DAX query view](https://learn.microsoft.com/en-us/power-bi/transform-model/dax-query-view), paste `check_slicers.dax` and run. Copy or export its result grid to a CSV or tab-delimited text file with column headers (bracketed DAX headers are accepted), then compare it locally:

```bash
python validate_powerbi.py --results powerbi_build/actual_slicers.csv
```

The verifier reports missing, extra, duplicated or incorrect scenarios and exits nonzero if they differ. Return Rate is represented as a decimal fraction in the raw query (0.3125 = 31.25%). Independently check these visual interactions:

| Filter | Sold | Returned | Return rate | Returned sales value | Avg days |
| --- | ---: | ---: | ---: | ---: | ---: |
| All | 16 | 5 | 31.25% | $4,295 | 4.40 |
| Cedar Point | 8 | 3 | 37.50% | $2,497 | 4.33 |
| West Park | 8 | 2 | 25.00% | $1,798 | 4.50 |
| Cedar Point / Ridge Fold | 2 | 1 | 50.00% | $1,099 | 5.00 |
| Cedar Point / Meadow A | 3 | 0 | 0.00% | $0 | blank |

The local package generator and SQL validator are tested; the TMDL apply, DAX query execution and visual interactions still need to be verified inside Power BI Desktop. The expected CSV is reference data, not an actual DAX result. Save the native PBIX and capture a readable screenshot only after those checks pass.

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

## Remaining milestones

- Apply the generated semantic model and build/save the native Power BI Desktop report.
- Run the actual DAX validation and visually verify slicers in Desktop; capture final portfolio screenshots.

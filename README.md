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

## Build the report page

Open [dashboard.html](dashboard.html) locally in a browser for the interactive preview. The native Power BI Desktop report is a separate, remaining deliverable. To build the native report in Power BI Desktop, generate the CSV with `python export_dashboard.py` or the SQLite commands above. Import it as `Dashboard Sales` and add the three DAX measures one at a time. Set `is_returned` to Whole number and format Return Rate as a percentage with two decimal places.

On the View ribbon, open Theme settings and select Import theme to apply [power-bi-theme.json](power-bi-theme.json). Use a single report page with the store slicer and KPI cards across the top, and the two charts below.

| Visual | Fields |
| --- | --- |
| Selling store slicer | `store` |
| Three cards | Units Sold, Units Returned, and Return Rate |
| Return rate by phone model | Bar chart with `phone_model` on the category axis and Return Rate as the value. Sort by Return Rate descending and enable data labels. |
| Return reasons by store | Stacked bar chart with `return_reason` on the category axis, `store` as the legend, and Units Returned as the value. Apply `is_returned = 1` to this visual only. |

Check the totals with the store slicer before saving the report.

| Selling store | Units sold | Units returned | Return rate |
| --- | ---: | ---: | ---: |
| All stores | 16 | 5 | 31.25% |
| Cedar Point | 8 | 3 | 37.50% |
| West Park | 8 | 2 | 25.00% |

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

- Build and save the native Power BI Desktop report using the exported CSV and report theme.
- Validate native report slicers against the expected store totals, capture final portfolio screenshots, and document limitations.

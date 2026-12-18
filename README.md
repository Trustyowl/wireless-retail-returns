# Wireless Retail Returns

Which phone models have the highest return rates, and what reasons do customers give when they return them? This portfolio project is inspired by my experience in wireless retail.

## Starter milestone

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

## Next milestone

Build the report page with three KPI cards, a return-rate chart by phone model, and a return-reason chart by selling store. Filter the reason chart to returned units.

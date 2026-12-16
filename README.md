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

## Next milestone

Summarize return reasons by model and store. Those results will help shape the one-page Power BI dashboard.

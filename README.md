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

## Next milestone

Write a SQL query that joins sales to returns and reports units sold, units returned, and return rate by model. Use all sold units as the denominator and keep models with zero returns in the results. Then compare the ranking by return count with the ranking by return rate.

Later, summarize return reasons by store and model and build a one-page Power BI dashboard.

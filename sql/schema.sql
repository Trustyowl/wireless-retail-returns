PRAGMA foreign_keys = ON;

CREATE TABLE sales (
    sale_id INTEGER PRIMARY KEY,
    sale_date TEXT NOT NULL,
    store TEXT NOT NULL,
    phone_model TEXT NOT NULL,
    sale_price_usd INTEGER NOT NULL CHECK (sale_price_usd >= 0)
);

CREATE TABLE returns (
    sale_id INTEGER PRIMARY KEY REFERENCES sales (sale_id),
    return_date TEXT NOT NULL,
    return_reason TEXT NOT NULL
);

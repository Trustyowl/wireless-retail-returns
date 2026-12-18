SELECT
    sales.sale_id,
    sales.sale_date,
    sales.store,
    sales.phone_model,
    sales.sale_price_usd,
    CASE WHEN returns.sale_id IS NULL THEN 0 ELSE 1 END AS is_returned,
    returns.return_date,
    returns.return_reason
FROM sales
LEFT JOIN returns ON returns.sale_id = sales.sale_id
ORDER BY sales.sale_id;

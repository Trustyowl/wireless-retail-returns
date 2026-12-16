SELECT
    sales.phone_model,
    COUNT(*) AS units_sold,
    COUNT(returns.sale_id) AS units_returned,
    ROUND(100.0 * COUNT(returns.sale_id) / COUNT(*), 2) AS return_rate_pct
FROM sales
LEFT JOIN returns ON sales.sale_id = returns.sale_id
GROUP BY sales.phone_model
ORDER BY
    1.0 * COUNT(returns.sale_id) / COUNT(*) DESC,
    units_returned DESC,
    sales.phone_model;

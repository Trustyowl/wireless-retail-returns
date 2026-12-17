SELECT
    sales.store,
    sales.phone_model,
    returns.return_reason,
    COUNT(*) AS units_returned
FROM returns
JOIN sales ON sales.sale_id = returns.sale_id
GROUP BY
    sales.store,
    sales.phone_model,
    returns.return_reason
ORDER BY
    sales.store,
    sales.phone_model,
    units_returned DESC,
    returns.return_reason;

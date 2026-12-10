-- Calendar spine retains empty months; endpoint months are incomplete coverage.
WITH bounds AS (
  SELECT date_trunc('month', MIN(OrderDate))::date AS first_month,
         date_trunc('month', MAX(OrderDate))::date AS last_month
  FROM Orders
), months AS (
  SELECT generate_series(first_month::timestamp, last_month::timestamp,
                         INTERVAL '1 month')::date AS month
  FROM bounds
), monthly AS (
  SELECT date_trunc('month', order_date)::date AS month, COUNT(*) AS orders,
         SUM(gross_cents) AS gross_cents, SUM(retained_cents) AS retained_cents,
         SUM(returned_cents) AS returned_cents, SUM(is_returned) AS returned_orders
  FROM order_facts GROUP BY date_trunc('month', order_date)::date
)
SELECT m.month, COALESCE(a.orders,0) AS orders,
       COALESCE(a.gross_cents,0)/100.0 AS gross_value,
       COALESCE(a.retained_cents,0)/100.0 AS retained_value,
       COALESCE(a.returned_cents,0)/100.0 AS returned_value,
       ROUND(1.0*a.returned_orders/NULLIF(a.orders,0),6) AS return_rate,
       CASE WHEN m.month IN (b.first_month, b.last_month)
            THEN 'Partial boundary month' ELSE 'Full calendar month within coverage' END AS coverage
FROM months m CROSS JOIN bounds b LEFT JOIN monthly a ON a.month=m.month
ORDER BY m.month;

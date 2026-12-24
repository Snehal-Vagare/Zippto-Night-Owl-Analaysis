-- @Q1 Delivered orders after cleaning (all 16 weeks)
SELECT count(*) AS delivered_orders FROM orders_d;

-- @Q2 Net GMV by city since launch, ranked
SELECT city,
       round(sum(gmv - refund_amount), 0) AS net_gmv,
       rank() OVER (ORDER BY sum(gmv - refund_amount) DESC) AS rnk
FROM orders_f
WHERE since_launch
GROUP BY city
ORDER BY net_gmv DESC;

-- @Q3 Share of orders since launch that are night orders
SELECT count(*) AS orders_since_launch,
       sum(CAST(is_night AS INTEGER)) AS night_orders,
       round(100.0 * avg(CAST(is_night AS INTEGER)), 2) AS night_share_pct
FROM orders_f
WHERE since_launch;

-- @Q4 Average order value, night and day
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(avg(gmv), 2) AS aov
FROM orders_f
WHERE since_launch
GROUP BY 1
ORDER BY 1;

-- @Q5 On-time percentage, night and day
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * avg(CAST(delivered_minutes <= promised_minutes AS INTEGER)), 2) AS on_time_pct
FROM orders_f
WHERE since_launch
GROUP BY 1
ORDER BY 1;

-- @Q6 Contribution margin per order, night and day
WITH l AS (
    SELECT is_night, net_revenue - rider_cost - 7.0 AS m
    FROM orders_f
    WHERE since_launch
)
SELECT 'night' AS period,
       round((sum(m) - (SELECT sum(store_cost) FROM store_cost)) / count(*), 2) AS margin_per_order
FROM l WHERE is_night
UNION ALL
SELECT 'day', round(avg(m), 2) FROM l WHERE NOT is_night;

-- @Q7 Night margin per order by city, most negative first
SELECT o.city,
       count(*) AS night_orders,
       round((sum(o.net_revenue - o.rider_cost - 7.0) - max(sc.store_cost)) / count(*), 2) AS night_margin_per_order
FROM orders_f o
JOIN store_cost sc ON sc.city = o.city
WHERE o.since_launch AND o.is_night
GROUP BY o.city
ORDER BY night_margin_per_order;

-- @Q8 Night repeat rate
WITH n AS (
    SELECT customer_id, count(*) AS k
    FROM orders_f
    WHERE since_launch AND is_night
    GROUP BY customer_id
)
SELECT count(*) AS night_customers,
       sum(CASE WHEN k >= 2 THEN 1 ELSE 0 END) AS repeaters,
       round(100.0 * avg(CASE WHEN k >= 2 THEN 1 ELSE 0 END), 2) AS repeat_rate_pct
FROM n;

-- @Q9 Refund rate (refunded GMV as % of GMV), night and day
SELECT CASE WHEN is_night THEN 'night' ELSE 'day' END AS period,
       round(100.0 * sum(refund_amount) / sum(gmv), 2) AS refund_rate_pct
FROM orders_f
WHERE since_launch
GROUP BY 1
ORDER BY 1;

-- @Q10 Duplicate rows removed
SELECT (SELECT count(*) FROM stage1 WHERE NOT is_test) - (SELECT count(*) FROM dedup) AS duplicate_rows_removed,
       (SELECT count(*) FROM stage1) - (SELECT count(DISTINCT order_id) FROM stage1) AS repeated_ids_in_raw_file;

-- @Q11 Raw rows with UTC timestamps
SELECT count(*) AS utc_rows FROM stage1 WHERE is_utc;

-- @Q12 Night orders per assigned user, by experiment group, and the lift
WITH n AS (
    SELECT customer_id, count(*) AS k
    FROM orders_f
    WHERE since_launch AND is_night
    GROUP BY customer_id
),
r AS (
    SELECT a.grp, sum(COALESCE(n.k, 0)) * 1.0 / count(*) AS per_user
    FROM assign a
    LEFT JOIN n ON n.customer_id = a.customer_id
    GROUP BY a.grp
)
SELECT round(max(per_user) FILTER (WHERE grp = 'free_delivery'), 4) AS free_delivery,
       round(max(per_user) FILTER (WHERE grp = 'control'), 4) AS control,
       round(100 * (max(per_user) FILTER (WHERE grp = 'free_delivery')
                    / max(per_user) FILTER (WHERE grp = 'control') - 1), 2) AS lift_pct
FROM r;

-- @M2 Margin per order by city and 4-hour band since launch
SELECT o.city,
       (o.hr // 4) * 4 AS band_start_hour,
       count(*) AS orders,
       round((sum(o.net_revenue - o.rider_cost - 7.0)
              - CASE WHEN (o.hr // 4) = 0 THEN max(sc.store_cost) ELSE 0 END) / count(*), 2) AS margin_per_order
FROM orders_f o
JOIN store_cost sc ON sc.city = o.city
WHERE o.since_launch
GROUP BY o.city, (o.hr // 4) * 4, (o.hr // 4)
ORDER BY o.city, band_start_hour;
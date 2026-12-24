-- Rebuilds the clean tables from the raw CSV files. Cost values come from cost_sheet.json.

CREATE OR REPLACE TABLE stage1 AS
SELECT
    order_id, customer_id, store_id, rider_id,
    CASE lower(trim(city))
        WHEN 'bengaluru' THEN 'Bengaluru' WHEN 'bangalore' THEN 'Bengaluru' WHEN 'blr' THEN 'Bengaluru'
        WHEN 'mumbai' THEN 'Mumbai' WHEN 'bombay' THEN 'Mumbai'
        WHEN 'gurugram' THEN 'Gurugram' WHEN 'gurgaon' THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad' WHEN 'hyd' THEN 'Hyderabad'
    END AS city,
    source_system, status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
    lower(is_test) = 'true' AS is_test,
    created_at LIKE '%Z' AS is_utc,
    COALESCE(
        try_strptime(created_at, '%Y-%m-%dT%H:%M:%SZ') + INTERVAL 330 MINUTE,
        try_strptime(created_at, '%Y-%m-%d %H:%M:%S')
    ) AS created_ist
FROM read_csv('data/orders.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE rider AS
SELECT CAST("hour" AS INTEGER) AS hr, CAST(rider_cost_per_order AS DOUBLE) AS rider_cost
FROM read_csv('data/cost_rider_by_hour.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE stores AS
SELECT store_id, city, lower(night_enabled) = 'true' AS night_enabled
FROM read_csv('data/stores.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE assign AS
SELECT customer_id, lower(trim(experiment_group)) AS grp
FROM read_csv('data/experiment_assignment.csv', header = true, all_varchar = true);

CREATE OR REPLACE TABLE dedup AS
SELECT * EXCLUDE (rn) FROM (
    SELECT *, row_number() OVER (PARTITION BY order_id ORDER BY source_system) AS rn
    FROM stage1
    WHERE NOT is_test
) WHERE rn = 1;

CREATE OR REPLACE TABLE orders_d AS
SELECT
    d.order_id, d.customer_id, d.store_id, d.city, d.created_ist,
    d.gmv, d.discount, d.delivery_fee, d.promised_minutes, d.delivered_minutes,
    CAST(d.created_ist AS DATE) AS dt,
    hour(d.created_ist) AS hr,
    hour(d.created_ist) < 4 AS is_night,
    d.created_ist >= TIMESTAMP '2026-09-28 00:00:00' AS since_launch,
    r.rider_cost
FROM dedup d
JOIN rider r ON r.hr = hour(d.created_ist)
WHERE d.status = 'DELIVERED';

CREATE OR REPLACE TABLE refunds AS
SELECT replace(order_id, '-R', '') AS base_id, -gmv AS refund_amount
FROM dedup
WHERE status = 'REFUNDED';

CREATE OR REPLACE TABLE orders_f AS
SELECT
    o.*,
    COALESCE(r.refund_amount, 0) AS refund_amount,
    0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue
FROM orders_d o
LEFT JOIN (SELECT base_id, sum(refund_amount) AS refund_amount FROM refunds GROUP BY base_id) r
    ON r.base_id = o.order_id;

CREATE OR REPLACE TABLE params AS
SELECT date_diff('day', DATE '2026-09-28', max(dt)) + 1 AS nights FROM orders_d;

CREATE OR REPLACE TABLE store_cost AS
SELECT s.city, count(*) AS night_stores, count(*) * p.nights * 2300.0 AS store_cost
FROM stores s, params p
WHERE s.night_enabled
GROUP BY s.city, p.nights;
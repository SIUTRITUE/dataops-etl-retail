-- SILVER -> GOLD cho một lô ($batch_date). Idempotent như tầng silver.

-- fact_sales: chỉ đơn bán thật (không tính hoá đơn huỷ).
DELETE FROM gold.fact_sales WHERE batch_date = $batch_date;
INSERT INTO gold.fact_sales
SELECT batch_date, invoice, stock_code, customer_id, country, invoice_ts,
       quantity, price, quantity * price AS revenue
FROM silver.sales
WHERE batch_date = $batch_date AND NOT is_cancelled;

-- dim_product: thêm sản phẩm mới, cập nhật mô tả và ngày thấy gần nhất.
INSERT INTO gold.dim_product
SELECT stock_code, any_value(description), min(batch_date), max(batch_date)
FROM silver.sales
WHERE batch_date = $batch_date
GROUP BY stock_code
ON CONFLICT (stock_code) DO UPDATE SET
    description = coalesce(excluded.description, gold.dim_product.description),
    last_seen   = greatest(gold.dim_product.last_seen, excluded.last_seen);

-- dim_customer: chỉ khách có mã (khách vãng lai không có dòng dim).
INSERT INTO gold.dim_customer
SELECT customer_id, any_value(country), min(batch_date), max(batch_date)
FROM silver.sales
WHERE batch_date = $batch_date AND customer_id IS NOT NULL
GROUP BY customer_id
ON CONFLICT (customer_id) DO UPDATE SET
    country   = excluded.country,
    last_seen = greatest(gold.dim_customer.last_seen, excluded.last_seen);

-- daily_revenue: một dòng tổng hợp cho ngày của lô.
INSERT OR REPLACE INTO gold.daily_revenue
SELECT
    $batch_date,
    count(DISTINCT invoice) FILTER (WHERE NOT is_cancelled),
    count(DISTINCT customer_id) FILTER (WHERE NOT is_cancelled),
    count(*) FILTER (WHERE NOT is_cancelled),
    coalesce(sum(quantity * price) FILTER (WHERE NOT is_cancelled), 0),
    count(*) FILTER (WHERE is_cancelled),
    coalesce(sum(quantity * price) FILTER (WHERE is_cancelled), 0)
FROM silver.sales
WHERE batch_date = $batch_date;

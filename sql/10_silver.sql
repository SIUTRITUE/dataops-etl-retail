-- BRONZE -> SILVER cho một lô ($batch_date).
-- Chạy lại nhiều lần vẫn ra cùng kết quả (idempotent): xoá phần cũ của lô rồi ghi lại.

DELETE FROM silver.sales      WHERE batch_date = $batch_date;
DELETE FROM silver.quarantine WHERE batch_date = $batch_date;

-- Bước 1: ép kiểu. try_cast trả NULL thay vì lỗi khi giá trị không hợp lệ.
CREATE OR REPLACE TEMP TABLE typed AS
SELECT
    batch_date,
    trim(invoice)                       AS invoice,
    trim(stock_code)                    AS stock_code,
    trim(description)                   AS description,
    try_cast(quantity AS INTEGER)       AS quantity,
    try_cast(invoice_date AS TIMESTAMP) AS invoice_ts,
    try_cast(price AS DECIMAL(12, 4))   AS price,
    nullif(trim(customer_id), '')       AS customer_id,
    trim(country)                       AS country,
    quantity                            AS quantity_raw,
    price                               AS price_raw
FROM bronze.invoices_raw
WHERE batch_date = $batch_date;

-- Bước 2: dòng không hợp lệ -> quarantine (kèm lý do).
CREATE OR REPLACE TEMP TABLE checked AS
SELECT *,
    CASE
        WHEN invoice IS NULL OR stock_code IS NULL THEN 'thiếu mã hoá đơn/sản phẩm'
        WHEN quantity IS NULL OR quantity = 0        THEN 'số lượng không hợp lệ'
        WHEN invoice_ts IS NULL                      THEN 'ngày không hợp lệ'
        WHEN price IS NULL OR price <= 0             THEN 'giá không hợp lệ'
    END AS reason
FROM typed;

INSERT INTO silver.quarantine
SELECT batch_date, invoice, stock_code, quantity_raw, price_raw, customer_id, reason, now()
FROM checked
WHERE reason IS NOT NULL;

-- Bước 3: dòng hợp lệ -> silver.sales.
INSERT INTO silver.sales
SELECT batch_date, invoice, stock_code, description, quantity, invoice_ts, price,
       customer_id, country, starts_with(invoice, 'C') AS is_cancelled
FROM checked
WHERE reason IS NULL;

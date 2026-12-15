-- Kho dữ liệu theo kiến trúc Medallion.
--   bronze: dữ liệu thô, giữ nguyên như nguồn gửi (kể cả sai)
--   silver: dữ liệu đã làm sạch + bảng quarantine chứa dòng bị cách ly
--   gold:   bảng phục vụ phân tích (fact/dim + tổng hợp theo ngày)
--   meta:   trạng thái từng lô chạy

CREATE SCHEMA IF NOT EXISTS bronze;
CREATE SCHEMA IF NOT EXISTS silver;
CREATE SCHEMA IF NOT EXISTS gold;
CREATE SCHEMA IF NOT EXISTS meta;

-- BRONZE: lưu dạng chữ (VARCHAR) để không bao giờ lỗi khi nguồn gửi sai kiểu.
CREATE TABLE IF NOT EXISTS bronze.invoices_raw (
    batch_date   DATE,
    invoice      VARCHAR,
    stock_code   VARCHAR,
    description  VARCHAR,
    quantity     VARCHAR,
    invoice_date VARCHAR,
    price        VARCHAR,
    customer_id  VARCHAR,
    country      VARCHAR,
    loaded_at    TIMESTAMP
);

-- SILVER: đúng kiểu dữ liệu, đã tách hoá đơn huỷ.
CREATE TABLE IF NOT EXISTS silver.sales (
    batch_date    DATE,
    invoice       VARCHAR,
    stock_code    VARCHAR,
    description   VARCHAR,
    quantity      INTEGER,
    invoice_ts    TIMESTAMP,
    price         DECIMAL(12, 4),
    customer_id   VARCHAR,   -- NULL = khách vãng lai (bình thường trong bộ dữ liệu này)
    country       VARCHAR,
    is_cancelled  BOOLEAN    -- hoá đơn bắt đầu bằng 'C'
);

CREATE TABLE IF NOT EXISTS silver.quarantine (
    batch_date  DATE,
    invoice     VARCHAR,
    stock_code  VARCHAR,
    quantity    VARCHAR,
    price       VARCHAR,
    customer_id VARCHAR,
    reason      VARCHAR,
    held_at     TIMESTAMP
);

-- GOLD: mô hình sao (star schema) đơn giản.
CREATE TABLE IF NOT EXISTS gold.dim_product (
    stock_code  VARCHAR PRIMARY KEY,
    description VARCHAR,
    first_seen  DATE,
    last_seen   DATE
);

CREATE TABLE IF NOT EXISTS gold.dim_customer (
    customer_id VARCHAR PRIMARY KEY,
    country     VARCHAR,
    first_seen  DATE,
    last_seen   DATE
);

CREATE TABLE IF NOT EXISTS gold.fact_sales (
    batch_date  DATE,
    invoice     VARCHAR,
    stock_code  VARCHAR,
    customer_id VARCHAR,
    country     VARCHAR,
    invoice_ts  TIMESTAMP,
    quantity    INTEGER,
    price       DECIMAL(12, 4),
    revenue     DECIMAL(14, 4)
);

CREATE TABLE IF NOT EXISTS gold.daily_revenue (
    sales_date        DATE PRIMARY KEY,
    invoices          INTEGER,
    customers         INTEGER,
    lines             INTEGER,
    revenue           DECIMAL(16, 2),
    cancelled_lines   INTEGER,
    cancelled_revenue DECIMAL(16, 2)
);

-- META: mỗi lô một dòng.
CREATE TABLE IF NOT EXISTS meta.etl_runs (
    batch_date      DATE PRIMARY KEY,
    status          VARCHAR,
    note            VARCHAR,
    rows_bronze     INTEGER,
    rows_silver     INTEGER,
    rows_quarantine INTEGER,
    updated_at      TIMESTAMP
);

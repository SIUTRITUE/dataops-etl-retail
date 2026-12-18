"""Kết nối kho DuckDB và chạy các file SQL trong thư mục sql/."""

import duckdb

from etl import settings


def connect() -> duckdb.DuckDBPyConnection:
    settings.WAREHOUSE_FILE.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(settings.WAREHOUSE_FILE))
    run_sql_file(con, "00_schema.sql")  # tạo schema/bảng nếu chưa có
    return con


def run_sql_file(con: duckdb.DuckDBPyConnection, name: str, batch_date: str | None = None) -> None:
    """Chạy một file SQL. Chuỗi $batch_date trong file được thay bằng ngày của lô."""
    sql = (settings.SQL_DIR / name).read_text(encoding="utf-8")
    if batch_date is not None:
        sql = sql.replace("$batch_date", f"DATE '{batch_date}'")
    con.execute(sql)


def record_run(con: duckdb.DuckDBPyConnection, batch_date: str, status: str, note: str = "") -> None:
    """Ghi trạng thái của lô vào meta.etl_runs: EXTRACTED, HELD, LOADED, ROLLED_BACK, QUARANTINED."""
    con.execute(
        """
        INSERT OR REPLACE INTO meta.etl_runs
        SELECT ?::DATE, ?, ?,
               (SELECT count(*) FROM bronze.invoices_raw WHERE batch_date = ?::DATE),
               (SELECT count(*) FROM silver.sales        WHERE batch_date = ?::DATE),
               (SELECT count(*) FROM silver.quarantine   WHERE batch_date = ?::DATE),
               now()
        """,
        [batch_date, status, note, batch_date, batch_date, batch_date],
    )


def next_unprocessed_date(con: duckdb.DuckDBPyConnection) -> str | None:
    """Ngày kế tiếp có dữ liệu trong nguồn mà kho chưa xử lý (dùng để 'giả lập' dữ liệu mới đến)."""
    row = con.execute(
        f"""
        SELECT min(CAST(invoice_date AS DATE))
        FROM read_parquet('{settings.SOURCE_FILE.as_posix()}')
        WHERE CAST(invoice_date AS DATE) > coalesce(
            -- lô bị giữ (HELD) cũng tính là đã đi qua: nó chờ job phục hồi, pipeline đi tiếp ngày sau
            (SELECT max(batch_date) FROM meta.etl_runs WHERE status <> 'EXTRACTED'),
            DATE '1900-01-01')
        """
    ).fetchone()
    return str(row[0]) if row and row[0] else None


def latest_held_date(con: duckdb.DuckDBPyConnection) -> str | None:
    """Lô vừa bị cổng giữ lại (theo thời điểm giữ, không theo ngày của lô): job phục hồi xử lý lô này.

    Platform không gửi ngày của lô cho job phục hồi, và lô và job phục hồi dùng chung nhóm
    concurrency `etl-warehouse`, nên lô bị giữ mới nhất chính là lô của sự cố vừa xảy ra.
    """
    row = con.execute(
        "SELECT batch_date FROM meta.etl_runs WHERE status = 'HELD' ORDER BY updated_at DESC LIMIT 1"
    ).fetchone()
    return str(row[0]) if row and row[0] else None

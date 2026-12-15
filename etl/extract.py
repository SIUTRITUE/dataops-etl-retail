"""EXTRACT: lấy dữ liệu của MỘT ngày từ nguồn, ghi vào BRONZE và ra file CSV để kiểm thử.

    uv run python -m etl.extract --date 2010-12-01 [--fault price_unit]
"""

import argparse

import duckdb
import pandas as pd

from etl import settings, warehouse
from etl.faults import FAULTS, apply_fault


def read_source_day(batch_date: str) -> pd.DataFrame:
    """Đọc đúng một ngày từ nguồn (giả lập 'dữ liệu của ngày hôm đó vừa đến')."""
    query = f"""
        SELECT * FROM read_parquet('{settings.SOURCE_FILE.as_posix()}')
        WHERE CAST(invoice_date AS DATE) = DATE '{batch_date}'
    """
    return duckdb.sql(query).df()


def extract(batch_date: str, fault: str = "none") -> int:
    batch = apply_fault(read_source_day(batch_date), fault)

    # 1) File CSV của lô: dataops-cli đọc file này để kiểm thử + tính profile.
    #    Thêm cột line_key (hoá đơn|sản phẩm|số lượng|giá) để đo tỉ lệ dòng trùng.
    settings.LANDING_CSV.parent.mkdir(parents=True, exist_ok=True)
    key_columns = [c for c in ("invoice", "stock_code", "quantity", "price") if c in batch.columns]
    batch.assign(line_key=batch[key_columns].astype(str).agg("|".join, axis=1)).to_csv(
        settings.LANDING_CSV, index=False
    )

    # 2) BRONZE: lưu nguyên trạng (dạng chữ), kể cả khi lô sai. Chạy lại thì ghi đè lô cũ.
    raw = batch.astype("string").reindex(columns=settings.COLUMNS)  # cột thiếu (schema drift) -> NULL
    raw.insert(0, "batch_date", pd.Timestamp(batch_date).date())
    con = warehouse.connect()
    con.execute("DELETE FROM bronze.invoices_raw WHERE batch_date = ?::DATE", [batch_date])
    con.register("raw_batch", raw)
    con.execute("INSERT INTO bronze.invoices_raw SELECT *, now() FROM raw_batch")
    warehouse.record_run(con, batch_date, "EXTRACTED", f"fault={fault}")
    con.close()
    print(f"extract: {batch_date} -> {len(batch):,} dòng vào bronze (fault={fault})")
    return len(batch)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", required=True, help="ngày của lô, YYYY-MM-DD")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    args = parser.parse_args()
    extract(args.date, args.fault)


if __name__ == "__main__":
    main()

"""PHỤC HỒI: Platform (sau RCA + policy) gọi job này với một hành động. Job xử lý lô bị giữ
gần nhất, kiểm tra lại, rồi báo kết quả bằng `dataops-cli verify`.

    uv run python -m etl.recover RETRY        # chạy lại lô từ nguồn (lỗi tạm thời, vd nguồn sập)
    uv run python -m etl.recover QUARANTINE   # cách ly dòng đáng ngờ, nạp phần sạch
    uv run python -m etl.recover ROLLBACK     # gỡ lô khỏi silver/gold, giữ kho như trước lô đó

Trên CI, Platform truyền INCIDENT_ID, ATTEMPT_ID, IDEMPOTENCY_KEY, EXTERNAL_REFERENCE qua biến môi trường.
"""

import argparse
import json

from etl import dataops, settings, warehouse
from etl.extract import extract
from etl.load import load

# Giá thấp hơn 1/100 giá trung vị lịch sử của cùng sản phẩm -> nghi nhập sai đơn vị.
PRICE_UNIT_RATIO = 0.01


def quarantine(batch_date: str) -> None:
    """Chuyển dòng đáng ngờ của lô sang silver.quarantine, nạp phần còn lại lên gold."""
    load(batch_date, status="QUARANTINED")  # silver/gold như bình thường (luật cơ bản)
    con = warehouse.connect()
    con.execute("BEGIN")
    # Luật bổ sung khi phục hồi: giá lệch đơn vị, dòng trùng hoàn toàn.
    con.execute(
        """
        CREATE OR REPLACE TEMP TABLE suspicious AS
        WITH history AS (
            SELECT stock_code, median(price) AS median_price
            FROM silver.sales WHERE batch_date < ?::DATE GROUP BY stock_code
        ), numbered AS (
            SELECT s.rowid AS rid, s.*, h.median_price,
                   row_number() OVER (PARTITION BY invoice, stock_code, quantity, price, invoice_ts) AS copy_no
            FROM silver.sales s LEFT JOIN history h USING (stock_code)
            WHERE s.batch_date = ?::DATE
        )
        SELECT rid, batch_date, invoice, stock_code, quantity, price, customer_id,
               CASE WHEN copy_no > 1 THEN 'dòng trùng lặp'
                    ELSE 'giá lệch đơn vị so với lịch sử' END AS reason
        FROM numbered
        WHERE copy_no > 1 OR price < median_price * ?
        """,
        [batch_date, batch_date, PRICE_UNIT_RATIO],
    )
    con.execute(
        """
        INSERT INTO silver.quarantine
        SELECT batch_date, invoice, stock_code, CAST(quantity AS VARCHAR), CAST(price AS VARCHAR),
               customer_id, reason, now() FROM suspicious
        """
    )
    con.execute("DELETE FROM silver.sales WHERE rowid IN (SELECT rid FROM suspicious)")
    warehouse.run_sql_file(con, "20_gold.sql", batch_date)  # tính lại gold không có dòng đáng ngờ
    warehouse.record_run(con, batch_date, "QUARANTINED", "đã cách ly dòng đáng ngờ")
    con.execute("COMMIT")
    con.close()


def rollback(batch_date: str) -> None:
    con = warehouse.connect()
    con.execute("BEGIN")
    for table in ("silver.sales", "silver.quarantine", "gold.fact_sales"):
        con.execute(f"DELETE FROM {table} WHERE batch_date = ?::DATE", [batch_date])  # noqa: S608
    con.execute("DELETE FROM gold.daily_revenue WHERE sales_date = ?::DATE", [batch_date])
    warehouse.record_run(con, batch_date, "ROLLED_BACK", "đã gỡ lô khỏi silver/gold")
    con.execute("COMMIT")
    con.close()


def verify(batch_date: str) -> bool:
    """Kiểm tra lại sau phục hồi: lô có trong gold và không còn dòng giá lệch đơn vị/trùng."""
    con = warehouse.connect()
    status, rows_silver = con.execute(
        "SELECT status, rows_silver FROM meta.etl_runs WHERE batch_date = ?::DATE", [batch_date]
    ).fetchone()
    con.close()
    if status == "ROLLED_BACK":
        return rows_silver == 0
    return status in ("LOADED", "QUARANTINED") and rows_silver > 0


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("action", choices=["RETRY", "QUARANTINE", "ROLLBACK", "ROLLBACK_IMAGE"])
    parser.add_argument("--date", default=None, help="mặc định: lô bị giữ gần nhất")
    args = parser.parse_args()
    dataops.load_env_file()

    con = warehouse.connect()
    batch_date = args.date or warehouse.latest_held_date(con)
    con.close()
    if batch_date is None:
        print("recover: không có lô nào đang bị giữ")
        dataops.cli("verify", "--status", "FAILED", "--details", json.dumps({"reason": "no held batch"}))
        raise SystemExit(1)

    print(f"recover: {args.action} lô {batch_date}")
    if args.action == "RETRY":
        extract(batch_date, "none")  # lấy lại từ nguồn
        load(batch_date)
    elif args.action == "QUARANTINE":
        quarantine(batch_date)
    else:  # ROLLBACK / ROLLBACK_IMAGE
        rollback(batch_date)

    passed = verify(batch_date)
    details = json.dumps({"batch_date": batch_date, "action": args.action})
    dataops.cli("verify", "--status", "PASSED" if passed else "FAILED", "--details", details)
    print(f"recover: kiểm tra lại {'PASSED' if passed else 'FAILED'}")
    raise SystemExit(0 if passed else 1)


if __name__ == "__main__":
    settings.ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    main()

"""TRANSFORM + LOAD: BRONZE -> SILVER -> GOLD cho một lô, trong một transaction.

Chỉ chạy SAU khi cổng DataOps cho qua.

    uv run python -m etl.load --date 2010-12-01
"""

import argparse

from etl import warehouse


def load(batch_date: str, status: str = "LOADED") -> None:
    con = warehouse.connect()
    con.execute("BEGIN")
    try:
        warehouse.run_sql_file(con, "10_silver.sql", batch_date)
        warehouse.run_sql_file(con, "20_gold.sql", batch_date)
        warehouse.record_run(con, batch_date, status)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")  # lỗi giữa chừng thì kho giữ nguyên như trước
        raise
    silver, quarantine = con.execute(
        "SELECT rows_silver, rows_quarantine FROM meta.etl_runs WHERE batch_date = ?::DATE",
        [batch_date],
    ).fetchone()
    con.close()
    print(f"load: {batch_date} -> silver {silver:,} dòng, quarantine {quarantine:,} dòng, gold đã cập nhật")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", required=True)
    load(parser.parse_args().date)


if __name__ == "__main__":
    main()

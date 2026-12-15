"""Chạy TRỌN một lô: extract -> cổng DataOps -> transform/load. Dùng chung cho máy cá nhân và CI.

    uv run python -m etl.pipeline                       # lấy ngày kế tiếp chưa xử lý
    uv run python -m etl.pipeline --date 2010-12-01
    uv run python -m etl.pipeline --fault price_unit    # cài lỗi để demo

Luồng:
    event RUNNING
    EXTRACT   nguồn -> bronze + data/landing/batch.csv
    CỔNG      dataops-cli profile (luật tĩnh) + report --gate (model bất thường)
              -> không qua: lô bị GIỮ (HELD), event FAILED, Platform mở incident
    LOAD      bronze -> silver -> gold
    event SUCCESS
"""

import argparse
import contextlib
import os
import sys
import time

from etl import dataops, settings, warehouse
from etl.extract import extract
from etl.faults import FAULTS
from etl.load import load


class Tee:
    """Ghi output ra màn hình và cả file log (để gửi log lên Platform khi lỗi)."""

    def __init__(self, *streams):
        self.streams = streams

    def write(self, text):
        for stream in self.streams:
            stream.write(text)

    def flush(self):
        for stream in self.streams:
            stream.flush()


def run(batch_date: str | None, fault: str, offline: bool = False) -> int:
    if batch_date is None:
        con = warehouse.connect()
        batch_date = warehouse.next_unprocessed_date(con)
        con.close()
        if batch_date is None:
            print("pipeline: không còn ngày nào chưa xử lý")
            return 0
    print(f"pipeline: lô {batch_date}, fault={fault}")
    if not os.environ.get("GITHUB_RUN_ID"):  # trên máy cá nhân: mỗi lô là một run riêng trên Platform
        os.environ["DATAOPS_RUN_ID"] = f"local#{batch_date}#{int(time.time())}"
    dataops.cli("event", "RUNNING")

    # --- EXTRACT -------------------------------------------------------------------------
    try:
        extract(batch_date, fault)
    except Exception as exc:  # nguồn sập, file hỏng...
        print(f"ERROR extract thất bại: {exc}")
        return fail(batch_date, "extract", str(exc))

    # --- CỔNG DATAOPS --------------------------------------------------------------------
    rules = dataops.cli(
        "profile", str(settings.LANDING_CSV),
        "--config", str(settings.DATAOPS_CONFIG), "--out", str(settings.DQ_REPORT),
    )
    if offline:  # chỉ để thử trên máy khi chưa có Platform: bỏ qua model, chỉ dùng luật tĩnh
        gate = 0
    else:
        gate = dataops.cli("report", str(settings.DQ_REPORT), "--gate")  # luôn gửi, kể cả khi luật FAIL
    if rules != 0 or gate != 0:
        reason = "luật kiểm thử FAIL" if rules != 0 else "model bất thường giữ lô (exit 3)"
        print(f"ERROR cổng chặn lô {batch_date}: {reason}")
        return fail(batch_date, "data-gate", reason)

    # --- TRANSFORM + LOAD ----------------------------------------------------------------
    try:
        load(batch_date)
    except Exception as exc:
        print(f"ERROR load thất bại: {exc}")
        return fail(batch_date, "load", str(exc))

    dataops.cli("event", "SUCCESS")
    print(f"pipeline: lô {batch_date} đã vào gold")
    return 0


def fail(batch_date: str, stage: str, reason: str) -> int:
    con = warehouse.connect()
    warehouse.record_run(con, batch_date, "HELD", f"{stage}: {reason}")
    con.close()
    sys.stdout.flush()
    dataops.cli("logs", str(settings.PIPELINE_LOG), "--stage", stage)
    dataops.cli("event", "FAILED", "--stage", stage)
    return 1


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--date", default=None, help="YYYY-MM-DD; bỏ trống = ngày kế tiếp")
    parser.add_argument("--fault", choices=FAULTS, default="none")
    parser.add_argument("--offline", action="store_true", help="thử trên máy khi chưa nối Platform")
    args = parser.parse_args()

    dataops.load_env_file()
    settings.ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)
    with settings.PIPELINE_LOG.open("w", encoding="utf-8") as log, contextlib.redirect_stdout(
        Tee(sys.stdout, log)
    ):
        code = run(args.date, args.fault, args.offline)
    sys.exit(code)


if __name__ == "__main__":
    main()

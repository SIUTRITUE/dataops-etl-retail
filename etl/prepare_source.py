"""Chạy MỘT LẦN: biến file Excel của UCI thành "hệ thống nguồn" dạng Parquet.

File gốc là .xlsx (2 sheet, ~1 triệu dòng) đọc rất chậm. Ta đổi sang Parquet một lần,
các lần chạy pipeline sau chỉ đọc đúng một ngày từ Parquet.

    uv run python -m etl.prepare_source
"""

import io
import sys
import urllib.request
import zipfile

import pandas as pd

from etl import settings

RENAME = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "price",
    "Customer ID": "customer_id",
    "Country": "country",
}


def download_if_missing() -> None:
    if settings.RAW_ZIP.exists():
        return
    settings.RAW_ZIP.parent.mkdir(parents=True, exist_ok=True)
    print(f"Tải dữ liệu từ {settings.UCI_URL} ...")
    urllib.request.urlretrieve(settings.UCI_URL, settings.RAW_ZIP)  # noqa: S310 - URL cố định


def read_excel_from_zip() -> pd.DataFrame:
    with zipfile.ZipFile(settings.RAW_ZIP) as archive:
        name = next(n for n in archive.namelist() if n.endswith(".xlsx"))
        content = archive.read(name)
    print("Đọc Excel (mất 1-3 phút) ...")
    sheets = pd.read_excel(io.BytesIO(content), sheet_name=None, dtype={"Invoice": str, "StockCode": str})
    return pd.concat(sheets.values(), ignore_index=True)


def main() -> None:
    download_if_missing()
    frame = read_excel_from_zip().rename(columns=RENAME)[settings.COLUMNS]
    for column in ("invoice", "stock_code", "description", "country"):
        frame[column] = frame[column].astype("string")  # Excel có ô kiểu số lẫn trong cột chữ
    # Customer ID trong Excel là số thực (12345.0) -> chuỗi "12345"; ô trống giữ là rỗng.
    frame["customer_id"] = frame["customer_id"].astype("Int64").astype("string")
    frame["invoice_date"] = pd.to_datetime(frame["invoice_date"])
    settings.SOURCE_FILE.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(settings.SOURCE_FILE, index=False)
    days = frame["invoice_date"].dt.date
    print(f"Xong: {len(frame):,} dòng, {days.nunique()} ngày ({days.min()} -> {days.max()})")
    print(f"Nguồn: {settings.SOURCE_FILE}")


if __name__ == "__main__":
    if "--if-missing" in sys.argv and settings.SOURCE_FILE.exists():
        print(f"Nguồn đã có: {settings.SOURCE_FILE}")
    else:
        main()

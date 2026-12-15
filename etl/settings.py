"""Mọi đường dẫn và cấu hình nằm ở một chỗ. Đổi ở đây, không sửa rải rác trong code."""

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

# Thư mục dữ liệu. Trên runner self-hosted có thể trỏ ra ngoài repo để giữ kho giữa các lần chạy.
DATA_DIR = Path(os.environ.get("ETL_DATA_DIR", ROOT / "data"))
RAW_ZIP = DATA_DIR / "raw" / "online_retail_ii.zip"  # file tải về từ UCI
SOURCE_FILE = DATA_DIR / "source" / "online_retail.parquet"  # "hệ thống nguồn" đã chuẩn hoá
LANDING_CSV = DATA_DIR / "landing" / "batch.csv"  # lô của ngày đang xử lý (để kiểm thử)

WAREHOUSE_FILE = Path(os.environ.get("ETL_WAREHOUSE", DATA_DIR / "warehouse" / "retail.duckdb"))
SQL_DIR = ROOT / "sql"

ARTIFACTS_DIR = ROOT / "artifacts"
DQ_REPORT = ARTIFACTS_DIR / "data-quality-report.json"
PIPELINE_LOG = ARTIFACTS_DIR / "pipeline.log"

DATAOPS_CLI = ROOT / "ops" / "dataops" / "dataops-cli.py"
DATAOPS_CONFIG = ROOT / "ops" / "dataops" / "batch.json"

UCI_URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"

# Tên cột chuẩn hoá (snake_case) cho toàn bộ pipeline.
COLUMNS = [
    "invoice",
    "stock_code",
    "description",
    "quantity",
    "invoice_date",
    "price",
    "customer_id",
    "country",
]

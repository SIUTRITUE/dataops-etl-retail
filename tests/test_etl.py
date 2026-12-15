"""Test code pipeline trên dữ liệu mẫu nhỏ (không cần dữ liệu UCI, không cần Platform)."""

import importlib

import pandas as pd
import pytest

from etl.faults import SourceTimeout, apply_fault


def sample_batch() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "invoice": ["1001", "1001", "1002", "C1003", "1004"],
            "stock_code": ["A", "B", "A", "B", "C"],
            "description": ["Cốc", "Đĩa", "Cốc", "Đĩa", "Thìa"],
            "quantity": [2, 1, 5, -1, 3],
            "invoice_date": pd.to_datetime(["2010-12-01 08:00"] * 5),
            "price": [2.5, 10.0, 2.5, 10.0, 0.0],  # dòng cuối giá 0 -> quarantine
            "customer_id": ["17850", "17850", None, "13047", "13047"],
            "country": ["United Kingdom"] * 5,
        }
    )


@pytest.fixture()
def env(tmp_path, monkeypatch):
    """Kho và nguồn tạm trong thư mục test."""
    monkeypatch.setenv("ETL_DATA_DIR", str(tmp_path))
    from etl import settings

    importlib.reload(settings)
    settings.SOURCE_FILE.parent.mkdir(parents=True)
    sample_batch().to_parquet(settings.SOURCE_FILE, index=False)
    import etl.extract
    import etl.load
    import etl.warehouse

    for module in (etl.warehouse, etl.extract, etl.load):
        importlib.reload(module)
    return settings


def test_medallion_flow(env):
    from etl import warehouse
    from etl.extract import extract
    from etl.load import load

    assert extract("2010-12-01") == 5
    load("2010-12-01")
    con = warehouse.connect()
    assert con.execute("SELECT count(*) FROM silver.sales").fetchone()[0] == 4
    assert con.execute("SELECT reason FROM silver.quarantine").fetchone()[0] == "giá không hợp lệ"
    revenue, cancelled = con.execute(
        "SELECT revenue, cancelled_lines FROM gold.daily_revenue"
    ).fetchone()
    assert float(revenue) == 2 * 2.5 + 1 * 10.0 + 5 * 2.5  # không tính hoá đơn huỷ
    assert cancelled == 1
    assert con.execute("SELECT count(*) FROM gold.dim_customer").fetchone()[0] == 2


def test_rerun_is_idempotent(env):
    from etl import warehouse
    from etl.extract import extract
    from etl.load import load

    for _ in range(2):
        extract("2010-12-01")
        load("2010-12-01")
    con = warehouse.connect()
    assert con.execute("SELECT count(*) FROM gold.fact_sales").fetchone()[0] == 3


def test_faults():
    batch = sample_batch()
    assert "unit_price" in apply_fault(batch, "schema_drift").columns
    assert len(apply_fault(batch, "duplicate")) > len(batch)
    shifted = apply_fault(pd.concat([batch] * 20, ignore_index=True), "price_unit")
    assert (shifted["price"].between(0.0001, 0.02)).any()
    with pytest.raises(SourceTimeout):
        apply_fault(batch, "source_timeout")

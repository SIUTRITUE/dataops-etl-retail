"""Cài lỗi vào lô dữ liệu để DEMO. Pipeline thật không dùng file này.

Mỗi lỗi mô phỏng một sự cố hay gặp ở hệ thống nguồn:

    none          không cài lỗi
    price_unit    25% giá bị nhập theo đơn vị nghìn (12.5 -> 0.0125): luật tĩnh KHÔNG bắt được,
                  chỉ model bất thường thấy phân phối giá bị lệch  (lỗi "lặng")
    volume_drop   nguồn chỉ gửi 10% số dòng (mất dữ liệu)
    null_burst    60% dòng mất customer_id (lỗi đồng bộ khách hàng)
    duplicate     30% dòng bị gửi lặp lại
    schema_drift  cột price đổi tên thành unit_price (nguồn đổi schema)
    source_timeout  không lấy được dữ liệu (nguồn sập) -> lỗi khi extract
"""

import pandas as pd

FAULTS = ["none", "price_unit", "volume_drop", "null_burst", "duplicate", "schema_drift", "source_timeout"]


class SourceTimeout(RuntimeError):
    """Nguồn không phản hồi."""


def apply_fault(batch: pd.DataFrame, fault: str, seed: int = 42) -> pd.DataFrame:
    if fault not in FAULTS:
        raise ValueError(f"Lỗi không hỗ trợ: {fault}. Chọn một trong {FAULTS}")
    batch = batch.copy()

    if fault == "source_timeout":
        raise SourceTimeout("Hệ thống nguồn không phản hồi sau 30 giây")
    if fault == "price_unit":
        rows = batch.sample(frac=0.25, random_state=seed).index
        batch.loc[rows, "price"] = (batch.loc[rows, "price"] / 1000).round(4)
    elif fault == "volume_drop":
        batch = batch.sample(frac=0.10, random_state=seed)
    elif fault == "null_burst":
        rows = batch.sample(frac=0.60, random_state=seed).index
        batch.loc[rows, "customer_id"] = None
    elif fault == "duplicate":
        extra = batch.sample(frac=0.30, random_state=seed)
        batch = pd.concat([batch, extra], ignore_index=True)
    elif fault == "schema_drift":
        batch = batch.rename(columns={"price": "unit_price"})
    return batch

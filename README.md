# dataops-etl-retail

Pipeline ETL theo kiến trúc **Medallion** (bronze → silver → gold) cho dữ liệu bán lẻ thật
[UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii) (1.067.371 dòng hoá đơn,
604 ngày, 12/2009 – 12/2011), được vận hành bởi **DataOps Control Plane**.

```
nguồn (Parquet) ──extract──► BRONZE ──[CỔNG DataOps]──► SILVER ──► GOLD
                              thô        luật + model     sạch      fact/dim/daily_revenue
                                         │ chặn
                                         ▼
                              incident → RCA → policy → dataops-recovery.yml (RETRY / QUARANTINE / ROLLBACK)
```

Pipeline **không gửi dữ liệu** lên Control Plane, chỉ gửi trạng thái lượt chạy, profile thống kê của lô và log khi lỗi.

## Cấu trúc

| File | Việc |
|---|---|
| `etl/prepare_source.py` | chạy 1 lần: tải dữ liệu UCI, đổi Excel → Parquet (giả lập "hệ thống nguồn") |
| `etl/extract.py` | lấy 1 ngày từ nguồn → `bronze.invoices_raw` + `data/landing/batch.csv` |
| `etl/faults.py` | cài lỗi để demo (price_unit, volume_drop, null_burst, duplicate, schema_drift, source_timeout) |
| `sql/00_schema.sql` | tạo các tầng bronze / silver / gold / meta |
| `sql/10_silver.sql` | bronze → silver: ép kiểu, tách hoá đơn huỷ, dòng sai → `silver.quarantine` |
| `sql/20_gold.sql` | silver → gold: `fact_sales`, `dim_product`, `dim_customer`, `daily_revenue` |
| `etl/load.py` | chạy 2 file SQL trên trong 1 transaction |
| `etl/pipeline.py` | **chạy trọn 1 lô**: extract → cổng DataOps → load |
| `etl/recover.py` | job phục hồi do Control Plane gọi: RETRY / QUARANTINE / ROLLBACK + verify |
| `etl/backfill.py` | chạy liên tiếp N lô sạch để gom dữ liệu train model |
| `ops/dataops/batch.json` | cấu hình cổng: cột bắt buộc, luật tĩnh, đặc trưng cho model |
| `ops/dataops/dataops-cli.py` | tải từ Control Plane (`$DATAOPS_URL/agent/dataops-cli.py`) |
| `.github/workflows/ci.yml` | LUỒNG CODE: test khi push |
| `.github/workflows/etl.yml` | LUỒNG DỮ LIỆU: 1 lô mỗi lần chạy (lịch hoặc bấm tay) |
| `.github/workflows/dataops-recovery.yml` | LUỒNG PHỤC HỒI: Control Plane gọi |

## Chạy trên máy

```powershell
uv sync
uv run python -m etl.prepare_source          # 1 lần, ~2 phút
uv run pytest -q                              # test code
uv run python -m etl.pipeline --offline       # thử 1 lô khi chưa nối Control Plane
```

Nối Control Plane: tạo file `.env` (không commit) rồi chạy không có `--offline`:

```
DATAOPS_URL=http://localhost:8000
DATAOPS_TOKEN=<agent token của project>
DATAOPS_PROVIDER=github
DATAOPS_PROJECT_REF=<owner>/dataops-etl-retail
```

Xem chi tiết từng bước trong `HUONG-DAN.md`.

# Hướng dẫn từng bước: chạy ETL và nối vào DataOps Control Plane

## Bước 0. Control Plane đang chạy trên máy

Control Plane chạy bằng Docker từ `D:\TLCN\dataops-control-plane\compose.release.yaml`
(image `ghcr.io/andyanh174/dataops-control-plane:0.2.0`).

```powershell
cd D:\TLCN\dataops-control-plane
docker compose -f compose.release.yaml ps          # xem trạng thái
docker compose -f compose.release.yaml up -d       # bật
docker compose -f compose.release.yaml logs -f platform   # xem log
docker compose -f compose.release.yaml down        # tắt (dữ liệu vẫn giữ trong volume)
```

Mở http://localhost:8000.

## Bước 1. Tạo project và token trong console

1. Đăng nhập.
2. **Add project**: provider **GitHub Actions**, repository `<owner>/dataops-etl-retail`
   (đúng tên repo sẽ đẩy lên GitHub sau này).
3. Vào project, bấm **Create Agent token**. Token chỉ hiện **một lần**: chép ngay.
4. Tạo file `D:\TLCN\dataops-etl-retail\.env` (đã có trong `.gitignore`, không bao giờ commit):

```
DATAOPS_URL=http://localhost:8000
DATAOPS_TOKEN=<token vừa tạo>
DATAOPS_PROVIDER=github
DATAOPS_PROJECT_REF=<owner>/dataops-etl-retail
```

## Bước 2. Chạy lô đầu tiên có nối Platform

```powershell
cd D:\TLCN\dataops-etl-retail
uv run python -m etl.pipeline
```

Trên console sẽ thấy 1 run mới, có báo cáo chất lượng. Dòng `dataops: anomaly verdict null`
nghĩa là **project chưa có model**: cổng chỉ dùng luật tĩnh và cho qua.

## Bước 3. Gom dữ liệu train (backfill)

```powershell
uv run python -m etl.backfill --count 40
```

Mỗi lô gửi 1 profile (khoảng 15 con số) lên Platform. Cần ít nhất 30 lô SUCCESS không có incident.

## Bước 4. Train model bất thường cho project

```powershell
cd D:\TLCN\dataops-control-plane
docker compose -f compose.release.yaml run --rm --user root -v ./models:/out platform `
  python -m dataops_control_plane.anomaly_cli train --provider github `
  --project-ref <owner>/dataops-etl-retail --out /out
docker compose -f compose.release.yaml restart platform
```

Model nằm ở `D:\TLCN\dataops-control-plane\models\github__<owner>__dataops-etl-retail\`.

## Bước 5. Chạy các kịch bản

```powershell
cd D:\TLCN\dataops-etl-retail
uv run python -m etl.pipeline                       # ngày bình thường: phải qua cổng
uv run python -m etl.pipeline --fault price_unit    # lỗi lặng: luật PASS, model phải chặn
uv run python -m etl.pipeline --fault volume_drop
uv run python -m etl.pipeline --fault null_burst
uv run python -m etl.pipeline --fault duplicate
uv run python -m etl.pipeline --fault schema_drift  # luật tĩnh chặn
uv run python -m etl.pipeline --fault source_timeout
```

Mỗi lô bị chặn → console có incident → RCA → policy đề xuất hành động.

## Bước 6. Phục hồi

- **Trên GitHub** (repo đã đẩy lên, có runner self-hosted, Platform có `DATAOPS_GITHUB_RECOVERY_TOKEN`):
  duyệt hành động trong console → Platform gọi `dataops-recovery.yml` → job chạy `etl.recover`
  → `verify PASSED` → incident **RESOLVED**. Đây là vòng tự động đầy đủ.
- **Trên máy** (chưa có GitHub): chạy tay để xem phục hồi làm gì với kho:

```powershell
uv run python -m etl.recover QUARANTINE   # hoặc RETRY / ROLLBACK
```

## Xem kho dữ liệu

```powershell
uv run python -c "import duckdb; c=duckdb.connect('data/warehouse/retail.duckdb', read_only=True); print(c.sql('SELECT * FROM meta.etl_runs ORDER BY 1'))"
uv run python -c "import duckdb; c=duckdb.connect('data/warehouse/retail.duckdb', read_only=True); print(c.sql('SELECT * FROM gold.daily_revenue ORDER BY 1'))"
```

Làm lại từ đầu: xoá thư mục `data\warehouse` (nguồn trong `data\source` vẫn giữ).

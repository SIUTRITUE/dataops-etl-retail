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

## Bước 4b. Bật AI (Gemini) và nạp kho tri thức

1. Lấy API key Gemini tại https://aistudio.google.com/apikey (key chỉ dán vào `.env`, không dán vào chat).
2. Sửa `D:\TLCN\dataops-control-plane\.env` (đổi 2 dòng `rules`/`none` có sẵn):

```
DATAOPS_LLM_PROVIDER=gemini
DATAOPS_LLM_MODEL=gemini-3.8-flash
DATAOPS_LLM_API_KEY=<key Gemini>
DATAOPS_EMBEDDING_PROVIDER=gemini
DATAOPS_EMBEDDING_MODEL=gemini-embedding-001
DATAOPS_EMBEDDING_API_KEY=<key Gemini>
```

3. Tạo file `D:\TLCN\dataops-control-plane\compose.local-ai.yaml`. Gemini 3.x dùng một phần
   `maxOutputTokens` để "suy nghĩ"; mặc định 1200 làm JSON của RCA bị cắt (`LLMResponseInvalid`):

```yaml
services:
  platform:
    environment:
      DATAOPS_LLM_MAX_OUTPUT_TOKENS: ${DATAOPS_LLM_MAX_OUTPUT_TOKENS:-6000}
```

4. Tạo lại container (`restart` không đọc lại `.env`). Từ giờ luôn bật Platform bằng đủ 2 file:

```powershell
cd D:\TLCN\dataops-control-plane
docker compose -f compose.release.yaml -f compose.local-ai.yaml up -d
```

5. Nạp 8 runbook trong `knowledge/`. Ghi kho tri thức cần quyền operator; bản release không có
   token operator cho script, nên dùng phiên đăng nhập web:
   - Mở `http://localhost:8000`, đăng nhập, bấm F12 → tab **Console**.
   - Dán toàn bộ file `ops/knowledge-upload.console.js` (lần đầu Chrome yêu cầu gõ `allow pasting`), Enter.
   - Kết quả đúng: `knowledge: 8/8 tài liệu`.
   - Sửa runbook thì sinh lại file script (xem đầu file) rồi dán lại; cùng nội dung chỉ cập nhật, không nhân bản.
   - Nếu Platform có token operator (biến `DATAOPS_AGENT_TOKEN` được truyền vào container), có thể dùng
     `uv run python -m etl.knowledge` với `DATAOPS_OPERATOR_TOKEN` trong `.env` của repo này.

6. Chạy một lô lỗi (`--fault price_unit`), mở incident mới: RCA ghi `gemini/...`, có số token.

> Không bấm **Re-run analysis** trên incident được tạo trước khi tên lỗi bị giấu khỏi log
> (trên máy này: lô 2010-03-19 → 2010-03-28): bằng chứng cũ chứa `fault=...`, Platform sẽ
> ghi lại đáp án vào kho tri thức.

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

## Bước 7. Đo số liệu cho báo cáo (chương 5)

Script `etl/evaluate.py` chạy một lịch gồm 6 loại lỗi × 5 lần + 20 ngày bình thường (50 lô),
chờ Platform phân tích từng lô, rồi chấm theo đáp án (lô nào tiêm lỗi gì; Platform không thấy đáp án).

```powershell
cd D:\TLCN\dataops-etl-retail
uv run python -m etl.evaluate plan                 # 1. lập lịch, lưu data/eval/plan.json
uv run python -m etl.evaluate run --label gemini   # 2. đợt Gemini + RAG (1,5–2 giờ)
```

Đợt so sánh với bộ luật: sửa `.env` của Platform thành `DATAOPS_LLM_PROVIDER=rules`, bật lại Platform
(`docker compose -f compose.release.yaml -f compose.local-ai.yaml up -d`), rồi chạy lại **đúng các ngày đó**:

```powershell
uv run python -m etl.evaluate run --label rules
uv run python -m etl.evaluate report               # 3. bảng số liệu: data/eval/report.md, results.csv
```

- Bị ngắt giữa chừng thì chạy lại đúng lệnh cũ: lô đã có kết quả được bỏ qua.
- Chấm "nguyên nhân đúng" bằng từ khoá nên chỉ là ước lượng; đọc cột `root_cause` trong `results.csv`
  để kiểm tra tay trước khi đưa vào báo cáo.
- Script đọc kết quả bằng `docker compose exec` vào PostgreSQL/Elasticsearch của Platform (chỉ SELECT),
  nên chạy trên máy đang chạy Platform. Platform ở thư mục khác thì đặt `DATAOPS_PLATFORM_DIR`.

## Xem kho dữ liệu

```powershell
uv run python -c "import duckdb; c=duckdb.connect('data/warehouse/retail.duckdb', read_only=True); print(c.sql('SELECT * FROM meta.etl_runs ORDER BY 1'))"
uv run python -c "import duckdb; c=duckdb.connect('data/warehouse/retail.duckdb', read_only=True); print(c.sql('SELECT * FROM gold.daily_revenue ORDER BY 1'))"
```

Làm lại từ đầu: xoá thư mục `data\warehouse` (nguồn trong `data\source` vẫn giữ).

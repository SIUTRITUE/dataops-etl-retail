---
type: RUNBOOK
stage: load
title: Lỗi nạp silver/gold (load failure)
---
# Lỗi nạp silver/gold (load failure)

## Dấu hiệu
- Pipeline FAILED ở stage `load` sau khi đã qua cổng `data-gate`.
- Log có lỗi SQL, khoá file kho DuckDB (đang có tiến trình khác mở), hoặc hết dung lượng đĩa.

## Nguyên nhân thường gặp
- Hai job cùng ghi vào kho (workflow `etl.yml` dùng `concurrency` để tránh việc này).
- Thay đổi SQL trong `sql/10_silver.sql`, `sql/20_gold.sql` có lỗi mà chưa được test đủ.

## Hành động đề xuất
1. Bước load chạy trong một transaction nên lỗi giữa chừng tự rollback; kho không ở trạng thái nửa vời.
2. **RETRY** nếu lỗi do khoá tạm thời.
3. Nếu lỗi do code SQL mới: **ROLLBACK** lô, sửa code qua luồng CI rồi chạy lại.

## Kiểm tra sau phục hồi
- `verify` PASSED; `meta.etl_runs` của lô ở trạng thái LOADED.

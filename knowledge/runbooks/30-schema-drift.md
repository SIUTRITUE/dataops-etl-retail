---
type: RUNBOOK
stage: data-gate
title: Thay đổi schema nguồn (schema drift)
---
# Thay đổi schema nguồn (schema drift)

## Dấu hiệu
- Luật `schema.required_columns` FAIL, ví dụ thiếu cột `price`.
- Kéo theo `completeness.price` = 1,0 vì cột bị đổi tên nên toàn bộ giá trị trống ở bronze.
- Model cũng báo bất thường (Isolation Forest và robust z cùng kích hoạt).

## Nguyên nhân thường gặp
- Bên nguồn đổi tên cột (`price` → `unit_price`), bỏ cột, hoặc đổi kiểu dữ liệu mà không báo trước.

## Hành động đề xuất
1. **Không QUARANTINE**: toàn bộ lô đều thiếu cột nên không có phần sạch để giữ.
2. Lô đang được giữ ở bronze, chưa vào silver/gold, nên kho tin cậy an toàn.
3. Cần người quyết định: hoặc bên nguồn khôi phục tên cột, hoặc nhóm dữ liệu cập nhật mapping trong
   `etl/extract.py` và hợp đồng dữ liệu, commit qua luồng CI.
4. Sau khi sửa: **RETRY** để trích xuất và nạp lại lô.

## Kiểm tra sau phục hồi
- `verify` PASSED; luật `schema.required_columns` PASS ở lô kế tiếp.

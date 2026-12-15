---
type: RUNBOOK
stage: data-gate
title: Trùng lặp dòng hoá đơn (duplicate rows)
---
# Trùng lặp dòng hoá đơn (duplicate rows)

## Dấu hiệu
- `duplicate_rate.line` cao bất thường so với các lô gần đây (thường dưới 0,02), thường kèm `row_count` tăng.
- Model báo `triggered_by: robust_z` với đặc trưng `duplicate_rate.line`.

## Nguyên nhân thường gặp
- Extract chạy hai lần rồi nối kết quả (append thay vì overwrite), hoặc job nguồn retry và gửi lại một phần.
- Join sai trong bước export làm nhân bản dòng.

## Lưu ý riêng cho bộ dữ liệu này
Nguồn thật có một số ngày trùng lặp tự nhiên rất cao (tới 0,5) ngay trong dữ liệu gốc, có thể do cùng một sản phẩm được ghi nhiều dòng trên
cùng hoá đơn (giả thuyết, chưa xác minh với bên nguồn). Nếu lô bị chặn chỉ vì trùng lặp mà `row_count` bình thường, kiểm tra xem các dòng trùng có
thuộc cùng vài hoá đơn hay không trước khi kết luận là lỗi pipeline.

## Hành động đề xuất
1. **QUARANTINE**: giữ một bản của mỗi dòng, chuyển các bản trùng hoàn toàn vào `silver.quarantine`
   với lý do "dòng trùng lặp", rồi tính lại gold. Doanh thu không bị cộng hai lần.
2. Nếu trùng do extract chạy hai lần: **RETRY** để trích xuất lại sạch là đủ.

## Kiểm tra sau phục hồi
- `verify` PASSED; số dòng silver + quarantine bằng số dòng bronze.

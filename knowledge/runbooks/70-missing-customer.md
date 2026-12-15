---
type: RUNBOOK
stage: data-gate
title: Thiếu mã khách hàng (missing customer_id)
---
# Thiếu mã khách hàng (missing customer_id)

## Dấu hiệu
- `null_rate.customer_id` tăng; luật `completeness.customer_id` FAIL khi vượt 0,9.

## Lưu ý riêng cho bộ dữ liệu này
Thiếu mã khách là **bình thường** ở nguồn này (đo được trên dữ liệu gốc): trung vị 0,18 và có ngày
tới 0,87. Vì vậy một mình `null_rate.customer_id` cao không đủ để kết luận lỗi; cả luật và model đều
được đặt lỏng cho đặc trưng này. Đây là giới hạn đã biết: lỗi làm mất mã khách cỡ 60% có thể không bị phát hiện.

## Hành động đề xuất
1. Nếu chỉ `null_rate.customer_id` cao, các đặc trưng khác bình thường: người vận hành xác nhận và cho qua;
   doanh thu ngày không bị ảnh hưởng, chỉ báo cáo theo khách hàng bị thiếu.
2. Nếu kèm `row_count` hoặc giá bất thường: xử lý theo runbook tương ứng (RETRY hoặc QUARANTINE).
3. Không QUARANTINE các dòng thiếu mã khách: chúng là giao dịch hợp lệ.

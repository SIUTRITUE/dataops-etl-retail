---
type: RUNBOOK
stage: data-gate
title: Sụt khối lượng dữ liệu (volume drop / partial extract)
---
# Sụt khối lượng dữ liệu (volume drop / partial extract)

## Dấu hiệu
- Luật `volume.min_rows` FAIL (dưới 200 dòng), hoặc `row_count` thấp bất thường so với các ngày cùng mùa.
- Các tỉ lệ (null, zero, duplicate) vẫn bình thường: dữ liệu đúng nhưng **thiếu**.

## Nguyên nhân thường gặp
- Extract bị cắt giữa chừng (timeout, phân trang lỗi), hoặc nguồn chưa đổ đủ dữ liệu ngày đó.
- Ngày nghỉ thật của doanh nghiệp: bộ dữ liệu không có thứ Bảy và kỳ nghỉ Giáng sinh; ngày sát lễ có thể rất ít đơn.

## Hành động đề xuất
1. **RETRY**: trích xuất lại cả ngày từ nguồn. Đây là hành động an toàn vì pipeline idempotent
   (xoá dữ liệu cũ của lô trước khi ghi lại).
2. Nếu RETRY vẫn ít dòng và ngày đó là ngày lễ hoặc sát lễ: người vận hành duyệt cho qua.
3. Không QUARANTINE: không có dòng nào sai để cách ly.

## Kiểm tra sau phục hồi
- `verify` PASSED; `row_count` của lô trở về gần mức các ngày cùng thứ trong tuần.

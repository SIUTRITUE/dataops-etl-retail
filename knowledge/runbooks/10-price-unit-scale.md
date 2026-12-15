---
type: RUNBOOK
stage: data-gate
title: Giá lệch đơn vị (price unit / scale anomaly)
---
# Giá lệch đơn vị (price unit / scale anomaly)

## Dấu hiệu
- Luật tĩnh vẫn PASS (giá không null, không bằng 0), nhưng model báo bất thường với
  `triggered_by: robust_z` trên các đặc trưng giá.
- `log10_price.std` tăng mạnh (bình thường khoảng 0,40), `log10_price.p05` giảm sâu (bình thường khoảng −0,37;
  khi bị chia 1000 xuống khoảng −2,9 tức 0,001 GBP), `log10_price.mean` giảm.
- Chỉ một phần dòng bị lệch, nên phân phối giá có hai cụm cách nhau khoảng 3 bậc (×1000) hoặc 2 bậc (×100).

## Nguyên nhân thường gặp
- Hệ thống nguồn đổi đơn vị (GBP sang pence, hoặc nghìn đồng sang đồng) cho một nhóm sản phẩm hay một kênh bán.
- Lỗi parse số thập phân (dấu `,` và `.`), hoặc nhân/chia hệ số sai trong bước export.

## Hành động đề xuất
1. **QUARANTINE**: giữ phần dòng đúng, cách ly các dòng có giá thấp hơn 1% trung vị lịch sử của chính
   `stock_code` đó ("giá lệch đơn vị so với lịch sử"), sau đó tính lại `gold.daily_revenue`.
   Không đưa dòng lệch đơn vị vào gold vì doanh thu ngày sẽ sai.
2. Không RETRY ngay: trích xuất lại từ cùng nguồn sẽ lặp lại lỗi. Chỉ RETRY sau khi bên nguồn xác nhận đã sửa.
3. Báo chủ sở hữu nguồn kèm danh sách `stock_code` bị lệch (`SELECT stock_code, count(*) FROM silver.quarantine
   WHERE reason = 'giá lệch đơn vị so với lịch sử' GROUP BY 1`).

## Kiểm tra sau phục hồi
- `verify` PASSED: lô ở trạng thái QUARANTINED, gold có doanh thu của phần dòng sạch.
- Lô kế tiếp phải có `log10_price.std` trở lại gần 0,40.

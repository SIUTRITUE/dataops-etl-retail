---
type: RUNBOOK
stage: data-gate
title: Hợp đồng dữ liệu lô hoá đơn bán lẻ (UCI Online Retail II)
---
# Hợp đồng dữ liệu lô hoá đơn bán lẻ

Pipeline `dataops-etl-retail` nạp mỗi lần **một ngày hoá đơn** của một công ty bán lẻ quà tặng
trực tuyến ở Anh (UCI Online Retail II, 12/2009 – 12/2011) theo kiến trúc medallion:
nguồn → bronze (thô) → cổng DataOps (stage `data-gate`) → silver (sạch) → gold (fact/dim).

## Cột của lô (file landing `batch.csv`)

| Cột | Ý nghĩa | Ràng buộc |
|---|---|---|
| invoice | số hoá đơn; bắt đầu bằng `C` là hoá đơn huỷ | bắt buộc |
| stock_code | mã sản phẩm | bắt buộc, không null |
| description | tên sản phẩm | có thể trống |
| quantity | số lượng; âm với hoá đơn huỷ | khác 0 |
| invoice_date | thời điểm lập hoá đơn | đúng ngày của lô |
| price | đơn giá, đơn vị **bảng Anh (GBP)** | không null, > 0 với dòng bán hàng |
| customer_id | mã khách | được phép null |
| country | quốc gia khách | chủ yếu United Kingdom |
| line_key | khoá dòng = invoice + stock_code + quantity + price | dùng để đo trùng lặp |

## Mức bình thường đo trên 604 ngày thật

Các con số dưới đây do nhóm dự án tự đo trên dữ liệu gốc. Nguồn dữ liệu: UCI Machine Learning
Repository, bộ "Online Retail II" (https://archive.ics.uci.edu/dataset/502/online+retail+ii).

- Số dòng/ngày (`row_count`): trung vị khoảng 1.570; 5% ngày thấp nhất dưới khoảng 790; thấp nhất 279; cao nhất 7.756.
  Cuối tháng 11 – đầu tháng 12 là mùa cao điểm. Không có dữ liệu ngày thứ Bảy và kỳ nghỉ Giáng sinh.
- Giá (`log10_price.*`): trung vị `log10_price.mean` khoảng 0,37 (tương đương 2,4 GBP),
  `log10_price.p05` khoảng −0,37 (0,43 GBP), `log10_price.p95` khoảng 1,0 (10 GBP).
- Thiếu mã khách (`null_rate.customer_id`): trung vị 0,18; có ngày tới 0,67–0,87. Đây là **đặc điểm có sẵn**
  của nguồn (đo được trên dữ liệu gốc, chưa rõ nguyên nhân nghiệp vụ), không phải lỗi do pipeline.
- Giá bằng 0 (`zero_rate.price`): thường dưới 0,01; ngày cao nhất 0,22.
- Trùng dòng (`duplicate_rate.line`): thường dưới 0,02, nhưng vài ngày tới 0,5 ngay trong dữ liệu gốc.
- Ngoài United Kingdom (`unknown_rate.country`): trung vị 0,07; ngày cao 0,26.

## Cổng chất lượng

Luật tĩnh (file `ops/dataops/batch.json`) chỉ chặn lỗi rõ ràng: thiếu cột, dưới 200 dòng,
`stock_code`/`price` null, giá bằng 0 quá 25%, thiếu mã khách quá 90%.
Lỗi tinh tế (lệch đơn vị, phân phối giá lạ, trùng lặp bất thường) do model Isolation Forest + robust z
của Platform phát hiện, so với các lô sạch trước đó của chính project này.

## Hành động phục hồi có sẵn (`dataops-recovery.yml` → `python -m etl.recover <ACTION>`)

- `RETRY`: trích xuất lại lô từ nguồn rồi nạp. Dùng khi lỗi nằm ở lần lấy dữ liệu (nguồn tạm lỗi, trích xuất thiếu).
- `QUARANTINE`: nạp phần sạch, chuyển dòng trùng hoàn toàn và dòng có giá thấp hơn 1% trung vị lịch sử
  của sản phẩm vào `silver.quarantine`, rồi tính lại gold. Dùng khi chỉ một phần dòng hỏng.
- `ROLLBACK_IMAGE` / `ROLLBACK`: xoá lô khỏi silver và gold, đánh dấu ROLLED_BACK. Dùng khi lô đã lỡ vào gold mà sai.
Mỗi hành động kết thúc bằng `dataops-cli verify` báo PASSED/FAILED.

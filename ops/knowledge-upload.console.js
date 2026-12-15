// Dán toàn bộ file này vào Console (F12) khi đang mở http://localhost:8000 và đã đăng nhập.
// Sinh bởi: uv run python -m etl.knowledge --console-js  (không sửa tay).
(async () => {
  const docs = [
 {
  "document_type": "RUNBOOK",
  "title": "Hợp đồng dữ liệu lô hoá đơn bán lẻ (UCI Online Retail II)",
  "content": "# Hợp đồng dữ liệu lô hoá đơn bán lẻ\n\nPipeline `dataops-etl-retail` nạp mỗi lần **một ngày hoá đơn** của một công ty bán lẻ quà tặng\ntrực tuyến ở Anh (UCI Online Retail II, 12/2009 – 12/2011) theo kiến trúc medallion:\nnguồn → bronze (thô) → cổng DataOps (stage `data-gate`) → silver (sạch) → gold (fact/dim).\n\n## Cột của lô (file landing `batch.csv`)\n\n| Cột | Ý nghĩa | Ràng buộc |\n|---|---|---|\n| invoice | số hoá đơn; bắt đầu bằng `C` là hoá đơn huỷ | bắt buộc |\n| stock_code | mã sản phẩm | bắt buộc, không null |\n| description | tên sản phẩm | có thể trống |\n| quantity | số lượng; âm với hoá đơn huỷ | khác 0 |\n| invoice_date | thời điểm lập hoá đơn | đúng ngày của lô |\n| price | đơn giá, đơn vị **bảng Anh (GBP)** | không null, > 0 với dòng bán hàng |\n| customer_id | mã khách | được phép null |\n| country | quốc gia khách | chủ yếu United Kingdom |\n| line_key | khoá dòng = invoice + stock_code + quantity + price | dùng để đo trùng lặp |\n\n## Mức bình thường đo trên 604 ngày thật\n\nCác con số dưới đây do nhóm dự án tự đo trên dữ liệu gốc. Nguồn dữ liệu: UCI Machine Learning\nRepository, bộ \"Online Retail II\" (https://archive.ics.uci.edu/dataset/502/online+retail+ii).\n\n- Số dòng/ngày (`row_count`): trung vị khoảng 1.570; 5% ngày thấp nhất dưới khoảng 790; thấp nhất 279; cao nhất 7.756.\n  Cuối tháng 11 – đầu tháng 12 là mùa cao điểm. Không có dữ liệu ngày thứ Bảy và kỳ nghỉ Giáng sinh.\n- Giá (`log10_price.*`): trung vị `log10_price.mean` khoảng 0,37 (tương đương 2,4 GBP),\n  `log10_price.p05` khoảng −0,37 (0,43 GBP), `log10_price.p95` khoảng 1,0 (10 GBP).\n- Thiếu mã khách (`null_rate.customer_id`): trung vị 0,18; có ngày tới 0,67–0,87. Đây là **đặc điểm có sẵn**\n  của nguồn (đo được trên dữ liệu gốc, chưa rõ nguyên nhân nghiệp vụ), không phải lỗi do pipeline.\n- Giá bằng 0 (`zero_rate.price`): thường dưới 0,01; ngày cao nhất 0,22.\n- Trùng dòng (`duplicate_rate.line`): thường dưới 0,02, nhưng vài ngày tới 0,5 ngay trong dữ liệu gốc.\n- Ngoài United Kingdom (`unknown_rate.country`): trung vị 0,07; ngày cao 0,26.\n\n## Cổng chất lượng\n\nLuật tĩnh (file `ops/dataops/batch.json`) chỉ chặn lỗi rõ ràng: thiếu cột, dưới 200 dòng,\n`stock_code`/`price` null, giá bằng 0 quá 25%, thiếu mã khách quá 90%.\nLỗi tinh tế (lệch đơn vị, phân phối giá lạ, trùng lặp bất thường) do model Isolation Forest + robust z\ncủa Platform phát hiện, so với các lô sạch trước đó của chính project này.\n\n## Hành động phục hồi có sẵn (`dataops-recovery.yml` → `python -m etl.recover <ACTION>`)\n\n- `RETRY`: trích xuất lại lô từ nguồn rồi nạp. Dùng khi lỗi nằm ở lần lấy dữ liệu (nguồn tạm lỗi, trích xuất thiếu).\n- `QUARANTINE`: nạp phần sạch, chuyển dòng trùng hoàn toàn và dòng có giá thấp hơn 1% trung vị lịch sử\n  của sản phẩm vào `silver.quarantine`, rồi tính lại gold. Dùng khi chỉ một phần dòng hỏng.\n- `ROLLBACK_IMAGE` / `ROLLBACK`: xoá lô khỏi silver và gold, đánh dấu ROLLED_BACK. Dùng khi lô đã lỡ vào gold mà sai.\nMỗi hành động kết thúc bằng `dataops-cli verify` báo PASSED/FAILED.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/00-data-contract.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Giá lệch đơn vị (price unit / scale anomaly)",
  "content": "# Giá lệch đơn vị (price unit / scale anomaly)\n\n## Dấu hiệu\n- Luật tĩnh vẫn PASS (giá không null, không bằng 0), nhưng model báo bất thường với\n  `triggered_by: robust_z` trên các đặc trưng giá.\n- `log10_price.std` tăng mạnh (bình thường khoảng 0,40), `log10_price.p05` giảm sâu (bình thường khoảng −0,37;\n  khi bị chia 1000 xuống khoảng −2,9 tức 0,001 GBP), `log10_price.mean` giảm.\n- Chỉ một phần dòng bị lệch, nên phân phối giá có hai cụm cách nhau khoảng 3 bậc (×1000) hoặc 2 bậc (×100).\n\n## Nguyên nhân thường gặp\n- Hệ thống nguồn đổi đơn vị (GBP sang pence, hoặc nghìn đồng sang đồng) cho một nhóm sản phẩm hay một kênh bán.\n- Lỗi parse số thập phân (dấu `,` và `.`), hoặc nhân/chia hệ số sai trong bước export.\n\n## Hành động đề xuất\n1. **QUARANTINE**: giữ phần dòng đúng, cách ly các dòng có giá thấp hơn 1% trung vị lịch sử của chính\n   `stock_code` đó (\"giá lệch đơn vị so với lịch sử\"), sau đó tính lại `gold.daily_revenue`.\n   Không đưa dòng lệch đơn vị vào gold vì doanh thu ngày sẽ sai.\n2. Không RETRY ngay: trích xuất lại từ cùng nguồn sẽ lặp lại lỗi. Chỉ RETRY sau khi bên nguồn xác nhận đã sửa.\n3. Báo chủ sở hữu nguồn kèm danh sách `stock_code` bị lệch (`SELECT stock_code, count(*) FROM silver.quarantine\n   WHERE reason = 'giá lệch đơn vị so với lịch sử' GROUP BY 1`).\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED: lô ở trạng thái QUARANTINED, gold có doanh thu của phần dòng sạch.\n- Lô kế tiếp phải có `log10_price.std` trở lại gần 0,40.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/10-price-unit-scale.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Trùng lặp dòng hoá đơn (duplicate rows)",
  "content": "# Trùng lặp dòng hoá đơn (duplicate rows)\n\n## Dấu hiệu\n- `duplicate_rate.line` cao bất thường so với các lô gần đây (thường dưới 0,02), thường kèm `row_count` tăng.\n- Model báo `triggered_by: robust_z` với đặc trưng `duplicate_rate.line`.\n\n## Nguyên nhân thường gặp\n- Extract chạy hai lần rồi nối kết quả (append thay vì overwrite), hoặc job nguồn retry và gửi lại một phần.\n- Join sai trong bước export làm nhân bản dòng.\n\n## Lưu ý riêng cho bộ dữ liệu này\nNguồn thật có một số ngày trùng lặp tự nhiên rất cao (tới 0,5) ngay trong dữ liệu gốc, có thể do cùng một sản phẩm được ghi nhiều dòng trên\ncùng hoá đơn (giả thuyết, chưa xác minh với bên nguồn). Nếu lô bị chặn chỉ vì trùng lặp mà `row_count` bình thường, kiểm tra xem các dòng trùng có\nthuộc cùng vài hoá đơn hay không trước khi kết luận là lỗi pipeline.\n\n## Hành động đề xuất\n1. **QUARANTINE**: giữ một bản của mỗi dòng, chuyển các bản trùng hoàn toàn vào `silver.quarantine`\n   với lý do \"dòng trùng lặp\", rồi tính lại gold. Doanh thu không bị cộng hai lần.\n2. Nếu trùng do extract chạy hai lần: **RETRY** để trích xuất lại sạch là đủ.\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED; số dòng silver + quarantine bằng số dòng bronze.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/20-duplicate-rows.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Thay đổi schema nguồn (schema drift)",
  "content": "# Thay đổi schema nguồn (schema drift)\n\n## Dấu hiệu\n- Luật `schema.required_columns` FAIL, ví dụ thiếu cột `price`.\n- Kéo theo `completeness.price` = 1,0 vì cột bị đổi tên nên toàn bộ giá trị trống ở bronze.\n- Model cũng báo bất thường (Isolation Forest và robust z cùng kích hoạt).\n\n## Nguyên nhân thường gặp\n- Bên nguồn đổi tên cột (`price` → `unit_price`), bỏ cột, hoặc đổi kiểu dữ liệu mà không báo trước.\n\n## Hành động đề xuất\n1. **Không QUARANTINE**: toàn bộ lô đều thiếu cột nên không có phần sạch để giữ.\n2. Lô đang được giữ ở bronze, chưa vào silver/gold, nên kho tin cậy an toàn.\n3. Cần người quyết định: hoặc bên nguồn khôi phục tên cột, hoặc nhóm dữ liệu cập nhật mapping trong\n   `etl/extract.py` và hợp đồng dữ liệu, commit qua luồng CI.\n4. Sau khi sửa: **RETRY** để trích xuất và nạp lại lô.\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED; luật `schema.required_columns` PASS ở lô kế tiếp.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/30-schema-drift.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Sụt khối lượng dữ liệu (volume drop / partial extract)",
  "content": "# Sụt khối lượng dữ liệu (volume drop / partial extract)\n\n## Dấu hiệu\n- Luật `volume.min_rows` FAIL (dưới 200 dòng), hoặc `row_count` thấp bất thường so với các ngày cùng mùa.\n- Các tỉ lệ (null, zero, duplicate) vẫn bình thường: dữ liệu đúng nhưng **thiếu**.\n\n## Nguyên nhân thường gặp\n- Extract bị cắt giữa chừng (timeout, phân trang lỗi), hoặc nguồn chưa đổ đủ dữ liệu ngày đó.\n- Ngày nghỉ thật của doanh nghiệp: bộ dữ liệu không có thứ Bảy và kỳ nghỉ Giáng sinh; ngày sát lễ có thể rất ít đơn.\n\n## Hành động đề xuất\n1. **RETRY**: trích xuất lại cả ngày từ nguồn. Đây là hành động an toàn vì pipeline idempotent\n   (xoá dữ liệu cũ của lô trước khi ghi lại).\n2. Nếu RETRY vẫn ít dòng và ngày đó là ngày lễ hoặc sát lễ: người vận hành duyệt cho qua.\n3. Không QUARANTINE: không có dòng nào sai để cách ly.\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED; `row_count` của lô trở về gần mức các ngày cùng thứ trong tuần.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/40-volume-drop.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Nguồn dữ liệu không phản hồi (source timeout)",
  "content": "# Nguồn dữ liệu không phản hồi (source timeout)\n\n## Dấu hiệu\n- Pipeline FAILED ở stage `extract`, log có `SourceTimeout` hoặc lỗi kết nối tới hệ thống nguồn.\n- Không có báo cáo chất lượng cho lô vì pipeline dừng trước bước profile.\n\n## Nguyên nhân thường gặp\n- Hệ thống nguồn bảo trì, quá tải, mất mạng tạm thời, hoặc thông tin đăng nhập hết hạn.\n\n## Hành động đề xuất\n1. **RETRY** sau vài phút; lỗi tạm thời thường tự hết. Platform giới hạn số lần tự động thử lại.\n2. Nếu lỗi lặp lại nhiều lần: dừng tự động, báo người vận hành kiểm tra nguồn và credential.\n3. Kho dữ liệu không bị ảnh hưởng: lô chưa ghi gì vào silver/gold.\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED; lô đi qua cổng và vào gold.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/50-source-timeout.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "extract"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Lỗi nạp silver/gold (load failure)",
  "content": "# Lỗi nạp silver/gold (load failure)\n\n## Dấu hiệu\n- Pipeline FAILED ở stage `load` sau khi đã qua cổng `data-gate`.\n- Log có lỗi SQL, khoá file kho DuckDB (đang có tiến trình khác mở), hoặc hết dung lượng đĩa.\n\n## Nguyên nhân thường gặp\n- Hai job cùng ghi vào kho (workflow `etl.yml` dùng `concurrency` để tránh việc này).\n- Thay đổi SQL trong `sql/10_silver.sql`, `sql/20_gold.sql` có lỗi mà chưa được test đủ.\n\n## Hành động đề xuất\n1. Bước load chạy trong một transaction nên lỗi giữa chừng tự rollback; kho không ở trạng thái nửa vời.\n2. **RETRY** nếu lỗi do khoá tạm thời.\n3. Nếu lỗi do code SQL mới: **ROLLBACK** lô, sửa code qua luồng CI rồi chạy lại.\n\n## Kiểm tra sau phục hồi\n- `verify` PASSED; `meta.etl_runs` của lô ở trạng thái LOADED.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/60-load-failure.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "load"
 },
 {
  "document_type": "RUNBOOK",
  "title": "Thiếu mã khách hàng (missing customer_id)",
  "content": "# Thiếu mã khách hàng (missing customer_id)\n\n## Dấu hiệu\n- `null_rate.customer_id` tăng; luật `completeness.customer_id` FAIL khi vượt 0,9.\n\n## Lưu ý riêng cho bộ dữ liệu này\nThiếu mã khách là **bình thường** ở nguồn này (đo được trên dữ liệu gốc): trung vị 0,18 và có ngày\ntới 0,87. Vì vậy một mình `null_rate.customer_id` cao không đủ để kết luận lỗi; cả luật và model đều\nđược đặt lỏng cho đặc trưng này. Đây là giới hạn đã biết: lỗi làm mất mã khách cỡ 60% có thể không bị phát hiện.\n\n## Hành động đề xuất\n1. Nếu chỉ `null_rate.customer_id` cao, các đặc trưng khác bình thường: người vận hành xác nhận và cho qua;\n   doanh thu ngày không bị ảnh hưởng, chỉ báo cáo theo khách hàng bị thiếu.\n2. Nếu kèm `row_count` hoặc giá bất thường: xử lý theo runbook tương ứng (RETRY hoặc QUARANTINE).\n3. Không QUARANTINE các dòng thiếu mã khách: chúng là giao dịch hợp lệ.",
  "source_uri": "https://github.com/SIUTRITUE/dataops-etl-retail/blob/main/knowledge/runbooks/70-missing-customer.md",
  "project_ref": "SIUTRITUE/dataops-etl-retail",
  "provider": "github",
  "incident_type": "data-gate"
 }
];
  let ok = 0;
  for (const d of docs) {
    const r = await fetch('/api/v1/retrieval/documents', {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json'}, body: JSON.stringify(d)});
    const t = await r.text();
    if (r.ok) ok++;
    console.log((r.ok ? 'OK   ' : 'FAIL ') + r.status + '  ' + d.title + (r.ok ? '' : '  ' + t.slice(0, 200)));
  }
  console.log('knowledge: ' + ok + '/' + docs.length + ' tài liệu');
})();

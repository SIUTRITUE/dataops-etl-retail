---
type: RUNBOOK
stage: extract
title: Nguồn dữ liệu không phản hồi (source timeout)
---
# Nguồn dữ liệu không phản hồi (source timeout)

## Dấu hiệu
- Pipeline FAILED ở stage `extract`, log có `SourceTimeout` hoặc lỗi kết nối tới hệ thống nguồn.
- Không có báo cáo chất lượng cho lô vì pipeline dừng trước bước profile.

## Nguyên nhân thường gặp
- Hệ thống nguồn bảo trì, quá tải, mất mạng tạm thời, hoặc thông tin đăng nhập hết hạn.

## Hành động đề xuất
1. **RETRY** sau vài phút; lỗi tạm thời thường tự hết. Platform giới hạn số lần tự động thử lại.
2. Nếu lỗi lặp lại nhiều lần: dừng tự động, báo người vận hành kiểm tra nguồn và credential.
3. Kho dữ liệu không bị ảnh hưởng: lô chưa ghi gì vào silver/gold.

## Kiểm tra sau phục hồi
- `verify` PASSED; lô đi qua cổng và vào gold.

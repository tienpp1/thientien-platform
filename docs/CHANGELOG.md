# Nhật ký thay đổi

## Chưa phát hành · M2

- Thêm bộ quy tắc Quản trị dùng chung cho các nguồn. Phân loại cũ/mới, người thu mua, năm và ngày nhập, nhóm sản phẩm và cảnh báo. Có tra giá chính xác, xử lý mã tạm, gắn cờ dịch vụ và đối chiếu ngữ nghĩa C073.
- Migration `0003` tạo cấu hình có phiên bản, quy tắc phân nhóm và phân loại chung theo Kiot, mã hàng, phiên bản. Seed mặc định từ YAML. Giữ lại lịch sử cấu hình.
- Thêm [bộ golden](../backend/tests/golden/README.md), kiểm thử Hypothesis và tích hợp PostgreSQL. CI kiểm tra schema sau migration. Xem [nhật ký quy tắc](rulebook-changelog.md).
- Đối chiếu lại [25 lỗi gốc và C001–C022, C073](rule-coverage.md). Giữ 289 ca, thêm 21 ca. Siết kiểm tra ID, trường kỳ vọng, cảnh báo, BLOCK, thiếu khóa và chênh 1 đồng kể cả khi tổng các chiều khớp.
- Thêm hàm thuần chọn cột tiền nguồn, cộng theo nhóm động, loại điều chuyển khỏi doanh thu, tính tổng công ty và quyết định C021 trên metadata. Từ chối thiếu cột tiền trong đối chiếu.
- Đính chính [ADR-018](adr/ADR-018.md) theo Quy tắc 22 dòng 24. Khi lệch người hoặc năm, ưu tiên mã thu mua rõ ràng ở đầu tên. E026 đổi từ 19/06/2025 sang 20/06/2026. E027 vẫn ưu tiên ngày có thực trước năm suy đoán. Giữ C019 và các nhãn đặc biệt.
- Bổ sung cảnh báo ngày không hợp lệ trong tên và trường hợp chỉ lệch ngày trong cùng năm. Giữ đủ 310 ID, thêm 19 ca thành 329 golden, thêm kiểm thử Hypothesis và PostgreSQL. Không thay đổi schema sau `0003`.
- Nâng `cryptography` từ 49.0.0 lên 50.0.2 theo cảnh báo Dependabot GHSA-g6cj-pr64-35w5.
- Chưa chạy pipeline V1 hoặc phát hành báo cáo. Hai phần này thuộc M3 và M4.

## M1 · Đã merge qua PR #3

- Đăng nhập, quản lý người dùng, phân quyền theo phạm vi, nhật ký, sáu tài khoản demo và migration `0002`.

## 0.1.0 — M0

- Khởi tạo cấu trúc dự án và chép `AGENTS.md` vào gốc repo.
- Thêm FastAPI, kiểm tra sức khỏe PostgreSQL, logging JSON và tiện ích tiền, tỷ lệ.
- Thêm Next.js, trang đăng nhập khung, dải dữ liệu giả lập và định dạng tiếng Việt.
- Thêm môi trường PostgreSQL 16 cho dev, Alembic, Makefile, pre-commit và CI.
- Lưu nhật ký quyết định kiến trúc theo AGENTS.md §24.

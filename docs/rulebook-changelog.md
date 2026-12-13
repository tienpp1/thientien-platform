# Nhật ký bộ quy tắc Quản trị

## M2 · Cấu hình 1 · 13/12/2026

Căn cứ là AGENTS.md v2.1 §5.1, §6, §14, §15 và ADR-017. [Bộ golden](../backend/tests/golden/rule_cases.yaml) dùng dữ liệu giả lập. Chưa đối chiếu với dữ liệu khách hàng.

| Ca | Phạm vi kiểm chứng |
|---|---|
| E001, E002, E003, E004, E007, E013, E014 | Khóa nguồn Đà Nẵng, nhóm ưu tiên Hà Nội, SP00 Quy Nhơn |
| E005, E021, E022 | C019, nhãn hàng mới trong kho cũ, dgd |
| E009, E010, E012, E015, E016 | C013, giữ dòng chưa biết, trạng thái theo nguồn, loại NCC chung |
| E017–E019, E023, E025 | Tổng theo người thu mua, nhãn năm, trạng thái, nhân viên và chi nhánh. §14 yêu cầu kiểm tổng trên tập nhỏ, chỉ mô tả một phần chi tiết từng mã. |
| E024 | Mẫu số 0 hoặc trống |
| E006, E008, E011, E020 | ⚠️ TODO(verify) Repo không nêu riêng nội dung các mã này. Tạm liên hệ lần lượt với ví dụ R23 về model, R22 về lệch người, R11 về SP00 Hà Nội và C020 về tiền tố dài nhất. Các quy tắc đều có căn cứ trong §6 và §14. |

⚠️ TODO(verify) Đối chiếu cách gắn mã và các bộ tổng hợp với sheet “Lỗi” gốc. Nếu có khác biệt, giữ nguyên ví dụ đã kiểm tra dưới ID riêng và bổ sung ca theo căn cứ đã xác nhận.

### Kết quả rà soát trước phát hành

- Hai kiểm thử phát hiện “Vật tư” bị nhận thành “tủ” sau bỏ dấu. Đã tách cụm chung trước khi xét nhóm. Bổ sung kiểm tra chức năng chính của kệ tivi, bàn máy tính, bếp từ có LED và phụ kiện.
- Các ca chồng chéo kiểm tra C019 trước dự phòng R43, ngoại lệ phụ kiện Đà Nẵng và mâu thuẫn C013. Tất cả dùng dữ liệu ảo, chưa có báo cáo phát hành.
- Cấu hình mặc định tại [v1.yaml](../backend/app/modules/quan_tri/rules/config/v1.yaml). Giữ tệp này cố định sau khi merge vì migration 0003 dùng để seed. Thay đổi về sau cần phiên bản mới.

# Kiểm thử quy tắc Quản trị

Chạy từ `backend` bằng `uv run --locked pytest tests/golden -q`. Dữ liệu trong `rule_cases.yaml` được viết độc lập với cấu hình của engine. Mốc thời gian mặc định là ngày báo cáo 10/12/2026.

- `rows` dùng mặc định nguồn tồn, tên Ghế, đang kinh doanh, chưa tra giá. Mỗi ca nêu căn cứ `ref`, dữ kiện `input` và các trường cần kiểm tra trong `expect`. Khi có `warnings` hoặc `blocks`, so cả danh sách, kể cả danh sách rỗng. Chạy lại cùng đầu vào phải bằng nhau trên toàn bộ kết quả.
- `groups` tạo một test cho từng tên, dùng DN_MOI để cô lập nhận diện nhóm.
- `datasets` kiểm tra số dòng, thứ tự đảo, tổng từng khóa và tổng toàn tập theo số nguyên đồng. Đây là kiểm tra trên đầu ra phân loại. Kiểm tra tổng V1 và báo cáo thực hiện ở M3 và M4.
- `ratios` kiểm tra mẫu số 0 và thiếu kế hoạch.
- `test_c018_inventory` kiểm đủ E001–E025, ID duy nhất và ít nhất 120 đầu vào dòng phân biệt. Hypothesis và các thử nghiệm C020 bổ sung ở `../unit/test_rule_properties.py`.

⚠️ TODO(verify) Đối chiếu với sheet “Lỗi” khi được cung cấp bản mô tả đã loại dữ liệu thật. Xem [nhật ký quy tắc](../../../docs/rulebook-changelog.md). Khi có lỗi mới, thêm ca tái hiện trước khi sửa logic, giữ lại các ca cũ và ghi rõ căn cứ nếu phải đính chính kỳ vọng.

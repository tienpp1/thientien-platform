# Kiểm thử quy tắc Quản trị

Chạy từ `backend` bằng `uv run --locked pytest tests/golden -q`. Lọc theo mã bằng `uv run --locked pytest tests/golden -k E020 -v`. CI chạy cả thư mục qua `make test-backend`. Xem [bảng truy vết E và C](../../../docs/rule-coverage.md).

Mỗi ID trong [rule_cases.yaml](rule_cases.yaml) tạo một lần chạy `test_golden`. Mỗi tên trong `groups` là một ID. Các giá trị kỳ vọng được viết độc lập với cấu hình và mã xử lý. Ngày báo cáo mặc định là 10/12/2026.

- `rows` mặc định là dòng tồn, tên Ghế, đang kinh doanh, chưa tra giá. Mỗi ca nêu căn cứ `ref`, dữ kiện `input` và các trường cần kiểm tra trong `expect`. Khi có `warnings` hoặc `blocks`, so cả danh sách, kể cả danh sách rỗng. Phân loại lặp lại phải khớp toàn bộ kết quả.
- `groups` dùng DN_MOI để cô lập nhận diện nhóm.
- `datasets` giữ sáu bộ phân loại gốc với trọng số `amount`. Kiểm tra thứ tự đảo, tổng từng khóa và toàn tập. `ratios` kiểm tra mẫu số 0 và thiếu kế hoạch.
- `workbooks` kiểm tra C021 qua tên file và kết quả đọc giả lập. Theo dõi lần tra kết quả để bắt việc đọc file tạm và tiếp tục đọc sau lỗi.
- `reconciliations` dùng cột tiền của từng nguồn theo §5.1. Mỗi ô trong `cells` chứa các giá trị theo thứ tự `by`, cuối cùng là số nguyên đồng. `wrong` là bộ sai chủ đích với mọi tổng một chiều vẫn đúng. Từng bộ được thử đảo dòng, cộng ngược, thiếu và thừa khóa, lệch ±1 đồng và chuyển tiền giữa các khóa.

Trình đọc từ chối khóa YAML trùng, ID trùng, phần hoặc trường kỳ vọng lạ. C018 kiểm kê toàn bộ E001–E025 và hai hồi quy nội bộ E026–E027. Khi gặp lỗi mới, thêm ca tái hiện trước khi sửa, giữ toàn bộ ca cũ và ghi căn cứ vào [nhật ký quy tắc](../../../docs/rulebook-changelog.md).

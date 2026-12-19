# Sao lưu demo

Đặt TT_DEMO_DIR trỏ tới thư mục đã khởi tạo và xác nhận. Xem [quy trình đầy đủ](../../docs/runbook.md).

- `infra/backup/backup.sh` tạo một bộ nhất quán và kiểm từng kho.
- `infra/backup/restore-test.sh local` phục hồi tạm vào dự án riêng.
- `infra/backup/restore-test.sh offsite` yêu cầu kho ngoài máy đã xác minh.
- `make backup-test` sao lưu và chạy kiểm tra phục hồi cục bộ.

Không chạy trên production. Không lưu mật khẩu trong repo. Không tự phục hồi đè lên dữ liệu hiện tại.

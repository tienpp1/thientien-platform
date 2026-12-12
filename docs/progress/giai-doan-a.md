# Giai đoạn A — Bản demo dữ liệu ảo

Cập nhật ngày 12/12/2026. Repo hiện ở `D:\thientien-platform`, nhánh `feat/m0-repo-scaffold`.

## Trạng thái chuẩn bị

| Điều kiện | Kiểm tra thực tế | Kết quả |
|---|---|---|
| Ubuntu chạy WSL 2 | `wsl --status`, `wsl -l -v` và `wsl.exe --install` | Windows báo WSL chưa được cài. Tiến trình hiện tại không có token Administrator. |
| Docker chạy trong Ubuntu | Kiểm tra `docker`, dịch vụ Docker và vị trí cài đặt mặc định | Chưa thấy Docker Desktop hay Docker CLI. Chưa chạy `docker run hello-world`. |
| M0 có commit và merged vào `main` | `git branch -avv`, `git log --all --oneline`, `git remote -v` | `main` và nhánh M0 cùng trỏ tới `fe38a00`. Mã M0 có trong cây làm việc. Chưa có remote. |
| Commit M0 | Kiểm tra danh sách 129 tệp rồi chạy `git add -A` | Không thấy tệp khớp mẫu bí mật/dữ liệu thật trong danh sách Git ngoài `infra/.env.example`. Git báo `Permission denied` khi tạo `.git/index.lock`. |
| AGENTS.md 2.1 vào `main` | Kiểm tra đầu tệp trong repo, Downloads và các tệp đính kèm | Tìm thấy bản 2.0. Tệp đính kèm của yêu cầu này là hướng dẫn dạng văn bản. |
| Dọn cache trên ổ C | Thử xóa hai thư mục `pytest-cache-files-*` do pytest tạo trong repo cũ | Windows báo `Access is denied` cho cả hai. |

Kết quả từ phiên M0 ghi trong `PR-M0.md`: `make lint test` qua 15 bài backend và 6 bài frontend trên Windows, tích hợp với PostgreSQL 16.16 cục bộ. Bản build frontend và kiểm tra banner ở hai chế độ đã qua. Đây là bằng chứng M0 tại chỗ, còn kiểm tra CI và trên WSL đang chờ.

**Điểm tiếp tục:** hoàn tất môi trường WSL/Docker, merge M0, rồi đưa bản AGENTS.md 2.1 vào `main`. M1–M8 đang chờ các điều kiện này. Cấu hình mặc định cho các điểm ⚠️ sẽ được ghi ở đúng mốc sử dụng.

## Xác minh khi có quyền quản trị và Git

Mở PowerShell bằng quyền Administrator và chạy `wsl --install -d Ubuntu`. Khởi động lại khi Windows yêu cầu, mở Ubuntu để tạo tài khoản cục bộ, rồi dùng `wsl -l -v` kiểm tra Ubuntu mang VERSION 2. Cài Docker Desktop, bật WSL 2 engine và tích hợp Ubuntu. Trong Ubuntu chạy `docker run hello-world` để xác nhận daemon thực sự hoạt động. [Hướng dẫn cài WSL](https://learn.microsoft.com/en-us/windows/wsl/install) · [Hướng dẫn Docker với WSL 2](https://docs.docker.com/desktop/features/wsl/)

Nếu Git trong Codex vẫn bị chặn, chạy các lệnh M0 sau trong Git Bash tại `D:/thientien-platform`. File tiến độ dành cho Giai đoạn A nên nằm ngoài commit M0.

```sh
git status --short
git add -A -- . ':(exclude)docs/progress/giai-doan-a.md'
git diff --cached --name-only
git diff --cached --check
git commit -m "chore: M0 khung repo"
```

Tạo repo GitHub **private** rỗng tên `thientien-platform`, thêm remote đúng tài khoản, push `main` và `feat/m0-repo-scaffold`. Mở PR vào `main` và chờ cả job `backend` lẫn `frontend` thành công trước khi merge. Sau đó xác minh nhánh `main` yêu cầu PR và CI xanh, cùng trạng thái Dependabot và Secret scanning. Trong bản clone Ubuntu, đưa AGENTS.md 2.1 lên nhánh `docs/agents-2-1` qua PR riêng rồi cập nhật `main` trước M1.

Trước mỗi lần chuyển mốc, ghi lệnh và kết quả thật của `make lint`, `make test`, `pnpm build` và `docker compose -f infra/docker-compose.prod.yml config`. Từ M3 thêm `make demo-seed` trên DB trống. Từ M4 thêm Playwright `make e2e` cho sáu tài khoản. Ghi lệnh commit riêng cho mốc vào nhánh `feat/giai-doan-a` sau khi có kết quả kiểm tra.

## Checklist nghiệm thu cuối Giai đoạn A

Mỗi mục chỉ được đánh dấu khi có lệnh và kết quả kiểm tra kèm theo.

- [ ] 1. Từ clone sạch chạy `make setup`, `make dev`, `make demo-seed` và đăng nhập cả sáu vai trò tại cổng 3000.
- [ ] 2. Báo cáo CEO ngày dữ liệu 10/12/2026 đủ khối §8.3, đúng công thức §8.2, màu §8.4, tổng cha khớp tổng con, xuất PDF và Excel được.
- [ ] 3. Cố ý làm lệch một đồng ở V1 khiến báo cáo bị BLOCK, hiện cảnh báo và giữ báo cáo đã phát hành trước đó.
- [ ] 4. Hàng hóa đủ bộ lọc §9.1, phân trang máy chủ, tổng chân bảng và xuất Excel. Sales không thấy giá vốn qua giao diện, API hay file.
- [ ] 5. Admin phân loại một họ sản phẩm, V1 cập nhật ngay và ngày dữ liệu sau nhận quy tắc mới.
- [ ] 6. Kế hoạch tháng sửa trên lưới, tải mẫu, tải lên, sao chép tháng trước và có lịch sử.
- [ ] 7. MockProvider trả đúng 15 câu mẫu, từ chối câu vượt quyền và vô hiệu câu chèn lệnh.
- [ ] 8. Staff chỉ thấy tài liệu được giao qua tìm kiếm và tải trực tiếp. Bản mới yêu cầu đọc lại và báo cáo thể hiện trạng thái đã đọc.
- [ ] 9. Khóa tài khoản thu hồi phiên ngay, sai năm lần khóa 15 phút, CSRF bắt buộc, tệp giả đuôi bị từ chối và thao tác quản trị vào `audit_log`.
- [ ] 10. Đo Báo cáo CEO ≤ 3 giây và lọc hàng hóa ≤ 2 giây trên dữ liệu demo.
- [ ] 11. Build image, chạy Compose production cục bộ ở chế độ demo, kiểm tra `/health`, sao lưu và khôi phục restic cục bộ. Kiểm tra trang Trạng thái, mô phỏng ngày tiếp theo, xem trước Kiểm đếm và hai tài liệu tiếng Việt.

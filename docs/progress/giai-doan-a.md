# Giai đoạn A — Bản demo dữ liệu ảo

Cập nhật ngày 13/12/2026 trong repo WSL `~/thientien-platform`. M0 và AGENTS.md 2.1 đã có trên `main` tại `b8df1cd`. Mỗi mốc dùng một nhánh và một PR riêng.

## M1 · Nền tảng

Nhánh `feat/m1-nen-tang`. [PR #3](https://github.com/tienpp1/thientien-platform/pull/3) vào `main`, chờ chủ repo merge.

- Có migration 0002, dữ liệu nền 4 chi nhánh, 5 Kiot, 6 tài khoản demo và 7 mẫu quyền. Không có dữ liệu khách hàng hoặc kết nối KiotViet, OpenAI.
- Đăng nhập, đăng xuất, khóa và thu hồi phiên, CSRF, giới hạn đăng nhập, TOTP, nạp quyền mỗi request, lọc truy vấn và che cột theo danh sách được cấp. PostgreSQL từ chối sửa, xóa hay xóa trắng nhật ký.
- Giao diện Tổng quan, Người dùng và quyền, Nhật ký. Admin có thể tạo tài khoản, gán tên nhân viên theo đơn vị, thay đổi phạm vi và khóa tài khoản. Đường dẫn `/cai-dat/quyen` mở màn hình quản lý người dùng.
- Có Gitleaks trong pre-commit và CI. Xem [hướng dẫn chạy và cấp TOTP](../../README.md). Mục liên quan là §0, §3, §13, §15, §17, §18, §19 và §22.

### Bằng chứng M1

| Kiểm tra | Kết quả |
|---|---|
| `docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --wait postgres` | PASS, PostgreSQL 16.16 trên Docker, cổng loopback 55432. Lần đầu cần đợi Docker tải và khởi tạo image. |
| `make migrate-test`, Alembic `upgrade head`, `downgrade 0001`, `upgrade head`, `check` trên thientien_test | PASS, không phát sinh thay đổi schema. |
| `make demo-accounts`, đếm bảng app_user, branch, kiot bằng psql | PASS, 6 tài khoản, 4 chi nhánh, 5 Kiot. Chạy lại giữ nguyên tài khoản. |
| `make api-client`, so SHA-256 tệp schema.ts trước và sau | PASS, trùng khớp. |
| `make lint test` | PASS, Ruff, mypy strict 63 tệp, ESLint, Prettier, TypeScript, 31 pytest gồm tích hợp PostgreSQL và ma trận quyền, 6 Vitest. Có cảnh báo Starlette về HTTPX trong TestClient. |
| `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` rồi `(cd frontend && pnpm build)` | PASS với pnpm 10.32.1. Chạy từ thư mục frontend để Corepack chọn đúng phiên bản. |
| `docker compose -f infra/docker-compose.prod.yml config -q` | PASS cho cấu hình PostgreSQL của M1. M8 bổ sung các dịch vụ còn lại. |
| `make e2e` | PASS 6/6 tài khoản trong 16 giây. Lượt đầu 5/6 do chờ trang tổng quan quá ngắn. Đã tách kiểm tra chuyển URL và kiểm tra nội dung. Bao gồm đăng xuất, phân quyền menu, thử truy cập trực tiếp trang quản trị và kiểm tra lỗi console, HTTP 5xx. |
| `bash infra/scripts/gitleaks.sh --log-opts=--all` và pre-commit | PASS, không phát hiện bí mật. |
| `gh pr checks 3 --watch` | PASS [CI trên e7d1f15](https://github.com/tienpp1/thientien-platform/actions/runs/49068795780), backend 53 giây, frontend 1 phút 28 giây, Gitleaks 7 giây. Xem [kết quả mới nhất của PR](https://github.com/tienpp1/thientien-platform/pull/3/checks). |

Máy WSL này thiếu thư viện Chromium. Thư viện đã được giải nén cục bộ trong `data/`, không thay đổi cấu hình hệ thống. Để chạy lại Playwright trong chính bản làm việc này, đặt `export PLAYWRIGHT_BROWSERS_PATH="$PWD/data/browsers" PLAYWRIGHT_LIBS="$PWD/data/chromium-libs/usr/lib/x86_64-linux-gnu"` từ gốc repo. Cả `data/` và `infra/.env` được Git bỏ qua.

### Mặc định và điểm tiếp tục

- ⚠️ Chưa áp dụng điểm nghiệp vụ nào của §25. TOTP mặc định tắt cho tài khoản demo theo §18. Giới hạn mặc định 30 lượt đăng nhập mỗi IP mỗi phút, chỉnh qua `LOGIN_IP_LIMIT`. Tài khoản thu mua, bán hàng và nhân viên demo thuộc Đà Nẵng. Tên bán hàng mẫu là An.
- Checklist 9 đã qua phần khóa 15 phút sau 5 lần sai, thu hồi phiên, từ chối yêu cầu thiếu CSRF, nhật ký quản trị và Gitleaks (`make test`, `gh pr checks 3`). Kiểm tra nội dung thật của tệp chờ API tải lên ở các mốc sau. Chưa đánh dấu PASS toàn mục.
- Dừng sau M1. Chỉ khi có lệnh “tiếp tục” và PR M1 đã merge mới chạy `git checkout main && git pull`, tạo `feat/m2-rule-engine`, đọc lại §6 và §14. Viết ít nhất 120 ca golden trước logic. M2–M8 chưa thực hiện.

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

# Phần mềm quản lý Thiên Tiến

Nền ứng dụng hỗ trợ đăng nhập, quản lý người dùng, phân quyền và nhật ký. Báo cáo CEO sử dụng dữ liệu Quản trị đã kiểm tra và phát hành trong PostgreSQL. [AGENTS.md](AGENTS.md) mô tả kiến trúc và nghiệp vụ. Xem [tiến độ Giai đoạn A](docs/progress/giai-doan-a.md) để biết các tính năng đã kiểm thử.

## Mở chuỗi và kho tài liệu

Trên demo M6 đã có tài khoản và PostgreSQL đang chạy, dùng `make demo-documents` để nâng schema và thêm kho minh họa một lần. Trên máy mới, `make demo-seed` nạp cả hai mô-đun. Người dùng chỉ có Mở chuỗi vào thẳng thư viện sau khi đăng nhập. Xem [hướng dẫn thử, sao lưu và khôi phục](docs/m7-mo-chuoi.md) và [biên bản kiểm thử M7](docs/m7-nghiem-thu.md).

## Chạy demo cục bộ

Dùng WSL2 Ubuntu, Git, GNU Make, Docker Compose, uv với Python 3.12, Node.js 20.19+ và pnpm theo `frontend/package.json`. Chạy các lệnh từ thư mục gốc repo.

1. Chạy `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` trong terminal. Nếu chưa có `infra/.env`, sao chép `infra/.env.example` thành `infra/.env`, đặt quyền 600. Giữ `APP_MODE=demo`. Tạo riêng mật khẩu PostgreSQL và `DEMO_PASSWORD`, mỗi mật khẩu dài và ngẫu nhiên. Không đưa tệp này vào Git.
2. Điền `DATABASE_URL` và `TEST_DATABASE_URL` theo dạng `postgresql+psycopg://thientien:<mật-khẩu-đã-mã-hóa-URL>@127.0.0.1:<cổng>/<tên-db>`. Dùng cùng cổng và mật khẩu với Compose. Tên DB lần lượt là `thientien` và `thientien_test`.
3. Chạy `make setup` rồi `make dev`. Trong terminal thứ hai chạy `make demo-seed` để nâng schema, tạo sáu tài khoản ở §18 và xử lý giao dịch. Lệnh `make demo-accounts` chỉ tạo tài khoản và dữ liệu nền. Chạy lại giữ nguyên mật khẩu và quyền hiện có.
4. Mở [Đăng nhập](http://localhost:3000/dang-nhap) với một trong các tên `ceo.demo`, `admin.demo`, `qlcn.danang.demo`, `thumua.hoang.demo`, `sales.demo`, `nhanvien.demo`. Dùng `DEMO_PASSWORD` từ lần tạo tài khoản đầu tiên. Chỉ admin có menu Người dùng và quyền và Nhật ký trong sáu tài khoản này.

Cookie phiên dùng Secure. Trình duyệt phải hỗ trợ Secure trên localhost hoặc truy cập qua HTTPS. API [kiểm tra sức khỏe](http://127.0.0.1:8000/health) trả 200 khi PostgreSQL đáp ứng. Mỗi phản hồi API mang `X-Request-ID` tương ứng với log JSON.

## Dữ liệu demo M3

Dùng database PostgreSQL 16 riêng dành cho demo. `make demo-seed` kiểm tra chế độ demo và mật khẩu, nâng schema tới `0005` rồi chạy `python -m app.demo.generator --seed 2026 --from 2026-10-01 --to 2026-12-10` qua uv trong backend. Lệnh sinh 71 ngày lũy kế theo tháng và 20 tài liệu DOCX mẫu có 24 phiên bản trong `data/demo-documents/`. Tài liệu sẽ được nhập vào kho ở M7. Ảnh mẫu SVG nằm ở `frontend/public/demo/`.

Để nghiệm thu từ DB trống, đặt `DATABASE_URL` trỏ tới database mới và chạy từ gốc repo sau khi thiết lập môi trường ở trên.

```bash
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
time make demo-seed
(cd backend && uv run --locked python -m app.demo.stats)
time make demo-seed
(cd backend && uv run --locked python -m app.demo.stats)
```

Lệnh thống kê dùng cho database nghiệm thu sạch. Lệnh kiểm tra có đúng một lần chạy và một bản chụp mỗi ngày, đủ kết quả BLOCK, đúng hai ngày thiếu ảnh chụp tồn theo thiết kế. Số giao dịch chỉ tính ngày chứng từ, số dòng V1 tính cả lũy kế. CI so sánh hai kết quả. Có thể chạy lại sau gián đoạn. Nguồn và quy tắc không đổi sẽ dùng lại lần phát hành cũ sau khi đối chiếu V1. Khi nguồn thay đổi, phiên bản mới chỉ thay thế bản hiện hành sau khi vượt cổng kiểm tra.

Truy vấn lịch sử bằng `report_run` và `check_result` theo `run_id`. Khi lấy số liệu, lọc `status='PUBLISHED'` theo một Ngày dữ liệu, đọc `report_snapshot.payload` để xem các chỉ tiêu đã chốt. C073 và W001 giới hạn bảng tồn theo nhóm. Xem [phạm vi kiểm tra](docs/rule-coverage.md). M4 lưu các phần chi tiết và kế hoạch đã chốt trong `report_snapshot_part`. Với DB demo từ M3, chạy lại `make demo-seed` để bổ sung các phần này sau kiểm tra.

## Báo cáo CEO

Sau khi sinh dữ liệu, đăng nhập bằng `ceo.demo` hoặc `admin.demo` và chọn [Báo cáo CEO](http://localhost:3000/quan-tri/bao-cao-ceo). Chọn ngày, chi nhánh và xem từng khối qua các liên kết bên dưới biểu đồ. Dùng nút **In**, **Xuất PDF** hoặc **Xuất Excel** để lấy đúng bản đang xem. Quản lý Đà Nẵng chỉ thấy số liệu của chi nhánh đó. Xem [công thức, cách kiểm tra và giới hạn](docs/reports-ceo.md).

`make dev` chạy cả worker 06:00 theo giờ Việt Nam. Ngoài kỳ demo, không có nguồn của hôm trước nên lượt xử lý bị chặn, báo cáo hợp lệ vẫn xem được. Không chạy nhiều worker cho cùng môi trường.

## Xác thực hai bước

TOTP mặc định tắt khi tạo tài khoản demo. Để cấp TOTP, cấu hình `APP_ENCRYPTION_KEY` bằng 32 byte ngẫu nhiên mã hóa base64url và khởi động lại API. Chạy `cd backend && uv run --locked python -m app.platform.auth.enroll` tại máy chủ, nhập tên tài khoản, khóa base32 từ trình quản lý mật khẩu và mã xác nhận. Các phiên cũ bị thu hồi. Chọn “Dùng mã xác thực hai bước” khi đăng nhập. Sau khi cấp khóa cho các vai trò đặc quyền, có thể đặt `DEMO_REQUIRE_TOTP=true` để bắt buộc như production. Production từ chối đăng nhập admin, CEO và quản trị kỹ thuật khi chưa có TOTP.

## Trợ lý AI quản trị M6

Chạy `make migrate` trên DB dev đã có M5.1 rồi mở **Trợ lý AI** trong ứng dụng. Chế độ cơ bản hoạt động trên báo cáo demo đã phát hành khi chưa cấu hình khóa. Có thể đặt `LLM_PROVIDER=mock` để luôn xử lý nội bộ. Với dữ liệu giả, thử “Tồn kho cuối ngày 10/12/2026?” rồi “Tách theo chi nhánh”. Xem [hướng dẫn sử dụng và chuyển provider](docs/m6-tro-ly.md) cùng [kết quả kiểm tra M6](docs/m6-nghiem-thu.md). Xem thêm [5 hội thoại và 34 ví dụ](docs/m6-nghiep-vu.md). Bộ 125 tình huống chạy riêng trên bản sao PostgreSQL.

## Kiểm tra

Khởi động Postgres bằng `docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --wait postgres`. Tạo DB thử nghiệm riêng một lần bằng `docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T postgres createdb -U thientien thientien_test`. Lệnh `make test` tự nâng schema thử nghiệm. Chạy kiểm tra trong cùng terminal đã export biến Corepack.

```sh
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
make lint test
make api-client
(cd frontend && pnpm build)
docker compose -f infra/docker-compose.prod.yml config -q
```

Dừng API và Next.js dev trước khi chạy Playwright. Giữ Postgres với đủ 71 ngày đã xử lý bằng `make demo-seed`. Tải Chromium một lần bằng `(cd frontend && pnpm exec playwright install chromium --only-shell)`. Chạy `make e2e` sau khi build. Playwright tự bật API và Next.js tạm thời trên cổng 8000 và 3000. Kiểm thử chỉ dùng máy cục bộ.

Hook pre-commit chạy Gitleaks bằng Docker trên thay đổi đã stage và chạy lint. CI kiểm tra toàn bộ lịch sử Git, cấu hình Compose, backend trên PostgreSQL 16, client OpenAPI, frontend và đăng nhập sáu tài khoản.

## Quản trị M5

Xem [hướng dẫn Hàng hóa, Kế hoạch tháng, Phân loại và Cài đặt nghiệp vụ](docs/m5-nghiep-vu.md), [nghiệm thu M5](docs/m5-nghiem-thu.md) và [kiểm toán M5.1](docs/m5-1-nghiem-thu.md). Chạy migration trước khi mở phiên bản mới. Chỉ thử lưu, duyệt và chạy lại báo cáo trên bản sao demo riêng.

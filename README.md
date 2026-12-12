# Phần mềm quản lý Thiên Tiến

Khung dự án M0 cho Hướng 1. [AGENTS.md](AGENTS.md) mô tả kiến trúc, quy tắc và lộ trình. Nguồn Demo, Excel và KiotViet sẽ đi qua cùng một đường ống `SourceBundle` (§4, §5.2).

## Chạy M0

Cần Git, GNU Make, Docker Compose v2, uv với Python 3.12, Node.js 22.12+ hoặc 24 và pnpm 10. Windows có thể chạy các lệnh Make từ Git Bash.

1. Sao chép `infra/.env.example` thành `infra/.env`. Đặt mật khẩu dev tự tạo cho `POSTGRES_PASSWORD` và điền cùng mật khẩu trong `DATABASE_URL`. Ví dụ cấu trúc DSN là `postgresql+psycopg://thientien:<mat-khau-dev>@127.0.0.1:5432/thientien`. Mật khẩu chứa ký tự dành riêng phải được mã hóa URL trong DSN.
2. Chạy `make setup` rồi `make dev`. Compose khởi động riêng PostgreSQL trên loopback. Make chạy API và giao diện ở máy dev.
3. Mở terminal thứ hai, chạy `make migrate`. Alembic bảo đảm có `unaccent` và `pg_trgm`. Compose cũng cài hai extension này khi tạo volume lần đầu.
4. Mở [trang đăng nhập](http://127.0.0.1:3000/dang-nhap) và [trạng thái API](http://127.0.0.1:8000/health).

`APP_MODE=demo` bật dải “DỮ LIỆU GIẢ LẬP — chỉ để thử chức năng”. Đổi sang `production` và khởi động lại frontend để kiểm tra giao diện ở chế độ còn lại. Biến môi trường của tiến trình được ưu tiên hơn `infra/.env`.

`GET /health` trả HTTP 200 với `status=ok` và `db=ok` khi truy vấn PostgreSQL thành công. HTTP 503 đi kèm `status=degraded` và `db=unconfigured` hoặc `db=unavailable`. Mỗi phản hồi API mang `X-Request-ID` tương ứng với trường `request_id` trong log JSON.

## Kiểm tra

```sh
make lint test
```

Để chạy cả integration tại chỗ, tạo một cơ sở dữ liệu tạm trên PostgreSQL 16 của dev. Ví dụ sau dùng Git Bash hoặc một shell tương thích POSIX.

```sh
docker compose --env-file infra/.env -f infra/docker-compose.yml exec -T postgres createdb -U thientien thientien_test
export TEST_DATABASE_URL='postgresql+psycopg://thientien:<mat-khau-dev>@127.0.0.1:5432/thientien_test'
DATABASE_URL="$TEST_DATABASE_URL" make migrate
make lint test
```

Thay các thông số ví dụ theo `infra/.env`. Pytest bỏ qua bài integration nếu thiếu `TEST_DATABASE_URL`. GitHub Actions cấp PostgreSQL 16 riêng cho job backend và luôn chạy bài integration. Các test chỉ dùng dữ liệu ảo và kết nối cục bộ.

`make demo-seed`, `make e2e`, `make api-client` và `make backup-test` hiện in “chưa làm”. Các tệp triển khai production và tài liệu vận hành trong cây thư mục là chỗ giữ cho các mốc sau.

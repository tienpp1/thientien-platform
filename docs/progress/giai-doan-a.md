# Giai đoạn A — Bản demo dữ liệu ảo

## Sau M8 · Bản thử Tổng quan và Kế hoạch CEO

Đã đối chiếu merge #10, #11 và [#12](https://github.com/tienpp1/thientien-platform/pull/12) trên main tại `85e574a4ee66`. Tiến cho biết đã chạy gói M8 qua HTTPS trên BKNS. Biên bản M8 bên dưới phản ánh thời điểm trước lần đưa lên máy khách thử. Bản đầu được nghiệm thu cục bộ. [Quy trình nâng cấp và quay lại M8](../ceo-phat-hanh.md) tách nghiệm thu mã khỏi phát hành. Đích demo cần kho ngoài máy đã kiểm chứng. Trạng thái phát hành thực tế được ghi theo SHA và biên nhận vận hành.

Xem [kịch bản dùng thử](../ceo-dung-thu.md), [ADR-022](../adr/ADR-022.md) và [đối chiếu với tài liệu 0.21.119](../ceo-nghiem-thu.md). Các công thức chưa có dữ liệu nguồn để kiểm chứng và bộ ngoại lệ của khách còn cần đối chiếu riêng.

Cập nhật ngày 19/12/2026 trong repo WSL `~/thientien-platform`. M0 và AGENTS.md 2.1 đã có trên `main` tại `b8df1cd`. Mỗi mốc dùng một nhánh và một PR riêng.

## M1 · Nền tảng

Nhánh `feat/m1-nen-tang`. [PR #3](https://github.com/tienpp1/thientien-platform/pull/3) đã merge vào `main` ở `d9a7541` ngày 13/12/2026. [CI trên main](https://github.com/tienpp1/thientien-platform/actions/runs/49071504865) đã qua.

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
- Đã xác minh lại M0 và M1 trên Ubuntu 24.04 WSL2 trước M2 bằng `make lint test`. Đạt 31 pytest và 6 Vitest. Nhánh `feat/giai-doan-a` dừng ở `b8df1cd`, không có commit riêng.

## M2 · Bộ quy tắc Quản trị

Nhánh `feat/m2-rule-engine` từ `main` tại `d9a7541`. [PR #4](https://github.com/tienpp1/thientien-platform/pull/4) đã merge vào `main` tại `33b3f24` ngày 13/12/2026.

- Theo §0, §5.1, §6, §14, §15, §17, §19, §22 và ADR-011, 014, 015, 017. Giữ kiến trúc hiện tại. Thêm PyYAML trực tiếp, Hypothesis và kiểu PyYAML cho kiểm thử.
- Bộ quy tắc thuần nhận cấu hình, ngày báo cáo, Kiot và dữ kiện dòng. Kết quả gồm cũ/mới, người và nguồn thu mua, nhãn năm, ngày nhập, nhóm, họ sản phẩm, dịch vụ, trạng thái bán, cảnh báo và dấu vết quy tắc. Tra giá bằng khóa Kiot và mã đã chuẩn hóa. Không lấy giá gần đúng. Giá trùng mâu thuẫn trả trống trường bị ảnh hưởng.
- C013 dừng lô khi dữ kiện cũ/mới mâu thuẫn sau khi đã bổ sung trường thiếu từ danh mục. R32 xét NCC từng dòng. C019 chặn năm tương lai tách từ mã. C073 chuyển về CHỜ và chặn phần báo cáo phụ thuộc nhóm. M3 tiếp nhận tín hiệu để ghi kết quả kiểm tra.
- Migration `0003` tạo `rule_config_version`, `product_group_rule` và `product_classification`. Seed cấu hình 1. Chỉ một phiên bản hoạt động. [Hướng dẫn sử dụng](../../backend/app/modules/quan_tri/rules/config/README.md).
- Đã viết [golden](../../backend/tests/golden/rule_cases.yaml) trước logic. Lần đầu pytest báo thiếu mô-đun M2. Ở lần triển khai đầu, SHA-256 trước và sau cùng là `8db431d99ac76d9d3b8089563e9d3f2fa04f1c308889884f443f13833c12e947`. Hai ca “Vật tư” ban đầu sai do trùng từ sau bỏ dấu. Đã sửa nhận diện và thêm hồi quy cho trường hợp chồng chéo, giữ nguyên kỳ vọng.
- Khi đẩy nhánh, GitHub báo hai cảnh báo Dependabot trên `main` cùng thuộc `GHSA-g6cj-pr64-35w5` trong `backend/pyproject.toml` và `backend/uv.lock`. Đã nâng cùng thư viện `cryptography` từ 49.0.0 lên 50.0.2, yêu cầu từ 50.0.0 đến trước 51. Kiểm tra lại cảnh báo trên nhánh mặc định sau merge.

### Bằng chứng M2 trước đối chiếu tại `3bf95e9`

| Kiểm tra | Kết quả |
|---|---|
| `cd backend && uv run --locked pytest -q tests/golden tests/unit/test_rule_properties.py tests/integration/test_rule_repository.py` | PASS 332 kiểm thử mới. 289 ca golden gồm 125 dòng phân biệt, 156 tên, 6 tập tổng hợp, 2 phép chia. Thêm 1 kiểm tra danh mục ca, 39 kiểm thử đơn vị gồm Hypothesis và 3 tích hợp PostgreSQL. |
| `make lint test` | PASS Ruff, mypy strict 79 tệp, ESLint, Prettier, TypeScript, 363 pytest (57,28 giây) và 6 Vitest. Còn cảnh báo cũ về HTTPX trong TestClient của Starlette. |
| `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` rồi `(cd frontend && pnpm build)` | PASS với pnpm 10.32.1 trên Node 20.20.2. |
| `make migrate-test`, `uv run --locked alembic -x test downgrade 0002`, `upgrade head`, `check` | PASS trên PostgreSQL 16 Docker tạm dùng tmpfs, tách riêng. Không hạ schema DB hiện có. |
| `make demo-accounts e2e` trên DB tạm sau khi nâng schema | PASS 6/6 đăng nhập và phân quyền M1, 43,5 giây. |
| `docker compose -f infra/docker-compose.prod.yml config -q`, `bash infra/scripts/gitleaks.sh --log-opts=--all` | PASS cấu hình hiện có, không phát hiện bí mật trong lịch sử đã quét. |
| `gh pr checks 4 --watch` | PASS [ba job trên ee41e4a](https://github.com/tienpp1/thientien-platform/actions/runs/49073990920). Kiểm tra [CI của commit mới nhất](https://github.com/tienpp1/thientien-platform/pull/4/checks) trước khi merge. |
| Sau cập nhật `cryptography` | PASS `uv lock --check`, phiên bản cài 50.0.2, `make lint test` (363 pytest, gồm TOTP và chặn dùng lại mã, 6 Vitest), build frontend, Compose, Gitleaks, kiểm tra migration trên DB tạm và Playwright 6/6 trong 15,6 giây. |

### M2 sau đối chiếu sheet “Lỗi” tại `774a2d5` · 13/12/2026

- Vẫn làm việc trên `feat/m2-rule-engine`. PR #4 mở và trỏ đến `3bf95e9` khi bắt đầu. Không tạo PR mới. Chưa bắt đầu M3.
- [Bảng truy vết](../rule-coverage.md) và [nhật ký quy tắc](../rulebook-changelog.md) ghi 9 mã sai tình huống cùng E007 thiếu phạm vi. So sánh đa tập dữ kiện YAML với `git show 3bf95e9:backend/tests/golden/rule_cases.yaml`, bung từng tên và chỉ bỏ `id`, `ref`. Giữ nguyên **289/289** ca, thêm 21. Tổng 310 gồm 133 dòng, 156 tên, 6 bộ phân loại, 2 phép chia, 2 bộ metadata file, 11 bộ đối chiếu.
- Viết kiểm thử trước logic. E026 và E027 thất bại trước sửa. Đã thêm cảnh báo lệch năm và ưu tiên ngày hợp lệ trước năm suy đoán. E026 được đính chính tiếp ở lần rà soát Quy tắc 22 bên dưới. Thêm quyết định C021, chọn tiền đúng cột, đối chiếu theo nhiều chiều, tính tổng doanh thu và tách nội bộ theo §7 bằng hàm thuần. Không đổi kiến trúc, cấu hình v1, migration, API hoặc giao diện.
- E020 phát hiện 4/4 ô sai ở mỗi tập mua, tồn, NCC và bán khi tổng các chiều vẫn khớp. Các tổng lần lượt là 100, 81, 26 và 10. Thử thiếu, thừa, chuyển 1 đồng và ±1 đồng trên từng khóa. E023 phát hiện mất Đồ gia dụng ngay khi nhóm có tổng 0. E025 tổng nguồn 292, hoàn thành 107, chờ 55, dự kiến 162 sau khi loại nội bộ 130.

| Lệnh kiểm tra sau đối chiếu | Kết quả trên Ubuntu WSL2 và PostgreSQL 16 Docker tạm, tách biệt |
|---|---|
| `make lint` | PASS Ruff, định dạng, mypy strict 82 tệp, ESLint, Prettier và TypeScript. |
| `make test` | PASS 401 pytest (39,61 giây), gồm 315 kiểm thử trong thư mục golden, 10 tích hợp PostgreSQL, 9 phân quyền, 67 đơn vị. PASS 6 Vitest. Còn cảnh báo Starlette về TestClient dùng HTTPX. |
| `cd backend && uv run --locked --offline pytest tests/golden -q` và chạy lại với `-v` | PASS 315 gồm 310 ca và 5 kiểm tra trình chạy. Đối chiếu danh sách ID pytest báo PASS với YAML, khớp 310/310, không trùng. |
| `cd backend && uv run --locked --offline alembic -x test check` | PASS sau khi nâng từ DB trống, không phát hiện chênh lệch schema. |
| `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` rồi `(cd frontend && pnpm build)` | PASS build Next.js. |
| `make demo-accounts e2e` | PASS 6/6 tài khoản, đăng nhập và phân quyền hiện có, 30,9 giây. |
| `docker compose -f infra/docker-compose.prod.yml config -q`, `bash infra/scripts/gitleaks.sh --log-opts=--all`, `git diff --check` | PASS cấu hình, không phát hiện bí mật trong lịch sử quét, không lỗi khoảng trắng. |
| `gh pr checks 4 --watch` | PASS [ba job trên 774a2d5](https://github.com/tienpp1/thientien-platform/actions/runs/49099122264). |

### Rà soát cuối M2 theo Quy tắc 22 · 13/12/2026

- Nhánh `feat/m2-rule-engine`, [PR #4](https://github.com/tienpp1/thientien-platform/pull/4) vẫn mở. Bắt đầu từ `774a2d5`. Chỉ sửa logic, kiểm thử và tài liệu M2. Không thay kiến trúc, migration, YAML cấu hình v1 hoặc giao diện.
- Nguồn do chủ dự án cung cấp là Quy tắc 22, dòng 24, sheet “Tách tên thu mua và năm trên mã” trong Bộ quy tắc cho công cụ báo cáo (2).xlsx. [ADR-018](../adr/ADR-018.md) đã được đính chính. Khi khác người **hoặc** khác năm, chọn mã rõ ràng ở đầu tên. Ghi nhận R22 và cảnh báo, giữ nguyên C019. Không dùng Excel thật.
- E026 trước đây kỳ vọng Hoàng, 19/06/2025, năm 2025. Kỳ vọng đúng là Hoàng, 20/06/2026, năm 2026. Giữ YEAR_CODE_NAME_MISMATCH. Trước khi sửa logic, `uv run --locked --offline pytest -q 'tests/golden/test_rules.py::test_golden[E026]' --tb=short` trong backend báo **FAIL** với `assert '2025' == '2026'`. Kiểm tra tích hợp cũng **FAIL** với 19/06/2025. Sau sửa, cả hai **PASS**. E027 giữ 19/06/2025 và INVALID_CODE_DATE.
- So sánh từng ID với `git show 774a2d5:backend/tests/golden/rule_cases.yaml`. Giữ 310/310 ID, 309 ca giống toàn bộ, chỉ E026 đổi tham chiếu và hai trường ngày, năm. Thêm 19 ca thành 329, gồm 152 ca dòng và 177 ca khác. E001–E025 giữ nguyên ánh xạ. E020 vẫn phát hiện 4/4 ô sai từng bộ khi số tiền lệch ±1 đồng nhưng tổng một chiều khớp.
- Tác động sau M2 gồm ghi V1 đúng người và năm, phân rã báo cáo, lọc ngày, tuổi tồn và dữ liệu trả lời AI. Xem [bảng truy vết](../rule-coverage.md) và [nhật ký sửa lỗi](../rulebook-changelog.md).

| Kiểm tra trên WSL2, PostgreSQL 16 Docker cách ly | Kết quả sau sửa |
|---|---|
| `make lint` | PASS Ruff, định dạng, mypy strict 82 tệp, ESLint, Prettier, TypeScript. |
| `make test` | PASS 422 pytest (45,67 giây), gồm 334 trong thư mục golden, 11 tích hợp, 9 phân quyền, 68 đơn vị. PASS 6 Vitest. Còn cảnh báo cũ về HTTPX trong Starlette TestClient. |
| `cd backend && uv run --locked --offline pytest tests/golden -q` và chạy lại với `-v` | PASS 329/329 ID YAML khớp danh sách pytest thực thi và 5 kiểm tra trình chạy. |
| `cd backend && uv run --locked --offline alembic -x test check` | PASS không chênh schema. Kiểm tra PostgreSQL xác nhận ngày, nguồn, cảnh báo và R22 lưu trong danh mục rồi áp dụng cho Mua–Bán–Tồn. |
| `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` rồi `(cd frontend && pnpm build)` | PASS bản build Next.js. |
| `make demo-accounts e2e` | PASS Playwright 6/6 tài khoản, 27,7 giây. |
| `docker compose -f infra/docker-compose.prod.yml config -q`, `bash infra/scripts/gitleaks.sh --log-opts=--all`, `git diff --check` | PASS cấu hình, không phát hiện bí mật trong lịch sử quét hoặc lỗi khoảng trắng. |
| `gh pr checks 4 --watch` | [CI mới nhất của PR #4](https://github.com/tienpp1/thientien-platform/pull/4/checks). Xác minh ba job và SHA trước khi bàn giao cho chủ repo merge. |

### Điểm cần đối chiếu và bước tiếp theo

- ⚠️ TODO(verify) §6.2 và §25.1, 7–9. HCM dùng bảng Đà Nẵng sau khi bỏ HCM, có xét thương hiệu và bật cảnh báo. M ở Đà Nẵng tạm là Mai. Nhãn năm hàng mới trong nguồn cũ dùng năm báo cáo. Mã tạm dùng năm báo cáo, có chế độ không xác định. Mã thiếu trong danh mục đang kinh doanh và còn giá trị tồn mặc định là Không còn KD.
- ⚠️ TODO(verify) §7, §25.6, §25.11 và ADR-018. Mặc định loại nhập nội bộ khỏi Thu mua. Xác nhận trường hợp chỉ lệch ngày trong cùng năm của cùng người (mặc định ưu tiên mã), cách hiểu năm đứng riêng và ngày không tồn tại ở đầu tên.
## M3 · Dữ liệu giả lập và kiểm tra V1

Nhánh `feat/m3-demo-data` từ `33b3f24`. [PR #5](https://github.com/tienpp1/thientien-platform/pull/5) vào `main`. Commit triển khai `add3945`. Xem [CI trên commit mới nhất của PR #5](https://github.com/tienpp1/thientien-platform/pull/5/checks). Đã xác minh PR #4 merge và kiểm tra CI trên main. Dependabot #1 đã sửa. [#2](https://github.com/tienpp1/thientien-platform/security/dependabot/2) cho `backend/uv.lock` còn mở ở mức cao khi kiểm tra. `git show main:backend/uv.lock` có một bản 50.0.2, ngoài dải `>=44.0.0, <50.0.0` của GHSA-g6cj-pr64-35w5. Bản vá đầu tiên theo GitHub là 50.0.0. Không tự đóng cảnh báo.

- Theo §0, §4–7, §8.1–8.2, §10, §14–15, §17–18, §22, §25 và ADR-011, 014–018. Giữ FastAPI, SQLAlchemy, PostgreSQL và Rule Engine M2. Không thêm dependency. Không có kết nối bên ngoài hoặc dữ liệu thật trong test.
- Migration `0004` lưu từng bộ nguồn và V1 theo lần chạy, Kiot và tham chiếu gốc. V1 có phiên bản, danh sách quy tắc, nguồn xác định người thu mua, ngày nhập, nhãn năm, nhóm, cảnh báo và lỗi chặn. Tên khách chỉ có ở nguồn giả lập. Cấu hình đối tác chỉ dùng khi đã xác nhận theo Kiot, loại và mã.
- Chạy từng ngày trong một giao dịch có khóa tư vấn PostgreSQL. Đối chiếu số dòng, cột tiền, từng ô chi tiết và các chiều tổng hợp. Thay nguồn hoặc cấu hình tạo bản nháp mới. Giữ lịch sử `BLOCKED`, `SUPERSEDED` và bản chụp JSON. Dữ liệu trùng được đối chiếu lại trước khi dùng lại bản đã phát hành.
- Đã chạy thử cả chênh 1 đồng và E020 trong PostgreSQL. Lượt thử hiệu năng đầu dừng sau ngày 23 vì truy vấn C014 quét lặp. Đã chuyển sang tra theo khóa khi đọc lại V1. Đã chạy lại từ DB trống.
- ⚠️ TODO(verify) Giữ các mặc định §25 của M2, loại mua nội bộ theo §7 và chỉ lấy phiếu tạm trong tháng. Hai ngày 13/11 và 03/12 cố ý thiếu ảnh chụp tồn, nguồn 03 và V1 vẫn đầy đủ. Chờ đối chiếu file và API ở giai đoạn B.

### Kết quả M3 từ PostgreSQL 16

Trên Ubuntu WSL2, mỗi đợt kiểm thử dùng container PostgreSQL 16 riêng, cổng động loopback, mật khẩu sinh khi chạy. `make demo-seed` dùng seed 2026. Chi tiết đọc từ `cd backend && uv run --locked python -m app.demo.stats`. Đếm dòng V1 theo tất cả 71 lần phát hành. Đếm giao dịch mua tại ngày chứng từ. Với bán, chốt 31/10, 30/11 và 10/12 để mỗi phiếu chỉ có một trạng thái cuối. Các khoản tiền dưới đây tính bằng đồng.

| Chỉ tiêu | Kết quả đo |
|---|---:|
| Chi nhánh / Kiot | 4 / 5 |
| Ngày dữ liệu / lần chạy / bản chụp phát hành | 71 / 71 / 71 |
| Sản phẩm theo khóa Kiot và mã | 25.000 |
| DN_CU / DN_MOI / HN / QN / HCM | 9.000 / 2.000 / 9.000 / 3.000 / 2.000 |
| Thiếu giá vốn / thiếu ảnh / lệch người giữa mã và tên | 759 / 1.250 / 227 |
| Người thu mua theo chi nhánh và tên / tên riêng biệt | 58 / 38 |
| Mã NCC gồm nội bộ / nhân viên bán | 65 / 20 |
| Dòng mua / trong đó có trả NCC | 6.435 / 162 |
| Dòng bán cuối kỳ / hóa đơn dương / phiếu trả âm / đơn còn chờ | 19.388 / 17.756 / 639 / 993 |
| Đơn đặt của khách bên ngoài, kể cả đơn đã lên hóa đơn | 2.485 |
| Điều chuyển đã hoàn thành / phiếu nhập đối ứng | 3 / 3 |
| Doanh thu điều chuyển đã loại / nhập nội bộ đã loại | 5.400.000 / 2.850.000 |
| Giá trị nhập trước trả / trả NCC | 42.768.786.110 / 440.088.520 |
| Doanh thu hoàn thành / thu mua thuần ngoài nội bộ cả kỳ | 76.133.909.960 / 42.325.847.590 |
| Lũy kế 01–10/12 hoàn thành / chờ / nếu hoàn thành | 10.887.256.770 / 568.655.900 / 11.455.912.670 |
| Lũy kế 01–10/12 thu mua ngoài nội bộ | 6.376.839.120 |
| Mã tồn khác 0 ngày 10/12 / giá trị cuối kỳ | 4.499 / 33.114.461.760 |
| Giá trị tồn trên 180 ngày, có dùng ngày tạo khi thiếu ngày nhập | 9.968.459.320 |
| Ngày có ảnh chụp tồn / dòng ảnh chụp | 69 / 310.491 |
| Dòng V1 mua / bán / tồn | 91.210 / 277.444 / 319.490 |
| Tổng dòng V1 | **688.144** |
| Sản phẩm G1 / G2 / G3 / G4 / chờ | 14.208 / 4.306 / 6.192 / 267 / 27 |
| Kế hoạch mỗi tháng 11 và 12, cấp chi nhánh / bán / thu mua | 16 / 20 / 63 |

Hai tên nhóm Chưa xác định và Đồ gia dụng không tính vào số người. Thống kê `sales.lines` theo ngày chứng từ quan sát 19.391 dòng, gồm 996 phiếu chờ lúc tạo. Ba đơn chuyển DN → QN đã chuyển trạng thái hôm sau. Truy vấn bổ sung dưới đây xác nhận số cuối kỳ và khoản loại khỏi doanh thu.

```sql
SELECT count(*) AS lines,
       count(*) FILTER (WHERE s.status='PENDING') AS pending,
       count(*) FILTER (WHERE s.status='COMPLETED' AND amount>=0) AS invoices,
       count(*) FILTER (WHERE amount<0) AS returns,
       sum(amount) FILTER (WHERE s.status='COMPLETED' AND NOT is_internal) AS revenue,
       sum(amount) FILTER (WHERE is_internal) AS transfer
FROM v1_sale s JOIN report_run r ON r.id=s.run_id
WHERE r.status='PUBLISHED' AND r.data_date IN ('2026-10-31','2026-11-30','2026-12-10');
```

### Cảnh báo và kiểm tra M3

Đếm `unnest(warnings)` của cả ba bảng V1 theo 71 bản chốt lũy kế. Cùng giao dịch có thể xuất hiện ở nhiều ngày. Ví dụ 121 lượt cảnh báo nội bộ tương ứng ba đợt chuyển hàng.

| Cảnh báo | Số lượt |
|---|---:|
| `BRANCH_TRANSFER_PREFIX` | 864 |
| `BUYER_CODE_NAME_MISMATCH` | 6.190 |
| `BUYER_NOT_IN_PREFIX_TABLE` | 145 |
| `BUYER_UNKNOWN` | 3.979 |
| `COST_MISSING` | 21.868 |
| `HCM_RULE_UNCONFIRMED` | 73.293 |
| `INTERNAL_TRANSFER` | 121 |
| `INVALID_CODE_DATE` | 318 |
| `NO_IMAGE` | 34.999 |
| `PREFIX_NEEDS_CONFIRM` | 14.764 |
| `PRICE_NOT_FOUND` | 132 |
| `PRODUCT_GROUP_PENDING` | 1.457 |
| `TEMP_CODE` | 208 |
| `YEAR_CODE_NAME_MISMATCH` | 296 |
| `YEAR_FROM_LAST2` | 367 |

Các mã khác có 0 lượt trên V1 chuẩn. [Phạm vi từng mã](../rule-coverage.md) phân biệt cổng V1 với những kiểm tra trình bày của M4.

| Mã | Mức | Trạng thái | Ngày |
|---|---|---|---:|
| C001 | BLOCK | PASS | 71/71 |
| C002 | BLOCK | PASS | 71/71 |
| C003 | BLOCK | PASS | 71/71 |
| C004 | BLOCK | PASS | 71/71 |
| C005 | BLOCK | PASS | 71/71 |
| C006 | BLOCK | PASS | 71/71 |
| C007 | BLOCK | PASS | 71/71 |
| C008 | BLOCK | PASS | 71/71 |
| C009 | BLOCK | PASS | 71/71 |
| C010 | BLOCK | PASS | 71/71 |
| C011 | BLOCK | PASS | 71/71 |
| C012 | BLOCK | PASS | 71/71 |
| C013 | BLOCK | PASS | 71/71 |
| C014 | BLOCK | PASS | 71/71 |
| C015 | BLOCK | PASS | 71/71 |
| C016 | BLOCK | PASS | 71/71 |
| C017 | BLOCK | PASS | 71/71 |
| C019 | BLOCK | PASS | 71/71 |
| C022 | BLOCK | PASS | 71/71 |
| C073 | GROUP_BLOCK | PASS | 71/71 |
| W001 | WARN | WARN | 71/71 |
| W002 | WARN | PASS | 71/71 |
| W003 | WARN | PASS | 71/71 |

Đạt 1.349/1.349 kết quả BLOCK toàn cục. C018 và C020 chạy qua bộ hồi quy trong CI. C021 kiểm metadata tại M2, chờ file Excel ở giai đoạn B. W001 giới hạn bảng tồn theo nhóm sản phẩm. Tổng tồn không mất phần chưa phân loại.

### Kiểm thử và bằng chứng chặn phát hành

- PASS `make lint test` với Ruff, định dạng, mypy strict 98 tệp, ESLint, Prettier, TypeScript, 439 pytest gồm kiểm thử đơn vị, phân quyền và tích hợp PostgreSQL, 6 Vitest. `make api-client` không đổi schema TypeScript. Giữ nguyên 329 ca YAML. `cd backend && uv run --locked pytest tests/golden -q` gồm thêm 5 kiểm thử trình chạy. Cảnh báo Starlette về HTTPX trong TestClient vẫn còn.
- `backend/tests/integration/test_pipeline.py` thử tăng 1 đồng trên dòng bán. C001, C010, C012, C015, C016 và C022 lỗi. Bản mới BLOCKED, ID lần phát hành trước và nội dung JSON giữ nguyên. Thử giảm 1 đồng tồn rồi chạy lại cùng nguồn cũng bị chặn. PostgreSQL từ chối sửa bản chụp.
- E020 thử bốn ô người × năm với +1, −1, −1, +1. Mua vẫn khớp C001 và C002 nhưng sai C003, C004, C016. Tồn vẫn khớp C001 và C007 nhưng sai C008, C009, C016. Cả hai đều bị C022 chặn. Có kiểm thử mất dòng 0 đồng, sai loại C013, sai người C014, đổi phiên bản, C019 và giới hạn C073.
- E026 và E027 xác nhận trên mua, bán, tồn. Hoàng 20/06/2026 và 19/06/2025 kèm cảnh báo tương ứng. Bán thiếu mã hoặc vốn vẫn còn dòng, vốn trống. Hồi quy [mã trống và R33](../rulebook-changelog.md) có bằng chứng trước và sau sửa. Thử cả đơn nội bộ chờ và hoàn thành, nhập đối ứng, cấu hình cho phép cộng nhập và hủy xác nhận đối tác.
- Alembic `upgrade head`, `check`, `downgrade 0003`, `upgrade head` trên DB thử riêng. `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` trước `(cd frontend && pnpm build)`, `make demo-accounts e2e` qua 6/6 tài khoản. `docker compose -f infra/docker-compose.prod.yml config -q`, Gitleaks lịch sử và vùng chờ, `git diff --check` đều đạt.
- Lần đo đầu `time make demo-seed` từ DB trống mất 8 phút 42,922 giây, phần sinh và phát hành 468,11 giây. Lượt chạy lại mất 4 phút 26,329 giây, phần sinh và đối chiếu 254,20 giây. `cmp` hai bản thống kê trùng khớp. SHA-256 của mỗi bản là `d570bad984ab3bcf0a52f21ab3cd30c9bb28bb4efbadd3b64b10fe03cd8bffe5`. Máy đồng thời chạy các kiểm tra khác. Không dùng số đo này làm p90 báo cáo.

Đối chiếu bổ sung trực tiếp bằng SQL trên PostgreSQL cách ly cho thấy cả 71 ngày tồn đều lưu đúng cảnh báo của từng mã E026 và E027. Giá trị nhập nội bộ loại 2.850.000 đồng được lấy từ `sum(net_value) FILTER (WHERE is_internal)` khi nối mua với lần chạy đúng ngày chứng từ. `count(DISTINCT snap_date)` và `count(*)` trên `snap_stock_daily` xác nhận số ngày và số dòng.

## M4 · Dashboard và báo cáo CEO

[PR #5](https://github.com/tienpp1/thientien-platform/pull/5) đã merge vào main tại `68ad5b7`. Nhánh `feat/m4-ceo-report`, [PR #6](https://github.com/tienpp1/thientien-platform/pull/6) vào `main`, commit triển khai `dff277f`. Xem [kiểm tra trên commit cuối](https://github.com/tienpp1/thientien-platform/pull/6/checks). Migration 0005 và ADR-019 bổ sung bản chụp theo Kiot, kế hoạch, cấu hình và tham chiếu ngày tồn. API, màn hình, in A4, PDF và Excel dùng chung bảng sau phân quyền.

- Đã đối chiếu M3 qua SQL độc lập. Hai lần `make demo-seed` từ DB M4 trống và chạy lại mất 8 phút 42,324 giây và 4 phút 59,341 giây. Cả hai thống kê trùng SHA-256 M3. Có 355 phần chi tiết và 200 phần kế hoạch, tháng 10 không có kế hoạch.
- `cd backend && uv run --locked python tests/verify_demo_reports.py` qua 71/71 ngày. W001 chặn riêng tồn theo nhóm, giữ nguyên tổng, các cột trống 13/11 và 03/12. Tệp đối chiếu cục bộ trong `data/m4`.
- Sau gián đoạn đã kiểm tra lại nhánh M4, không có PR trùng. Đã sửa C015 ở phần kiểm tra bảng hiển thị. Khóa từ M3 có thứ tự chi nhánh, trạng thái, loại. Đọc nhầm hai chiều cuối gây 17 lỗi giả. Giữ nguyên dữ liệu, quy tắc và kỳ vọng.
- Tạo PostgreSQL 16 cách ly mới. Lần tạo đầu sau sửa C015 nhận SIGTERM sau 59 ngày đã chốt. Xác minh database còn nguyên đến 28/11 rồi tiếp tục cùng generator từ 29/11 qua 10/12. Thống kê 71 ngày trùng M3. Sequence có khoảng trống sau giao dịch dở dang. Không dùng số thứ tự ID để suy số ngày.
- Ba ca hồi quy mới thất bại trước sửa. Khi có BLOCK sau sai lệch ±1 đồng, thao tác xác nhận cảnh báo qua API từng chạy lại bản hợp lệ và trả 200. Đã yêu cầu trả 409, chỉ cho chạy lại có kiểm tra. Khi chạy lại ngày cũ, thông báo từng lùi về ngày cũ theo ID. Đã dùng cùng bộ lọc quyền, trạng thái và thứ tự ngày dữ liệu với báo cáo.
- [Báo cáo CEO](../reports-ceo.md) có đối chiếu từng mục §8, hướng dẫn, API, công thức và các điểm ⚠️. Các lần chạy lại bị dừng bởi SIGTERM đã được tiếp tục theo ngày còn thiếu. Thống kê sau chạy lại trùng khớp từng byte với thống kê lần đầu và M3.

### Bằng chứng M4 trên bản cục bộ

| Kiểm tra | Kết quả |
|---|---|
| `make lint`, `make api-client`, `pnpm build` trong frontend sau khi đặt `COREPACK_ENABLE_DOWNLOAD_PROMPT=0` | PASS, mypy strict 117 tệp. SHA-256 hợp đồng TypeScript giữ nguyên khi sinh lại. |
| `make test`, kiểm riêng `pytest tests/golden -q` | PASS 468 pytest, 9 Vitest. 329 ca YAML và 5 kiểm thử trình chạy đã tính trong pytest. Còn cảnh báo Starlette về HTTPX trong TestClient. |
| Alembic `upgrade head`, `check`, `-x test check` | PASS, không có khác biệt schema trên hai database tách biệt. |
| `make demo-seed`, `app.demo.stats`, SQL và `tests/verify_demo_reports.py` | Đủ 71/71 ngày, 1.349 kết quả BLOCK đạt, 355 phần chi tiết, 200 phần kế hoạch. C073 đạt 71, W001 cảnh báo 71. Không thay đổi seed hoặc dữ liệu M3. |
| `make e2e`, `tests/verify_exports.py` trên DB chuẩn và bản sao có BLOCK | PASS 7/7 mỗi lượt, 6 tài khoản, 5 kích thước, 8 ngày trọng điểm. Không lệch 7 chỉ tiêu, đúng quyền, không có HTTP 500 hay lỗi JS ngoài dự kiến. |
| `tests/measure_reports.py` và `MEASURE_REPORT=1` với Playwright | PASS. Mở báo cáo p90 SQL 20,6 ms, API 279 ms, giao diện 1.091 ms. Đổi ngày p90 giao diện 1.199 ms. [Chi tiết đo](../reports-ceo.md#thời-gian-đo-ngày-14122026). |
| Compose production `config -q`, Gitleaks lịch sử và `git diff --check` | PASS. Chưa triển khai lên máy chủ. |

Bằng chứng cục bộ trong `data/m4/resume/`, ảnh trong `data/m4/screens/`. M5 còn trang Hàng hóa, xử lý 27 mã chờ phân loại, nhập kế hoạch và quản trị cấu hình. Dừng ở M4 chờ chủ repo quyết định merge.

## M4.1 · Hoàn thiện sau nghiệm thu Dashboard và báo cáo CEO

[PR #6](https://github.com/tienpp1/thientien-platform/pull/6) đã merge vào main tại `d23b6d7`. Nhánh `fix/m4-dashboard-refinement` có [PR #7](https://github.com/tienpp1/thientien-platform/pull/7) vào `main`, commit triển khai `382a3db`. Xem [kiểm tra trên commit cuối](https://github.com/tienpp1/thientien-platform/pull/7/checks). Không đổi pipeline, quy tắc phân loại, ngưỡng màu, dữ liệu mẫu hoặc schema PostgreSQL. Không có migration mới.

- Đã bổ sung API phân bổ kế hoạch và chênh lệch đến Ngày dữ liệu. Mở chi tiết cảnh báo để xem từng chi nhánh, chiều nghiệp vụ và chênh lệch có dấu. Phần chi nhánh có cùng bộ lọc quyền như báo cáo.
- Bản gốc có hai dòng “Hàng mới” vì dòng loại hàng có một dòng con cùng giá trị. Đã phân biệt nhãn năm và trường hợp không tách người thu mua ở cả màn hình, bản in và tệp xuất. Giữ nguyên nhãn gốc để đối chiếu.
- Bằng chứng riêng trong `data/m4/refinement/`. Lần tạo dữ liệu từ DB trống bị ngắt sau 20/10. Chạy lại cùng lệnh trên cùng DB để tiếp tục. Chỉ đếm ngày đã phát hành, không suy từ ID tuần tự.
- SQL độc lập dựng mục tiêu từ dữ liệu V1. Đà Nẵng tháng 12 giao cho nhân viên bán cao hơn chi nhánh 247.434.984 đ và thu mua cũ cao hơn 302.259.726 đ. Cả 4 chi nhánh đều lệch ở hai tháng có kế hoạch. Giữ nguyên kế hoạch chi nhánh cho KPI. Xem [số liệu và hướng dẫn](../reports-ceo.md#đối-chiếu-phân-bổ-theo-10).
- Hai lần tạo và chạy lại có cùng thống kê SHA-256 `d570bad984ab3bcf0a52f21ab3cd30c9bb28bb4efbadd3b64b10fe03cd8bffe5` như M4. Có 71 bản phát hành, bản ngày 10/12 mang ID 72 vì sequence có một khoảng trống. Đối chiếu `verify_demo_reports.py` đủ 71 ngày và 1.349 kết quả BLOCK, 25.000 sản phẩm và 688.144 dòng V1.
- Database riêng `thientien_e2e` có 1 ngày với nhóm đã xác nhận giả lập. Bản #2 tăng 1 đ bị chặn bởi C001, C010–C012, C015–C017, C022. Bản #1 vẫn xem và xuất được, đối chiếu đúng tổng 33.114.461.760 đ và riêng Đà Nẵng 14.456.689.470 đ. Bộ chuẩn vẫn có 27 mã chờ, không dùng G4 thay thế.
- Chạy tuần tự sau khi một số lượt chạy đồng thời nhận SIGTERM. `make test` đạt 470 pytest và 9 Vitest. Kiểm tra riêng 329 ca golden và 5 ca kiểm tra trình chạy đều qua, không cộng lặp vào tổng. Alembic `check` và `-x test check` không phát hiện khác biệt. Có cảnh báo Starlette về HTTPX từ M4.
- `pnpm build` và `make e2e` trên bản production qua 7/7 kịch bản, gồm 6 vai trò. Đã kiểm tra phân bổ của API với giao diện 71 ngày, các tệp mẫu tháng 10, 11, 12 và riêng Đà Nẵng. Sửa hiện tượng bảng dừng giữa cột che chữ số đầu khi cuộn ngang. Ảnh cũ không thay đổi.
- `make lint` đạt Ruff, mypy 118 tệp, ESLint, Prettier, TypeScript. `make api-client` sinh lại cùng SHA-256 của schema. Compose production, Gitleaks và `git diff --check` đạt. Chạy riêng thêm 2/2 kịch bản Playwright tồn theo nhóm cho CEO và quản lý Đà Nẵng.
- Đã đọc lại PDF 24 trang, Excel 9 trang tính, bản in 22 trang. 7 chỉ tiêu khớp. P90 của 30 lượt mở Dashboard là 1.440 ms, đổi ngày 1.395 ms. Xem [phân tích trước và sau](../reports-ceo.md#m41--hiệu-năng-ngày-15122026). Có 23 ảnh trong `data/m4/refinement/screens/`.
- ⚠️ TODO(verify) §25.5, §25.6, §25.10 giữ theo M4. Lưới kế hoạch và xác nhận phân loại thuộc M5, chưa triển khai.

## M4.2 · Hoàn thiện Dashboard và báo cáo CEO trước M5

[PR #7](https://github.com/tienpp1/thientien-platform/pull/7) đã merge vào main tại `2ba6440`, cây mã trùng `e97a9be`. Mốc bổ sung M4.2 dùng nhánh `fix/m4-2-ceo-dashboard-polish`. Xem [PR của nhánh](https://github.com/tienpp1/thientien-platform/pulls?q=head%3Afix%2Fm4-2-ceo-dashboard-polish) và [ma trận nghiệm thu, số liệu, ảnh và giới hạn](../m4-2-nghiem-thu.md).

- Làm rõ kế hoạch trống, bằng 0 và kế hoạch từng phần. Giữ màu của cả hai tỷ lệ theo §8.4, nhấn tiến độ ngày. Điều hướng bám theo nội dung, hỗ trợ vuốt và bàn phím. Bảng nhóm giải thích nguyên nhân chặn trong phạm vi quyền. Thống nhất thuật ngữ, chú thích tồn âm và nhãn năm, phân cấp dòng tổng và chi tiết.
- Không sửa dữ liệu giả lập, Rule Engine, V1, cổng kiểm tra, bản đã phát hành, quyền, công thức hay schema. Đối chiếu 71 ngày × 5 phạm vi với M4.1, API và trình duyệt, đủ 57.283 dòng và 544.672 ô. Kiểm tra riêng W001 trên bộ chuẩn và 4 nhóm trên DB cách ly, bản nháp lệch 1 đ không thay thế bản hợp lệ.
- Cục bộ đạt `make lint test` với 479 pytest, 19 Vitest, hợp đồng API, Alembic, Compose, Gitleaks và bản dựng production. Playwright qua 10 kịch bản chuẩn và 2 phân nhóm. Có 44 ảnh mới trong `data/m4/refinement-v2/screens/`, giữ SHA-256 của 37 ảnh trước. P90 mở Dashboard 896 ms, đổi ngày 641 ms trên WSL2.
- Các phần liên quan trong AGENTS.md là §0, §6–8, §10, §13–14, §18, §23 và §25. Giữ mặc định chờ xác nhận của anh Huỳnh.

## M5 · Hàng hóa, kế hoạch, phân loại và cài đặt

[PR #8](https://github.com/tienpp1/thientien-platform/pull/8) của M4.2 đã merge ngày 15/12/2026 tại `7a0252d`. Cây mã trùng `59cb26b`. Tạo nhánh `feat/m5-business-modules` từ main sau fast-forward. [Tra cứu PR M5](https://github.com/tienpp1/thientien-platform/pulls?q=head%3Afeat%2Fm5-business-modules).

- M5 thêm Hàng hóa, Chất lượng dữ liệu, Kế hoạch tháng, Phân loại sản phẩm và Cài đặt nghiệp vụ. Xem [cách dùng, quyền, API và migration 0006](../m5-nghiep-vu.md).
- Bộ demo chưa chỉnh sửa khớp 355 báo cáo M4.2, 688.144 dòng V1 và 27 mã chờ. Mọi thử nghiệm ghi dùng DB riêng. Xem [kịch bản, kết quả, ảnh và giới hạn](../m5-nghiem-thu.md).
- Cục bộ đạt 493 pytest, 31 Vitest, 10 Playwright chuẩn, 2 phân nhóm và 12 ca M5 theo từng nhóm. Đã xem 42 ảnh M5. P90 mở Hàng hóa 914 ms, lọc chi nhánh 517 ms, tìm kiếm 550 ms và lọc còn tồn 583 ms. P90 mở Dashboard 1.103 ms, đổi ngày 1.224 ms.
- Phạm vi AGENTS.md gồm §0, §3–10, §13–15, §18–19 và §22–25. Giữ các mặc định chờ xác nhận. M6–M8 chưa triển khai.

## M5.1 · Kiểm toán và hoàn thiện M5 trước nghiệm thu

Ngày 16/12/2026, tiếp tục nhánh `feat/m5-business-modules` trên [PR #9](https://github.com/tienpp1/thientien-platform/pull/9). Mốc đầu M5 là `1d98f5c`. Chưa merge, chưa triển khai M6.

- Tách người có căn cứ nhận chỉ tiêu mới khỏi nhãn đã có tiền. Giữ tám chênh lệch gốc. Bổ sung kiểm soát tiền trên Excel, xem trước sao chép và phân biệt trống với 0.
- Dùng Rule Engine tính ảnh hưởng trước khi xác nhận, đối chiếu lại khi ghi, giữ lịch sử, biên nhận và quyền theo phiên. Giải thích BLOCK, giá vốn, nguồn tồn và ngày chưa phát hành.
- Thay điều hướng chính ở màn hình hẹp, thu gọn bộ lọc và nhập kỳ theo định dạng Việt Nam. Tách bằng chứng mới tại `data/m5-1/`. Xem [kết quả, giới hạn và ma trận M5.1](../m5-1-nghiem-thu.md).

- Đã kiểm tra lại 355 báo cáo, 57.283 dòng và 544.672 ô. Bản sao thử riêng có hai phiên bản kế hoạch 10 và 11 tỷ. W001 từ 27 về 0, bản lệch một đồng bị chặn. Demo chuẩn còn 27 mã chờ.
- Kết quả cục bộ gồm 495 pytest, 41 Vitest, 13 ca Playwright chuẩn và 2 ca phân nhóm. Kiểm tra bổ sung đăng xuất ba tab, thu hồi quyền, nhiều phiên ghi, tương tác 14 cỡ và đối chiếu tệp. P90 mở Dashboard 705 ms, đổi ngày 627 ms, tìm kiếm 550 ms và lọc chi nhánh 450 ms. Xem ma trận để phân biệt các lượt chạy tiếp nối, giới hạn và kiểm tra chưa thực hiện.

## M6 · Trợ lý AI quản trị

PR [#9](https://github.com/tienpp1/thientien-platform/pull/9) đã merge ngày 16/12/2026 vào `main` ở `73669da`. M6 dùng nhánh `feat/m6-ai-assistant`.

- Tái sử dụng V1, Báo cáo CEO, Hàng hóa, Kế hoạch và phân quyền. Trợ lý chỉ đọc dữ liệu hoặc gợi ý. Bổ sung trạng thái hội thoại và truy vết bằng migration `0007_assistant`.
- Chạy được trên demo với chế độ cơ bản. Đường gọi Responses kiểm thử qua HTTP giả. Kết nối có phí, nghiệm thu của doanh nghiệp và chính sách cho phép dữ liệu thật có điều kiện riêng.
- Đánh giá lại 125/125 ca gồm 100 ca phát triển và 25 ca để riêng sau khi sửa tra mã. Bổ sung [5 hội thoại và 34 ví dụ](../m6-nghiep-vu.md). OpenAI thật và dữ liệu thật chưa được kiểm thử.
- Kiểm tra cục bộ trên mã `f6d943d` có 603 pytest, 41 Vitest, 24 Playwright chuẩn, 25 ảnh trợ lý. P90 mở Dashboard 726 ms, đổi ngày 630 ms, lọc chi nhánh Hàng hóa 1.266 ms. Thời gian tính lại M5 khi có tải cần đo thêm tại M8.
- [Rà soát PR #10](https://github.com/tienpp1/thientien-platform/pull/10) ngày 17/12/2026. Sửa phủ định giao dịch, kỳ rút gọn, riêng ngày và tiến độ. Thêm đối chiếu độc lập từng lượt và lựa chọn công cụ qua tín hiệu đã lọc. Đạt 125/125 tình huống, 146 lượt, 647 pytest, 41 Vitest và 28 ca trình duyệt qua các lượt chạy được ghi riêng. Xem [kết quả trước và sau](../m6-nghiem-thu.md) cùng [các câu tự thử](../m6-nghiep-vu.md).
- Chốt kiểm tra kỳ ngày M6 trên PR #10 sau `62a4a50`. Sửa nhầm “tôi” với “tới”, cách giữ ngày và chỉ tiêu, thứ tự xếp hạng, tỷ trọng và từ chối so sánh ngoài quyền. Đã đối chiếu 125 tình huống với 146 lượt trên cả chín công cụ, 760 pytest, 41 Vitest, 31 ca Chromium theo nhóm và 7 ca SDK mô phỏng. Hai truy vấn danh mục từng quá hạn đã qua kiểm tra hai phiên. Chưa xác định chắc chắn nguyên nhân quá hạn cũ. Xem [số liệu, giới hạn và bằng chứng](../m6-nghiem-thu.md). Chờ Tiến quyết định merge.
- Tiếp quản sau `5ef1498` ngày 17/12/2026 trên `feat/m6-ai-assistant`, cùng [PR #10](https://github.com/tienpp1/thientien-platform/pull/10). Đã tái hiện nhầm “công ty” với “cộng”, chọn sai số chính dù đúng bảng, xếp hạng toàn công ty trên một chi nhánh và mất ngữ cảnh sau từ chối. Dùng một chỉ tiêu cho kết luận, so sánh, xếp hạng và tỷ trọng. Tách kế hoạch tháng, mức cần đạt, tiến độ và phần còn thiếu. Không đổi V1, quyền gốc, công thức, kiến trúc hay migration.
- Giữ nguyên đề 125 tình huống, 146 lượt, đủ 9 công cụ, không có lượt sai. Bộ độc lập đạt 96/96 sau khi sửa thêm cụm “tổng cộng tiền đơn chờ”. Đã kiểm bộ chấm bằng câu trả lời cố ý sai. `make test` đạt 874 pytest gồm 329 golden và 96 ca độc lập, 41 Vitest. Đối chiếu OpenAPI khớp TypeScript. PostgreSQL giới hạn 7 giây hủy truy vấn cố ý chậm, rollback, trả 503 không kèm dữ liệu và lượt kế tiếp trả 200.
- Đối chiếu API và SQL độc lập đạt 28 lượt cơ bản, 28 lượt SDK mô phỏng và 14 phép đối chiếu nghiệp vụ. Kiểm thêm 29 lượt mỗi chế độ về số chính và quyền. `make e2e` chạy bù toàn bộ đạt 33/33, Chromium qua SDK mô phỏng đạt 9/9. Kiểm tra mã, build, Alembic, Compose và Gitleaks đạt cục bộ. Bằng chứng theo `data/m6/review10/RESUME.md`. Đối chiếu CI với đúng SHA tại [PR #10](https://github.com/tienpp1/thientien-platform/pull/10/checks) trước khi quyết định merge.
- CI trên `fe07868` phát hiện lượt đăng nhập thứ 31 trong một phút bị chặn với HTTP 429. Đã điều tiết Playwright theo giới hạn hiện có, kiểm thêm mã phản hồi đăng nhập, giữ nguyên cơ chế bảo mật. Kiểm tra lại đạt 42 Vitest và 8 ca trình duyệt mục tiêu. Theo dõi bộ đầy đủ trên commit tiếp theo của PR #10.
- Xem [thử ba hội thoại và bàn giao](../m6-tro-ly.md), [ma trận kiểm tra M6](../m6-nghiem-thu.md). Chưa triển khai hoặc thực hiện M7.

## M7 · Mở chuỗi và kho tài liệu nội bộ

- [PR #10 của M6](https://github.com/tienpp1/thientien-platform/pull/10) đã merge. Nền M7 là `1a4ab63`, nhánh `feat/m7-mo-chuoi`. [PR và trạng thái kiểm tra theo nhánh](https://github.com/tienpp1/thientien-platform/pulls?q=is%3Apr+head%3Afeat%2Fm7-mo-chuoi).
- Thêm thư viện, tìm kiếm, phát hành, xác nhận đọc, thống kê theo người, bản và chi nhánh. Dùng quyền và phiên hiện có. Xem [ADR-020](../adr/ADR-020.md) và [hướng dẫn](../m7-mo-chuoi.md).
- Migration 0008 và kho tệp riêng. Bản sao từ 0007 giữ nguyên kết quả Quản trị 71 ngày. Hai lần nạp kho cho 20 tài liệu, 21 phiên bản, 47 lượt giao và 2 xác nhận. Kiểm phục hồi từng bảng và SHA-256 của tệp. Xem [biên bản A–H và lệnh hồi quy](../m7-nghiem-thu.md).
- ⚠️ TODO(verify) Anh Huỳnh xác nhận cây danh mục, cách giao và thu quyền, cách xếp nhân sự đa nhánh, hạn đọc, quyền xem lịch sử và thời gian lưu khi chuyển sang tài liệu thật. Giữ các mặc định demo ở ADR-020.
- Kiểm tra cục bộ thoát 0 gồm 884 Pytest (329 golden M2, 96 hồi quy M6), 42 Vitest, 35 Playwright, bộ AI gốc 125/125 qua HTTP mô phỏng, đối chiếu xuất báo cáo, build, Alembic, schema, Compose, Gitleaks và thử volume. Bản phục hồi sau thử ghi khớp 29 tệp. Tra cứu CI cuối trong PR.
- Dừng ở PR để Tiến nghiệm thu. Không tự chuyển mốc. Khi tiếp quản lại, kiểm tra trạng thái GitHub, nhật ký trong `data/m7/RESUME.md` và đúng mã nguồn của từng lượt chạy.

### Quy trình sau khi khôi phục phiên

- Luôn kiểm tra PR mốc trước đã merge trên GitHub. Không tự merge, không force push, không triển khai VPS. Tiến đã yêu cầu bắt đầu M8 sau khi merge M7 với tên nhánh thực tế bên dưới.
- Dùng WSL trong repo này, đặt `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` trước mọi lệnh pnpm. Chỉ dùng dữ liệu giả, không gọi KiotViet hoặc OpenAI. Kiểm thử dùng loopback hoặc mock.
- Mỗi mốc chạy `make lint test`, build frontend, xác thực Compose production và Gitleaks. Từ M3 chạy `make demo-seed` trên DB trống cách ly, kiểm mọi ngày và toàn bộ BLOCK. Từ M4 chạy `make e2e` với sáu tài khoản qua từng menu và nghiệp vụ trong quyền, kiểm tra lỗi JS, HTTP 500 và rò rỉ. Bổ sung CI tương ứng.
- Cập nhật tiến độ và changelog trong từng PR. Dùng Conventional Commits, đẩy nhánh, `gh pr create` chính thức bằng tiếng Việt, `gh pr checks --watch`, sửa lỗi và kiểm tra lại đúng commit cuối. Dừng chờ merge trước khi làm mốc tiếp.
- M8 phải ghi PASS, FAIL hoặc BLOCKED cho từng mục dưới đây, kèm kịch bản, kỳ vọng, kết quả thực, bằng chứng và lý do chưa đạt. Chỉ tổng kết hoàn thành sau khi đủ 11 PASS và CI cuối xanh.

## M8 · Ứng viên demo

[PR #11](https://github.com/tienpp1/thientien-platform/pull/11) đã merge vào main tại `bed5397`. Nhánh `feat/m8-demo-release`. Xem [biên bản A–I](../m8-nghiem-thu.md), [ADR-021](../adr/ADR-021.md) và [PR cùng CI cuối](https://github.com/tienpp1/thientien-platform/pulls?q=is%3Apr+head%3Afeat%2Fm8-demo-release). Chưa có hạ tầng Internet để giao khách.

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

### Kết quả tại thời điểm chuẩn bị bản dựng

Kịch bản và kỳ vọng nằm ở 11 dòng trên. Kết quả cập nhật **sau commit** nằm trong mô tả PR và biên bản ngoài Git cùng nhật ký ở `data/m8/RESUME.md`. Không đánh dấu nghiệm thu của Tiến thay cho kết quả kỹ thuật.

| Mục | Trạng thái trước dựng | Thực tế và bằng chứng |
| --- | --- | --- |
| 1 | BLOCKED | Sáu tài khoản đã chạy ở HTTPS thử. Chờ job demo thử checkout sạch cổng 3000. |
| 2 | BLOCKED | Đã so SQL và kiểm báo cáo trong suite.xml. Chờ đọc lại bản in, PDF và Excel ứng viên. |
| 3 | PASS | test_one_dong_preserves_views_and_exports kiểm sai một đồng, giữ bản đã phát hành và tệp. Kiểm tra thêm trên trình duyệt bằng block_demo_report.py. |
| 4 | BLOCKED | test_catalog_sql_totals và test_scopes đạt. Chờ giao diện và xuất trên bản cuối. |
| 5 | PASS | test_learn_revise_disable_rollback và test_cross_batch_catalog_and_kiot_boundary trong suite.xml. |
| 6 | BLOCKED | test_plan_versions_and_import và test_invalid_plans_atomic đạt. Chờ bộ lưới business.e2e.ts. |
| 7 | BLOCKED | Đã qua Pytest, lượt chấm độc lập đầu tiên lỗi đăng nhập bản sao, cần chạy lại đủ bộ. |
| 8 | BLOCKED | 10 bài test_documents đạt. Cần thử thêm bản mới qua proxy và tải sau phục hồi. |
| 9 | PASS | Kiểm thử tích hợp đăng nhập, quyền, phiên, tệp và nhật ký trong suite.xml. |
| 10 | BLOCKED | Đo riêng qua Caddy trên bản dựng tối ưu sau khi chốt SHA. |
| 11 | BLOCKED | Có gói thử, kho cục bộ đã sao lưu và kiểm tra script. Chờ phục hồi và thử mô phỏng trên bản sao ứng viên. |

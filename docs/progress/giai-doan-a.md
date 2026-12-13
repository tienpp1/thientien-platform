# Giai đoạn A — Bản demo dữ liệu ảo

Cập nhật ngày 13/12/2026 trong repo WSL `~/thientien-platform`. M0 và AGENTS.md 2.1 đã có trên `main` tại `b8df1cd`. Mỗi mốc dùng một nhánh và một PR riêng.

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

Nhánh `feat/m2-rule-engine` từ `main` tại `d9a7541`. [PR #4](https://github.com/tienpp1/thientien-platform/pull/4) vào `main`, chờ chủ repo merge.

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
- M3 còn đối chiếu nguồn với V1, ánh xạ ảnh và đối tác nội bộ, ghi kết quả, chặn phát hành và giữ bản hợp lệ trước. M4 kiểm tra V1 với báo cáo CEO, giao diện, PDF và Excel. Giai đoạn B kiểm thử đọc workbook thật và quy tắc header, file tạm và file hỏng.
- Chưa có pipeline, V1, giao diện quản lý quy tắc hay báo cáo. Chưa xác nhận checklist cuối giai đoạn. Không có thay đổi giao diện tại M2.
- Khi nhận “tiếp tục”, đọc lại AGENTS.md và tài liệu này, kiểm tra Git, PR, CI. Đang dừng tại M2 theo yêu cầu của chủ repo. Chỉ khi được yêu cầu chuyển sang M3 và PR M2 đã merge, kiểm tra cây làm việc sạch, chạy `git checkout main`, `git pull --ff-only` rồi tạo `feat/m3-demo-data`. M3 dùng §5.2, §7, §14, §15, §18 để triển khai SourceBundle, dữ liệu ảo 01/10–10/12/2026, V1, kiểm tra lệch 1 đồng và bảo toàn báo cáo đã phát hành. Mỗi mốc một PR chính thức và chờ chủ repo merge.

### Quy trình sau khi khôi phục phiên

- Luôn kiểm tra PR mốc trước đã merge trên GitHub. Không tự merge, không force push, không triển khai VPS. Tiếp tục tuần tự M3 `feat/m3-demo-data`, M4 `feat/m4-ceo-report`, M5 `feat/m5-business-modules`, M6 `feat/m6-ai-assistant`, M7 `feat/m7-knowledge-base`, M8 `feat/m8-deploy-demo`.
- Dùng WSL trong repo này, đặt `export COREPACK_ENABLE_DOWNLOAD_PROMPT=0` trước mọi lệnh pnpm. Chỉ dùng dữ liệu giả, không gọi KiotViet hoặc OpenAI. Kiểm thử dùng loopback hoặc mock.
- Mỗi mốc chạy `make lint test`, build frontend, xác thực Compose production và Gitleaks. Từ M3 chạy `make demo-seed` trên DB trống cách ly, kiểm mọi ngày và toàn bộ BLOCK. Từ M4 chạy `make e2e` với sáu tài khoản qua từng menu và nghiệp vụ trong quyền, kiểm tra lỗi JS, HTTP 500 và rò rỉ. Bổ sung CI tương ứng.
- Cập nhật tiến độ và changelog trong từng PR. Dùng Conventional Commits, đẩy nhánh, `gh pr create` chính thức bằng tiếng Việt, `gh pr checks --watch`, sửa lỗi và kiểm tra lại đúng commit cuối. Dừng chờ merge trước khi làm mốc tiếp.
- M8 phải ghi PASS, FAIL hoặc BLOCKED cho từng mục dưới đây, kèm kịch bản, kỳ vọng, kết quả thực, bằng chứng và lý do chưa đạt. Chỉ tổng kết hoàn thành sau khi đủ 11 PASS và CI cuối xanh.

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

# Đối chiếu bản thử CEO sau M8

Ngày 21/12/2026 · Nhánh `feat/ceo-overview-planning` tách từ `origin/main` tại `85e574a4ee66`. Phạm vi gồm 10 phần yêu cầu CEO và tài liệu khách **v0.21.119** gồm 5 mục, 6 bảng. Số hiệu tài liệu không thay phiên bản của ứng dụng.

## Mốc đối chiếu

- M1 xác thực, phân quyền và nhật ký. M2 quy tắc. M3 dữ liệu mẫu, SourceBundle và V1. M4, M5 báo cáo, xuất tệp, kế hoạch tháng, phân loại, hàng hóa. M6 trợ lý, M7 tài liệu, M8 gói demo và công cụ vận hành. Kế thừa cả các đợt sửa xen kẽ.
- Đã kiểm tra GitHub [#10](https://github.com/tienpp1/thientien-platform/pull/10) tại 1a4ab63, [#11](https://github.com/tienpp1/thientien-platform/pull/11) tại bed5397 và [#12](https://github.com/tienpp1/thientien-platform/pull/12) tại 85e574a. [CI M8](https://github.com/tienpp1/thientien-platform/actions/runs/50505963852) thành công cho bản nền. Nhánh mới chỉ chạy ở máy thử.
- Cây gốc M8 b88dfc6 có nội dung commit trùng cây main và thay đổi riêng của Tiến trong `docs/runbook.md`. Giữ tại chỗ và sao lưu. Máy BKNS đang phục vụ gói 0.8.0-rc.4-85e574a4ee66 theo thông tin của Tiến. Phiên này không truy cập máy đó. Không chạm lịch worker, DNS, cấu hình mạng hay bản sao lưu của khách.
- Bằng chứng lưu riêng tại `~/thientien-platform/data/ceo/`. Trong bảng, tên log nằm dưới `logs/`, ảnh dưới `screens/`. Các đường dẫn `data/m8` trong kết quả Playwright thuộc **cây thử** `worktree/`. Không đưa tệp khách hoặc dữ liệu thử vào Git.

## Số liệu kiểm tra độc lập

| Ngày cuối có bản phát hành | ID trong bộ thử | Bán hoàn thành | Đơn còn chờ tại mốc | Thu mua thuần | Vốn tồn |
|---|---:|---:|---:|---:|---:|
| 31/10/2026 | 31 | 33.046.082.390 | 1.923.436.670 | 18.012.194.390 | 34.045.072.640 |
| 30/11/2026 | 61 | 32.200.570.800 | 1.738.699.880 | 17.936.814.080 | 33.097.141.750 |
| 10/12/2026 | 71 | 10.887.256.770 | 568.655.900 | 6.376.839.120 | 33.114.461.760 |

SQL chỉ đọc trong `sql-check.sql`, kết quả `independent`. Tổng bán ba kỳ **76.133.909.960 đ**, mua **42.325.847.590 đ**. Chỉ lấy 568.655.900 đ còn chờ và 33.114.461.760 đ tồn tại 10/12. Không kết luận các đơn cũ vẫn còn chờ. Thiếu tháng 1–9, không ngoại suy. Kế hoạch của tháng 10 trong mẫu chưa đủ để suy tiến độ ba tháng. Ngày 10/12 riêng lẻ phải được tách khỏi doanh thu lũy kế.

Tồn ngày 10/12 theo thứ tự Đà Nẵng, Hà Nội, Quy Nhơn, Hồ Chí Minh lần lượt là 14.456.689.470, 12.086.608.510, 3.994.716.950, 2.576.446.830 đ. Cộng đúng 33.114.461.760 đ. Giá bán tham chiếu của 4.499 dòng tồn là 57.780.591.000 đ. Mẫu ngày này có đủ giá nên kiểm tra giá khuyết bằng ca riêng. Doanh thu bán tồn theo phiên bản 2025 là 2.187.429.530 đ, khác giá bán tham chiếu của hàng còn trong kho và tồn trên 180 ngày.

## Ma trận đối chiếu

Tên tệp backend viết gọn theo `app/modules/quan_tri`, tên trang theo `src/app/(app)`. Xem [ADR-022](adr/ADR-022.md) cho giới hạn và căn cứ.

| Mã và yêu cầu | Nền cũ, khác biệt | Cách xử lý và vị trí | Cách kiểm tra và bằng chứng | Phạm vi kết luận |
|---|---|---|---|---|
| 01 · Nền M8, Word §1 | Thư mục và cấu hình sản phẩm tham khảo khác ứng dụng | Dùng FastAPI, Next, PostgreSQL và M7. Tách Compose, DB, worktree | `backup/sha256`, nhật ký, migration 0009 | Đã đối chiếu nền. Không nhận thư mục ứng dụng cũ |
| 02 · Menu §3 | CEO mở báo cáo và dùng menu chung | `destinations.ts`, `session.tsx`, đăng nhập, tổng quan và AI. Chỉ ẩn lối tắt hàng hóa và chất lượng cho CEO | `platform.e2e.ts`, `documents.e2e.ts`, `uat2/menu-360.png`. Kiểm đếm 5 nhóm, 8 đích, quyền trực tiếp và điều hướng riêng sáu vai trò | Bổ sung, giữ quyền M8 |
| 03 · Năm, tháng §4 | M8 có số lũy kế từng ngày và tồn thời điểm | `executive/overview.py`, `tong-quan/summary.tsx` lấy lần chốt từng tháng, so kế hoạch riêng và dẫn sang báo cáo | `independent`, `uat2`, chọn T12, Đà Nẵng, quay lại và tải lại. `test_closing_once_and_precision` có 29/02 và hai bản một ngày | Bổ sung, mẫu có 3 kỳ |
| 04 · Trợ lý §4 | M6 có chín công cụ và câu nối tiếp | `ai/language.py`, `answer.py`, `contracts.py`. Công cụ CEO và kế hoạch đọc tổng quan theo quyền | `test_ai_language.py`, `uat2`, nhóm assistant trong `e2e2` | Mô phỏng nội bộ |
| 05 · Mở chuỗi §4 | M7 có tài liệu và xác nhận theo phiên bản | `mo_chuoi/roadmap.py`, `mo-chuoi/lo-trinh`. Dùng lịch sử thay đổi M5 và truy vấn người đọc M7 | `uat2` ghi tiến độ rồi tải lại, 4 liên kết tài liệu theo quyền, CEO không có quyền sửa. `e2e2` đọc lại và chuyển tài khoản | Bước, hạn và người phụ trách là ví dụ |
| 06 · Ô gốc và chế độ, Word §§2.1–2.4 | M5 chỉ lưu theo tháng | `executive/annual.py`, `ke-hoach-nam`. Hai cách nhập, 192 ô, tách cũ/mới, chỉ tiêu công ty, trọng số, LNG và bình quân | `test_annual_distribution`, `test_revisions_and_month_link`. Đổi cách nhập, đọc lại 192 ô, Excel và số lẻ | Bổ sung. Bản thử 2027 chỉ để lập dự toán |
| 07 · Điều chỉnh, Word §2.5 | Chưa có khóa và phân bổ năm | `annual.py`, `router.py`. Áp dụng trên bản sao theo thứ tự, kiểm lại mọi điều chỉnh và phần giữ nguyên | Kiểm tra xung đột tổng, biên từng nhóm, ngày Việt Nam và tháng bị khóa trong `test_executive.py` | Bổ sung, tổng phải khớp đến đồng |
| 08 · Phiên bản, Word §2.6 | Thiếu lưu từng lần sửa của kế hoạch năm | `plan_edition`, `business/changes.py`. Lưu số bản, lần sửa, khóa đồng bộ, tác giả, cơ cấu và trước khi chuyển chế độ | Hai lần lưu cùng cha trả 409 ở lần sau, cùng yêu cầu nhận lại ID, bản đang dùng không cho lưu trữ. `test_revisions_and_month_link` | Kiểm tra xung đột revision và phát lại |
| 09 · Tệp kế hoạch, Word §2.7 | M5 có mẫu Excel tháng | `executive/exports.py`. PDF A4 hai trang, tỷ đồng 3 chữ số lẻ, Excel nguyên đồng. Tháng ngoài nguồn bỏ trống | `sample`, `exports/2026.*`, `exports/2027.*`, `screens/202?-p*.png` và đọc 192 ô qua openpyxl | Có bản xuất riêng, thiếu Google.pdf để so mẫu |
| 10 · Liên kết kỳ và người, Word §3.9 | Tháng M5 có bản đã lưu và cảnh báo phân bổ | `targets.py`, `targets.tsx`, `reports/snapshot.py`. Chọn đúng kỳ, phân biệt bản năm, lưới và KPI, lưu nguồn xác nhận riêng. Liên kết chỉ áp dụng cho bản phát hành sau | `test_matrix_handles_missing_and_duplicates`, `test_complete_v3_and_source_values`, lưới 768 px. Trùng tên, sai kỳ và 0 khác trống | Dán bảng dài hoặc ma trận. Dạng ngày chưa rõ bị từ chối |
| 11 · Dữ liệu và kiểm tra, Word §§3.1–3.3 | Đã có SourceBundle, Rule Engine, V1, SOURCE_GATE, CHECK GATE | Giữ 5 Kiot, 4 chi nhánh và khóa Kiot + mã. `reports/repository.py`, `executive/closing.py`. Xem dòng, quy tắc và chứng từ theo quyền | `baseline`, `independent`, golden và kiểm tra lệch 1 đ. 71 ngày, 69 bản chụp, thiếu 13/11 và 03/12. 25.000 sản phẩm nguồn, 25.001 mã trên lưới | Không có bảng mô tả để chứng nhận từng mã S001–S032 |
| 12 · Định giá, Word §3.4 | M8 có giá trị vốn | `closing.py` dùng giá theo mã và nguồn, tách thiếu giá, giá xung đột, kiểm tồn vốn, giá bán theo ba chiều | `test_sale_valuation_independent_catalogue_and_capital`, `test_complete_v3_and_source_values`, `independent` | Có kiểm tra âm, lượng 0, thiếu giá, thứ tự nguồn. Bảng nhóm bị chặn trên mẫu chuẩn |
| 13 · Mua, bán, điều chuyển, Word §§3.5–3.8 | M8 có thẻ, biểu đồ, bảng I–IV và kiểm thu mua nội bộ | Giữ n/N, E + F, 85% và 100%. Tách doanh thu bán tồn theo năm số 1900–2025, đối chiếu tuyến, không nhân thành tiền lần hai, giữ hàng trả âm | `word`, `independent`, `reportPM`, `exportsPM`. Kiểm 15/31 cho ra 16.983.870.968 đ. Điều chuyển đối chiếu nguồn V1 với bản đã lưu | Không tự liên kết giao dịch khác nguồn nếu thiếu khóa |
| 14 · Báo cáo và hồ sơ, Word §3.10 | Bản đã phát hành M8 và BLOCK | `report_confirmation`, `closing.py`, `bao-cao-ceo/closing.tsx`. Chặn khi thiếu căn cứ. Thu hẹp các dòng, cột và tổng trước khi dựng tệp | `block`, `prepareG2`, `bg2`, năm hồ sơ trong `test_executive_api.py` và kiểm tra tải qua trình duyệt | Mô phỏng hồ sơ, không tự cấp quyền theo tên |
| 15 · Ghi Google, Word §§2.6, 3.9 | Không nhận chứng thực hoặc sheet | `executive/sync.py` định nghĩa hợp đồng. Phải phát hiện khóa lặp, thay nguồn và đọc lại số | `test_sheet_contract_checks_amounts_and_revision`, đối chiếu ví dụ ở `word` | Đã thử nguồn giả. Tích hợp thật để sau demo |
| 16 · Tương thích và nghiệm thu, Word §§4–5 | Tham chiếu ứng dụng cũ có tệp và ngoại lệ riêng | Migration chỉ thêm bảng, không thay hệ số hoặc nguồn cũ. Giữ bộ kiểm thử M1–M8 | `migration`, `restored`, `after`, `exportsPM`, `e2e2`, hướng dẫn dùng thử | Chưa có bản đối chứng từ dữ liệu thật |

## Các điểm cần anh Huỳnh chốt trước khi áp dụng cho dữ liệu thật

1. Cung cấp định nghĩa S001–S032, bộ ngoại lệ theo chi nhánh và cách ưu tiên khi tên, mã và nhà cung cấp mâu thuẫn. Xem đối chiếu E026/E027 ở ADR-022.
2. Xác nhận cận năm nhập sau 2025, cách làm tròn giá suy ra, nguồn nhập nội bộ và tình huống đơn chờ chuyển thành hóa đơn khi không có khóa nối.
3. Cung cấp mẫu KPI dạng báo cáo ngày đã ẩn thông tin cá nhân, định danh nhân viên và phạm vi thu mua cũ tại HCM. Xác nhận cách xử lý người trùng tên hoặc đã chuyển chi nhánh.
4. Xác nhận ánh xạ người nhận từng hồ sơ PDF, mẫu trình bày và nguồn khóa khi tích hợp Google sau demo.
5. Chốt bộ bước, người chịu trách nhiệm, tài liệu và thời hạn mở chuỗi. Hiện dùng bốn bước minh họa.

Xem [kịch bản nghiệm thu trong 12 phút](ceo-dung-thu.md).

## Nhật ký kiểm tra trên máy thử

Môi trường Ubuntu WSL2, PostgreSQL 16 của riêng dự án Compose thử, FastAPI, Next.js production build, trình duyệt Chromium tự động. Mọi tài khoản và chứng từ đều giả lập. Tệp tham chiếu thật của khách nằm ngoài cây mã. Không sử dụng dịch vụ AI, KiotViet hoặc Google thật.

- Đối chiếu đề và Word qua SHA-256 ở `backup/sha256`. Ví dụ §2.6 cho ra bán 500.000.000.000 đ, mua 326.446.000.000 đ, LNG 173.554.000.000 đ và biên 34,71%. Ví dụ ngày 15/12 §3.6 cho ra mức cần đạt 16.983.870.968 đ. Với §3.10 chỉ kiểm được các phép cộng từ con số đã cho, chẳng hạn thu mua mới Đà Nẵng 2.623.950.209 đ. Không có dòng nguồn để chứng minh toàn bộ đầu ra. Xem `logs/word`. Không dùng các giá trị này làm đầu vào demo.
- Bản thử 2027 có tổng bán 384.000.000.007 đ. Khi chuyển từ Tổng đến chi tiết sang Chi tiết lên tổng rồi mở lại, hai lần lưu giữ nguyên từng ô. Bản 2026 chỉ có tháng 12. Không dùng số tháng 12 để chia doanh thu của cả ba tháng. Xem `logs/sample`, `src/lib/annual.test.ts` và trang năm sau khi chọn bản so sánh.
- Migration và phục hồi riêng từ 0008, qua 0009, quay về 0008 rồi nâng lại trước khi nạp bản năm. `logs/migration`, `logs/drift5` không báo thay đổi cần sinh thêm. `make api-client` khớp từng byte với TypeScript trước khi sinh lại. `make lint` đạt, Ruff kiểm định dạng 187 tệp, mypy 183 tệp. ESLint còn cảnh báo React Compiler bỏ qua tối ưu tại TanStack Table. Vitest 43/43. Xem `logs/quality-logs`, `lint5`, `api5`, `vitest5`, `build5`.
- Lần `make lint test` đầu có lỗi phân loại ý định qua SDK mô phỏng. Đo riêng rồi kiểm lại trọn bộ. Có hai lần tiến trình bị ngắt. Lượt `pytestPM` chạy cùng kiểm thử ghi, bị hết thời gian kết nối khi thiết lập một ca, 909 ca khác đạt. Không chứng minh được nguyên nhân duy nhất của việc chậm kết nối. Tách tải và chạy `make test-backend` đến mã thoát 0 trong 456,53 giây, **910/910** gồm golden, phân quyền và tám ca tích hợp CEO. Giữ nguyên timeout và cảnh báo Starlette TestClient. Xem `logs/all1`, `sdkPM`, `pytestPM`, `pytestSolo`.
- M5 có 10/10 ca trước BLOCK và 7/7 sau BLOCK. `logs/beforePM`, `blockM5`, `afterPM`, `verifyBusiness` xác nhận doanh thu Đà Nẵng 10/10 giữ 5.069.586.780 đ khi kế hoạch đổi từ 10 lên 11 tỷ, tiến độ từ 157,16% về 142,87%. Bản #8 bị chặn, bản #7 tiếp tục dùng. Đây là ID trên DB M5 cách ly. Hai ca nhóm trên DB khác đạt. `logs/groupPM` và `verifyGroup` khớp 45 dòng toàn công ty và 11 dòng Đà Nẵng. Giữ 27 mã chưa phân loại ở bản thử chính.
- `logs/e2e2` chứa 35 ca Chromium đầu trước khi ngắt ở ca cuối. Chạy riêng ca báo cáo đạt, `logs/reportPM`, `exportsPM` kiểm 24 trang PDF, 9 trang tính Excel, bản in ảo 22 trang công ty và 19 trang Đà Nẵng. Ca bổ sung `test-new5` từng thao tác trước khi chuyển trang vì số tháng cũng xuất hiện trên trang năm. Sau khi đợi đúng tiêu đề, `test-new5b` kiểm ngày chốt, chi nhánh, Back, tải lại, menu di động và quyền chỉ xem thành công.

### Đo trên Chromium 1440 × 900

Mỗi thao tác báo cáo chạy 30 lần trên DB 71 bản hợp lệ có tình huống giữ bản trước, không bỏ lần đầu. Thời gian tính bằng ms. Xem `logs/dashboardPM` và `worktree/data/m8/final/regression-m5/regression/benchmarks/`, gồm mẫu, chẩn đoán và kết quả xuất. Đếm 210 yêu cầu lấy báo cáo, không lỗi. Đo riêng 10 lượt mỗi định dạng tệp.

| Thao tác | P50 | P90 | P95 | Lớn nhất | P90 API báo cáo |
|---|---:|---:|---:|---:|---:|
| Mở báo cáo | 1.513 | 1.850 | 1.958 | 2.487 | 633 |
| Đổi ngày | 1.356 | 1.812 | 1.844 | 2.027 | 965 |
| Đà Nẵng | 596 | 747 | 913 | 937 | 348 |
| Hà Nội | 512 | 866 | 938 | 939 | 532 |
| Quy Nhơn | 428 | 620 | 637 | 691 | 356 |
| Hồ Chí Minh | 430 | 625 | 824 | 857 | 376 |
| Toàn công ty | 827 | 1.166 | 1.188 | 1.216 | 596 |
| PDF M8 | 1.712 | 1.972 | 2.071 | 2.071 | — |
| Excel M8 | 1.483 | 1.943 | 2.079 | 2.079 | — |

Chạy tiếp trên cùng bản dựng, tài khoản quản trị, không ghi kế hoạch. Mỗi dòng 30 lượt. Không có request lỗi hoặc hủy. Mốc P90 lọc Hàng hóa không quá 2.000 ms và mở báo cáo không quá 3.000 ms đạt trên máy thử. Có lượt riêng lẻ chậm hơn. Không dùng phép đo này để kết luận về VPS. Mẫu đầy đủ ở `worktree/data/m6/regression-m5/benchmarks/final-read.json`, log `productsPM`.

| Thao tác | P50 | P90 | P95 | Lớn nhất |
|---|---:|---:|---:|---:|
| Mở Hàng hóa | 1.428 | 1.905 | 1.987 | 3.504 |
| Lọc chi nhánh | 947 | 1.265 | 1.363 | 1.384 |
| Tìm kiếm | 968 | 1.317 | 1.386 | 1.386 |
| Còn tồn | 1.085 | 1.250 | 1.330 | 1.400 |
| Kế hoạch tháng | 543 | 1.062 | 1.124 | 4.655 |
| Lịch sử | 331 | 918 | 999 | 1.029 |
| Chất lượng dữ liệu | 1.413 | 1.913 | 1.949 | 1.980 |

## Chạy lại trên máy đã chuẩn bị

Các bước dưới đây dùng thư mục cục bộ ngoài Git, chỉ dành cho máy đang nghiệm thu. Bản dựng mới ở `~/thientien-platform/data/ceo/worktree`. Không chạy seed. Nếu đã có dịch vụ ở các cổng này, kiểm tra trước khi khởi động. Các lệnh chỉ áp dụng khi dịch vụ tương ứng chưa chạy.

1. Trong WSL kiểm tra `docker ps -a --filter name=ttceo-local-postgres-1`. Khi DB đang dừng, chạy `docker start ttceo-local-postgres-1`. Dùng DB `ceo_ui` ở 127.0.0.1 cổng 54931 cho bản mẫu đã có kế hoạch. Bản nền 0008 lưu riêng, không trỏ ứng dụng mới vào đó.
2. Tại hai cửa sổ WSL riêng chạy lần lượt `bash ~/thientien-platform/data/ceo/start-local api` và `bash ~/thientien-platform/data/ceo/start-local web`. Hai lệnh dùng 127.0.0.1 cổng 8000 và 3000. Không chạy worker.
3. Mở [đăng nhập](http://localhost:3000/dang-nhap). Dùng `ceo.demo` và `admin.demo` trong hai phiên riêng. Mật khẩu thử được giữ ở biến `DEMO_PASSWORD` trong tệp cục bộ `~/thientien-platform/data/ceo/local` quyền 0600. Chỉ xem tại máy, không chép tệp cấu hình vào Git, log, ảnh hoặc nội dung gửi khách.
4. Để dừng hai dịch vụ, dùng Ctrl+C trong cửa sổ tương ứng. Giữ nguyên cơ sở dữ liệu và tệp. Cây M8 ban đầu, DB nền và bản sao lưu nằm riêng. Xem đường lui của [ADR-022](adr/ADR-022.md), không dùng downgrade trên bản có lịch sử cần giữ.

## Nghiệm thu trực tiếp bản dựng cuối

- `logs/e2e5` ghi nhận `make e2e` kết thúc mã 0, 37/37 ca trên Chromium, gồm 6 vai trò và điều hướng từ năm đến đúng tháng, chi nhánh và ngày chốt. `logs/verify-exports5` đọc lại tệp và bản in, `logs/all-dates5` kiểm độc lập 71/71 ngày, `logs/afterPMbaseline` khớp bản nền qua `cmp`. Dùng DB thử riêng cho từng nhóm. Không chạy seed trên máy đang phục vụ khách.
- `logs/uatFinalB` chạy giao diện thực với tài khoản CEO và admin. Kiểm tra 8 đích, Back, tải lại, quyền chỉ xem, tra mã DN_CU, PDF và Excel. Trang năm hiển thị 3/12 tháng. Trợ lý dùng dịch vụ nội bộ, trả 76.133.909.960 đ cho năm, 10.887.256.770 đ cho tháng 12. Đơn chờ riêng ngày 08/12 là 62.268.390 đ, hỏi tiếp “Còn ngày trước?” là 44.206.800 đ. Khớp SQL độc lập. Không có lỗi console hoặc tràn trang ở các khung hình đã ghi, các bảng rộng cuộn riêng.
- Lượt đầu kịch bản kiểm thử đợi nút mở PDF khi đi theo liên kết lộ trình. Tài liệu là DOCX, chức năng M7 chỉ cho tải. Sửa kịch bản chọn thao tác theo MIME, đi từ liên kết thực, kiểm chữ ký và độ dài tệp tải. Tiến độ 45% do tài khoản quản trị cập nhật vẫn còn khi tải lại. CEO chỉ được theo dõi. Việc tải tài liệu không tự hoàn thành bước.
- Tệp `exports/finalB-annual.xlsx` được đọc bằng openpyxl. Phép cộng đầu trong `profiles5` đếm cả 12 dòng toàn công ty, phát hiện qua số ô vượt 192. Sửa phép kiểm, giữ nguyên tệp. `logs/profiles5b` kiểm riêng 192 ô con so với hai lần lưu PostgreSQL, 13 tổng công ty, 5 tổng năm. Bán 384.000.000.007 đ, mua 295.680.000.006 đ, LNG 88.320.000.001 đ. PDF kế hoạch hai trang A4. Bản trước khi lưu có chữ “Bản nháp” trên cả hai trang.
- Kiểm máy bằng pypdf cho 5 PDF hồ sơ trên bản #71 và xem trực tiếp trang đầu, cuối đã kết xuất bằng pypdfium2. CEO tổng 15 trang, Đà Nẵng 9, Hà Nội – Long 9, Hà Nội – Nghĩa 9, Quy Nhơn – Tuyền 8. Đối chiếu tiêu đề, số tồn từng chi nhánh, phân quyền cột vốn, biên và phạm vi mua. Có trang ngắn vì phân tách bảng. Đây là các bản xuất theo hồ sơ trên dữ liệu đã phát hành, chưa đủ điều kiện xác nhận V3 toàn phần. Trạng thái đủ điều kiện đã kiểm bằng dữ liệu tích hợp cách ly.
- Vòng xem ảnh phát hiện bộ KPI mới tính số chưa giao trên cả dòng lịch sử, khác quy tắc M5.1. `executive/targets.py` dùng đúng danh sách bị hạn chế từ lưới, giữ tiền cũ và tách riêng số dòng chỉ đối chiếu. `logs/uatKpi6` và `screens/kpi6/kpi-1440.png` kiểm bằng bảng dài, ma trận, số 0 và ô trống. Tại Đà Nẵng, 20 dòng thu mua cũ gồm một người đủ điều kiện trên bộ mẫu và 19 dòng chỉ đối chiếu. Giao 0 đ hiện 0/1 chưa giao, trống hiện 1/1. `test_kpi_preview_distinguishes_locked_history_and_missing_people` kiểm trường hợp không có người đủ điều kiện và trường hợp vẫn có chỉ tiêu cũ. Không thay đổi tiền hoặc xác nhận tự động. Đây là thay đổi nội dung cảnh báo sau `e2e5`, đã chạy lại luồng bị ảnh hưởng với API mới.
- `XEM-DEMO.html` trong thư mục nghiệm thu gồm 19 ảnh ở `screens/finalB/`, 2 ảnh ở `screens/kpi6/` và 8 tệp tải trong `exports/`. `evidence.sha256` ghi dấu từng tệp. Xem trực tiếp các kích thước 360, 390, 768, 1366 và 1440 px trong Chromium. Không kiểm trên điện thoại vật lý, Microsoft Excel, máy in thật, mạng khách hay tài khoản Google.

Nhánh thử chưa được đẩy lên GitHub. Không có kết quả Actions của thay đổi này. Chưa thực hiện diễn tập vận hành M8 trên máy khách, seed lặp trên môi trường đang dùng hay kiểm thử tải VPS. Phạm vi bàn giao là demo cục bộ.

### Lượt kiểm tra sau cùng ngày 21/12/2026

Chạy riêng `make lint test` sau thay đổi cách đếm người nhận KPI, chờ kết thúc cả hai phần. Mã thoát 0. Ruff và kiểm tra định dạng đạt, mypy không báo lỗi trên 183 tệp, ESLint không lỗi, Prettier và TypeScript đạt. **911/911 pytest** trong 551,29 giây, gồm Golden và tám ca tích hợp API mới. **43/43 Vitest** trong năm tệp. Vẫn có cảnh báo TanStack Table và Starlette TestClient. Xem `logs/full6`. Chạy lại `infra/scripts/check-baseline.sql` trên `ceo_ui`, `cmp` cho kết quả `logs/baseline6` giống từng byte với `logs/baseline`. Kết luận này giới hạn ở các trường mà tập lệnh kiểm tra. Không lấy dữ liệu thử đã xử lý hết W001 để thay mẫu chuẩn.

Các thay đổi nằm trong cây làm việc của nhánh riêng. Trong thư mục bàn giao ngoài Git, xem `handoff/changed.txt` để duyệt tệp mới lẫn tệp sửa, `GIT.md` để kiểm tra và lưu commit khi Tiến quyết định, `PR.md` cho nội dung đề xuất. Không đưa dữ liệu thử hoặc ảnh vào nhánh.

## Kiểm tra lại sau bàn giao ngày 21–22/12/2026

Bộ bằng chứng lần này nằm ngoài Git, thư mục `release-2112-2055` dưới `data/ceo`. Các kết quả cũ ở trên được giữ theo thời điểm chạy. Hai lượt độc lập dùng cùng bản Next.js tối ưu, khởi động lại ứng dụng và dùng hai bản sao cơ sở dữ liệu riêng. Đích diễn tập M8 là một dự án Docker khác với cả hai bản sao.

| Hạng mục | Kiểm tra và kết quả | Chứng cứ trong thư mục lần chạy |
|---|---|---|
| Màn hình và phiên | Đăng nhập mới bằng sáu vai trò, kiểm trang đầu, quyền gọi API, tải lại, Back và đăng xuất. CEO có 5 nhóm và 8 đích. Đối chiếu đúng phạm vi Đà Nẵng khi mở từ tháng sang báo cáo. Mô phỏng chờ và lỗi 503 rồi thử lại. | `logs/uat-a-2`, `logs/roles-a-5`, `logs/uat-b-1`, `logs/roles-b-1` |
| Bố cục | Đã xem ảnh Chromium tại 360×800, 390×844, 430×932, 768×1024, 844×390, 1024×768, 1366×768, 1440×900 và 1920×1080. Cỡ dọc và ngang là khung nhìn mô phỏng. | `delivery/danh-muc-anh.tsv`, `view` |
| Năm và tháng | Tổng ba mốc chốt khớp truy vấn độc lập. Số đơn chờ và tồn lấy tại lần chốt cuối. Tháng 12/2026 chỉ có đến ngày 10. Kiểm cả năm không có kế hoạch, cảnh báo thiếu tháng và mẫu chỉ có kế hoạch tháng 12. | `logs/sql-a-5`, `logs/sql-b-1`, `logs/sources` |
| Trợ lý nội bộ | Lỗi thực tế khi bỏ dấu tên Quy Nhơn. Từ đầu bị hiểu là quý, làm câu hỏi năm nhận 847.482.280 đ của tháng 12. Tách địa danh khỏi cụm xác định kỳ, giữ kiểm quyền. Cả năm có dữ liệu là 5.810.071.000 đ, hỏi tiếp tháng 11 là 2.444.466.870 đ. Hỏi quý sẽ yêu cầu làm rõ. Bốn ca tái hiện trước sửa, 188 kiểm thử ngôn ngữ qua sau sửa. 35/35 lượt kiểm mỗi lần gồm nguồn, câu thiếu tồn, mơ hồ, yêu cầu ghi và ngoài phạm vi. | `logs/period-red`, `logs/period-green`, `logs/ai-a-4`, `logs/ai-b-1` |
| Chỉ tiêu và lịch sử | Hai lượt thử bảng dài và ma trận. Đà Nẵng có một người đủ điều kiện thu mua cũ, giữ 19 dòng lịch sử chỉ đối chiếu. Đã lưu và mở lại 0 đồng rồi ô trống. Số chưa giao từ 0/1 thành 1/1. Kế hoạch năm đã lưu vẫn là 384.000.000.007 đ sau khi thử điều chỉnh và bỏ nháp. | `logs/kpi-a-2`, `logs/kpi-b-1`, `logs/revisions-b-1` |
| Tệp tải thật | Mỗi lượt có 5 PDF hồ sơ, PDF kế hoạch và nháp mỗi bản 2 trang A4, Excel 65 dòng số liệu. Dùng openpyxl kiểm 192 ô so với hai lần lưu, tổng theo từng chiều, ô ẩn và công thức. Dùng pypdf đọc nội dung, pypdfium2 kết xuất và xem các trang. Chỉ giờ xuất trên 5 hồ sơ khác nhau giữa hai lượt. Chưa mở bằng Microsoft Excel hoặc in vật lý. | `exports`, `logs/validate-files-a-2`, `logs/validate-files-b-1`, `logs/sources` |
| Mở chuỗi | CEO xem, mở tài liệu đúng MIME, quản trị cập nhật lộ trình từ 45% lên 48%, tải lại kiểm lịch sử. | `screens/a-2/road-1366.png`, `screens/b-1/road-1366.png` |

### Lỗi phát hiện và điều kiện vận hành

- Kiểm thử ban đầu chờ sai trang đầu của quản trị viên và điều hướng Back từ một trang duy nhất. Đã mở thêm một trang bảo vệ trước khi đăng xuất và kiểm theo đúng vai trò. Với ngày thiếu tồn, vẫn phải có nguồn và cảnh báo. Đã kiểm cả hai danh sách dữ liệu rỗng.
- Cây thử không có siêu dữ liệu Git khiến Tailwind quét ngoài thư mục nguồn. Chỉ rõ phạm vi `src`. So lại bốn mã băm CSS, kiểm tra build Next.js và build Docker. Gitleaks ở worktree liên kết cần gắn thêm thư mục Git dùng chung ở chế độ chỉ đọc.
- Lượt diễn tập ngay sau dựng Docker dừng trước khi chuyển do M8 trả 503. Nhật ký worker ghi nhiều nhịp trễ khoảng 2,2–2,4 giây. Không nới hạn hoặc bỏ kiểm tra. Đợi máy ổn định, xác minh M8, rồi tách các tác vụ nặng. Theo dõi độ mới của worker trước khi dừng ghi.
- Trên máy thử, phục hồi một bản 0008 cùng 21 tệp vào đích riêng, chạy Alembic và đối chiếu trước khi thử lỗi. Khi bản CEO đã trả HTTPS và Caddy chặn ghi, tiêm lỗi trước khi mở ghi. Công cụ quay lại bộ M8, schema 0008 và tệp tương ứng. Đăng nhập qua HTTPS đủ sáu vai trò. So sánh giữ nguyên dữ liệu báo cáo, quyền và phiên bản tài liệu. Khác biệt tài khoản do hai trường thời gian cập nhật khi đăng nhập, được kiểm lại bằng SQL chỉ đọc. Xem `logs/drill-fault22`, `logs/https-rollback`, `logs/normalized-rollback`.
- Xem [quy trình chuyển bản](ceo-phat-hanh.md) và [hướng dẫn dùng thử](ceo-dung-thu.md). Chỉ chuyển bản demo sau khi đáp ứng mọi điều kiện vận hành. Kết quả Docker cục bộ không chứng minh trạng thái sao lưu ngoài VPS hoặc khả năng phục hồi của máy chủ khách.

### Diễn tập trên dữ liệu ảo, tách riêng khỏi máy khách

| Lần kiểm tra | Chứng cứ | Kết quả tại máy thử |
|---|---|---|
| Phục hồi 0008, nâng và gây lỗi trước mở ghi | `logs/drill-fault22`, `logs/drill-old` | 279,39 giây cho bước phục hồi. Schema 0009 sau nâng có đúng ba bảng mới trống. Chặn ghi 503. Quay lại đúng 0008 và khởi động lại M8. |
| Lượt nâng tiếp theo, không tiêm lỗi | `logs/drill-go`, `logs/drill-new`, `logs/https-upgraded` | Phục hồi 285,60 giây. Nâng và so dữ liệu đúng. Xác minh sáu vai trò qua HTTPS. Hai phiên cùng cập nhật một kế hoạch chỉ lưu một lần, phiên cũ bị từ chối. Gửi lại yêu cầu không sinh bản trùng. |
| Sao lưu và phục hồi 0009 có lịch sử | `logs/drill-save`, `logs/drill-restore`, `logs/relations22`, `logs/relations-restored-final22`, `logs/https-post` | 386,11 giây cho bước phục hồi. Khớp 21 tệp, hai lần lưu, một liên kết tháng tới phiên bản 2 và sáu khóa ngoại sau khi pg_restore kết thúc. Xác nhận báo cáo vẫn trống vì W001. Kiểm trên đích khôi phục gồm quyền đọc báo cáo và tải tài liệu. |

Các thời gian trên đo bước khôi phục, không đại diện cho toàn bộ thời gian gián đoạn. Trên máy này, lệnh nâng trọn vẹn mất 12 phút 14 giây và lệnh diễn tập lỗi mất 13 phút 56 giây. Cần dành cửa sổ bảo trì phù hợp và kiểm thời gian trên hạ tầng đích. Không áp dụng thẳng số đo WSL2 cho VPS.

### Hồi quy trên cùng bản ứng dụng

- `make lint test` gồm Ruff, định dạng, mypy, ESLint, Prettier, TypeScript, 915 pytest và 43 Vitest. Tăng bốn ca ngôn ngữ so với 911. Các ca golden đã nằm trong pytest. Alembic check và đối chiếu OpenAPI với TypeScript đều khớp. Bộ vận hành 13 ca qua, gồm các chốt khi sai máy, sai phiên bản và thiếu bản sao. Đối chiếu tại `logs/full`, `logs/lint22`, `logs/alembic`, `logs/client`, `logs/migration-green`, `logs/validation-final` và `logs/build-final`.
- Lượt đầu `make e2e` đạt 36/37. Khi tải tài liệu M7, kiểm thử bắt đầu chờ thông báo trước khi tạo nháp, ghi tệp và nạp lại. SQL xác nhận đã có bản nháp gắn tệp. Kịch bản nay chờ cả hai phản hồi, kiểm mã HTTP, tiêu đề, liên kết phiên bản và SHA-256 của nội dung. Giữ kiểm tra thông báo, không tăng thời hạn hay gửi lại lần ghi cũ. Đã chạy lại lint và toàn bộ bốn nhóm. Xem `logs/e2e`, `logs/m7-target22` và `logs/e2e22`.
- `make e2e` 37/37, phân nhóm 2/2, nghiệp vụ trước và sau BLOCK 10/10 và 7/7. Đối chiếu đúng 56 tên và tệp với lần bàn giao, cả hai chế độ trước và sau lỗi một đồng. Hai lượt đo hiệu năng có kịch bản riêng. Cảnh báo React Compiler bỏ tối ưu riêng vị trí dùng TanStack Table và cảnh báo tương thích TestClient của Starlette vẫn còn. Đã kiểm trong luồng tìm kiếm, cuộn, tải tài liệu và kiểm thử API. Chưa thấy tác động chức năng trên bản này.
- `logs/reports`, `logs/block` và `logs/verifyExports` ghi đối chiếu 71 ngày, trường hợp hỏng 1 đồng và tệp PDF 24 trang, Excel 9 trang tính, bản in Chromium 22 trang công ty, 19 trang Đà Nẵng. Bản lỗi giữ nguyên bản hợp lệ. Dữ liệu phân nhóm tách biệt ở `logs/gverify` còn 45 dòng toàn công ty và 11 dòng Đà Nẵng, lần lượt 33.114.461.760 và 14.456.689.470 đồng. `logs/verifyBusiness` kiểm lịch sử riêng, thông tin phân loại và số liệu sau lần phát hành bị chặn.

### Hiệu năng cục bộ

Đo thời gian theo mili giây trên bản Next.js tối ưu và PostgreSQL tách riêng ở WSL2. Dùng thứ hạng làm tròn lên theo bộ M8. Giữ đủ các mẫu, kể cả lần đầu và lần chậm nhất, trong `delivery/hieu-nang.tsv`. Hai kịch bản chạy nối tiếp. Mốc 3 giây áp dụng cho P90 của báo cáo, 2 giây cho lọc Hàng hóa. Cần đo riêng trên hạ tầng đích nếu chuyển bản.

| Thao tác | n | P50 | P90 | P95 | Max |
|---|---:|---:|---:|---:|---:|
| Mở báo cáo | 30 | 891 | 1133 | 1292 | 1595 |
| API · Mở báo cáo | 30 | 301 | 414 | 480 | 488 |
| Đổi ngày | 30 | 680 | 1124 | 1363 | 1549 |
| API · Đổi ngày | 30 | 379 | 661 | 736 | 793 |
| Xuất PDF | 10 | 1119 | 1603 | 2280 | 2280 |
| Xuất Excel | 10 | 822 | 1210 | 1283 | 1283 |
| Kế hoạch tháng | 30 | 455 | 978 | 1396 | 4427 |
| Lịch sử | 30 | 367 | 867 | 883 | 984 |
| Hàng chờ | 30 | 374 | 875 | 891 | 924 |
| Mở phê duyệt | 30 | 83 | 116 | 166 | 183 |
| Mở Hàng hóa | 30 | 1359 | 1902 | 2008 | 3429 |
| Lọc chi nhánh | 30 | 565 | 887 | 1082 | 1247 |
| Tìm kiếm | 30 | 616 | 1082 | 1162 | 1200 |
| Lọc còn tồn | 30 | 566 | 1113 | 1449 | 1466 |
| Chi tiết sản phẩm | 30 | 601 | 983 | 999 | 1916 |
| Chất lượng dữ liệu | 30 | 963 | 1466 | 1549 | 1905 |
| Cài đặt | 30 | 867 | 1067 | 1433 | 2399 |
| Trở lại báo cáo | 30 | 867 | 1219 | 1382 | 1488 |

### Lần ghi vượt thời hạn

Lượt nghiệp vụ đầu qua 9/10 ca trước BLOCK. Khi sửa kế hoạch Đà Nẵng ngày 10/10/2026 từ 10 tỷ lên 11 tỷ, trình duyệt không nhận được kết quả trong 30 giây. Backend ghi HTTP 200 sau 41,12 giây. Truy vấn chỉ đọc cho thấy đã có đủ hai lần thay đổi, hai biên nhận và hai nhật ký thành công. Giữ bản sao, không phát lại yêu cầu. Không dùng một lần chờ quá hạn làm lý do kết luận giao dịch thất bại.

Lượt kiểm tiếp theo dùng PostgreSQL 16 mới cùng cấu hình bền vững, bật thêm thống kê I/O, dừng riêng bộ diễn tập đã hoàn tất và giữ nguyên ngưỡng kiểm thử. Hai lần phát hành lần lượt 16,23 và 13,57 giây. Có quan sát chờ đồng bộ WAL và chờ giao dịch. Lượt đầu không có phân rã thời gian từng bước nên chưa thể quy toàn bộ chậm trễ cho đĩa. Vẫn có rủi ro trên máy chịu tải. Phải đối chiếu trạng thái và biên nhận khi mất phản hồi. Nguồn là `logs/before`, `logs/before-versions2`, `logs/before22`, `logs/pressure22`, `logs/pg-track22` và `logs/timing22`.

| Đà Nẵng 10/10/2026 | Doanh thu hoàn thành | Cần đạt | Tiến độ | Tiến độ dự kiến |
|---|---:|---:|---:|---:|
| 10 tỷ | 5.069.586.780 | 3.225.806.452 | 157,16% | 165,59% |
| 11 tỷ | 5.069.586.780 | 3.548.387.097 | 142,87% | 150,54% |

Đối chiếu với doanh thu dự kiến 5.341.750.370 đồng trên cả hai phiên bản. Các định danh của mỗi lượt chỉ có ý nghĩa trong bản sao đó.

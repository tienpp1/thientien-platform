# Nghiệm thu M5 · Quản trị Thiên Tiến

M5 kế thừa [PR #8](https://github.com/tienpp1/thientien-platform/pull/8) đã merge tại `7a0252d`, cùng cây mã với `59cb26b`. Dùng nhánh `feat/m5-business-modules`. [Hướng dẫn thao tác, API, quyền và migration](m5-nghiep-vu.md) dùng chung cho cả bản demo và kiểm thử. [PR và CI của nhánh](https://github.com/tienpp1/thientien-platform/pulls?q=head%3Afeat%2Fm5-business-modules) ghi kết quả từ xa theo từng commit.

## Phạm vi bằng chứng

Các đường dẫn ngắn dưới đây bắt đầu từ `data/m5/` trên máy chạy. Git bỏ qua ảnh, log, DB, tệp xuất và mẫu đo. Bộ chuẩn được dựng riêng từ M4.2 trên PostgreSQL 16 trong Docker, kiểm ở schema 0005, nâng lên 0006 rồi chạy lại. Các thử nghiệm thay đổi dữ liệu dùng bản sao tách biệt, DB tạm hoặc transaction được hoàn tác. Chỉ dùng dữ liệu sinh bởi DemoSource. Mọi bước trình duyệt chạy Chromium trên loopback với bản dựng Next.js production. Máy CI tạo riêng hai ngày 10/10 và 10/12 cho kịch bản ghi M5 sau phần hồi quy 71 ngày.

- `logs/baseline.log`, `logs/after.log`, `comparisons/before.json` và `comparisons/after.json` đối chiếu chạy lặp. Hai tệp thống kê có cùng SHA-256 `d570bad984ab3bcf0a52f21ab3cd30c9bb28bb4efbadd3b64b10fe03cd8bffe5`.
- `logs/compare2.log` và `comparisons/after/*.json.gz` so với bằng chứng M4.2. Đủ 355 kết quả báo cáo, 57.283 dòng, 544.672 ô. Khớp bảng, nhãn, màu, KPI, cảnh báo và phân bổ. Phép so toàn bộ dùng mô hình báo cáo của backend. Playwright kiểm tra lại dữ liệu qua HTTP và giao diện theo các kịch bản E2E.
- 4 chi nhánh, 5 Kiot, 25.000 sản phẩm nguồn tại 10/12/2026. Lưới có 25.001 mã vì giữ cả mã chỉ có ở nguồn tồn. V1 gồm 91.210 dòng mua, 277.444 bán và 319.490 tồn, tổng 688.144. Có 69 ngày chụp tồn. Hai ngày thiếu là 13/11 và 03/12. Cả 71 ngày W001 cảnh báo, C073 đạt. Hàng chờ gốc còn 27 mã.

### Số liệu chưa chỉnh sửa ngày 10/12/2026

| Chỉ tiêu toàn công ty | M4.2 (đồng) | M5 (đồng) |
|---|---:|---:|
| Doanh thu hoàn thành | 10.887.256.770 | 10.887.256.770 |
| Đơn chưa hoàn thành | 568.655.900 | 568.655.900 |
| Doanh thu dự kiến | 11.455.912.670 | 11.455.912.670 |
| Thu mua thuần | 6.376.839.120 | 6.376.839.120 |
| Tiền bán dự kiến hàng mua | 11.201.930.000 | 11.201.930.000 |
| Tổng tồn | 33.114.461.760 | 33.114.461.760 |
| Tồn trên 180 ngày | 9.968.459.320 | 9.968.459.320 |
| Kế hoạch bán | 40.618.212.579 | 40.618.212.579 |
| Kế hoạch thu mua | 20.902.216.246 | 20.902.216.246 |
| Đà Nẵng, hàng cũ, Không còn kinh doanh | −3.454.650 | −3.454.650 |
| Đà Nẵng, hàng cũ, 2026 - Hàng mới | 47.430.520 | 47.430.520 |

`logs/plan-before.log` đối chiếu tháng 12 trước thử nghiệm. Kế hoạch demo được tạo độc lập cho từng dòng theo giá trị mua bán và hệ số tuần tự 90, 110 hoặc 145. Vì vậy tổng nhân viên có thể lệch chi nhánh. KPI dùng kế hoạch chi nhánh. Không tự điều chỉnh khi lưu.

| Tổng đã giao trừ chỉ tiêu chi nhánh | Bán cũ + mới | Thu mua cũ |
|---|---:|---:|
| Đà Nẵng | +247.434.984 | +302.259.726 |
| Hà Nội | −2.371.716.954 | +1.191.728.133 |
| Quy Nhơn | +387.924.217 | +32.012.315 |
| Hồ Chí Minh | +185.604.704 | −615.948.903 |

## Đối chiếu nhiệm vụ và thiết kế

| Điều khoản | Chức năng và quyền mặc định | Backend và lưu trữ | Giao diện | Tiêu chí và phép thử |
|---|---|---|---|---|
| §3, §9.1, §13 | Hàng hóa trong phạm vi, trừ nhân viên tài liệu | products, nguồn kỳ và V1 từng Kiot | Bảng, lọc URL, lịch sử, Excel | test_scopes và test_catalog_sql_totals kiểm chứng phạm vi, dấu âm, giá vốn và tổng |
| §6.7, §9.2–3 | Tuổi tồn và chất lượng theo quyền Hàng hóa | Bộ lọc cảnh báo và cấu hình nhóm tuổi | Chất lượng dữ liệu, chi tiết mã | Gộp theo mã, số cảnh báo theo bộ lọc, tuổi ước tính tách riêng |
| §8.4, §10 | Admin nhập và phân bổ, CEO và quản lý xem | plans, workbook, plan_month, plan_change_log | Lưới tháng, sao chép, nhập mẫu, đối chiếu | Phân biệt trống và 0, cảnh báo lệch, không tự sửa chi nhánh |
| §6.6, §14 | Admin duyệt và sửa | decisions, classification_queue, product_group_rule | Phân loại, quy tắc và lịch sử | W001, C073, phiên bản, học R58 và vô hiệu hóa |
| §6.2, §7 | Admin cấu hình | rule_config_version và đối tác nội bộ | Cài đặt nghiệp vụ | Kiểm tra áp dụng, gỡ, giữ lịch sử và phạm vi |
| §8, §13–15 | Admin chạy lại, CEO và quản lý xem | Khóa giao dịch, business_change, audit và report_snapshot_part | Báo cáo CEO và lịch sử | Không ghi đè, chặn lệch một đồng, bản cũ giữ nguyên |

## Vấn đề phát hiện và cách xử lý

- Dán tiền sau khi chọn cả ô từng nối thêm số cũ do thay chuỗi lúc focus. Chuyển định dạng về lúc rời trường, giữ vị trí con trỏ khi sửa số đã có dấu chấm. Giữ nhân viên trong bộ lọc chưa giao khi đang nhập.
- Ô Excel kiểu số thập phân 1.234 có thể bị coi như văn bản phân cách hàng nghìn. Ca hồi quy ở `logs/excel-before.log` buộc phân biệt kiểu ô. Chỉ nhận số nguyên hoặc văn bản hợp lệ.
- Chế độ chỉ xem từng đưa tiền đã có dấu chấm vào BigInt. Hiển thị trực tiếp chuỗi đã định dạng. Kiểm tra bằng tài khoản CEO và quản lý Đà Nẵng.
- Mã A16018xv0 mất lịch sử khi xử lý hoa thường khác nhau. Giữ mã gốc để hiển thị và chuẩn hóa khi nối dữ liệu. Riêng mã chỉ ở nguồn tồn vẫn tham gia tổng.
- Bộ quan sát thay đổi kích thước có thể chạy sau khi đóng bảng. Kiểm tra phần tử còn tồn tại. Thanh mục Dashboard phân biệt liên kết bị cắt ở mép với liên kết đang chọn. “Dòng đầu” thể hiện vị trí cuộn. Số chênh lệch KPI 1366 px có dòng riêng.
- Truy vấn cảnh báo từng phải loại 1.872.677 cặp dòng khi ghép. Chuẩn hóa khóa Kiot và mã trước khi gom cảnh báo, tránh ghép lại chuỗi trên từng cặp. `logs/explain1.log` và `logs/explain2.log` ghi nhận phép đo SQL. Không dùng bộ nhớ đệm xuyên phiên, chi nhánh hoặc bản phát hành.

## Kiểm tra lịch sử sau khi phục hồi

PostgreSQL thử nghiệm cũ phục hồi thành công. Chỉ đọc các bản đã phát hành, không gửi lại hai lệnh lưu hoặc ba quyết định đã hoàn tất. Bản sao phục vụ Chromium dùng lại dữ liệu nghiệp vụ, bỏ tài khoản và phiên cũ rồi tạo sáu danh tính demo tạm theo đúng thứ tự vai trò. `logs/recovered-plans.log` lưu đối chiếu trực tiếp trên DB gốc của thử nghiệm. Số phiên bản sau đây chỉ áp dụng cho máy này. CI tạo DB riêng và đọc mã bản được cấp ở đó.

| Bản Đà Nẵng ngày 10/10 | Kế hoạch bán | Doanh thu hoàn thành | So với tiến độ | Trạng thái sau cùng |
|---|---:|---:|---:|---|
| #10 | Chưa nhập | 5.069.586.780 | — | Đã thay thế |
| #75 | 10.000.000.000 | 5.069.586.780 | 157,16% | Đã thay thế |
| #76 | 11.000.000.000 | 5.069.586.780 | 142,87% | Đang dùng |

- Quản trị viên lưu lần đầu lúc 14h18m58 và lần hai lúc 14h19m15 ngày 15/12/2026 giờ Việt Nam. Mỗi biên nhận #21 và #22 có một nhật ký thành công, cùng người và thời điểm. Hai ô bán cũ và mới từ trống thành 10 tỷ và 0. Lần sau chỉ ô cũ tăng 1 tỷ. V1 có 1.221 dòng bán hoàn thành ngoài nội bộ ở mỗi bản. Kiểm độc lập theo công thức (doanh thu × 31) / (kế hoạch × 10). Cả hai Kiot lưu ngữ cảnh chi nhánh, KPI chỉ tính mục tiêu một lần.
- Bản #71 ngày 10/12 có 27 mã chờ. Trên bản sao, ba quyết định thử lần lượt theo một mã rồi hai họ tạo #77, #78, #79. W001 lần lượt còn 26, 1, 0. C073 đạt ở cả bốn bản. Mỗi bản có 4.499 dòng tồn, tổng công ty 33.114.461.760 đồng, Đà Nẵng 14.456.689.470 đồng. Quyết định thử không phải đề xuất nhóm cho hàng thật.
- Thử nghiệm sai lệch một đồng của M4 trên bản nháp #80 khiến C015 và C022 chặn toàn cục. Bản #79 vẫn là bản phát hành. Thử nghiệm riêng về C073 dùng quy tắc mâu thuẫn ngữ nghĩa, sau sửa chỉ còn W001. Khi một thay đổi cấu hình không qua cổng, giao dịch hoàn tác cả cấu hình, phát hành và biên nhận.
- Hai lỗi của kịch bản cũ trong `logs/workflow3.log` gồm chọn nhầm nhiều trường cùng nhãn ngày và so sai kỳ vọng 7.663.073.345 đồng. Xác minh ô bán cũ Đà Nẵng tháng 12 trong DB là 7.673.073.345 đồng. Quy trình sao chép và bộ chọn ngày chính xác đã qua trong `logs/workflow4.log`.

## Ghi danh mục và xử lý dài

Trong `logs/profile1.log` và `logs/profile3.log`, cùng ngày thử và giao dịch hoàn tác, bước ghi danh mục từ 24,92 xuống 2,69 giây. Toàn bộ từ 47,99 xuống 24,48 giây. Lần sau có pytest chạy đồng thời. Phần chuẩn bị danh mục còn 11,84 giây, chiếu sang V1 mất 3,56 giây, phục hồi nguồn 2,23 giây, ghi nguồn 1,70 giây, ghi V1 0,95 giây và kiểm cổng 0,70 giây. Các khoảng tổng đã bao gồm các bước con.

Ghi tối đa 1.000 dòng mỗi lô bằng JSONB trong cùng giao dịch PostgreSQL. Khóa gồm Kiot, mã hàng và phiên bản. Kiểm tra biên 999 + 2 dòng gồm hai mã trùng nhau khác Kiot. So mọi trường lưu với kết quả Rule Engine, kể cả thứ tự danh sách quy tắc và cảnh báo, trước và sau khi ghi lại. Không dùng thứ tự vật lý của bản ghi để nối sản phẩm. Cổng nguồn, đối soát, khóa ngoại, khóa duy nhất và phát hành giữ nguyên. Ca ngắt ngay trước khi tạo biên nhận buộc hoàn tác cả danh mục và phiên bản mới.

Thao tác duyệt phải đợi xử lý trọn ngày. Hộp thoại khóa xác nhận, thông báo đang đối soát và chỉ thông báo thành công sau phản hồi. Nếu mất phản hồi, thử lại cùng yêu cầu trả biên nhận cũ. Hai thao tác POST phát hành có giới hạn thử trình duyệt 30 giây. Mẫu tải cao 24,48 giây chỉ còn dư 5,52 giây. Đây chưa phải bảo đảm thời gian đáp ứng khi nhiều người dùng. Theo dõi chờ khóa và thời gian phân loại theo quy mô mã, quy tắc học và tài nguyên máy tại M8.

## Quyền truy cập và phục hồi khi lỗi

API kiểm tra quyền và phạm vi trước khi truy vấn. Trên các trang Quản trị, trình duyệt kiểm tra lại khi trở về tab, khi gặp 403, khi chuyển trang và định kỳ 60 giây khi đang xem. Không có kênh đẩy tức thời. Trong lúc xác minh sau khi quay lại tab hoặc gặp từ chối, ẩn cả hộp thoại và bảng. Giữ bản nhập khi quyền vẫn như cũ. Nếu danh tính, vai trò hoặc phạm vi đổi, giao diện hủy cây dữ liệu cũ và bỏ các phản hồi muộn. Mất phiên 401 chuyển về đăng nhập. Nếu không xác minh được thì giữ ẩn, cho phép thử lại.

- `logs/resume-browser-ready.log` ghi nhận thu hồi quyền với hộp thoại đang mở ở 320 px, đổi tài khoản sang quản lý chỉ còn Đà Nẵng khi chi tiết cũ về muộn, 401 và 403. Ca thu hồi thay đổi phản hồi quyền trên trình duyệt có kiểm soát. Ca đổi tài khoản và 401, 403 dùng phiên demo thật trên loopback.
- Lần kiểm đầu sau khôi phục có hai ca lỗi. Bộ chọn thông báo khớp cả trình thông báo của Next.js. Chỉ chọn vùng cảnh báo trong nội dung. Ca in đợi bảng ngay khi bấm dù API còn xử lý. Chờ phản hồi thành công đúng số bản rồi mới kiểm tra bố cục in, giữ nguyên giới hạn chờ kiểm tra DOM. Lưu lại dữ liệu thử tháng 08/2027, tách lần kiểm tra mới sang tháng 09.
- `logs/resume-browser-outputs.log` chứng minh mất phản hồi ngay sau ghi và thử lại trả cùng biên nhận với một dòng lịch sử. Bản in sau BLOCK đã được tạo. `logs/verified-business.log` kiểm V1 và DB, lịch sử, audit, khoản kế hoạch, tiến độ, W001, C073, tổng cha con, các bảng trước và sau BLOCK. `exports/` có API JSON, Excel, PDF và PDF in bằng Chromium ở năm trạng thái before-plan, plan-10, plan-11, group-ready, blocked. Excel kiểm bằng openpyxl theo từng ô của các bảng. PDF và bản in kiểm văn bản, chỉ tiêu và tổng trọng yếu bằng pypdf. Chưa mở Microsoft Excel, chưa kiểm hết từng ô PDF hay máy in vật lý.
- `logs/race2.log` và `comparisons/parallel_edits.py` chạy hai phiên quản trị ở hai kết nối đồng thời, mỗi luồng có một HTTP 200 và một 409, không có hai bản ghi. Không giả làm hai nhân sự có thẩm quyền khác nhau. Ca kiểm tra từ chối quyền của các vai trò còn lại dùng API riêng.
- Bộ hồi quy `logs/resume-transactions.log` thử ngắt sau ghi lịch sử, ngắt sau phát hành nhưng trước biên nhận, thử lại, ngăn trùng và chặn khi thiếu nguồn. Hệ thống vẫn cho xem bản hợp lệ trước khi kế hoạch bị điều chỉnh. Với phê duyệt, thử hoàn tác, xử lý lại, lặp cùng khóa, từ chối khóa khác dùng số bản cũ. Chưa mô phỏng cắt mạng vật lý.

## Danh mục giao diện

Thư mục `data/m5/screens/` chứa 42 ảnh Chromium độc lập. `danh-muc.csv` ghi kịch bản, ngày hoặc kỳ, vai trò, kích thước, nguồn, mong đợi, quan sát và SHA-256 của từng ảnh. Các tệp ảnh và log được Git bỏ qua. Hai ảnh decision-busy và decision-block giữ rồi ngắt lần gửi đầu tại trình duyệt trước khi thử lại với API thật đang chặn phát hành. Tất cả tên dưới đây có đuôi `.png`.

| Màn hình | Tên ảnh |
|---|---|
| Lưới và đối chiếu | plans-320, plans-390, plans-820, plans-1366, plans-1920, allocation, confirm-mobile, copy-review |
| Nhập và lịch sử | create, invalid, edit-10, edit-11, history-10, history-11 |
| Hàng hóa, chi tiết | products-390, products-820, products-1440, product-390, product-1366, quality |
| Trạng thái, giới hạn quyền | denied, sales, empty, loading, retry |
| Phân loại và thiết lập | queue-390, queue-820, queue-1366, decision-390, decision-busy, decision-block, approved-0, approved-1, approved-2, rules, settings |
| Dashboard liên thông | no-plan, dashboard-10, dashboard-11, w001, group, block-after |

Kiểm tra 14 khung nhìn trong `logs/workflow4.log` gồm 320×568, 360×800, 375×812, 390×844, 430×932, 768×1024, 820×1080, 844×390, 1024×768, 1280×720, 1366×768, 1440×900, 1536×864 và 1920×1080. Các ca riêng kiểm tra tên dài, bàn phím, tiền 18 chữ số, điều hướng, tải chậm, phản hồi đến muộn, lỗi, phóng to và quyền. Không suy rộng thành thử mọi tổ hợp trạng thái trên mọi thiết bị thật.

## Các điểm cần doanh nghiệp xác nhận

Giữ mặc định §25. Anh Huỳnh cần xác nhận quy tắc và tiền tố HCM, tiền tố M ở Đà Nẵng, chuyển nhãn năm đặc biệt sang 2027, năm của mã tạm, định nghĩa ngừng kinh doanh, cách xử lý tồn âm, ngưỡng màu 85% và 100%, nhập nội bộ, doanh thu bán tồn dự kiến, cách nhận dạng ngày và năm trong ADR-018. Duyệt mã hay cả họ cần căn cứ từng trường hợp. Không gán tự động 27 mã chuẩn vào Nhóm khác. Đề nghị thử theo từng mã trước khi áp dụng quy tắc họ hoặc từ khóa rộng.

Giai đoạn B mới xác minh số liệu từ API thật, giảm giá cấp hóa đơn, liên kết trả hàng, trạng thái chứng từ và giá trị tồn theo từng Kiot bằng G001. Đường dẫn ảnh hiện phục vụ bộ ảnh demo nội bộ. Khi đổi nguồn cần kiểm tra cách phục vụ ảnh an toàn. M8 theo dõi tải thực tế, độ trễ khi nhiều người cùng chờ khóa, môi trường máy in, vận hành, phục hồi và bảo mật. Không thay đổi ADR hoặc AGENTS.md.

## Kiểm tra mã và dữ liệu

| Kiểm tra | M4.2 | M5 cục bộ | Bằng chứng |
|---|---:|---:|---|
| pytest | 479 | 493 đạt | logs/quality-resume.log và logs/quality-catalog.log, gồm 14 ca M5 và bộ kiểm tra thuộc tính của dự án |
| Golden | 329 + 5 | 329 + 5 đạt | Cũng nằm trong pytest. Đếm riêng khi chạy tests/golden |
| Vitest | 19 | 31 đạt | logs/quality-resume.log và logs/quality-catalog.log |
| Playwright chuẩn | 10 | 10 đạt | logs/regression-final.log |
| Playwright M5 | — | 12 đạt theo từng nhóm | workflow4 (6), resume-browser-ready (3), resume-browser-outputs (2), decision-retry (1) |
| Phân nhóm | 2 | 2 đạt | logs/regression-final.log, kiểm tệp và 45 dòng công ty, 11 dòng Đà Nẵng |
| Báo cáo công ty | Có | 24 trang PDF, 9 trang tính, 22 trang in | logs/regression-final.log, regression/exports/ |
| Ảnh gốc | 14 + 23 + 44 | Khớp 81 SHA-256 | comparisons/resume-images.log |
| Hồi quy giao diện | 44 | 44 ảnh lưu riêng | regression/screens/ |

- `make lint test` kiểm Ruff, định dạng, mypy, ESLint, Prettier, TypeScript, pytest và Vitest. Có cảnh báo tương thích React Compiler với TanStack Table và Starlette TestClient với httpx. Không tắt cảnh báo. Sinh lại hợp đồng OpenAPI khớp TypeScript. `logs/schema-roundtrip.log` ghi thử DB trống, nâng 0005 lên 0006, hạ 0005 và nâng 0006, Alembic không phát hiện chênh lệch. Không hạ cấp DB mang dữ liệu cần giữ.
- Timeout trước đó xuất hiện khi mở kết nối PostgreSQL lúc dựng fixture, trước thao tác thay đổi kế hoạch. Giới hạn ứng dụng vẫn là 2 giây. Máy vừa sao chép dữ liệu có một lần kiểm tra sẵn sàng trả 503 trong `logs/resume-browser-outputs.log`. Tại lần đo trước bộ kiểm tra có 2 kết nối hoạt động trên giới hạn 100, không thấy bằng chứng cạn pool. Không đủ dữ liệu hệ thống ở thời điểm lỗi cũ để quy duy nhất cho tải máy. Bốn ca trọng tâm và toàn bộ 493 ca đều đạt sau khôi phục.
- Ba chi tiết Dashboard đối chiếu tại `year-390`, `year-820`, `table-scroll-left`, `inventory-special-labels`, `navigation-mobile-start`, `navigation-mobile-end`, `sales-390`, `group-390`, `ceo-1366` trong thư mục hồi quy. Nhãn “Dòng đầu” mô tả vị trí cuộn. Dấu âm và các nhãn đặc biệt vẫn còn. Liên kết chỉ hiện một phần ở mép được ẩn khi không có focus bàn phím hoặc trạng thái đang chọn. Căn dòng tiền chênh lệch ở 1366 px. Đã kiểm tra lại bằng nút mũi tên, vuốt ngang và bàn phím trên 14 kích thước ở `logs/nav-touch.log`. Không thay đổi cách tính KPI.

## Ma trận nghiệm thu

Đường dẫn đến mã Quản trị được rút gọn từ `backend/app/modules/quan_tri` và `frontend/src/app/(app)/quan-tri`. Tên log lược đuôi .log trong `data/m5/logs/`.

| STT | Yêu cầu | Điều khoản | Giải pháp và tệp | Kiểm thử | Bằng chứng | Kết quả | Giới hạn |
|---|---|---|---|---|---|---|---|
| 01 | Chuyển schema | §15 | 0006_business.py, pipeline/tables.py | DB trống, nâng, hạ, nâng, check | schema-roundtrip, quality-resume | PASS | Hạ trên DB trống |
| 02 | Danh sách, ảnh, tìm và lọc | §9.1 | business/products.py và hang-hoa/catalog.tsx | SQL, tổng, lọc URL, phân trang, chi tiết, xuất | workflow4, products-390, product-1366 | PASS | Ảnh demo |
| 03 | Kiểm tra chất lượng | §6.7, §9.2–3 | Bộ lọc tuổi tồn, cảnh báo, chat-luong | API có và thiếu giá vốn, kiểm lưới | test_business.py, quality.png | PASS | Ngày tạo mã chỉ là ước tính |
| 04 | Kế hoạch tháng | §8.4, §10 | business/plans.py, ke-hoach | Lưới bốn chỉ tiêu, tài khoản chỉ xem, 0, trống, 18 chữ số, lỗi | create, edit-10, invalid, regression-final | PASS | Không có chỉ tiêu năm riêng |
| 05 | Nhập mẫu, sao chép | §10 | business/workbook.py, ke-hoach | Mẫu sai kỳ, số lẻ, công thức, sao chép | test_plan_versions_and_import, copy-review | PASS | Chưa dùng Excel máy tính |
| 06 | Phân bổ | §10 | lib/plan.ts và lưới nhân viên | Dương, âm, khớp, thiếu ô, cũ và mới | plan.test.ts, plan-before, allocation | PASS | Chỉ cảnh báo |
| 07 | Truy vết, đồng thời | §0, §10, §13 | changes.py, plan_change_log, khóa phát hành | Phát lại, xung đột và ngắt giữa giao dịch | race2, resume-transactions, recovered-plans, resume-browser-outputs | PASS | Hai phiên admin demo |
| 08 | Kế hoạch lên báo cáo | §8, §10 | Bản chụp khi chạy lại | 10/10 trước và sau, thiếu nguồn giữ bản cũ | verified-business, history-10, dashboard-11 | PASS | Không sửa ngày cũ tự động |
| 09 | Hàng chờ và phê duyệt | §6.6, §14 | decisions.py, phan-loai, product_group.py | Theo mã và họ, sửa, ngừng, nhóm sai, trùng, quyền, ngắt | workflow4, decision-retry, rules | PASS | Cần căn cứ cho từng quyết định thật |
| 10 | C073 và W001 | §6.6, §14 | pipeline/publish.py và R58 | 27 → 26 → 1 → 0, xung đột ngữ nghĩa | test_semantic_conflict_recovery, verified-business | PASS | Demo gốc còn 27 |
| 11 | BLOCK một đồng | §0, §14 | Giữ bản hợp lệ, không sửa lịch sử | C015, C022, tổng nhóm cha và con, báo cáo chi nhánh | blocked, verified-business, regression-final | PASS | Lỗi chủ động ở nháp riêng |
| 12 | Tiền tố và nội bộ | §6.2, §7 | decisions.py, cau-hinh | Xác nhận, thay đổi và gỡ | test_settings, settings.png | PASS | Mặc định §25 |
| 13 | Sáu vai trò, CSRF | §3, §13 | scope_filter, API, session.tsx | Sáu tài khoản, kiểm tham số, thay tab, 401, 403, phản hồi muộn | quality-resume, regression-final, resume-browser-ready | PASS | Kiểm tra theo sự kiện và định kỳ |
| 14 | Bảo toàn V1 và báo cáo | §0, §8, §14 | Nguồn, phân loại, CHECK GATE | Lặp seed, đối chiếu 71 × 5 và 81 ảnh | compare2, safety-final | PASS | G001 cần nguồn thật |
| 15 | Excel, PDF, in | §8, §9 | reports, products.py, e2e/paper.ts | Kiểu ô, tiền âm, tiêu đề, ngữ cảnh bản và quyền | verified-business, regression-final | PASS | Kiểm nội dung chọn lọc PDF và in |
| 16 | Responsive và ba điều chỉnh | §0, §22 | business.css, reports.css, navigation.tsx, tables.tsx | 14 khung, tên dài, bàn phím, điều hướng và cuộn | workflow4, nav-touch, screens/danh-muc.csv | PASS | Chromium |
| 17 | Ghi danh mục | §6.3.6, §14–15 | classification/repository.py | Biên lô, hai Kiot, ghi lại, hoàn tác | profile1, profile3, resume-transactions | PASS | Đo trên 25 nghìn sản phẩm |
| 18 | Kiểm tra kỹ thuật | §0, §19 | Makefile và CI | Lint, test, build, hợp đồng, Compose, Gitleaks lịch sử | last-build, quality-resume, safety-final | PASS | Chưa thay thế kiểm toán bảo mật |
| 19 | Ảnh và quan sát | §9, §22 | Bảng, hộp thoại và trạng thái | Mở ảnh, kiểm kích thước, SHA, tên, nguồn | screens/danh-muc.csv, regression/screens | PASS | 42 ảnh M5 và 44 hồi quy |
| 20 | Mở Microsoft Excel và in vật lý | Kiểm bổ sung | Đọc workbook và bản in Chromium | Không có ứng dụng và thiết bị được phép | exports/ | Chưa kiểm chứng | Đã kiểm cấu trúc và dữ liệu |
| 21 | Xác nhận mặc định | §25 | Giữ nguyên quyết định | Chờ anh Huỳnh | Phần cần xác nhận | Chờ xác nhận nghiệp vụ | Chưa dùng số thật |
| 22 | API thật, trợ lý và triển khai | §22–23 | Giai đoạn B, M6–M8 | Không kết nối | — | Ngoài phạm vi M5 | Không triển khai |
| 23 | Ngưỡng tốc độ | §23.5 | products.py và business-performance.e2e.ts | 30 vòng đọc, đối chiếu nội dung và thời gian | measure-stable, measure-report | PASS | Một máy WSL2, tải tuần tự |
| 24 | Giữ đúng toàn bộ mã và số | §0, §9 và §13 | Truy vấn ghép theo Kiot, mã và bản | So hai chiều toàn bộ danh mục, kiểm tổng từng chi nhánh | plan-tune, compare-catalog, filter-match | PASS | 25.001 dòng tại ngày cuối |
| 25 | Tải thực tế nhiều người và in tại doanh nghiệp | §22, §25 | Theo dõi tài nguyên khi vận hành | Cần thử trên hạ tầng đích | Chưa có | Chưa kiểm chứng | M8 và giai đoạn B |

## Hiệu năng trên WSL2

Chromium chạy bản production Next.js, API FastAPI trên loopback, PostgreSQL 16 trong Docker. Các thao tác đọc chính chạy 30 vòng. Sau mỗi thao tác M5, Playwright chờ nội dung hiển thị và hai khung hình. Bộ lọc còn chờ phản hồi đúng điều kiện, mã đầu tiên và tổng số mã trên màn hình. Báo cáo CEO đo riêng việc mở mới, đổi ngày và lần lượt đi qua bốn chi nhánh rồi quay về toàn công ty. Không chạy hai phép đo song song. Kết quả chỉ đại diện cho máy phát triển. Chưa đo VPS hay tải đồng thời nhiều người.

Cột tham chiếu dùng M4.2 cho báo cáo, dùng lượt đo M5 trước tối ưu cho các trang mới. Mốc M4.2 chưa có Hàng hóa để so. Cột yêu cầu đếm các lần gọi API ghi nhận trong thao tác, gồm cả việc nạp tùy chọn. Với báo cáo, đếm yêu cầu báo cáo tương ứng. Dấu gạch chỉ số không thu thập hoặc thiếu mốc tương ứng. Các dòng API đi cùng kết quả màn hình dùng chung mẫu.

P90 mở Hàng hóa 914 ms, lọc chi nhánh 517 ms, tìm kiếm 550 ms và lọc còn tồn 583 ms. P90 mở Dashboard 1.103 ms, đổi ngày 1.224 ms. Không ghi nhận lỗi trong hai lượt đo chốt.

Đơn vị ms. Phân vị theo thứ tự làm tròn lên. Giữ mọi mẫu của mỗi lượt đo.

| Thao tác | Mẫu | Yêu cầu API | P50 | P90 | P95 | Max | P90 tham chiếu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lưới kế hoạch | 30 | 60 | 295 | 331 | 360 | 468 | 446 |
| Lịch sử | 30 | 30 | 167 | 266 | 283 | 316 | 316 |
| Hàng chờ | 30 | 60 | 265 | 342 | 402 | 472 | 341 |
| Hộp duyệt | 30 | 0 | 83 | 117 | 181 | 183 | 133 |
| Mở hàng hóa | 30 | 90 | 858 | 914 | 1507 | 1522 | 3995 |
| Lọc chi nhánh | 30 | 30 | 419 | 517 | 1102 | 1216 | 1064 |
| Tìm hàng | 30 | 30 | 434 | 550 | 1016 | 1449 | 2502 |
| Lọc còn tồn | 30 | 30 | 484 | 583 | 1101 | 1432 | — |
| Chi tiết | 30 | 30 | 900 | 980 | 1133 | 1699 | 1035 |
| Chất lượng | 30 | 90 | 872 | 899 | 1498 | 1563 | 3532 |
| Cài đặt | 30 | 90 | 250 | 349 | 367 | 415 | 985 |
| Trở về Dashboard | 30 | 60 | 464 | 866 | 950 | 1322 | 983 |
| Ghi chi nhánh | 5 | 15 | 1054 | 1111 | 1111 | 1111 | 1139 |
| Ghi phân bổ | 5 | 15 | 1052 | 1213 | 1213 | 1213 | 1065 |
| Ghi kỳ tháng 10 | 2 | — | 247 | 257 | 257 | 257 | — |
| Duyệt và phát hành | 3 | — | 16012 | 16756 | 16756 | 16756 | — |
| Mở Dashboard | 30 | 30 | 868 | 1103 | 1172 | 1294 | 896 |
| API Mở Dashboard | 30 | cùng 30 | 230 | 364 | 387 | 428 | 271 |
| Đổi ngày | 30 | 30 | 743 | 1224 | 1339 | 1774 | 641 |
| API Đổi ngày | 30 | cùng 30 | 348 | 465 | 646 | 816 | 327 |
| Đà Nẵng | 30 | 30 | 375 | 450 | 485 | 543 | — |
| API Đà Nẵng | 30 | cùng 30 | 134 | 204 | 223 | 235 | — |
| Hà Nội | 30 | 30 | 291 | 347 | 384 | 409 | — |
| API Hà Nội | 30 | cùng 30 | 120 | 171 | 178 | 216 | — |
| Quy Nhơn | 30 | 30 | 207 | 263 | 294 | 311 | — |
| API Quy Nhơn | 30 | cùng 30 | 94 | 120 | 145 | 147 | — |
| Hồ Chí Minh | 30 | 30 | 226 | 280 | 296 | 299 | — |
| API Hồ Chí Minh | 30 | cùng 30 | 104 | 130 | 145 | 163 | — |
| Tất cả chi nhánh | 30 | 30 | 421 | 550 | 621 | 694 | — |
| API Tất cả chi nhánh | 30 | cùng 30 | 150 | 219 | 330 | 399 | — |
| PDF | 10 | 10 | 1438 | 1632 | 1698 | 1698 | 1522 |
| Excel | 10 | 10 | 1202 | 1447 | 1524 | 1524 | 1293 |

### Diễn giải và giới hạn

- Mẫu gốc ở `performance/before-index.json` và `performance/business.json`. P90 mở Hàng hóa 3.995 → 1.443 ms, tìm 2.502 → 1.583 ms, lọc chi nhánh 1.064 → 1.533 ms. Giữ cả lần tìm 4.134 ms. Số đo ban đầu có hạn chế về thời điểm bảng cập nhật nên dùng loạt mới để đánh giá ngưỡng.
- Lượt kiểm sau khôi phục ở `performance/first-read.json` và `logs/measure-business-final.log` **FAIL**, đủ 30 vòng, P90 lọc chi nhánh 2.949 ms, đỉnh 4.450 ms và bảy yêu cầu Hàng hóa bị gián đoạn. Đổi URL rồi thấy bảng chưa đủ chứng minh dữ liệu mới đã về. Có lần đã bắt đầu tìm kiếm trong lúc bộ lọc trước còn chờ. Đã sửa điểm kết thúc phép đo.
- `logs/plan-tune.log` xác nhận **lỗi hiệu năng độc lập với phép đo**. Khi lọc Hà Nội, PostgreSQL ước lượng 116 dòng, thực tế 9.000. Ghép theo Kiot rồi lọc mã phải loại 13.266.990 cặp khi nối tồn. Ghép theo cả Kiot và mã trước, sau đó nối thông tin chi nhánh bằng CTE vật hóa trong đúng truy vấn. Thời gian truy vấn thử Hà Nội từ 2.538 còn 186 ms. Truy vấn mã không tồn tại ở một Kiot tăng từ 63 lên 158 ms. Không lưu kết quả giữa các yêu cầu. Áp dụng quyền trước khi tính tổng và phân trang.
- `logs/compare-catalog.log` so toàn bộ cột bằng EXCEPT ALL hai chiều cho 25.001 dòng ngày 10/12 khi bật và tắt cả hai nguồn cảnh báo mua và bán. Cả hai đều có 0 dòng khác biệt, bảo toàn số lần xuất hiện và giá trị. `logs/filter-match.log` kiểm riêng tổng V1 của Hà Nội và Đà Nẵng, tìm kiếm, phân trang, lịch sử và Excel.
- Mẫu đọc chốt ở `performance/final-read.json` và `logs/measure-stable.log`. Mẫu ghi chi nhánh và phân bổ theo từng loại ở `performance/business.json` trên bản sao, mỗi loại năm lần. Các thay đổi sau đó không sửa cách ghi này. Hai lần lưu tháng 10 và ba lần duyệt có thời gian màn hình ở `performance/actions.json`, không có bộ đếm tất cả yêu cầu phụ riêng. Hai POST phát hành sau chỉnh kế hoạch lần lượt 12.544 và 11.739 ms. Ba POST duyệt gồm tái xử lý lần lượt 14.369, 16.479 và 15.710 ms. Chưa đủ mẫu ghi để dự báo tải dài hạn. Không lặp lại quyết định đã ghi để lấy thêm số đo.
- `regression/benchmarks/` và `logs/measure-report.log` ghi đủ 210 yêu cầu báo cáo, không có lỗi. Mở chậm hơn M4.2 khoảng 207 ms tại P90, đổi ngày chậm hơn 583 ms. Riêng P90 API đổi ngày tăng 138 ms, phần sau phản hồi tăng từ 319 lên 460 ms, phần trước khi gửi tăng từ 42 lên 69 ms. Các phân vị thuộc những vòng khác nhau nên không cộng chúng. Hai lượt đầu dựng giao diện sau phản hồi mất 883 và 932 ms. Cũng có lượt chậm từ API. Không phát hiện truy vấn HTTP báo cáo lặp trong bảy thao tác mỗi vòng. Không thay đổi mã backend tính báo cáo CEO. Chưa đủ bằng chứng quy mức tăng cho một nguyên nhân duy nhất.
- Dashboard ghi nhận khoảng 9–53 MB heap JavaScript, số nút DOM ổn định ở 7.950. Cần theo dõi phiên dài hơn ở M8. Số liệu trong 30 vòng chưa đủ để loại trừ mọi rò rỉ. Việc kiểm tra quyền định kỳ vẫn hoạt động.

Trong 30 vòng chuyển màn hình M5, bộ nhớ JavaScript từ 9,2 đến 38,6 MB. Không thấy lỗi HTTP hoặc yêu cầu bị hủy. Đối với danh mục, mỗi lần áp dụng bộ lọc dùng một yêu cầu cho trang, số dòng và tổng. Chi tiết chỉ tải khi mở mã.

## Tệp thay đổi của M5

```text
.github/workflows/ci.yml
README.md
backend/app/demo/generator.py
backend/app/main.py
backend/app/modules/quan_tri/business/__init__.py
backend/app/modules/quan_tri/business/changes.py
backend/app/modules/quan_tri/business/decisions.py
backend/app/modules/quan_tri/business/plans.py
backend/app/modules/quan_tri/business/products.py
backend/app/modules/quan_tri/business/workbook.py
backend/app/modules/quan_tri/classification/models.py
backend/app/modules/quan_tri/classification/repository.py
backend/app/modules/quan_tri/pipeline/publish.py
backend/app/modules/quan_tri/pipeline/tables.py
backend/app/modules/quan_tri/rules/models.py
backend/app/modules/quan_tri/rules/product_group.py
backend/migrations/versions/0006_business.py
backend/tests/block_demo_report.py
backend/tests/business_demo.py
backend/tests/group_demo_report.py
backend/tests/integration/test_business.py
backend/tests/verify_business.py
backend/tests/verify_exports.py
docs/CHANGELOG.md
docs/m5-nghiem-thu.md
docs/m5-nghiep-vu.md
docs/progress/giai-doan-a.md
docs/reports-ceo.md
frontend/e2e/business-performance.e2e.ts
frontend/e2e/business.e2e.ts
frontend/e2e/group.e2e.ts
frontend/e2e/measure.e2e.ts
frontend/e2e/paper.ts
frontend/e2e/platform.e2e.ts
frontend/e2e/polish.e2e.ts
frontend/e2e/report.e2e.ts
frontend/package.json
frontend/pnpm-lock.yaml
frontend/src/app/(app)/quan-tri/bao-cao-ceo/navigation.tsx
frontend/src/app/(app)/quan-tri/bao-cao-ceo/tables.tsx
frontend/src/app/(app)/quan-tri/business.css
frontend/src/app/(app)/quan-tri/cau-hinh/page.tsx
frontend/src/app/(app)/quan-tri/chat-luong/page.tsx
frontend/src/app/(app)/quan-tri/hang-hoa/catalog.tsx
frontend/src/app/(app)/quan-tri/hang-hoa/page.tsx
frontend/src/app/(app)/quan-tri/ke-hoach/page.tsx
frontend/src/app/(app)/quan-tri/layout.tsx
frontend/src/app/(app)/quan-tri/phan-loai/page.tsx
frontend/src/app/(app)/quan-tri/phan-loai/review.tsx
frontend/src/app/(app)/quan-tri/shared.tsx
frontend/src/app/reports.css
frontend/src/components/session.tsx
frontend/src/lib/api.ts
frontend/src/lib/plan.test.ts
frontend/src/lib/plan.ts
frontend/src/lib/schema.ts
```

Bản ghi trên phản ánh M5 ban đầu. Những thay đổi sau vòng đánh giá độc lập được ghi trong [nghiệm thu M5.1](m5-1-nghiem-thu.md).

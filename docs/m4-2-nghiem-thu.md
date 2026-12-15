# M4.2 · Nghiệm thu Dashboard và báo cáo CEO

Mốc bổ sung sau [PR #7](https://github.com/tienpp1/thientien-platform/pull/7). Đường cơ sở là `2ba6440` trên main, nội dung trùng `e97a9be`. Toàn bộ dữ liệu dưới đây là giả lập. Các đường dẫn bằng chứng tương đối với `data/m4/refinement-v2/` cục bộ, được Git bỏ qua. [Hướng dẫn đọc báo cáo](reports-ceo.md) giải thích cách sử dụng.

## Phạm vi đối chiếu

Giữ nguyên SourceBundle, SOURCE_GATE, Rule Engine, V1, CHECK GATE, phân quyền máy chủ, phiên, lịch sử bản chụp, công thức, ngưỡng và schema. Thay đổi ở lớp trình bày, điều hướng, kiểm thử và đường dẫn bằng chứng CI. Đối chiếu tiêu đề và chú thích tách khỏi khóa dòng, đơn vị, mức, giá trị, tỷ lệ và màu. Dòng B giữ nhãn gốc để tra cứu, dùng chú thích “B. Thu mua” khi hiển thị.

### Số liệu

Chạy PostgreSQL 16 cách ly. Lượt tạo bị ngắt sau ngày 26/11, chạy lại cùng seed 2026. Lượt kiểm tra chạy lại bị ngắt sau 29/11, tiếp tục từ 30/11 đến 10/12. Cả hai thống kê và M4.1 cùng SHA-256 `d570bad984ab3bcf0a52f21ab3cd30c9bb28bb4efbadd3b64b10fe03cd8bffe5`. Có 4 chi nhánh, 5 Kiot, 25.000 sản phẩm, 71 ngày từ 01/10 đến 10/12/2026, 69 ngày có bản chụp tồn. Ngày 13/11 và 03/12 để trống. V1 có 91.210 dòng mua, 277.444 dòng bán và 319.490 dòng tồn, tổng 688.144. Có 3 điều chuyển và 3 phiếu nhập tương ứng.

- `tests/verify_demo_reports.py` đối chiếu trực tiếp SQL với bản đã phát hành, kiểm tra từng Kiot, từng chi nhánh, nhân viên, loại hàng, kế hoạch, tồn, giá bán và tuổi tồn. 71 ngày × 19 kiểm tra BLOCK đã qua. Loại điều chuyển khỏi doanh thu và loại nhập nội bộ khỏi thu mua theo cấu hình. Các bảng nội bộ là phần giải trình.
- `comparisons/compare.py` chạy mã M4.1 lấy từ Git và M4.2 trên cùng 71 bản phát hành, từng lần với toàn công ty và 4 chi nhánh. So sánh 355 báo cáo, 57.283 dòng và 544.672 ô, cả số âm, ô trống, thứ tự, nhãn gốc, số thập phân trước làm tròn, KPI và phân bổ. So riêng bốn tệp M4.1 còn lưu cho ngày 01/10, 30/11, 10/12 và Đà Nẵng 30/11. Xem `logs/compare-before.log`, `logs/compare-after.log` và `logs/v1.log`.
- Chênh lệch kế hoạch là kết quả hệ số 90%, 110% và 145% được bộ sinh áp độc lập theo dòng. KPI giữ kế hoạch chi nhánh. [Bảng phân bổ](reports-ceo.md#đối-chiếu-phân-bổ-theo-10) có đủ hai tháng. Số dương là tổng nhân viên cao hơn mục tiêu chi nhánh, so thu mua cá nhân với riêng hàng cũ.

| Chỉ tiêu toàn công ty ngày 10/12/2026 | M4.1 (đ) | M4.2 (đ) | Còn thiếu đến ngày dữ liệu (đ) |
|---|---:|---:|---:|
| Doanh thu hoàn thành | 10.887.256.770 | 10.887.256.770 | 2.215.392.449 |
| Đơn chưa hoàn thành | 568.655.900 | 568.655.900 | — |
| Doanh thu dự kiến | 11.455.912.670 | 11.455.912.670 | 1.646.736.549 |
| Thu mua thuần | 6.376.839.120 | 6.376.839.120 | 365.811.282 |
| Tiền bán dự kiến của hàng mua | 11.201.930.000 | 11.201.930.000 | — |
| Tổng tồn kho | 33.114.461.760 | 33.114.461.760 | — |
| Trong đó trên 180 ngày | 9.968.459.320 | 9.968.459.320 | — |
| Kế hoạch bán | 40.618.212.579 | 40.618.212.579 | — |
| Kế hoạch thu mua | 20.902.216.246 | 20.902.216.246 | — |

### Truy vết tồn kho

Đọc `sources/demo.py`, quy tắc, `src_stock_line`, `src_product`, `v1_stock`, `report_snapshot_part` phần detail, rồi so bảng year và buyer trong `exports/api.json`, `exports/ui.json`. Xem `comparisons/special.sql`, `comparisons/special.txt` và `screens/inventory-special-labels.png`.

| Dòng | Nguồn và quy tắc | Ý nghĩa khi đối chiếu |
|---|---|---|
| Không còn kinh doanh | DN_CU, GH-CU, ngừng kinh doanh, đầu kỳ −1, nhập 0, xuất 0. §6.5.10 ưu tiên `Không còn KD`. | Giữ −3.454.650 đ trong tổng. Đây là tình huống giả lập. Chưa kết luận nguyên nhân tồn âm thực tế. |
| 2026 - Hàng mới | P-A theo R36, 18.548.200 đ. S160426 theo R19, 28.882.320 đ. Cùng nguồn DN_CU khóa hàng cũ. | 47.430.520 đ thuộc hàng cũ. Nhãn năm độc lập với loại hàng. |
| Không xác định | Thiếu năm, ví dụ dgd vẫn có người đại diện là Đồ gia dụng theo R46. | Vẫn nằm trong tổng theo năm. |
| Chưa xác định | Thiếu căn cứ về người sau chuỗi dự phòng §6.4, ví dụ CP300626 có năm 2026. | Vẫn nằm trong tổng theo người. Hai bảng là hai cách xem cùng số tồn. |
| Chi tiết hàng mới, Không chia theo người | DN_MOI khóa hàng mới R10, R34. Năm và người hiển thị theo hai trục của bản chụp. | 2.587.954.150 đ ở Đà Nẵng nằm trong dòng cha và dòng con duy nhất. Chỉ cộng một cấp. |

### Phát hành và quyền

Bộ chuẩn có W001 với 27 mã chờ, C073 đạt. Cả hai lỗi cùng xuất hiện trong `test_group_block_and_warnings`, C073 riêng có kiểm tra giao diện bằng phản hồi thử nghiệm. Số mã toàn công ty được ẩn ở phạm vi chi nhánh. Ngày thiếu tồn không mượn số ngày khác.

Trên `thientien_e2e` trống, fixture giả định hai họ phụ kiện đã có quyết định R58. Chỉ dùng cho kiểm thử. Tăng một dòng bán ngoài nội bộ 1 đ trong nháp #2 khiến C001, C010, C011, C012, C015, C016, C017, C022 chặn phát hành. Bản hợp lệ #1 vẫn xem, in và tải được. Đối chiếu bốn nhóm theo từng loại và chi nhánh với V1, công ty 45 dòng, 33.114.461.760 đ và Đà Nẵng 11 dòng, 14.456.689.470 đ. Kịch bản này không có kế hoạch. Dữ liệu chuẩn vẫn còn 27 mã.

## Hiệu năng

Đo local WSL2, Next.js production, Chromium 1440 × 900 và PostgreSQL 16 qua loopback. Mỗi vòng mở báo cáo CEO, chọn lần lượt DN, HN, QN, HCM, quay về công ty rồi chọn 30/11. Mỗi lần chờ phản hồi và hai khung hình sau khi có bảng tồn. PDF và Excel đo tải đủ nội dung qua API. Đơn vị ms, phân vị theo thứ hạng làm tròn lên. Xem `benchmarks/metrics.json`, `raw.json`, `exports.json`, `diagnostics.json` và `summary.txt`.

| Thao tác | P90 M4 | P90 M4.1 | P90 M4.2 |
|---|---:|---:|---:|
| Mở Dashboard | 1.091 | 1.440 | 896 |
| Đổi ngày | 1.199 | 1.395 | 641 |
| API mở báo cáo | 279 | 382 | 271 |
| API đổi ngày | 413 | 598 | 327 |
| PDF | 1.447 | 1.494 | 1.522 |
| Excel | 1.471 | 1.733 | 1.293 |

Lượt nghiệm thu cuối đủ 30 vòng và 10 tệp mỗi loại, 210 yêu cầu báo cáo cho 210 thao tác, không có lỗi. Giữ riêng 17 và 15 vòng trước khi hai tiến trình nhận SIGTERM, cùng 30 vòng và 10 tệp mỗi loại trong `initial/`. Lượt này phát hiện một lần hủy yêu cầu thông tin phiên khi rời Tổng quan. Bài đo nay đợi nội dung của Tổng quan trước khi bắt đầu. Cột gộp tính cả các lượt đó, không bỏ mẫu chậm. Dòng “sau API” gồm nhận dữ liệu, cập nhật giao diện, chờ Playwright và hai khung hình, không đo riêng thời gian CPU của React.

| Phép đo | N cuối | P50 | P90 | P95 | Max | N gộp | P50 | P90 | P95 | Max |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mở giao diện | 30 | 545 | 896 | 923 | 998 | 92 | 520 | 850 | 907 | 1354 |
| Mở API | 30 | 143 | 271 | 279 | 315 | 92 | 124 | 229 | 277 | 453 |
| Mở sau API | 30 | 213 | 374 | 376 | 391 | 92 | 214 | 375 | 384 | 607 |
| DN giao diện | 30 | 266 | 423 | 447 | 466 | 92 | 260 | 409 | 439 | 531 |
| DN API | 30 | 125 | 190 | 217 | 231 | 92 | 111 | 180 | 206 | 231 |
| DN sau API | 30 | 98 | 156 | 178 | 179 | 92 | 93 | 160 | 178 | 246 |
| HN giao diện | 30 | 214 | 323 | 327 | 359 | 92 | 223 | 353 | 378 | 714 |
| HN API | 30 | 111 | 155 | 183 | 185 | 92 | 111 | 169 | 185 | 537 |
| HN sau API | 30 | 78 | 127 | 133 | 134 | 92 | 85 | 134 | 149 | 198 |
| QN giao diện | 30 | 196 | 246 | 258 | 296 | 92 | 199 | 279 | 316 | 512 |
| QN API | 30 | 87 | 150 | 162 | 170 | 92 | 93 | 159 | 202 | 374 |
| QN sau API | 30 | 65 | 85 | 97 | 99 | 92 | 67 | 95 | 99 | 153 |
| HCM giao diện | 30 | 164 | 245 | 282 | 291 | 92 | 197 | 288 | 346 | 459 |
| HCM API | 30 | 77 | 130 | 150 | 192 | 92 | 89 | 150 | 175 | 305 |
| HCM sau API | 30 | 66 | 88 | 109 | 121 | 92 | 70 | 118 | 123 | 174 |
| Về công ty giao diện | 30 | 314 | 429 | 561 | 588 | 92 | 331 | 562 | 597 | 914 |
| Về công ty API | 30 | 139 | 198 | 275 | 284 | 92 | 147 | 243 | 286 | 376 |
| Về công ty sau API | 30 | 156 | 188 | 276 | 299 | 92 | 158 | 292 | 331 | 496 |
| Đổi ngày giao diện | 30 | 548 | 641 | 765 | 834 | 92 | 542 | 709 | 812 | 1578 |
| Đổi ngày API | 30 | 276 | 327 | 350 | 377 | 92 | 258 | 350 | 412 | 1027 |
| Đổi ngày sau API | 30 | 245 | 319 | 384 | 468 | 92 | 245 | 319 | 435 | 474 |
| PDF | 10 | 895 | 1522 | 1595 | 1595 | 20 | 921 | 1522 | 1548 | 1595 |
| Excel | 10 | 697 | 1293 | 1379 | 1379 | 20 | 666 | 1293 | 1371 | 1379 |

- Mỗi lần đo sau khi đổi ngày có 7.919 phần tử DOM. Bộ nhớ heap JS dao động 10,4–47,7 MB, số listener trình duyệt 348–1.046. Trình duyệt tự thu gom bộ nhớ. Đây là phép quan sát theo vòng có tải lại trang, chưa đủ để kết luận về phiên chạy cả ngày.
- Trạng thái cuộn chỉ thuộc thanh mục hoặc bảng tương ứng. Dùng sự kiện thụ động và tối đa một lần cập nhật mỗi khung hình. Dùng ResizeObserver để đo khi thay đổi kích thước, không gắn IntersectionObserver cho từng dòng. Grid đã có memo, tránh dựng lại ô khi đổi chỉ dẫn cuộn. Hai biểu đồ bán hàng và thu mua dùng ba chuỗi và cùng dữ liệu trả về. Không thêm truy vấn số liệu, cache liên phiên hay thay đổi quyền.
- M4.2 mở và đổi ngày nhanh hơn ở lần đo này. Thời gian API cũng giảm dù không đổi câu truy vấn. Tải máy và trình duyệt giữa các lượt khác nhau nên chưa thể quy mức giảm cho mã giao diện. PDF tăng 28 ms ở P90, trong khoảng biến động của 10 lượt đo. Không suy rộng sang VPS. M8 cần đo lại sau triển khai demo.

## Hướng dẫn kiểm tra thủ công

1. Mở mục Báo cáo CEO bằng tài khoản CEO demo. Chọn 10/12, đối chiếu ba thẻ và mở chi tiết phân bổ. Chọn 03/12 xem thu mua, 13/11 xem tồn trống, rồi 01/10 kiểm tra trạng thái chưa có kế hoạch.
2. Chuyển Đà Nẵng và quay lại công ty. Đổi liên tiếp bộ lọc. Thử Tab, phím mũi tên và Enter, cuộn qua sáu mục và vuốt riêng bảng. Tại bảng năm, kiểm tra dấu âm, nhãn 2026 và dòng thụt vào. Chọn mục nhóm để xem phạm vi W001.
3. Thử bằng quản lý chi nhánh. Kiểm tra bộ lọc bị khóa, khoản tồn, thông báo, PDF, Excel và bản in chỉ trong phạm vi Đà Nẵng. Thử bằng nhân viên không có quyền xem báo cáo.
4. Dùng quy trình CI trên database riêng cho kịch bản đủ bốn nhóm. Xác nhận số bản hợp lệ cạnh bộ lọc và mở nguyên nhân chặn bản mới. Không chạy kịch bản tăng 1 đ trên bộ chuẩn.

## Điểm chờ xác nhận

- Anh Huỳnh xác nhận ngưỡng 85%, doanh thu bán tồn dự kiến, phạm vi nhập nội bộ, nhãn năm đặc biệt khi sang 2027, năm của mã tạm, cách hiểu “Không còn kinh doanh” và quy trình kiểm tra tồn âm. Xác nhận thêm tiền tố M, quy tắc HCM và ưu tiên khi chỉ lệch ngày theo ADR-018. Giữ các mặc định §25. Không tự phân loại 27 mã.
- M5 theo dõi phân bổ kế hoạch, quyền sửa và lịch sử, phê duyệt phân loại. M8 kiểm tra trên môi trường triển khai, thiết bị thực, phiên dài và bộ Office đích. Giai đoạn B đối chiếu chiết khấu, trả hàng, trạng thái phiếu, đơn mở, giá trị tồn và Excel cùng ngày. Những nội dung này chưa triển khai trong M4.2.

## Kiểm thử và đối chiếu đầu ra

- M4 đặt nền báo cáo theo bản phát hành. M4.1 thêm phân bổ, cảnh báo và kiểm tra hai kịch bản phân nhóm. M4.2 xử lý sáu vấn đề trong ma trận dưới đây. Kế hoạch trước khi sửa nằm tại `comparisons/criteria.md`. Tái hiện trên giao diện cũ bằng Playwright trong `logs/reproduce.log`.
- `make lint test` đạt Ruff, định dạng 122 tệp, mypy strict 118 tệp, ESLint, Prettier, TypeScript, 479 pytest và 19 Vitest. M4.1 có 470 pytest và 9 Vitest. Đã chạy riêng 329 ca golden và 5 kiểm tra trình chạy, đều nằm trong pytest cùng các kiểm thử thuộc tính. Còn cảnh báo Starlette về HTTPX khi dùng TestClient. Không thay thư viện trong mốc này.
- `make api-client` giữ nguyên schema TypeScript. Bản dựng Next.js production, Alembic check ở cả hai cấu hình, Compose dev và production, Gitleaks và kiểm tra khoảng trắng đã qua. Xem `logs/quality.log` và `logs/build3.log`.
- `make e2e` qua 10 kịch bản gồm 7 kịch bản trước đây và 3 kịch bản bổ sung. Có đủ sáu tài khoản demo. Chạy riêng 2 kịch bản đủ bốn nhóm. Xem `logs/e2e.log`, `logs/group.log`, `logs/group-verify.log`. So hai báo cáo có nhóm với tệp M4.1, cùng 608 dòng, 5.039 ô và cùng nội dung bảng nhóm trên màn hình (`logs/group-compare.log`).
- Chromium gọi API thật cục bộ 71 ngày × 5 phạm vi. Đối chiếu JSON với mô hình báo cáo rồi đọc toàn bộ ô trong DOM sau khi đổi bộ lọc. 57.283 dòng và 544.672 ô dữ liệu khớp. Xem `comparisons/scopes.cjs`, `comparisons/ui-checks/`, `logs/scopes.log` và `logs/ui-summary.log`.
- Từ cùng 355 mô hình báo cáo, dựng PDF và Excel bằng bộ xuất của ứng dụng. Đọc lại 554.257 ô kể cả trang tổng quan bằng openpyxl, so giá trị tiền nguyên đồng, tỷ lệ hiển thị, nhãn, dấu và ô trống. Trích văn bản 5.571 trang PDF qua PDFium, kiểm tra đủ số lần xuất hiện của 417.296 giá trị, không có dấu hiệu lỗi số. Phép đếm này không chứng minh vị trí từng ô PDF. Xem `comparisons/outputs.py`, `comparisons/output-checks/`, `logs/audit-outputs.log`.
- Tải qua giao diện và in bằng Chromium trong bảy trường hợp dưới đây. Kiểm tra tệp tại `exports/`, kết quả ở `logs/exports-final.log` và `logs/group-verify.log`. Đã xem trực quan các trang mẫu PDF, bản in và bản xem trước HTML dựng từ Excel. Đã kiểm tra tiếng Việt, tiêu đề, phân cấp và dấu âm. Chưa mở trên Microsoft Excel hoặc in giấy.

| Tiền tố trong exports | Phạm vi | Ngày dữ liệu | Tình huống |
|---|---|---|---|
| report, print | Công ty | 10/12 | PDF 24 trang, Excel 9 trang tính, bản in 22 trang. W001 và phân bổ |
| 2026-10-01 | Công ty | 01/10 | Chưa có kế hoạch, bản in 14 trang |
| 2026-11-30 | Công ty | 30/11 | Tháng đủ 30 ngày, bản in 38 trang |
| 2026-12-03 | Công ty | 03/12 | Thiếu tồn, bản in 15 trang |
| filtered | Đà Nẵng | 30/11 | Lọc chi nhánh, bản in 19 trang |
| group-ready | Công ty | 10/12 | Bốn nhóm sau BLOCK, bản #1 |
| group-dn | Quản lý Đà Nẵng | 10/12 | Bốn nhóm sau BLOCK, bản #1 trong phạm vi quyền |

## Nghiệm thu trên Chromium

Áp dụng cùng bộ kiểm tra ở từng kích thước. Kiểm tra ba KPI, mở và thu gọn cảnh báo, đổi ngày và chi nhánh, tiếp cận nút xuất, duyệt sáu mục, vị trí tiêu đề, cuộn ngang riêng, cuộn dọc, phím, focus và vuốt thanh mục khi có thể cuộn. Kiểm tra kích thước ô, vị trí cột sau cuộn ở đầu, giữa và cuối. Không có lỗi JavaScript hay phản hồi lỗi ngoài kịch bản chủ động. Xem `logs/e2e.log` và `comparisons/access.log`.

| Nhóm | Kích thước đã kiểm tra (px) | Kết quả từng kích thước |
|---|---|---|
| Điện thoại | 320×568, 360×800, 375×812, 390×844, 430×932 | PASS cả 5 |
| Điện thoại ngang | 844×390 | PASS |
| Máy tính bảng | 768×1024, 820×1080, 1024×768 | PASS cả 3 |
| Máy tính | 1280×720, 1366×768, 1440×900, 1536×864, 1920×1080 | PASS cả 5 |

Đã thử phóng trang 2 lần qua CDP và thu vùng bố trí xuống 720×450. Trong trạng thái mở cảnh báo và chọn nhóm, 26 cặp màu chữ và nền đo được có tỷ lệ tương phản tối thiểu 5,68∶1. Xem `logs/a11y.log`. Phép đo có giới hạn với chữ ẩn, nền phức tạp và thành phần vô hiệu hóa. Không chứng nhận toàn bộ WCAG.

## Tự đánh giá theo vai trò

- **CEO.** Ba thẻ đầu trang hiển thị doanh thu hoàn thành, dự kiến, thu mua và khoản thiếu theo ngày, đối chiếu được với bảng số liệu trên. Ngày 10/12, Hà Nội chậm bán hàng, Hồ Chí Minh chậm thu mua. Ngày 03/12, thu mua mới đạt 9,83% tháng nhưng bằng 101,56% tiến độ của 3 ngày, vượt 31.584.099 đ. Màu, nhãn và mức nhấn phân biệt hai mẫu số. Thấy số bản đang dùng kể cả khi có bản mới không phát hành được.
- **Quản lý chi nhánh.** Đối chiếu mục tiêu trên thẻ với bảng nhân viên và chênh lệch phân bổ có dấu. Nhãn chi nhánh theo bảng và bộ lọc khóa theo quyền. Khi W001 chặn nhóm, vẫn xem số tồn Đà Nẵng. Trên DB đủ nhóm, số tiền khớp giữa màn hình, tệp xuất và V1.
- **Người mới.** Mũi tên của thanh mục tách khỏi nút Trái và Phải của bảng. Mục đang xem có nền riêng, phím Tab đưa đến từng nút. Phân cấp nền, thụt lề và chú thích giúp đọc dòng con mà không cộng lặp. Ô trống do thiếu tồn khác 0 đ, dấu “—” thay tỷ lệ không xác định. Thẻ nhóm giải thích nguyên nhân và hướng xử lý. Có thể chạm để đọc số liệu và mở Xuất báo cáo trên điện thoại.

Đây là tự đánh giá của người triển khai dựa trên tương tác và ảnh, chưa phải phản hồi sử dụng của doanh nghiệp.

## Ma trận nghiệm thu M4.2

Đường dẫn rút gọn dùng thư mục `screens/` cho ảnh PNG và `logs/` cho nhật ký. PASS giới hạn ở cấu hình và phép kiểm tra đã nêu. FAIL dùng khi kỳ vọng không đạt. Các điểm chờ xác nhận giữ nguyên mặc định nghiệp vụ.

| Mã tiêu chí | Vấn đề ban đầu | Nguyên nhân gốc | Giải pháp | Kiểm thử | Ảnh hoặc log chứng minh | Kết quả | Vấn đề còn tồn tại |
|---|---|---|---|---|---|---|---|
| 01 | Thiếu kế hoạch vẫn ghi cần đạt | Vẽ chú thích theo ngày, độc lập với mẫu số | Chỉ vẽ theo tỷ lệ có nghĩa trên từng dòng. Phân biệt thiếu, 0, chưa phát sinh và thiếu một phần | pytest, Vitest, Playwright, tệp xuất | reproduce.log, no-plan.png, blocked.png | PASS | Giữ quy tắc tổng khi thiếu thành phần |
| 02 | Nhìn như chọn III khi ở I | Ở 390 px hover và focus đều có nền RGB(229,240,255), thiếu trạng thái mục hiện hành | Tách gạch dưới, viền focus, nền active và aria-current. Đo vùng sticky, tự đưa mục vào tầm nhìn | Sáu mục, phím, vuốt, cuộn và đổi bộ lọc | reproduce.log, navigation-mobile-active.png, e2e.log | PASS | Thiết bị mô phỏng |
| 03 | Thẻ nhóm bị khuất cuối trang | Khối cuối chỉ cao 90 px, bắt đầu tại y=734 trên màn hình cao 900 | Thẻ nêu nguyên nhân, phạm vi, hướng xử lý và số tồn hợp lệ theo quyền | W001, C073, cả hai, thiếu tồn, rỗng, bốn nhóm, hai vai trò | group.png, group-390.png, group-ready.png, group-dn.png, a11y.log | PASS | C073 riêng kiểm bằng phản hồi mô phỏng |
| 04 | 9,83% đỏ và 101,56% xanh dễ nhầm | Hai mẫu số được nhấn như nhau | Giữ chữ màu §8.4, chỉ nhấn nền tiến độ ngày. Có nhãn chữ, số tiền và chú thích | 0, 84,99, 85, 85,01, 99,99, 100, 100,01 và trên 100%, thiếu và mẫu 0 | kpi-ahead-of-schedule.png, kpi-behind-schedule.png, quality.log | PASS | Không đổi ngưỡng |
| 05 | Tên mục và bảng khác nhau, lộ ký hiệu kỹ thuật | Nhãn riêng từng đầu ra | Dùng tiêu đề và chú thích từ báo cáo, ẩn ký hiệu §10, diễn giải các từ viết tắt | Web, PDF, Excel và in | warnings.png, purchase.png, exports-final.log | PASS | Giữ mã gốc để đối chiếu |
| 06 | Dễ cộng lặp hoặc hiểu sai nhãn và tồn âm | Hai cách phân tổ, dòng chi tiết duy nhất bằng dòng tổng, ngoại lệ DN_CU | Phân cấp, giải thích năm và người, giữ dấu và giá trị | Truy nguồn qua V1 và bản chụp đến từng ô | inventory-special-labels.png, buyer.png, comparisons/special.txt | PASS | Nguyên nhân tồn âm thực tế cần doanh nghiệp xác minh |
| 07 | Che số và mất ngữ cảnh khi cuộn | Cột tên cố định có thể che một phần cột kế tiếp | Dừng theo cột, chỉ dẫn hai chiều và phạm vi chi nhánh | 14 kích thước, tên dài, âm, 0 và số lớn | table-scroll-left.png, table-scroll-right.png, comparisons/access.log | PASS | Kiểm tra tại vị trí dừng cuộn |
| 08 | Đổi nhanh bộ lọc, lỗi tải và xuất | Phản hồi có thể về khác thứ tự, bộ lọc biến mất khi tải | Giữ điều khiển, hủy yêu cầu cũ, gỡ số liệu cũ, báo lỗi và cho thử lại | Trì hoãn, đổi liên tiếp, 404, 422, 403 | e2e.log, repeat-polish.log | PASS | Lỗi chủ động tách khỏi kết quả đo |
| 09 | Rủi ro đổi số tiền | Cùng dữ liệu được trình bày qua nhiều lớp | So với M4.1, SQL V1, API và DOM | 355 tổ hợp, 1.349 kết quả kiểm tra | v1.log, compare-after.log, ui-summary.log | PASS | Chỉ dữ liệu demo |
| 10 | Nhầm chặn bảng với chặn phát hành | Hai cấp chặn có phạm vi khác nhau | Nêu bản đang dùng và bản bị chặn | Lệch 1 đ, công ty và quản lý | blocked-390.png, group-verify.log, group-compare.log | PASS | Bốn nhóm chỉ trên DB riêng |
| 11 | Sai lệch tệp xuất và bản in | Phân trang, định dạng số và nhãn | Dùng chung dữ liệu đã lọc, tăng chiều cao dòng, lặp cột tên Excel | Kiểm tự động và xem mẫu | audit-outputs.log, exports-final.log, preview.log | PASS | Kiểm vị trí PDF bằng mẫu |
| 12 | Nguy cơ chậm khi cuộn và tải | Nhiều dòng và nhiều sự kiện | Tách trạng thái cuộn, dùng lại lưới, đo theo yêu cầu | 30 vòng, 10 PDF và 10 Excel | performance.log, benchmarks/metrics.json | PASS | P90 PDF tăng 28 ms |
| 13 | Rủi ro hồi quy và ghi đè ảnh | Dùng chung đường dẫn qua các mốc | Thư mục mới, kiểm tra SHA-256 | 37 ảnh cũ, 44 ảnh mới, lint và test | sha.log, comparisons/m42.sha256, quality.log | PASS | Ảnh chỉ ở máy phát triển |
| 14 | Mặc định kinh doanh | §25 và ADR-018 còn điểm mở | Giữ cấu hình | Đối chiếu quy tắc hiện tại | Mục điểm chờ xác nhận | Chờ xác nhận nghiệp vụ | Anh Huỳnh |
| 15 | Tương thích môi trường đích | Chưa có thiết bị và phần mềm đích trong môi trường kiểm tra | Dùng Chromium, PDFium và openpyxl | Chưa dùng Office gốc, máy in hay điện thoại vật lý | Phạm vi kiểm tra nêu trên | Chưa kiểm chứng | Theo dõi M8 |
| 16 | Phân loại, quản trị kế hoạch, triển khai | Các mốc sau phụ trách | Không thêm nút giả, không đổi dữ liệu | Không chạy | Kế hoạch Giai đoạn A | Ngoài phạm vi M4.2 | M5 và M8 |

## Danh mục 44 ảnh nghiệm thu

Mỗi tệp nằm trong `data/m4/refinement-v2/screens/`. Ngày dữ liệu thuộc năm 2026. Bộ chuẩn dùng DB demo, bộ riêng dùng DB kiểm thử bốn nhóm sau khi nháp #2 bị BLOCK. Hai ảnh KPI là ảnh chụp trực tiếp thẻ 387×239 px trong khung 1440×900. Đã mở xem từng ảnh. Có 44 SHA-256 khác nhau. Đối chiếu lại 14 ảnh M4 và 23 ảnh M4.1 với `comparisons/before.sha256`.

| STT | Tệp | Khung nhìn | Ngày | Vai trò | Bộ | Nội dung |
|---:|---|---|---|---|---|---|
| 01 | `ceo-320.png` | 320×568 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 02 | `ceo-390.png` | 390×844 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 03 | `ceo-430.png` | 430×932 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 04 | `ceo-768.png` | 768×1024 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 05 | `ceo-820.png` | 820×1080 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 06 | `ceo-1024.png` | 1024×768 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 07 | `ceo-1366.png` | 1366×768 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 08 | `ceo-1440.png` | 1440×900 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 09 | `ceo-1920.png` | 1920×1080 | 10/12 | CEO | Chuẩn | Ba KPI và biểu đồ |
| 10 | `warnings.png` | 1440×900 | 10/12 | CEO | Chuẩn | Phân bổ kế hoạch |
| 11 | `warnings-390.png` | 390×844 | 10/12 | CEO | Chuẩn | Phân bổ kế hoạch |
| 12 | `blocked.png` | 1440×900 | 10/12 | CEO | Riêng | Nháp #2 bị chặn, giữ #1 |
| 13 | `blocked-390.png` | 390×844 | 10/12 | CEO | Riêng | Nháp #2 bị chặn, giữ #1 |
| 14 | `no-plan.png` | 1440×900 | 01/10 | CEO | Chuẩn | Chưa có kế hoạch |
| 15 | `no-plan-390.png` | 390×844 | 01/10 | CEO | Chuẩn | Chưa có kế hoạch |
| 16 | `gap-2026-11-13.png` | 1440×900 | 13/11 | CEO | Chuẩn | Thiếu bản chụp tồn |
| 17 | `gap-2026-12-03.png` | 1440×900 | 03/12 | CEO | Chuẩn | Thiếu bản chụp tồn |
| 18 | `detail.png` | 1440×900 | 10/12 | CEO | Chuẩn | I. Mua bán |
| 19 | `detail-390.png` | 390×844 | 10/12 | CEO | Chuẩn | I. Mua bán |
| 20 | `detail-820.png` | 820×1080 | 10/12 | CEO | Chuẩn | I. Mua bán |
| 21 | `purchase.png` | 1440×900 | 10/12 | CEO | Chuẩn | II. Thu mua |
| 22 | `purchase-390.png` | 390×844 | 10/12 | CEO | Chuẩn | II. Thu mua |
| 23 | `purchase-820.png` | 820×1080 | 10/12 | CEO | Chuẩn | II. Thu mua |
| 24 | `sales.png` | 1440×900 | 10/12 | CEO | Chuẩn | III. Bán hàng |
| 25 | `sales-390.png` | 390×844 | 10/12 | CEO | Chuẩn | III. Bán hàng |
| 26 | `sales-820.png` | 820×1080 | 10/12 | CEO | Chuẩn | III. Bán hàng |
| 27 | `year.png` | 1440×900 | 10/12 | CEO | Chuẩn | IV. Tồn kho theo năm nhập |
| 28 | `year-390.png` | 390×844 | 10/12 | CEO | Chuẩn | IV. Tồn kho theo năm nhập |
| 29 | `year-820.png` | 820×1080 | 10/12 | CEO | Chuẩn | IV. Tồn kho theo năm nhập |
| 30 | `buyer.png` | 1440×900 | 10/12 | CEO | Chuẩn | Theo người thu mua |
| 31 | `buyer-390.png` | 390×844 | 10/12 | CEO | Chuẩn | Theo người thu mua |
| 32 | `group.png` | 1440×900 | 10/12 | CEO | Chuẩn | W001 chặn bảng nhóm |
| 33 | `group-390.png` | 390×844 | 10/12 | CEO | Chuẩn | W001 chặn bảng nhóm |
| 34 | `group-ready.png` | 1440×900 | 10/12 | CEO | Riêng | Đủ nhóm, công ty |
| 35 | `group-dn.png` | 1440×900 | 10/12 | Quản lý Đà Nẵng | Riêng | Đủ nhóm, Đà Nẵng |
| 36 | `navigation-mobile-start.png` | 390×844 | 10/12 | CEO | Chuẩn | Đầu thanh mục |
| 37 | `navigation-mobile-end.png` | 390×844 | 10/12 | CEO | Chuẩn | Cuối thanh mục sau vuốt |
| 38 | `navigation-mobile-active.png` | 390×844 | 10/12 | CEO | Chuẩn | Đang xem tồn kho |
| 39 | `table-scroll-left.png` | 390×844 | 10/12 | CEO | Chuẩn | Cuộn bảng về đầu |
| 40 | `table-scroll-right.png` | 390×844 | 10/12 | CEO | Chuẩn | Cuộn bảng về cuối |
| 41 | `inventory-special-labels.png` | 1920×1080 | 10/12 | CEO | Chuẩn | Năm đặc biệt và số âm |
| 42 | `kpi-ahead-of-schedule.png` | 1440×900 | 03/12 | CEO | Chuẩn | Thu mua vượt tiến độ |
| 43 | `kpi-behind-schedule.png` | 1440×900 | 10/12 | CEO | Chuẩn | Doanh thu hoàn thành chậm |
| 44 | `export-menu-mobile.png` | 390×844 | 10/12 | CEO | Chuẩn | Các thao tác xuất |

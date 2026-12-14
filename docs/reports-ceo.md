# Báo cáo quản trị CEO

## Cách xem

1. Làm theo [hướng dẫn khởi động](../README.md#chạy-demo-cục-bộ). Đợi lệnh tạo dữ liệu hoàn tất. Mở [Tổng quan](http://localhost:3000/tong-quan), đăng nhập và chọn **Báo cáo CEO**.
2. Kiểm tra ngày lũy kế, phạm vi, mã bản phát hành và cảnh báo trước khi đọc số liệu. **Ngày báo cáo** là ngày thực hiện theo giờ Việt Nam. **Ngày dữ liệu** quyết định tháng, số ngày đã qua và các giao dịch được tính.
3. Chọn ngày dữ liệu và chi nhánh. Di chuột hoặc dùng bàn phím để đọc giải thích ở thẻ KPI. Vạch trên biểu đồ thể hiện tiến độ thời gian. Bảng rộng cuộn trong khung riêng. Dùng liên kết phía trên khối I để nhảy đến từng bảng.
4. Dùng nút **In** của báo cáo để chuẩn bị bản A4. Chọn **Xuất PDF** nếu cần gửi bản cố định, **Xuất Excel** nếu cần đối chiếu. Nếu đã có bản mới thay thế khi đang xem, tải lại trước khi xuất.
5. Khi gặp BLOCK, đối chiếu ngày và mã kiểm tra. Bản đang xem là bản hợp lệ. Admin có thể chọn **Chạy lại** ở cuối báo cáo toàn công ty. **Phát hành có cảnh báo** chỉ áp dụng khi có WARN. Cả hai thao tác đều tạo bản nháp từ nguồn đã lưu và chạy lại cổng kiểm tra.

## Đối chiếu đặc tả

| Mục | Cách thực hiện | Bằng chứng có thể chạy lại |
|---|---|---|
| §8.1 | Chọn một lần phát hành cho mỗi ngày. Chỉ tồn kho dùng nhiều ngày, theo ID đã chốt. Dùng múi giờ Asia/Ho_Chi_Minh. | `test_not_double_count_and_history`, `test_historical_rerun_does_not_replace_latest_notice` |
| §8.2 | Doanh thu là tổng dòng hoàn thành gồm trả hàng âm. Dự kiến cộng đơn chờ. Thu mua dùng giá trị thuần. Loại điều chuyển theo §7. | `verify_demo_reports.py` đọc riêng V1, giá bán từ danh mục cùng Kiot và lịch sử tồn. |
| §8.3.0–2 | Tiêu đề, nguồn, thông báo, KPI, tiến độ bán và mua cho từng phạm vi được phép. | `report.e2e.ts`, `platform.e2e.ts` và trang Tổng quan trong Excel |
| §8.3.I | Bán và mua theo chi nhánh, hàng mới, hàng cũ, kế hoạch và tiến độ. | C015, C017 và SQL theo ngày, chi nhánh, trạng thái |
| §8.3.II | Mua cũ theo người, mua mới theo NCC. Bảng riêng cho nhập nội bộ. Doanh số dự kiến của hàng mua bằng tổng số lượng nhân giá bán, LNG là phần chênh giữa dự kiến và thu mua chia dự kiến. Thiếu giá thì để trống kết quả phụ thuộc. | Đối chiếu từng người, NCC, số tiền và đơn giá theo mã. Tỷ lệ cấp cha tính lại từ tổng. |
| §8.3.III | Sales theo nhân viên từ V1 và bảng điều chuyển bị loại. | C012, C016, E020, E025, đối chiếu từng nhân viên và trạng thái |
| §8.3.IV | Tồn theo nhãn năm, người, nhóm. Ngày mới nhất ở trái. Thiếu ảnh chụp để trống. Các nhãn năm được giữ riêng. | SQL trên 71 ngày, kiểm thử lịch sử và `test_complete_groups_and_gap` |
| §8.3 xuất | Bản in và PDF A4 dọc, tồn A4 ngang, lặp tiêu đề và chia dải ngày. Excel có tổng quan và tám bảng. | `verify_exports.py` đọc chính tệp tải trong Chromium. |
| §8.4 | Tỷ lệ trên thẻ và cột so thời gian dùng ngưỡng 85% và 100%. Không có tỷ lệ thì không tô. | `test_thresholds` thử ngay dưới, bằng và trên cả hai ngưỡng. |
| §8.5 | Worker lúc 06:00 xử lý hôm trước. Thông báo phát hành trong ứng dụng. Khi thiếu nguồn hoặc có lỗi toàn cục, giữ bản cũ. | `test_daily_source_and_alert`, `test_one_dong_preserves_views_and_exports`, Playwright với DB cách ly |

Kế hoạch chi nhánh được cộng thành kế hoạch công ty. Kế hoạch nhân viên được so riêng, chênh lệch chỉ cảnh báo theo §10. Tháng 10 không có kế hoạch. Cần đạt bằng kế hoạch nhân số ngày lũy kế chia số ngày trong tháng. Tỷ lệ so thời gian dùng trực tiếp kết quả nhân số ngày trong tháng chia tích của kế hoạch và ngày lũy kế. Chia cho 0 hoặc thiếu mẫu số hiển thị “—”. Tính tiền bằng số nguyên và Decimal. Trình duyệt nhận chuỗi thập phân, chỉ làm tròn khi trình bày. Excel lưu giá trị số và từ chối tiền từ 16 chữ số để tránh sai số.

## API và quyền

| Phương thức và đường dẫn | Yêu cầu |
|---|---|
| GET `/api/reports/notice` | Ngày mới nhất thuộc phạm vi xem. Admin và kỹ thuật có quyền trạng thái nhận mã lỗi. |
| GET `/api/reports/ceo` | Tùy chọn `day` dạng YYYY-MM-DD, `branch` và `run_id`. Mặc định lấy ngày đã phát hành gần nhất đủ kiểm tra. |
| GET `/api/reports/ceo/{kind}` | `kind` là `print`, `pdf` hoặc `xlsx`. Bắt buộc ngày và ID đang xem, cùng bộ lọc chi nhánh. In nhận dữ liệu đã kiểm quyền để dựng bản in. |
| POST `/api/reports/ceo` | Cần CSRF, `day`, `run_id`, `action` là `rerun` hoặc `accept`. Chỉ admin toàn công ty có quyền phát hành. |

- CEO và admin xem toàn bộ, quản lý Đà Nẵng chỉ xem DN_CU và DN_MOI. Thu mua, Sales và nhân viên không có quyền xem báo cáo tổng hợp. Phạm vi bắt buộc cho phép toàn bộ nhân viên trong đơn vị, có mô-đun Quản trị, quyền xem mua và giá vốn.
- Bộ lọc SQL giao với quyền chi nhánh và Kiot. Cờ kế hoạch và biên lợi nhuận kiểm riêng. Nếu chỉ có quyền theo Kiot thì ẩn kế hoạch cấp chi nhánh. In và xuất cần quyền xuất dữ liệu. Tác vụ được ghi nhật ký. Phản hồi báo cáo dùng `private, no-store`.
- Không đủ quyền trả 403. Không có bản hợp lệ trả 404. Bản đã thay đổi hoặc không được xác nhận cảnh báo trả 409. [ADR-019](adr/ADR-019.md) mô tả lưu trữ và cách nâng cấp dữ liệu M3.

## Kiểm tra lại

Dùng DB demo riêng theo README. Để trống cổng 3000 và 8000 cho Playwright. Cấu hình mật khẩu demo qua môi trường an toàn cho phép đo, cùng mật khẩu đã dùng khi khởi tạo. Không ghi mật khẩu vào lịch sử lệnh.

```bash
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
make lint test
make demo-seed
(cd backend && uv run --locked python -m app.demo.stats)
make demo-seed
(cd backend && uv run --locked python -m app.demo.stats)
(cd backend && uv run --locked python tests/verify_demo_reports.py)
(cd frontend && pnpm build)
make e2e
(cd backend && uv run --locked python tests/verify_exports.py)
(cd backend && uv run --locked python tests/measure_reports.py)
(cd frontend && MEASURE_REPORT=1 pnpm exec playwright test measure.e2e.ts)
```

Ảnh trong `data/m4/screens/`, số đo trong `data/m4/metrics.json`, `data/m4/raw.json`, `data/m4/exports.json`. Thư mục này không vào Git. Kịch bản `block_demo_report.py` chỉ dành cho bản sao dùng một lần trong kiểm thử. Không chạy trên DB làm việc.

## Điểm cần xác nhận

⚠️ TODO(verify) §25.5 ẩn dự báo bán tồn kho cho đến khi có công thức, §25.6 mặc định loại nhập nội bộ và §25.10 ngưỡng vàng 85%. Quy tắc HCM, nhãn năm Đà Nẵng, mã tạm và ngày khác nhau trong cùng năm tiếp tục theo M2 và [ADR-018](adr/ADR-018.md). Chỉ dùng dữ liệu giả lập. Không có kế hoạch cho từng NCC mới theo §10.

## Đối chiếu demo ngày 10/12/2026

Tất cả số tiền trong bảng là đồng. Đây là kết quả đo của seed 2026. Khi thay nguồn, báo cáo đọc lại bản phát hành thuộc phạm vi quyền.

| Chỉ tiêu | V1 | API | Giao diện | PDF | Excel | Lệch |
|---|---:|---:|---:|---:|---:|---:|
| Hoàn thành | 10.887.256.770 | 10.887.256.770 | 10.887.256.770 | 10.887.256.770 | 10.887.256.770 | 0 |
| Chưa hoàn thành | 568.655.900 | 568.655.900 | 568.655.900 | 568.655.900 | 568.655.900 | 0 |
| Nếu hoàn thành | 11.455.912.670 | 11.455.912.670 | 11.455.912.670 | 11.455.912.670 | 11.455.912.670 | 0 |
| Thu mua thuần | 6.376.839.120 | 6.376.839.120 | 6.376.839.120 | 6.376.839.120 | 6.376.839.120 | 0 |
| Bán dự kiến của hàng mua | 11.201.930.000 | 11.201.930.000 | 11.201.930.000 | 11.201.930.000 | 11.201.930.000 | 0 |
| Tồn kho | 33.114.461.760 | 33.114.461.760 | 33.114.461.760 | 33.114.461.760 | 33.114.461.760 | 0 |
| Tồn trên 180 ngày | 9.968.459.320 | 9.968.459.320 | 9.968.459.320 | 9.968.459.320 | 9.968.459.320 | 0 |

- Phạm vi toàn công ty, lũy kế từ 01/12, riêng tồn là cuối ngày. Truy vấn SQL trực tiếp theo ID đã phát hành. Đối chiếu lại bằng `verify_demo_reports.py` trên 71 ngày và `verify_exports.py` sau Playwright. Trên 180 ngày dùng ngày nhập, dự phòng ngày tạo của đúng Kiot và mã hàng. Doanh thu cả kỳ 76.133.909.960 đồng khi chỉ lấy giao dịch đúng ngày chứng từ.
- 355 phần chi tiết, 200 phần kế hoạch. Có 69 ngày chụp tồn. Ngày 13/11 và 03/12 để trống. W001 áp dụng 71 ngày, C073 đạt cả 71. Còn 27 mã chờ phân loại. Đã thử xung đột C073 và trường hợp đủ bốn nhóm trên tập kiểm thử riêng.
- Bản sao cách ly thêm 1 đồng ở bán. Bản #73 bị chặn bởi C001, C010–C012, C015–C017 và C022. Giữ bản #72 cho UI, in, PDF và Excel. Kiểm thử tích hợp cũng thử −1 đồng, thiếu nhóm, từ chối cả bốn đường đọc bản lỗi, rồi chạy lại và phát hành bản hợp lệ. E020 phát hiện bốn ô chênh mặc dù tổng chung vẫn đúng.
- Playwright qua sáu tài khoản cùng luồng báo cáo. Đã thử 1366×768, 1440×900, 1920×1080, 820×1080 và 390×844. Bảng I, II và Sales hiển thị đủ cột ở ba độ rộng desktop. Bảng ngày cuộn trong khung.
- Khi có thông báo BLOCK đã đọc lại PDF 24 trang, bản in 22 trang và chín sheet Excel. Đối chiếu cả bộ lọc Đà Nẵng ngày 30/11, PDF 19 trang. Xem trực quan bằng Chromium, pypdfium2 và bản xem trước dựng từ ô, màu và định dạng đọc bằng openpyxl. Chưa mở bằng Microsoft Excel trên Windows.

## Thời gian đo ngày 14/12/2026

Ubuntu WSL2, 8 CPU logic, 5,7 GiB RAM, PostgreSQL 16 Docker, 688.144 dòng V1, 71 ngày, Next.js production, Chromium 1440×900 và một phiên CEO qua localhost. Đơn vị ms. Mỗi vòng mở mới trang ngày 10/12 rồi đổi lần lượt bốn chi nhánh, về công ty và đổi sang 30/11. Có 30 vòng liên tiếp. API đo bằng thời gian đến hết phản hồi. Giao diện đo từ lúc bắt đầu thao tác đến khi có bảng tồn và thêm hai khung hình. Mỗi tệp đo 10 lượt qua API đã xác thực tới khi nhận đủ nội dung.

Bộ nhớ đệm HTTP tắt qua Playwright, phản hồi báo cáo dùng no-store. PostgreSQL và hệ điều hành đã có dữ liệu trong bộ nhớ sau seed. Lần đầu là mẫu đầu tiên của từng kịch bản trong phiên này. Phân vị dùng thứ hạng làm tròn lên. Thời gian SQL là tổng 7 lần thực thi qua trình điều khiển theo sự kiện SQLAlchemy trong mỗi lần dựng báo cáo, đo riêng với cùng tài khoản.

| Kịch bản | Mẫu | Lần đầu | Trung bình | p50 | p90 | p95 | Lớn nhất |
|---|---:|---:|---:|---:|---:|---:|---:|
| SQL toàn công ty | 30 | 21 | 20 | 18 | 21 | 37 | 40 |
| Mở báo cáo · API | 30 | 143 | 195 | 170 | 279 | 400 | 457 |
| Mở báo cáo · giao diện | 30 | 534 | 828 | 564 | 1091 | 1614 | 3787 |
| Đà Nẵng · API | 30 | 174 | 133 | 125 | 197 | 200 | 250 |
| Đà Nẵng · giao diện | 30 | 327 | 275 | 254 | 393 | 434 | 444 |
| Hà Nội · API | 30 | 86 | 134 | 114 | 183 | 346 | 400 |
| Hà Nội · giao diện | 30 | 165 | 239 | 213 | 343 | 459 | 531 |
| Quy Nhơn · API | 30 | 61 | 103 | 83 | 162 | 203 | 221 |
| Quy Nhơn · giao diện | 30 | 115 | 192 | 173 | 279 | 296 | 297 |
| Hồ Chí Minh · API | 30 | 71 | 118 | 102 | 176 | 263 | 266 |
| Hồ Chí Minh · giao diện | 30 | 135 | 220 | 204 | 299 | 396 | 432 |
| Về tổng công ty · API | 30 | 161 | 183 | 174 | 258 | 294 | 318 |
| Về tổng công ty · giao diện | 30 | 545 | 392 | 333 | 545 | 658 | 881 |
| Ngày 30/11 · API | 30 | 392 | 328 | 312 | 413 | 489 | 586 |
| Ngày 30/11 · giao diện | 30 | 782 | 815 | 561 | 1199 | 1915 | 4851 |
| PDF | 10 | 1447 | 1070 | 822 | 1447 | 1763 | 1763 |
| Excel | 10 | 977 | 994 | 865 | 1471 | 1763 | 1763 |

p90 của mọi kịch bản đều dưới 3.000 ms. Có lượt đơn lẻ vượt 3 giây khi mở trang và khi chuyển sang tháng có 30 cột tồn. Số đo phụ thuộc máy và tải cục bộ. Chưa đo trên máy chủ triển khai.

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
| §8.3.III | Bán hàng theo nhân viên từ V1 và bảng điều chuyển bị loại. | C012, C016, E020, E025, đối chiếu từng nhân viên và trạng thái |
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

Ảnh và số đo M4 giữ nguyên trong `data/m4/`. Riêng M4.1, xem `data/m4/refinement/screens/`, `metrics.json`, `raw.json` và `exports.json` trong thư mục `data/m4/refinement/`. Thư mục này không vào Git. Kịch bản `block_demo_report.py` chỉ dành cho bản sao dùng một lần trong kiểm thử. Không chạy trên DB làm việc.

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

## M4.2 · Cách đọc báo cáo sau nghiệm thu

- Chọn Ngày dữ liệu và chi nhánh. **Còn thiếu** là phần chênh giữa mốc cần đạt và kết quả. **Vượt tiến độ** là phần kết quả cao hơn mốc đó. Mốc cần đạt dùng số ngày trong tháng tương ứng. Không có kế hoạch thì tỷ lệ và chênh lệch hiện dấu “—”. Thanh liền biểu thị hoàn thành, thanh kẻ sọc biểu thị dự kiến. Đặt chuột hoặc chuyển tiêu điểm bằng Tab để xem số tiền và tỷ lệ.
- Mở **Xem chi tiết** để xem nguyên nhân và phạm vi. Chênh lệch phân bổ bằng tổng kế hoạch cá nhân trừ kế hoạch chi nhánh. Dấu dương nghĩa là giao cho nhân viên nhiều hơn. Bán hàng so với tổng hàng mới và cũ. Thu mua chỉ so với hàng cũ vì hàng mới theo nhà cung cấp. Kế hoạch toàn công ty vẫn là tổng kế hoạch chi nhánh. Tại M5, lưới nhập và nhập tệp cần giữ hai cấp, cảnh báo trước lưu và lưu lịch sử, giữ kế hoạch của các bản đã phát hành.
- W001 chặn riêng tồn theo nhóm khi còn sản phẩm chờ phân loại. C073 báo xung đột giữa tên và nhóm. Khi bản mới bị chặn toàn bộ, chọn **Xem nguyên nhân**. Xem mã bản hợp lệ bên cạnh ngày dữ liệu trước khi in hoặc tải tệp.
- Trên điện thoại, chọn **Xuất báo cáo** để in hoặc tải PDF, Excel. Mở biểu tượng tài khoản ở thanh trên cùng để đăng xuất. Vuốt thanh mục hoặc dùng hai nút mũi tên. Mục nền xanh theo phần đang xem. Có thể dùng Tab, phím trái, phải, Home, End và Enter. Trong bảng, nhấn **Trái** hoặc **Phải** để xem thêm cột. Cột tên và hàng tiêu đề giữ nguyên khi cuộn.
- Một dòng “Hàng mới” có thể có một dòng con bằng đúng tổng cha. “Chi tiết hàng mới” trình bày nhãn năm của loại hàng mới. “Không chia theo người” cho biết loại hàng mới được tổng hợp chung theo quy tắc thu mua. Khi đối chiếu, cộng các dòng con cùng cấp một lần. “Không còn kinh doanh” giữ nguyên mã nghiệp vụ `Không còn KD`.

### Đọc KPI và bảng

- **Kế hoạch tháng** là mục tiêu của cả tháng. **Cần đạt đến ngày dữ liệu** lấy theo số ngày đã qua. Tỷ lệ so với tiến độ dưới 85% hiện “Chậm tiến độ”, từ 85% đến dưới 100% hiện “Đang bám sát tiến độ”. Đúng 100% là “Đúng tiến độ”. Cao hơn 100% là “Vượt tiến độ”. Dùng tỷ lệ gốc trước khi làm tròn. Cả hai tỷ lệ trên KPI giữ màu §8.4. Chỉ tỷ lệ tiến độ được nhấn nền. Ví dụ ngày 03/12, thu mua đạt 9,83% kế hoạch tháng và 101,56% tiến độ do mới qua 3/31 tháng.
- Chỉ vẽ vạch trên dòng có tỷ lệ. Khi thiếu một thành phần kế hoạch, tổng phụ thuộc chưa xác định. Các dòng đủ kế hoạch vẫn có tỷ lệ riêng. Kế hoạch bằng 0 hiện số tiền 0 và tỷ lệ “—”. Thực hiện bằng 0 với kế hoạch dương hiện 0%. Không suy kế hoạch từ phân bổ nhân viên. Phạm vi bị giới hạn quyền xem kế hoạch không dùng số liệu toàn công ty để bù.
- **I. Mua bán** tách doanh thu hoàn thành (đã trừ hàng trả) và doanh thu dự kiến (cộng đơn chưa hoàn thành). **II. Thu mua** dùng giá trị thuần. LNG là tỷ suất lợi nhuận gộp dự kiến. **III. Bán hàng** phân theo nhân viên. Điều chuyển nội bộ được tách khỏi doanh thu. Nhập nội bộ có bảng riêng và mặc định được loại khỏi thu mua.
- **IV. Tồn kho** gồm tồn kho theo năm nhập, theo người thu mua và theo nhóm sản phẩm. Ô trống do thiếu bản chụp khác với 0 đ. “Không xác định” dùng cho năm, “Chưa xác định” dùng cho người, “Chưa phân loại” dùng cho nhóm. Giữ nguyên số âm. Tại nguồn hàng cũ Đà Nẵng, “2026 - Hàng mới” vẫn thuộc hàng cũ theo R19/R36. Dòng này khác năm 2026 và khác loại hàng mới.
- [Nghiệm thu M4.2](m4-2-nghiem-thu.md) dùng thư mục riêng `data/m4/refinement-v2/`. Ảnh trong `screens/`, tệp tải và bản in trong `exports/`, số đo trong `benchmarks/`, nhật ký trong `logs/`, đối chiếu trong `comparisons/`. Các tệp này được Git bỏ qua.

### Đối chiếu phân bổ theo §10

Trong bộ demo chuẩn, tháng 10 không có kế hoạch. Tháng 11 và 12 dùng dữ liệu V1 đã loại giao dịch nội bộ tại 30/11 và 10/12. Hàm `plans` trong `backend/app/demo/generator.py` tính mục tiêu từng dòng theo doanh số đã hoàn thành hoặc mua thuần, quy đổi đủ tháng rồi luân phiên hệ số 90%, 110% và 145% theo thứ tự cấp, chi nhánh, mảng và tên. Hệ số tạo các mức tiến độ mẫu theo §18. Cấp cá nhân và chi nhánh nhận hệ số độc lập nên có chênh lệch. Không có giá trị chênh cố định trong bộ sinh. Các hệ số này chỉ sinh kế hoạch mẫu, không dùng để tính báo cáo.

Kết quả SQL từ `plan_month` theo tháng và chi nhánh, đơn vị đồng. Cột chênh là tổng cá nhân trừ chi nhánh.

| Tháng | Chi nhánh | Kế hoạch bán | Tổng người bán | Chênh bán | Kế hoạch mua cũ | Tổng người mua | Chênh mua cũ |
|---|---|---:|---:|---:|---:|---:|---:|
| 11/2026 | DN | 17.777.799.833 | 17.932.571.767 | +154.771.934 | 4.591.059.616 | 4.783.826.713 | +192.767.097 |
| 11/2026 | HCM | 4.259.610.568 | 4.392.873.933 | +133.263.365 | 2.596.311.463 | 1.963.714.845 | -632.596.618 |
| 11/2026 | HN | 14.422.889.973 | 11.965.002.027 | -2.457.887.946 | 3.954.298.788 | 4.937.399.429 | +983.100.641 |
| 11/2026 | QN | 2.557.778.441 | 2.984.524.085 | +426.745.644 | 1.041.353.159 | 1.020.642.835 | -20.710.324 |
| 12/2026 | DN | 18.788.859.712 | 19.036.294.696 | +247.434.984 | 5.240.870.090 | 5.543.129.816 | +302.259.726 |
| 12/2026 | HCM | 4.561.106.764 | 4.746.711.468 | +185.604.704 | 2.708.254.266 | 2.092.305.363 | -615.948.903 |
| 12/2026 | HN | 14.477.157.105 | 12.105.440.151 | -2.371.716.954 | 4.515.486.632 | 5.707.214.765 | +1.191.728.133 |
| 12/2026 | QN | 2.791.088.998 | 3.179.013.215 | +387.924.217 | 1.316.342.385 | 1.348.354.700 | +32.012.315 |

### Kiểm tra hai trạng thái tồn theo nhóm

Kịch bản chuẩn giữ nguyên 27 sản phẩm chờ phân loại. W001 chặn riêng bảng nhóm. C073 đạt nên phần giải thích chỉ nêu W001. Cả hai ngày thiếu bản chụp 13/11 và 03/12 đều để ô trống.

Kịch bản thứ hai dùng database trống riêng `thientien_e2e` trên loopback. Chỉ trong bộ thử này, giả định đã có quyết định R58 cho hai họ phụ kiện nội thất. Dùng cùng DemoSource ngày 10/12, qua V1 và cổng phát hành, không sửa mã hoặc kế hoạch của bộ chuẩn. Bảng có cả bốn nhóm tại mỗi chi nhánh và mỗi loại hàng. Tổng khớp 33.114.461.760 đ toàn công ty và 14.456.689.470 đ ở Đà Nẵng. Chỉ tạo bản ngày 10/12 trong database này, các cột ngày trước để trống. Thêm bản nháp sai 1 đ sau phát hành để kiểm tra quyền và tính bất biến của bản cũ. Đây là kiểm thử đầu ra, thao tác phân loại của quản trị viên thuộc M5.

Có thể chạy lại bằng các bước sau trong repo khi `DATABASE_URL` đã trỏ vào đúng **database thử nghiệm riêng trống**, `APP_MODE=demo`, mật khẩu thử đã cấu hình trong môi trường và frontend đã build. Không dùng database làm việc.

```bash
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
export M4_DISPOSABLE=1 M41_GROUP=1
make migrate
(cd backend && uv run --locked python tests/group_demo_report.py prepare)
(cd backend && uv run --locked python tests/block_demo_report.py)
(cd frontend && pnpm exec playwright test group.e2e.ts)
(cd backend && uv run --locked python tests/group_demo_report.py verify)
```

## M4.1 · Hiệu năng ngày 15/12/2026

Đo nối tiếp trên WSL2 Ubuntu với PostgreSQL 16 Docker riêng, đủ 688.144 dòng V1 và 71 ngày. Dùng Next.js production và Chromium 1440 × 900, quyền CEO. Cùng phương pháp với M4, 30 vòng, giữ cả lượt đầu. Mỗi vòng mở trang rồi đổi lần lượt Đà Nẵng, Hà Nội, Quy Nhơn, Hồ Chí Minh, toàn công ty, ngày 30/11. Không dùng bộ nhớ đệm HTTP. PostgreSQL và hệ điều hành đã chạy qua tạo dữ liệu. Đơn vị ms, không loại lượt chậm.

| Kịch bản | Mẫu | Lần đầu | Trung bình | p50 | p90 | p95 | Lớn nhất |
|---|---:|---:|---:|---:|---:|---:|---:|
| SQL · 7 truy vấn | 30 | 34 | 34 | 30 | 53 | 61 | 62 |
| Mở báo cáo · API | 30 | 382 | 217 | 192 | 382 | 405 | 405 |
| Mở báo cáo · giao diện | 30 | 1686 | 853 | 697 | 1440 | 1538 | 1686 |
| Đà Nẵng · API | 30 | 476 | 162 | 120 | 267 | 383 | 476 |
| Đà Nẵng · giao diện | 30 | 1011 | 378 | 285 | 655 | 844 | 1011 |
| Hà Nội · API | 30 | 222 | 131 | 121 | 219 | 239 | 263 |
| Hà Nội · giao diện | 30 | 573 | 295 | 266 | 498 | 573 | 573 |
| Quy Nhơn · API | 30 | 183 | 119 | 109 | 184 | 235 | 240 |
| Quy Nhơn · giao diện | 30 | 461 | 256 | 230 | 461 | 479 | 501 |
| Hồ Chí Minh · API | 30 | 207 | 132 | 106 | 233 | 284 | 309 |
| Hồ Chí Minh · giao diện | 30 | 492 | 276 | 215 | 469 | 583 | 625 |
| Về công ty · API | 30 | 205 | 202 | 181 | 333 | 394 | 556 |
| Về công ty · giao diện | 30 | 936 | 491 | 367 | 762 | 1064 | 1159 |
| Đổi ngày sang 30/11 · API | 30 | 598 | 406 | 319 | 598 | 1111 | 1349 |
| Đổi ngày sang 30/11 · giao diện | 30 | 1395 | 860 | 615 | 1395 | 1671 | 2682 |
| PDF | 10 | 786 | 1078 | 786 | 1494 | 1732 | 1732 |
| Excel | 10 | 1319 | 1275 | 1296 | 1733 | 1824 | 1824 |

| Kịch bản | p90 M4 | p90 M4.1 | Max M4 | Max M4.1 |
|---|---:|---:|---:|---:|
| Mở báo cáo trên trình duyệt | 1.091 | 1.440 | 3.787 | 1.686 |
| Đổi ngày trên trình duyệt | 1.199 | 1.395 | 4.851 | 2.682 |
| Mở báo cáo qua API | 279 | 382 | 457 | 405 |
| Đổi ngày qua API | 413 | 598 | 586 | 1.349 |
| PDF | 1.447 | 1.494 | 1.763 | 1.732 |
| Excel | 1.471 | 1.733 | 1.763 | 1.824 |

P90 tăng nhưng mọi kịch bản vẫn dưới 3.000 ms. Ở M4, lần mở thứ 5 mất 3.787 ms với API 207 ms. Lần đổi ngày thứ 8 mất 4.851 ms với API 413 ms. Phần lớn thời gian của hai mẫu nằm ngoài phản hồi API. Dữ liệu cũ không ghi riêng thời gian điều hướng, lập lịch và vẽ nên chưa thể quy nguyên nhân cho một thao tác cụ thể.

M4.1 tránh dựng lại bảng khi trạng thái nút và gợi ý cuộn thay đổi. Ghi thêm thời gian trước yêu cầu và sau phản hồi tới hai khung hình, gồm thời gian chờ Playwright. Lượt mở chậm nhất lần này là lần đầu, lần lượt 346, 382 và 958 ms. Đổi ngày chậm nhất ở vòng 6, lần lượt 203, 1.349 và 1.131 ms (làm tròn từng phần). Các giá trị cực đại giao diện thấp hơn lần đo cũ nhưng chưa đủ căn cứ kết luận đã loại bỏ các lần chậm. Hai lần đo độc lập, tải máy và thời gian SQL cũng khác nhau.

## M5 · Kế hoạch và phân loại

[Lưới và hướng dẫn đối chiếu](m5-nghiep-vu.md) sử dụng cùng phạm vi kế hoạch §10. Khi lưu kế hoạch, bản đã phát hành vẫn giữ nguyên. Để thấy thay đổi, admin chạy lại đúng ngày và kiểm tra số phiên bản. Duyệt phân loại, đổi tiền tố hoặc xác nhận đối tác xử lý lại nguồn ngày mới nhất trong giao dịch. Những ngày lịch sử chưa được chạy lại tiếp tục dùng phần báo cáo đã chốt. Chỉ báo “Dòng đầu” trong bảng phản ánh vị trí cuộn, phạm vi báo cáo xem ở bộ lọc chi nhánh.

### Bổ sung M5.1 · Đọc cột tồn trống

Mỗi bản chụp báo cáo cố định danh sách bản phát hành trước đó trong kỳ. Ngày không có trong danh sách được ghi **chưa có bản phát hành trong kỳ**. Ngày có bản nhưng thiếu dữ liệu chụp của phạm vi đang xem được ghi **thiếu bản chụp tồn**. Với ngày có số tồn nhưng chưa đủ điều kiện nhóm, chỉ cột nhóm bỏ trống và ghi **chưa phát hành bảng nhóm**. Không điền số 0 hoặc dùng số ngày lân cận. Cùng chú thích đi theo bảng đến giao diện, Excel, PDF và bản in. Khi BLOCK, bản hợp lệ trước vẫn giữ danh sách ngày và số liệu của chính nó.

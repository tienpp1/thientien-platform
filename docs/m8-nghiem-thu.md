# Nghiệm thu M8 trên dữ liệu giả lập

Mốc đối chiếu là [M7 đã tích hợp](https://github.com/tienpp1/thientien-platform/pull/11), `bed5397`, schema 0008. Bản này dành cho thử nghiệm, chưa có URL Internet được xác minh. Tiến quyết định merge và mời khách riêng. Xem [vận hành](runbook.md), [hướng dẫn khách](user-guide.md), [bản nháp bàn giao](m8-ban-giao.md), [góp ý](m8-gop-y.md) và [quyết định triển khai](adr/ADR-021.md).

## Cách tra bằng chứng

- Nhật ký theo thời gian ở `data/m8/RESUME.md`. Bằng chứng ngoài Git ở `data/m8/1912-0837/` (Windows mở từ `\\wsl.localhost\Ubuntu\home\tien\thientien-platform\data\m8\1912-0837`). Mỗi tác vụ có log và mã thoát riêng. Mở thư mục handover để lấy bản nháp cho khách. Không chia sẻ toàn thư mục kiểm thử.
- Kết quả dưới đây tại thời điểm chuẩn bị commit. Các ô chờ phải đối chiếu với **biên bản sau dựng** ở thư mục trên và mô tả [PR M8](https://github.com/tienpp1/thientien-platform/pulls?q=is%3Apr+head%3Afeat%2Fm8-demo-release). Ghi SHA, mã workflow, bản ghép thử, phiên bản chạy, thời gian phục hồi và số đo cuối vào đó sau khi dựng. Không suy kết quả bản mới từ rc.1 hoặc rc.3.
- Đã chạy kiểm tra định dạng và kiểu, OpenAPI, Alembic (`quality5.log`), `make test` (`suite.log`, `suite.xml`, 895 Pytest và 42 Vitest, mã thoát 0), kiểm tra cấu hình proxy (`verifyProxy3.log`) và 8 bài vận hành (`ops8.log`). Không cộng nhóm con vào tổng. Kiểm tra hai container kho tài liệu thuộc job backend. Job demo chạy setup và dev trên checkout sạch, dùng lại dữ liệu cần cho kiểm tra nạp lặp.
- Giữ bằng chứng cũ trong `1912-0608`. Lần cài từ trống đã tạo 39 bảng và phát hành 71 ngày trước khi Caddy khởi động lỗi. Đã tiếp tục sau bước nạp trên cùng volume. Bộ hồi quy cũ bị ngắt nên chỉ lấy mã thoát của lượt hoàn chỉnh. Môi trường PostgreSQL ở cổng 54883 dùng cho các bản sao, tách khỏi hai dự án Compose.

## Đối chiếu độc lập

Chạy [SQL chỉ đọc](../infra/scripts/check-baseline.sql) trên máy cài, kiểm `base.txt`. Ngày 08/12 là riêng ngày, dòng 10/12 là lũy kế tháng với tồn cuối ngày. Đơn chờ tách khỏi doanh thu. Tồn là số tại ngày, không cộng nhiều ngày.

| Kỳ | Hoàn thành | Đơn chờ | Dự kiến | Thu mua | Tồn |
| --- | ---: | ---: | ---: | ---: | ---: |
| 08/12/2026 | 1.122.105.600 | 62.268.390 | 1.184.373.990 | 531.039.050 | 33.044.184.500 |
| 01–10/12/2026 | 10.887.256.770 | 568.655.900 | 11.455.912.670 | 6.376.839.120 | 33.114.461.760 |

Có 4 chi nhánh, 5 Kiot mẫu, 71 ngày từ 01/10 đến 10/12/2026, 69 ngày có snapshot. Để trống 13/11 và 03/12. Cả 1.349 kết quả mức BLOCK đều PASS. Có 25.000 sản phẩm và 25.001 khóa trên lưới vì DN_CU/FIN-SERIE còn ở nguồn tồn. Không loại mã này để ép bằng nhau. Kho M7 có 20 tài liệu, 21 phiên bản, 47 lượt giao, 2 xác nhận. Không sử dụng bộ đã thay đổi do kiểm tra mô phỏng để bàn giao.

## Ma trận A–I

| Nhóm | Cách kiểm và điều kiện | Đã xác nhận trước khi dựng ứng viên và phần phải đối chiếu sau dựng |
| --- | --- | --- |
| A | Cài trắng, nạp bản M7 có thay đổi, bảo toàn quyền, kế hoạch, dữ liệu và tệp. Gây lỗi sau migration, quay lại, nâng và restart. Một worker, đúng image. | Cài và nối lại HTTPS cục bộ đạt trên dữ liệu gốc. Chờ kiểm `m7-check.json`, rollback và so digest thực của ứng viên. |
| B | Đăng nhập từng vai trò, truy cập trực tiếp, thu hồi phiên và dữ liệu đến muộn, khóa sau 5 lần sai, CSRF, giới hạn theo Kiot, quyền kỹ thuật và tệp xuất. | Kiểm tra nền, quyền và 6 phiên HTTPS thử đạt. CEO vào báo cáo, nhân viên vào thư viện, bốn vai trò vào Tổng quan. Xác nhận lại bằng Playwright và gói cuối. |
| C | Golden, phân loại, C073, W001, tổng nhóm. Sai 1 đồng phải bị chặn ở C015/C022 theo điều kiện, còn dùng được bản cũ. | Kiểm tra tích hợp, trường hợp lệch và các mốc SQL đạt. Đối chiếu thêm `block_demo_report.py`, cảnh báo trên giao diện và lần phát hành sau khi sửa. |
| D | So ngày, kỳ, chi nhánh, số 0 và ô thiếu, tỷ lệ, tổng con và nguồn. Tải và đọc PDF, Excel, in A4 trên Chromium. | Kiểm tra báo cáo và giới hạn xuất đạt ở backend. Xem tiếp bản in, file tải qua Caddy, kiểm tra độc lập và bài theo nhóm trong job frontend. |
| E | Tra hàng, lọc và xuất, ảnh, tuổi tồn, chất lượng, che giá vốn Sales. Sửa, nhập, sao chép và xem lịch sử kế hoạch. Phân loại lại, xem trước, lưu lặp và đổi quyền. | Đạt test nghiệp vụ, thêm nhãn mẫu trên tệp xuất. Bài M5 trong job frontend dùng DB riêng, so cả khi bị chặn. Kiểm báo cáo đã phát hành khi admin đổi kế hoạch. |
| F | [Bộ M6](m6-nghiem-thu.md), 96 hồi quy và 125 tình huống, 146 lượt, 9 công cụ. Hỏi cả “toàn chuỗi” và “toàn công ty”, ngày trước 44.206.800 đ. Từ chối Hà Nội với quản lý Đà Nẵng, hỏi tiếp đúng phạm vi. | Hồi quy trong Pytest đạt. Lượt đầu của trình chấm riêng gặp lỗi đăng nhập trên bản sao. Đối chiếu kết quả sau khi cấp lại thông tin thử cho bản sao và tiêu đề, kỳ, nguồn trên web. |
| G | [M7 A–H](m7-nghiem-thu.md). Tìm trong thân PDF, DOCX, không dấu. Đúng người, đúng hạn, tải không tự xác nhận, bấm lặp, đổi bản, từ chối tab cũ và đường dẫn ngoài quyền. | 10 kiểm tra tích hợp và số liệu kho gốc đạt. Kiểm lại luồng HTTPS, hai container tách mạng, ghi đồng thời và sau phục hồi. |
| H | So tình trạng worker và nguồn, thử cảnh báo và phục hồi. Hai yêu cầu mô phỏng chỉ tạo một ngày, BLOCK giữ bản cũ. Phiếu đếm thử có dấu, đúng đơn vị, không ghi tồn. | Đạt kiểm tra API, biên lịch, xử lý lỗi, quyền, kho độc lập và bộ nhận giả. Đã sao lưu thử hai kho cùng máy. Cần kiểm từ volume rỗng, thời gian, tệp và quyền. Chưa xác minh S3, lịch trên VPS, giám sát ngoài máy và nhận tin thật. |
| I | Phiên sạch, thao tác theo vai trò trên màn hình dọc, ngang, máy tính và mạng ngoài. Đo 3 phiên cùng mở, từ thao tác đến khi thấy đúng kết quả, tách lần đầu và p90. | Có ảnh thử HTTPS cục bộ. Cần kết quả đo trên gói cuối. BLOCKED cho mạng ngoài và điện thoại thật. |

## Các lỗi cần giữ kiểm thử

- Caddy lỗi khi khởi động do năng lực gắn trên tệp thực thi xung đột với cấu hình bỏ quyền. Dùng cổng cao trong container và gỡ năng lực thừa khi build. Kiểm cả người dùng, quyền, digest và chính sách khởi động.
- API cũ chưa có mã kiểm tra phạm vi cuối. Đã tái hiện trường hợp chỉ giới hạn Kiot nhưng nhận 200 rỗng. Tính giao với chi nhánh trước khi trả kết quả và trả 403 ngoài phạm vi. Kiểm cả Sales được cấp thêm Kiểm đếm. Xem `regress-red.log` và `regress-green.log`.
- Hai bản Excel hàng hóa và mẫu kế hoạch thiếu dấu hiệu giả lập. Bổ sung nhãn cả khi in, kiểm đọc lại workbook và việc nhập mẫu.
- Lịch phục hồi từng bỏ qua kho thứ hai khi nơi thứ nhất lỗi. Thử từng nơi, tổng hợp lỗi sau cùng. Kiểm worker thực đang chạy khớp phiên bản. Xem `jobs-red.log`, `jobs-green.log` và `ops8.log`.

## Trước khi mời khách

Cần máy DEMO riêng được cấp quyền, SSH có đường dự phòng, tên miền và DNS, kênh chuyển mã được duyệt, bản sao khác nhà cung cấp có kiểm phục hồi, bộ giám sát ngoài máy, kênh cảnh báo thử và tài khoản riêng đã kiểm. Đối chiếu hướng dẫn với URL thật. Trên điện thoại qua mạng di động, mở phiên riêng, đổi ngày và chi nhánh, xoay ngang bảng, mở PDF, tìm hàng bằng bàn phím, hỏi một câu và hỏi tiếp. Đăng xuất, dùng nhân viên mở đúng tài liệu và xác nhận, thử lại sau restart. Không dùng dữ liệu thật. Xem thêm [checklist Giai đoạn A](progress/giai-doan-a.md).

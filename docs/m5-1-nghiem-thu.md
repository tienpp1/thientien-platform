# Nghiệm thu M5.1 · Hàng hóa, kế hoạch và phê duyệt

Mốc bổ sung trong [PR #9](https://github.com/tienpp1/thientien-platform/pull/9) trước khi nghiệm thu M5. Mốc đối chiếu là `1d98f5c` của M5, trên nền M4.2 đã merge tại `7a0252d`. Xem [hướng dẫn và quyền](m5-nghiep-vu.md), [báo cáo CEO](reports-ceo.md) và [kết quả M5 ban đầu](m5-nghiem-thu.md).

Bằng chứng bên dưới tính từ `data/m5-1/` trên máy phát triển. Các tệp cục bộ không đi cùng Git. Dùng dữ liệu giả lập, PostgreSQL 16 trên Docker riêng, FastAPI và Next.js production trong Ubuntu WSL2. Không truy cập KiotViet hoặc dịch vụ AI. Không chạy trên VPS.

## Phạm vi và kiểm tra kỹ thuật

Đã kiểm tra cục bộ trên mã M5.1 trước khi push. Kiểm tra trạng thái GitHub Actions trực tiếp theo SHA mới nhất trên PR. Trạng thái CI của `1d98f5c` chỉ thuộc M5 ban đầu.

| Hạng mục | Kết quả cục bộ | Bằng chứng |
|---|---|---|
| Backend | Ruff, định dạng, mypy strict trên 131 tệp. 495 pytest qua, trong đó 329 ca golden và 5 kiểm tra trình chạy. Gồm cả kiểm thử thuộc tính, quyền, giao dịch và chống ghi trùng. | `logs/full-final.log` |
| Frontend | ESLint không lỗi, Prettier, TypeScript, Vitest 41/41. Dựng production thành công. | `logs/build-7.log`, `logs/full-final.log` |
| Trình duyệt | Bộ chuẩn 13/13, phân nhóm 2/2. Đo Dashboard, nghiệp vụ và lọc 3/3. Các kiểm tra bổ sung liên quan phiên, điều hướng và dữ liệu ghi được tách riêng bên dưới. | `logs/e2e-final.log`, `group-final.log`, `logout-confirm.log`, `nav-swipe.log` |
| Cơ sở dữ liệu và hợp đồng | Alembic check không có sai lệch. OpenAPI sinh lại cùng nội dung TypeScript. Hai cấu hình Compose hợp lệ. Gitleaks không phát hiện bí mật trong lịch sử đã quét. | `logs/checks-final.log`, `logs/migration-race-2.log` |

React Compiler bỏ qua tối ưu tự động tại `useReactTable` vì API thư viện trả về các hàm không phù hợp để ghi nhớ tự động. Giữ định nghĩa cột ổn định và kiểm tra focus bằng trình duyệt. Starlette cảnh báo TestClient dùng httpx cũ, khuyến nghị httpx2. Giữ bộ phụ thuộc đã khóa, theo dõi khi nâng cấp công cụ kiểm thử. Không tắt cảnh báo.

## Kiểm toán đầu vào

### Người nhận chỉ tiêu

Hàm `plans` của bộ sinh demo tạo chỉ tiêu độc lập từ V1 bán hoàn thành và mua, bỏ giao dịch nội bộ. Bảng chi nhánh và từng cá nhân dùng các tập tổng hợp khác nhau. Lưới cũ hợp tên đã có kế hoạch, tên phát sinh từ bán và thu mua cùng bí danh tài khoản. Dòng tồn và tiền tố có thể giải thích một nhãn nhưng không chứng minh tư cách nhân viên. Doanh nghiệp chưa cung cấp sổ nhân sự có mã và khoảng hiệu lực.

| Tháng 12/2026 | Dòng bán đã ghi | Cá nhân bán xác minh được | Chênh lệch bán (đồng) | Dòng thu mua đã ghi | Cá nhân mua xác minh được | Chênh lệch thu mua cũ (đồng) |
|---|---:|---:|---:|---:|---:|---:|
| Đà Nẵng | 8 | 1 | +247.434.984 | 20 | 1 | +302.259.726 |
| Hà Nội | 4 | 0 | −2.371.716.954 | 19 | 0 | +1.191.728.133 |
| Quy Nhơn | 4 | 0 | +387.924.217 | 5 | 0 | +32.012.315 |
| Hồ Chí Minh | 4 | 0 | +185.604.704 | 19 | 0 | −615.948.903 |

“0 xác minh được” chỉ nói về liên kết tài khoản demo. Ở Đà Nẵng, tổng phân bổ thu mua cũ 5.543.129.816 trừ mục tiêu 5.240.870.090 bằng +302.259.726 đồng. Trong tổng có Chưa xác định 39.338.714, Đồ gia dụng 11.999.492 và Kho kiểm 693.642.284. Hai nhãn đầu lần lượt là kết quả dự phòng và nhóm nghiệp vụ. K nhận diện Kho kiểm trong quy tắc tách tên, chưa đủ xác nhận người nhận. Giữ nguyên tiền và khóa giao mới. Tách số người khỏi số dòng đã ghi. Quyết định này có thể thay bằng danh mục nhân sự sau xác minh. Không xóa hoặc sửa khoản cũ để làm khớp tổng.

### Hàng hóa, nguồn và cảnh báo

`logs/inventory-1.log` đối chiếu từng tập khóa Kiot và mã của bộ lọc với dữ liệu nguồn. Có 25.000 sản phẩm nguồn và thêm một mã từ hàng tồn ngoài danh mục. 4.483 khóa có ít nhất một cảnh báo. Tổng từng loại không cộng lại thành số mã duy nhất.

| Cảnh báo | Mã | Cảnh báo | Mã | Cảnh báo | Mã |
|---|---:|---|---:|---|---:|
| Quy tắc HCM chưa xác nhận | 2.000 | Chưa có ảnh | 1.251 | Giá vốn 0 hoặc thiếu | 760 |
| Tiền tố cần xác nhận | 557 | Lệch người giữa mã và tên | 227 | Chờ phân loại | 27 |
| Chưa rõ người thu mua | 19 | Tiền tố chuyển chi nhánh | 3 | Năm lấy hai số cuối | 2 |
| Điều chuyển nội bộ | 2 | Không tra được giá | 1 | Lệch năm | 1 |
| Ngày trong mã không hợp lệ | 1 | Mã tạm | 1 | Người chưa có trong bảng tiền tố | 1 |

DN_CU · C020826TT1585 có số lượng 2, giá bán 3.641.000 đồng, giá vốn trống và giá trị cuối kỳ 2.694.340 đồng. Cảnh báo thiếu giá vốn xuất hiện từ ba nguồn nhưng chỉ tính một lần. Không suy giá vốn từ tồn. Khi thiếu quyền xem vốn, máy chủ bỏ giá trị tồn, vốn, biên, cảnh báo liên quan và số tiền mua hoặc tồn trong chi tiết, từ chối lọc vốn.

### Tồn kho và phạm vi phiên bản

| Bộ dữ liệu | Ngày 01–09/12 ngoài ngày 03 | Ngày 03/12 | Ngày 10/12 |
|---|---|---|---|
| M5 cũ, 71 ngày, sau phê duyệt | 8 ngày có tồn, chưa phát hành bảng nhóm | Thiếu bản chụp tồn | Hiện bảng nhóm của bản hợp lệ |
| Kiểm thử riêng `group_demo_report.py` | Không có bản phát hành trước đó | Không có bản phát hành | Đủ bốn nhóm, sau đó tạo BLOCK |
| Demo chuẩn chưa duyệt | Có tồn, W001 | Thiếu bản chụp, còn W001 | W001 còn 27, C073 đạt |

M5 cũ dùng một câu cho mọi ngày vắng trong tập tồn. M5.1 đối chiếu với danh sách bản phát hành trong chính snapshot. Cả ba trường hợp trên giữ cột trống khi chưa có số liệu hợp lệ. Bộ hai ngày của CI chỉ có 10/10 và 10/12, không đại diện lịch sử 71 ngày. Lịch sử cũ được truy vấn chỉ đọc trong `comparisons/previous-releases.txt`.

### Đường cơ sở tài chính

So `comparisons/after` với kết quả M5 và M4.2 qua `comparisons/compare.py`. Đối chiếu cấp dòng, nhãn, các giá trị, màu, chỉ tiêu, phân bổ, phạm vi và quyền của báo cáo. Không so ID nội bộ hoặc câu chú thích được sửa. Có 4 mẫu M4.1 đối chiếu bổ sung. Kết quả `logs/compare.log` khớp 71 ngày × 5 phạm vi, 355 báo cáo, 57.283 dòng, 544.672 ô. Chỉ đếm V1 thuộc bản PUBLISHED, tránh cộng lại bản bị chặn. Có 91.210 dòng mua, 277.444 dòng bán, 319.490 dòng tồn, tổng 688.144. Thiếu bản chụp 13/11 và 03/12 theo thiết kế.

| Chỉ tiêu 10/12/2026 | Đồng | Chỉ tiêu | Đồng |
|---|---:|---|---:|
| Doanh thu hoàn thành | 10.887.256.770 | Đơn chưa hoàn thành | 568.655.900 |
| Doanh thu dự kiến | 11.455.912.670 | Thu mua thuần | 6.376.839.120 |
| Tiền bán dự kiến hàng mua | 11.201.930.000 | Tồn trên 180 ngày | 9.968.459.320 |
| Kế hoạch bán | 40.618.212.579 | Kế hoạch mua | 20.902.216.246 |
| Tồn Đà Nẵng | 14.456.689.470 | Tồn Hà Nội | 12.086.608.510 |
| Tồn Quy Nhơn | 3.994.716.950 | Tồn Hồ Chí Minh | 2.576.446.830 |
| Tổng tồn | 33.114.461.760 | Dòng âm Không còn kinh doanh | −3.454.650 |

## Mặc định demo cần doanh nghiệp xác nhận chính thức

Các dòng sau giữ quyết định hiện hành của §6–10, §25 và ADR-018. Thay đổi sau này cần phiên bản quy tắc, dữ liệu đối chiếu và kiểm thử hồi quy tương ứng. Không sửa báo cáo đã phát hành.

| Nội dung | Mặc định và ngoại lệ cần kiểm tra khi dùng thật |
|---|---|
| HCM | Xét dấu hiệu nhóm và thương hiệu. Bỏ tiền tố chi nhánh rồi dò bảng Đà Nẵng và dữ kiện dự phòng, cảnh báo HCM. Xác nhận bảng riêng. |
| M tại Đà Nẵng | Tạm ánh xạ Mai và cảnh báo, không suy tư cách nhận kế hoạch. |
| Nhãn năm đặc biệt | Giữ hàng cũ theo nguồn DN_CU. Nhãn có năm theo cấu hình năm báo cáo, chốt cách chuyển năm 2027. |
| Mã tạm | Năm hiện tại của báo cáo kèm cảnh báo. Có thể chuyển cấu hình sang không xác định. |
| Không còn kinh doanh | Giữ khoản tồn của mã ngừng hoặc vắng trong danh mục đang bán. Cần lấy đủ danh mục và xác nhận cờ nguồn. |
| Tồn âm | Giữ dấu và tổng. Đối chiếu chứng từ nguồn, không tự sửa dữ liệu. |
| Màu tiến độ | Đỏ dưới 85%, vàng từ 85% đến dưới 100%, xanh từ 100%. Xét trước khi làm tròn. |
| Nhập nội bộ | Tách khỏi thu mua mặc định, đối tác gợi ý phải được duyệt. |
| Bán tồn dự kiến | Tiếp tục ẩn chỉ tiêu chờ công thức. Phân biệt với doanh thu dự kiến và tiền bán dự kiến hàng mua. |
| Ngày, năm ADR-018 | Quy tắc 22 khi lệch người hoặc năm. Cùng người và năm nhưng lệch ngày giữ ngày trong mã và cảnh báo. C019 tiếp tục chặn năm tương lai do tách mã. |
| Chưa xác định nhóm | Để chờ nếu thiếu căn cứ. Không mặc định Nhóm khác. Xác minh sản phẩm mẹ, ưu tiên từng mã, xem trước toàn phạm vi khi sửa diện rộng. |

## Đối chiếu giao dịch và tệp

- Trên bản 71 ngày, so từng cặp Kiot và mã từ Excel với truy vấn PostgreSQL mà dịch vụ Hàng hóa dùng. Tệp tìm “ghe” có 1.561 dòng, tổng giá trị tồn 2.131.315.440 đồng. Tệp cảnh báo có 4.483 dòng, tổng 5.863.694.980 đồng. Ngày, phiên bản, giá, vốn trống, lượng tồn, nhập và xuất đều khớp, không có ô công thức. Mẫu có 16 ô chi nhánh và hai người xác minh được, cột E là văn bản. Xem `comparisons/workbooks.py`, `logs/workbooks.log` và `exports/`.
- Số nguyên Excel tối đa 15 chữ số được nhận theo kiểu số. 16–18 chữ số phải lưu dạng văn bản từ lúc nhập. Đổi định dạng sau khi Excel làm tròn không thể khôi phục giá trị ban đầu. Kiểm tra bằng openpyxl với 0, số âm, dấu phân cách, công thức, thập phân, số vượt 2⁵³ và 999.999.999.999.999.999. Trình duyệt tính tiền bằng BigInt, API dùng chuỗi số nguyên, dữ liệu lưu bằng số nguyên. Để trống để gỡ giá trị.
- Khoản thiếu 999.999.992.079.491.670 đồng ở ảnh M5 cũ là số cực đại thử nghiệm cộng bán mới rồi trừ phân bổ cũ. Ảnh `copy-normal.png` ở M5.1 tách lần sao chép 12/2026 sang 01/2027 khỏi lần cố ý nhập cực đại `copy-review.png`. Khi thay danh sách đủ điều kiện nhận, số phân bổ được sao chép có thể giảm. Tiền cũ vẫn còn ở tháng nguồn. Lưới báo số dòng đã bỏ qua, ô đã có tiền và giá trị thay thế trước khi ghi.
- Kiểm tra nâng cấp 0005 → 0006, Alembic check, quay về 0005 rồi nâng lại và kiểm tra lần nữa. Lượt đầu hết thời gian kết nối khi có tải đồng thời. Quan sát chờ ghi đĩa và WAL, chưa có bằng chứng cạn nhóm kết nối. Chạy tách tải qua cả hai lượt check, giữ nguyên thời gian chờ. Hai phiên quản trị gửi đồng thời vào kế hoạch và phân loại, mỗi cặp trả 200 và 409. Trong cơ sở dữ liệu chỉ có hai biên nhận, một dòng thay đổi kế hoạch và một quyết định. Xem `logs/migration-race*.log`.
- Mỗi lần mở chi tiết, hàm dựng ô của TanStack Table đổi tham chiếu. React tháo cả nút mở khỏi trang. Lỗi mất focus sau khi chạm và nhấn Escape tái hiện qua kiểm tra isConnected trong `logs/pw-focus.log`. Dùng useMemo cho khai báo cột và đóng hộp thoại trước khi tháo phần tử. Một lỗi kiểm thử riêng do nhận cả vùng thông báo chuyển trang của Next.js, nay chỉ xét thông báo lỗi trong nội dung chính.

## Phân tích hiệu năng và đồng thời

Phân vị theo hạng lấy trần, giữ các lượt chậm. Đo sản phẩm đã build cho production bằng Chromium trên máy phát triển, API và PostgreSQL trên loopback. Giữ phiên, làm nóng tự nhiên trong mỗi kịch bản, không xóa bộ nhớ đệm hệ điều hành giữa các lượt. API dùng no-store, không dùng lại báo cáo của quyền hoặc thời điểm khác. Thời gian máy phát triển không đại diện SLA trên VPS.

- `logs/profile.log` là một lần phát hành trong giao dịch đã chủ động rollback. Khôi phục nguồn 1,03 giây. Dựng nháp 10,76 giây, trong đó ghi nguồn 1,28 giây, chuẩn bị và phân loại danh mục 6,70 giây, dựng V1 2,23 giây, ghi V1 0,30 giây. Phát hành 2,69 giây, trong đó đối soát 0,30 giây, ghi dữ liệu công khai 2,22 giây gồm 2,18 giây ghi danh mục. Tổng 14,57 giây. Một số thời lượng nằm trong bước cha. Không cộng các mục lồng nhau. Không tính đây là thời gian lưu từ trình duyệt.
- Giữ ghi JSONB theo lô của M5. Xác nhận qua `test_cross_batch_catalog_and_kiot_boundary`, kiểm tra 25.000 mã nguồn, hai lượt tạo demo và các phiên bản phê duyệt. Phần tốn thời gian nhất là tính lại danh mục. Giữ đường xử lý đầy đủ khi cấu hình, từ khóa và sản phẩm có thể tác động lẫn nhau. Không dùng lại phân loại của bản trước hoặc rút gọn cổng kiểm tra.
- `logs/load-1.log` trên bản sao một ngày sau khi chạy lại hợp lệ. Hai phiên quản trị gửi cập nhật tiền tố kiểm thử cùng phiên bản. Trả 200 sau 19,168 giây và 409 sau 19,173 giây. Quan sát chờ khóa advisory ở PostgreSQL. Hai truy vấn CEO và Đà Nẵng trả đúng bản cũ sau 381 và 402 ms, tìm hàng của nhân viên bán hàng hết 1.269 ms. Tra biên nhận và gửi lại chỉ ghi đúng một lần. Có thêm một trình duyệt kiểm thử trên cơ sở dữ liệu khác cùng máy trong một phần lượt đo. Đây là phép thử đồng thời có kiểm soát bằng TestClient, chưa đo tải cực đại.
- M5 cũ có mẫu 24,48 giây dưới tải. Khoảng dự phòng 5,52 giây tới thời hạn 30 giây không bảo đảm cho lô dữ liệu lớn hơn hoặc nhiều ghi xếp hàng. Không tăng timeout hay mô phỏng phần trăm. Giữ nút khóa khi chờ. Sau lỗi kết nối hoặc lỗi 5xx, kiểm tra biên nhận theo người dùng và nội dung trước khi gửi lại. Khi đã nhận BLOCK, đọc lý do và bản còn hiệu lực trước khi kiểm tra nguồn.
- `logs/inventory-1.log` ghi 9 câu SQL với ngày 10/12, 8 với 30/11. Hai phản hồi lần lượt 121.721 và 190.967 byte. Thời gian chuyển sang JSON 1,37–4,28 ms trong các mẫu đã ghi. Tải các bảng lớn, dựng DOM và đo lại kích thước ảnh hưởng đến thời gian ngoài API. Gom phép đọc chiều cao sau khi đặt chiều rộng bảng. Dùng lại định nghĩa cột Hàng hóa trong cùng phạm vi và tránh phân tích phần thập phân khi chuỗi là số nguyên. Không có bằng chứng đủ để quy toàn bộ mức tăng giữa hai máy hoặc hai thời điểm cho một thay đổi đơn lẻ.

Vòng tìm kiếm thứ 19 của lần đo đầu M5.1 có thời gian 3.299 ms. Trong `logs/bench-1.log` giữa hai mốc `Start search` và `Start stocked` có một phản hồi thành công, máy chủ ghi 699,81 ms. Khoảng 2.599 ms còn lại bao gồm điền và gửi bộ lọc, vận chuyển, chờ giao diện và hai khung hình. Log cũ không có dấu thời gian chi tiết phía trình duyệt để quy phần còn lại cho một hàm cụ thể. Mẫu này vẫn nằm trong `benchmarks/business.json`. Sự cố truy vấn sau phát hành được đo riêng dưới đây.

### Tải Hàng hóa sau phát hành

Ca Chromium ở bản 75 bị hết thời gian 20 giây khi mở Hàng hóa. Câu SELECT vẫn chạy sau một phút và giữ phiên khác chờ. Đã hủy đúng truy vấn đọc này của môi trường cách ly. `logs/sql-before.log` cho thấy PostgreSQL 16 ước lượng một dòng nguồn cho mã lần chạy mới chưa có trong thống kê. Kế hoạch lặp phép ghép phù hợp với một dòng nhưng quá chậm với 25.000 sản phẩm. Dùng truy vấn con vô hướng cho chính tham số phiên bản và lần chạy để PostgreSQL lấy ước lượng trung bình. Vẫn so sánh bằng với đúng bản đang yêu cầu. Không đổi cấu hình máy, lịch chạy thống kê hay dữ liệu.

Trong `logs/pw-post-sql.log`, ước lượng nguồn của bản tiếp theo là 27.208 dòng. Truy vấn lấy đủ 25.001 dòng của bản 75 trong 0,615 giây. Phép đo này không gồm HTTP hay dựng trang. Kịch bản trở lại trình duyệt qua cùng giới hạn thời gian, xác nhận nút mở chi tiết vẫn còn trong DOM, nhận lại focus và giữ bộ lọc.

## Kiểm toán phê duyệt

Bộ 71 ngày dùng riêng. Khi thử nghiệm, căn cứ và sản phẩm mẹ chỉ là giá trị thử do người kiểm thử nhập. Không dùng các quyết định này làm quy tắc thật.

| Bản ngày 10/12 | Thao tác | Mã chờ | C073 | Tổng tồn (đồng) |
|---|---|---:|---|---:|
| 71 | Trước duyệt | 27 | PASS | 33.114.461.760 |
| 75 | Một mã tại DN_CU | 26 | PASS | 33.114.461.760 |
| 76 | Họ Phụ kiện rời | 1 | PASS | 33.114.461.760 |
| 77 | Họ Phụ kiện, sau khi xem xét riêng NK2 | 0 | PASS | 33.114.461.760 |

Họ Phụ kiện rời khớp **27 mã** ở cả 5 Kiot. Sau lần duyệt theo mã, 25 mã đổi nhóm, một mã giữ theo ưu tiên cao hơn và một mã không đổi vì đã là G1. Mã Hà Nội SP0003013 thuộc danh mục “19-Kệ sắt V”, đã có G1 theo R75. Đây là lý do số mã khớp vượt cả số mã đang chờ trong họ. Kết luận dựa trên `comparisons/family.txt`, `screens/impact-1.png` và phân loại theo phiên bản. Bài kiểm thử mới ban đầu dự kiến 26 mã khớp, đã sửa theo đối chiếu nguồn và kiểm riêng số đổi nhóm, số giải quyết, số được bảo vệ và số ghi đè. Giữ lần chạy đầu trong `logs/pw-business.log`, tiếp tục từ bản 75 trong `logs/pw-resume.log`. Không gửi lại lần duyệt đã ghi.

Quy tắc mã gắn Kiot, ưu tiên trên họ, rồi mới đến từ khóa. Phụ kiện cần chỉ rõ sản phẩm mẹ và căn cứ. Trình duyệt và API yêu cầu xem trước khi áp dụng. Phạm vi không giới hạn trong danh sách đang lọc. Dấu kiểm tra ràng buộc nội dung, yêu cầu, ngày qua mã bản phát hành, hàng chờ, phiên bản quy tắc và tập kết quả. Backend tính lại sau khi lấy khóa. Ngừng quy tắc giữ dấu vết, không cung cấp thao tác khôi phục tự động quyết định cũ.

### Kế hoạch Đà Nẵng ngày 10/10/2026

| Bản | Kế hoạch bán | Hoàn thành | Dự kiến | So với tiến độ | Trạng thái cuối |
|---|---:|---:|---:|---:|---|
| 10 | Chưa nhập | 5.069.586.780 | 5.341.750.370 | — | Đã thay thế |
| 73 | 10.000.000.000 | 5.069.586.780 | 5.341.750.370 | 157,16% | Đã thay thế |
| 74 | 11.000.000.000 | 5.069.586.780 | 5.341.750.370 | 142,87% | Đang phát hành |

| Bản | Cần đạt đến 10/10 (đồng) | Vượt tiến độ hoàn thành (đồng) | Tiến độ dự kiến | Vượt tiến độ dự kiến (đồng) |
|---|---:|---:|---:|---:|
| 73 | 3.225.806.452 | 1.843.780.328 | 165,59% | 2.115.943.918 |
| 74 | 3.548.387.097 | 1.521.199.683 | 150,54% | 1.793.363.273 |

Đối chiếu bằng doanh thu nhân 31 chia cho tích của kế hoạch và 10. Tính phần vượt trước khi làm tròn đến đồng. Xem `logs/plan-recheck-files.log`. Tệp Excel được kiểm tra giá trị, mục tiêu và tỷ lệ. PDF và bản in được dò số phiên bản, số tiền cần đạt và cả hai tỷ lệ. Bản in có thêm phần chênh lệch. Bán mới ghi 0, bán cũ tăng một tỷ đồng ở lần sửa. Không có chênh lệch tiền. Số thứ tự bản có thể có khoảng trống do chạy đo trong giao dịch hoàn tác. Lưu kế hoạch và phát hành là hai thao tác. Phê duyệt nhóm và tái xử lý cùng thuộc một giao dịch.

`backend/tests/verify_business.py` so lịch sử, người ghi, thời điểm audit, biên nhận, V1, các phần kế hoạch đóng băng, API, bảng Excel và các số trọng yếu của PDF lẫn bản in. Xem `logs/pw-block.log`. Trạng thái BLOCK sau khi cố ý lệch một đồng ở bản 78 không thay thế bản 77. C001, C010, C011, C012, C015, C016, C017 và C022 phát hiện sai lệch. Không nhầm với C073 kiểm tra xung đột ngữ nghĩa nhóm. Tệp `exports/blocked.*` còn đúng bảng nhóm của bản 77. Cả 32 dòng nhóm con đều được so với cấp cha theo phạm vi. Bản sao M5 cũ không bị ghi lại.

Bản PDF từ máy chủ và bản in ảo Chromium của Đà Nẵng lần lượt 13 và 12 trang cho mỗi trạng thái kế hoạch. Toàn công ty sau duyệt và sau BLOCK lần lượt 27 và 25 trang mỗi trạng thái. Dùng pypdf, openpyxl, pypdfium2 và Chromium. Kiểm tra trang đầu, trang cuối bảng nhóm và mẫu trang bảng ngang qua `comparisons/render/`, dò văn bản từng trang. Không có Microsoft Excel, LibreOffice, Firefox hoặc WebKit trong môi trường sử dụng. Chưa kiểm tra hiển thị Excel trên máy khách, máy in vật lý hay bàn phím ảo của điện thoại thật.

## Kiểm tra bổ sung sau khi tiếp quản

### Đăng xuất và dữ liệu còn mở

Năm ca của bản dựng trước ghi nhận HTTP 401 ở bước thoát, gồm bốn vai trò và một ca báo cáo. Cùng một tab tạo hai đối tượng BroadcastChannel nên nhận lại thông báo của chính mình rồi gửi yêu cầu xác minh tới phiên đã kết thúc. Trước đây kết quả có thể phụ thuộc vào trình duyệt kịp chuyển trang hay chưa.

Dùng một đối tượng gửi và nhận trong mỗi tab. Nút thoát chỉ gửi một lần trong lúc chờ. Sau phản hồi thành công, gỡ giao diện và biểu mẫu, bỏ kết quả muộn và dừng gọi API. Khi trình duyệt thiếu BroadcastChannel, dùng sự kiện storage. Dấu đã thoát không chứa thông tin đăng nhập và được gỡ sau lần đăng nhập thành công. Nhiều 401 đồng thời chỉ chuyển tới trang đăng nhập một lần. Thu hồi quyền khi vẫn còn phiên được xử lý riêng qua 403 và kiểm tra lại phạm vi.

- `logs/logout-target.log` và `logout/{broadcast,storage}.json` ghi thứ tự yêu cầu theo tab. Đã kiểm tra ba tab mở, kể cả nhập dở, mở chi tiết, phản hồi bị giữ, nhấn hai lần, quay về tab, tải lại, Back và đăng nhập tài khoản ít quyền hơn. Mỗi lượt có một POST đăng xuất, HTTP 204 và không có yêu cầu bảo vệ mới từ lúc nhận phản hồi tới khi đăng nhập lại. Ảnh `logout/signed-out.png` là tab biểu mẫu sau khi thoát. Hai 401 có chủ đích ở ca riêng xảy ra trên hai yêu cầu đã gửi khi mất phiên.
- `logs/rights-final.log` ghi nhận hai ca qua, gồm thu mua, nhân viên và thoát khi hai tab đang mở. Hai ca khác gặp lỗi trong lúc sao chép cơ sở dữ liệu. Lúc đó PostgreSQL đợi DataFileRead và WALWrite. Một yêu cầu đăng nhập mất 41,21 giây, proxy đã ngắt. Sau khi việc sao chép kết thúc, cả hai ca và ba ca sau BLOCK đều qua ở `logs/rights-quiet.log` với cùng bản dựng và cùng thời hạn. Đây là quan sát tải máy, chưa đủ để kết luận giới hạn tải thực tế.
- `logs/e2e-final.log` có 13 ca đạt, gồm sáu tài khoản, ba ca đăng xuất, ba ca Dashboard và một ca duyệt các ngày báo cáo. Đối chiếu 24 trang PDF, 9 trang tính, 22 trang in ảo toàn công ty và 19 trang in Đà Nẵng. Hai ca bảng nhóm có log `group-final.log`. Bước kiểm tra tệp riêng dừng đúng vì thiếu biến xác nhận môi trường thử. Sau khi kiểm tra lại cơ sở dữ liệu và bật biến này, `group-verify-final.log` khớp 45 dòng toàn công ty và 11 dòng chi nhánh.

### Hai quản trị viên cùng phê duyệt một mã

Lấy bản sao riêng của bộ 71 ngày tại `thientien_probe`. Lần đầu kế thừa BLOCK #72 nên cả hai lệnh nhận 409 và còn 27 mã chờ, chưa có biên nhận ghi. Chạy lại qua đường xử lý thông thường thành #73 trước khi lấy hai bản xem trước mới. Không sửa V1 hoặc bảng đã phát hành. Số bản ở đây thuộc một DB thử khác với kịch bản 10 và 11 tỷ.

Trong `logs/approval-active.log`, hai phiên quản trị tranh chấp cùng một mã. Một yêu cầu thành công sau 14.041 ms, một yêu cầu bị từ chối vì xung đột sau 14.047 ms. Hai lượt xem báo cáo vẫn đọc bản hợp lệ cũ trong khoảng 552–553 ms. Tìm hàng theo quyền bán hàng mất 629 ms. Tra biên nhận và gửi lại chỉ ghi đúng một quyết định. Script `comparisons/probe.py` xác minh cả số phiên bản và 25.001 mã trên từng lượt GET sau ghi. Lượt đầu 278 ms. Trên 30 lượt gồm cả lượt đầu, P50 278 ms, P90 338 ms, P95 572 ms, tối đa 592 ms, 0 lỗi. Đo FastAPI bằng TestClient trên PostgreSQL thật, chưa gồm trình duyệt. Bộ đệm hệ điều hành không bị xóa.

## Tự đánh giá theo vai trò

Đây là kiểm thử bằng tài khoản demo và nhận xét của người phát triển. Quyền chi tiết ở [tài liệu nghiệp vụ](m5-nghiep-vu.md). Cần người dùng doanh nghiệp nghiệm thu độc lập.

| Người dùng | Tình huống đã kiểm tra | Bằng chứng | Điểm cần lưu ý |
|---|---|---|---|
| CEO | Xem thực hiện, dự kiến, chênh lệch theo chi nhánh, xuất bản hợp lệ khi bản mới bị chặn | `block-after.png`, `exports/blocked.pdf` | Vẫn cần đọc cảnh báo và ngày thực sự đang xem |
| Quản lý Đà Nẵng | Xem kế hoạch, phân bổ và sản phẩm trong chi nhánh, không có ô chỉnh | `plans-dn.png`, `test_scopes` | Không quản trị phân loại hay lịch sử chỉnh sửa |
| Quản trị | Rà soát sao chép, nhập, đối chiếu, phê duyệt và thử lại | `copy-existing.png`, `impact-1.png`, `decision-block.png` | Có thể phải cuộn khi xem danh sách minh họa. Không xác nhận nếu chưa có căn cứ |
| Thu mua | Chỉ thấy hàng gắn với người được giao | `buyer-only.png` | Tên trùng cần mã nhân sự để phân biệt |
| Bán hàng | Xem giá bán và tồn, không có vốn, biên hoặc tổng giá trị tồn | `sales.png`, `test_scopes` | Không cấp xuất dữ liệu |
| Nhân viên khác | Mở trực tiếp liên kết Hàng hóa bị từ chối | `staff-denied.png` | Không thuộc nhóm người dùng Quản trị |
| Người dùng mới | Menu ghi trang hiện tại, mở bộ lọc, nhận biết còn mã ngoài điều kiện | `menu-320.png`, `approved-1.png` | Chưa có đo lường với người dùng mới của doanh nghiệp |

## Ma trận nghiệm thu

Đường dẫn rút gọn theo tên tệp. Backend nghiệp vụ nằm trong `backend/app/modules/quan_tri/business/`, giao diện trong `frontend/src/app/(app)/quan-tri/`. Tệp bằng chứng tính từ `data/m5-1/`. Bảng tách kết quả đo với quyết định chưa được doanh nghiệp xác nhận.

| Mã | Yêu cầu | Hiện trạng ban đầu | Nguyên nhân | Giải pháp | Tệp liên quan | Kiểm thử | Bằng chứng | Kết quả | Giới hạn còn lại |
|---|---|---|---|---|---|---|---|---|---|
| A1 | Giao đúng cá nhân | 20 dòng được coi là 20 người | Gộp nhãn V1, tiền tố và bên nhận cũ | Tài khoản hoạt động, bí danh duy nhất đúng phạm vi, khóa nhãn | roster.py, plans.py, page.tsx | test_roster, test_plan_versions_and_import | allocation.png, inventory-1.log | PASS | Cần danh mục nhân sự chính thức |
| A2 | Đối chiếu 4 chi nhánh | 8 chênh lệch | Cấp lập kế hoạch độc lập | Tính đủ khoản cũ, chỉ so mua cũ | plan.ts, plans.py | test_allocations_preserve_monthly_scope_and_sign, SQL | logs/inventory-1.log | PASS | Vẫn cảnh báo đúng quy định |
| B1 | Xem trước | Không thấy mã đã có nhóm | Hàng chờ chỉ là một phần danh mục | Dùng lại phân nhóm, phân biệt khớp, thay đổi, ưu tiên và đã có nhóm | impact.py, product_group.py, review.tsx | test_learn_revise_disable_rollback, duyệt hai họ | impact-0/1/2.png, family.txt | PASS | Minh họa tối đa 12 mã, đếm toàn tập |
| B2 | Ngăn áp dụng ngoài ý muốn | Thiếu căn cứ cho phụ kiện, nguy cơ thay đổi giữa hai bước | Thiếu đối chiếu phạm vi trước ghi | Kiểm tra sản phẩm mẹ, lý do, phiên bản và dấu kiểm tra, tính lại sau khóa | decisions.py, impact.py | Xung đột, đổi nội dung, sửa, ngừng, trùng, C073 | logs/full-2.log, decision-390.png | PASS | Căn cứ do người có thẩm quyền nhập, không tự xác minh mã mẹ |
| B3 | Đồng bộ báo cáo | W001 chặn bảng nhóm | 27 mã đang chờ | Duyệt bản sao qua toàn bộ cổng và phát hành | verify_business.py, business.e2e.ts | 27 → 26 → 1 → 0 | logs/pw-business.log, pw-resume.log, pw-block.log | PASS | Chỉ trên bản sao |
| C1 | Chặn phát hành sai | Thông báo chưa rõ đã lưu hay chưa | Chưa trình bày kết quả rollback, mã chặn | Bổ sung mã, bản đang dùng, bước tiếp theo | decisions.py, review.tsx | BLOCK lệch một đồng, ngắt trước biên nhận | decision-block.png, logs/block-m5.log | PASS | Phải xử lý nguồn trước khi duyệt tiếp |
| C2 | Chống trùng, lỗi mạng | Không rõ giao dịch đã hoàn tất | Có thể mất phản hồi sau commit | Khóa, tra biên nhận, so nội dung, giữ mã khi thử lại | changes.py, plans.py, decisions.py | Ngắt trước và sau ghi, 502, hai phiên cùng ghi | logs/migration-race-2.log, load-1.log, pw-block.log | PASS | Thử lại cùng thao tác trong phiên, kiểm tra lịch sử nếu đóng trang |
| D | Tách thiếu tồn và thiếu phát hành | 8 và 9 ngày trống trên hai ảnh | Dữ liệu thử khác nhau và câu giải thích gộp | So ngày có trong bản chụp với lịch sử phát hành | inventory.py, group_demo_report.py | Một ngày và 71 ngày, bảng cha con | group.png, logs/group-1.log, pw-block.log | PASS | Cột trống giữ nguyên |
| E1 | Sao chép, trống, 0 | Ảnh có số thiếu gần 10¹⁸ | Dùng cùng ảnh cho thử cực đại | Xem trước tháng nguồn, đích, khoản thay thế, bỏ nhãn chưa xác minh | plan.ts, page.tsx | Vitest, nhập, hủy, đổi kỳ | copy-existing.png, copy-normal.png, copy-review.png | PASS | Không ghi đến khi xác nhận |
| E2 | Số tiền chính xác | Nguy cơ mất chữ số Excel | Kiểu số và giới hạn độ chính xác | Chuỗi, BigInt, cột văn bản, từ chối số không an toàn | workbook.py, plan.ts | 15–18 chữ số, vượt giới hạn, âm, công thức, trống | invalid.png, logs/workbooks.log, full-2.log | PASS | Không khôi phục số đã bị Excel làm tròn |
| E3 | Phát hành và lịch sử | Đổi kế hoạch dễ nhầm với đổi KPI ngay | Phiên bản độc lập | Làm rõ thời điểm hiệu lực | plans.py, verify_business.py | 10/10 trước, 10 và 11 tỷ | history-10/11.png, dashboard-10/11.png | PASS | Không thay đổi bản cũ |
| F1 | Giá vốn và tồn | Tồn có giá trị nhưng thiếu vốn | Hai nguồn độc lập | Giải thích nguồn và giới hạn theo quyền | products.py, catalog.tsx | Chi tiết mã và kiểm quyền | product-independent.png, logs/inventory-1.log | PASS | Thiếu vốn vẫn để trống |
| F2 | Chất lượng và lọc | Mã có nhiều cảnh báo | Đếm dòng lặp không phản ánh số mã | Tập khóa Kiot và mã, giữ cảnh báo, thêm lọc tồn âm | products.py, test_business.py | So 15 tập lọc, đối chiếu Excel | logs/sql-compare.log, inventory-1.log | PASS | 4.483 mã cần kiểm tra |
| G1 | Không cắt menu | Lộ một phần chữ khi cuộn | Điều hướng chính quá rộng | Menu mở bằng tên trang, Escape và focus, giữ riêng điều hướng báo cáo | session.tsx, reports.css | Mục hiện tại và 9 liên kết, 14 kích thước | menu-320/820/844.png | PASS | Giả lập Chromium |
| G2 | Dễ tra cứu | Bộ lọc che kết quả, mất focus | Tất cả trường mở và hàm dựng ô không ổn định | Thu gọn, đếm bộ lọc, giữ nút mở chi tiết | catalog.tsx, shared.tsx, business.css | Chạm, Escape, cuộn, truy vấn giữ nguyên | products-390.png, product-independent.png, pw-post-sql.log | PASS | Mã rất dài vẫn cần ngắt dòng |
| G3 | Định dạng ngày, kỳ | Phụ thuộc trình duyệt | Dùng ô nhập native | Nhập DD/MM/YYYY và MM/YYYY, kiểm tra rồi gửi ISO | plan.ts, page.tsx, catalog.tsx | 8 ngày, ngày sai, vi-VN và en-US | plan.test.ts, pw-business.log, pw-post-sql.log | PASS | Không có trình chọn lịch native |
| G4 | Biết còn mã ngoài bộ lọc | Còn 1, danh sách 0 | Tổng khác số khớp | Hiện số còn lại, xóa bộ lọc ngay | review.tsx | Tiếp tục từ 26 đến 0 | approved-1.png | PASS | Cần giữ nguyên điều kiện khi tìm tiếp |
| G5 | Thanh điều hướng CEO khi vuốt | Ảnh cuối thanh trống | Kịch bản đặt vị trí cuộn khi quán tính chưa kết thúc | Đợi scrollend, xác minh liên kết cuối, mép phải và nút trước khi chụp | polish.e2e.ts | Vuốt thật qua CDP trên các cỡ có tràn, kiểm tra 14 cỡ | logs/nav-final.log, nav-swipe.log, navigation-mobile-end.png | PASS | Chromium giả lập |
| H1 | Quyền và chống suy vốn | Có thể hiểu nhầm dấu gạch là số 0 | Nguồn thiếu hoặc không được phép | Giữ kiểm tra quyền trước lọc, tổng, chi tiết và xuất, chỉ giải thích vốn khi có quyền | products.py, catalog.tsx | test_scopes, tài khoản bán và mua | sales.png, buyer-only.png, staff-denied.png | PASS | Quyền phải cấp đúng khi vận hành |
| H2 | Thu hồi quyền | Kiểm tra nền mỗi phút | Các tab giữ trạng thái riêng | Xác minh nền 20 giây không kéo dài phiên, kiểm tra khi trở lại, 401/403, khóa trước biên nhận | dependencies.py, changes.py, session.tsx | Trả kết quả muộn, thu quyền cả khi ghi | logs/full-2.log, pw-block.log | PASS | Không hứa xóa tức thì ở tab đang mở khi máy mất mạng hoặc trình duyệt trì hoãn bộ hẹn giờ |
| H3 | Đăng xuất liên tab | Tab vừa thoát nhận 401 ngoài dự kiến | Hai đối tượng BroadcastChannel trong cùng tab | Một kênh mỗi tab, gỡ biểu mẫu, ngăn thao tác lặp, dự phòng bằng storage | session.tsx, api.ts, platform.e2e.ts, logout.e2e.ts | Ba tab, Back, tải lại, đăng nhập lại, yêu cầu đang treo, hai 401 | logs/logout-target.log, logout/*.json, logout/signed-out.png | PASS | Khi cả hai cơ chế bị trình duyệt chặn, cần lần xác minh phiên tiếp theo |
| I1 | Tải sau phát hành | Vượt 20 giây | Ước lượng một dòng, nested loop | InitPlan trên tham số, giữ đúng phiên bản | products.py | So toàn bộ trường ngày 10/10, 13/11, 03/12 và 10/12 | logs/sql-before.log, sql-compare.log, pw-post-sql.log | PASS | Thống kê máy đích có thể khác |
| I2 | Đọc khi đang ghi | Nguy cơ gián đoạn hoặc trùng | Tính lại trong giao dịch có khóa | Đọc bản đã phát hành và từ chối yêu cầu cũ khi đến lượt | changes.py, decisions.py | 2 ghi, 3 đọc, tra và gửi lại | logs/load-1.log | PASS | Chưa đo điểm bão hòa |
| I3 | P90 màn hình | Đổi ngày ở M5 mất 1.224 ms | Cả API và dựng bảng | Gộp đo kích thước, giữ một yêu cầu mỗi thao tác | tables.tsx, report.ts, measure.e2e.ts | 30 vòng × 7 thao tác, 20 lần xuất | regression/benchmarks | PASS | Đo trên WSL2 |
| I4 | Lọc trong 2 giây | Lượt đầu có mẫu tìm kiếm 3.299 ms | Chi phí ngoài API đáng kể | Đo tới khi hiển thị đúng dữ liệu | catalog.tsx, business-performance.e2e.ts | 30 vòng đọc, 480 bộ lọc | benchmarks/final-read.json, filters.json | PASS | Thống kê P90, không cam kết tối đa |
| I5 | Duyệt cùng mã sau BLOCK | Hai lệnh 409 khi còn BLOCK | Nguồn thử kế thừa bản chặn | Chạy lại hợp lệ, xem trước mới trước ghi | changes.py, decisions.py | Hai phiên, ba người đọc, 30 GET đối chiếu bản | logs/approval-active.log | PASS | TestClient trên bản sao |
| J | Mặc định Giai đoạn A | 11 điểm còn mở | Chưa có xác nhận chính thức | Giữ cấu hình, cảnh báo và ADR-018 | rules/, docs/m5-nghiep-vu.md | Golden, biên tiến độ, V1 | logs/full-2.log, inventory-1.log | Chờ xác nhận chính thức của doanh nghiệp | Xem bảng mặc định |
| K | Responsive | Thiếu ảnh một số chiều rộng | Chưa có ảnh riêng cho 4 cỡ | Chụp bổ sung, kiểm tra tương tác và xem ảnh | business.e2e.ts, polish.e2e.ts | 14 kích thước, ngang, dọc, bàn phím, chạm và phóng to | screens/danh-muc.csv, logs/pw-block.log | PASS | Chưa kiểm tra thiết bị thật |
| L1 | Excel, PDF, bản in | Rủi ro nhầm bản | Nhiều lần phát hành | So nội dung từng bản, tách thư mục | verify_business.py, verify_exports.py | SQL, pypdf, openpyxl, Chromium | logs/pw-block.log, sql-compare.log, pdf-m5.log | PASS | Chỉ kiểm tra trực quan mẫu trang PDF |
| L2 | Excel desktop, máy in thật | Không có phần mềm và thiết bị | Môi trường WSL2 | Kiểm tra cấu trúc và in ảo | Tệp trong exports/ | Không chạy thiết bị vật lý | Không có | Chưa kiểm chứng | Nghiệm thu máy khách |
| QA | Hồi quy và hợp đồng | Có thay đổi API và kiểm thử | M5.1 bổ sung kiểm soát ghi, lọc và xem trước | Sinh lại kiểu và kiểm tra toàn bộ | schema.ts, ci.yml, tests/ | make lint test, Playwright, build, Alembic và API | logs/full-final.log, checks-final.log | PASS | Hai cảnh báo đã ghi ở đầu tài liệu |
| M8/B | VPS và đồng bộ KiotViet | Chưa đến mốc | Phạm vi bản demo | Theo dõi riêng | Lộ trình Giai đoạn A | Không gọi dịch vụ thật | Không áp dụng | Ngoài phạm vi | Không triển khai từ PR này |

## Kết quả đo trên bản dựng cuối

Chromium, Next.js production `yFH_exGz1sBrn0fhFkO6Q`, PostgreSQL 16 trên bản sao cách ly 71 ngày. Đo tuần tự sau khi hoàn tất sao chép và chạy thử đồng thời. Dùng lại các lượt ghi đã có bằng chứng, không lặp các quyết định. Không loại mẫu chậm. Trong lần đo lại M5 khi có tải nền, mở Dashboard có một mẫu 10.888 ms. Các số liệu được lưu riêng ở `benchmarks/dashboard-before/`.

| Thao tác | P90 M5 | M5.1 đầu | M5.1 cuối (ms) |
|---|---:|---:|---:|
| Mở Hàng hóa | 914 | 1.358 | 877 |
| Tìm kiếm | 550 | 1.085 | 550 |
| Lọc chi nhánh | 517 | 785 | 450 |
| Còn tồn | 583 | 1.034 | 486 |

Trong 30 vòng đọc chính có 600 yêu cầu API trong thời gian đo. Trong 30 vòng lọc mở rộng có 480 truy vấn lấy hàng hóa và 10 lần xác minh phiên. Cả hai lượt không phát hiện lỗi hoặc hủy yêu cầu. Kiểm tra đúng một yêu cầu danh sách cho mỗi lần lọc mở rộng. Tìm có dấu và không dấu khớp số mã. Lọc rỗng chờ trạng thái không có kết quả. Xem `logs/business-final.log`, `logs/filters-final.log` và `logs/dash-final.log`.

P90 mở và đổi ngày lần lượt 705 và 627 ms. Thời gian từ lúc nhận API đến khi dựng giao diện ở lần đổi ngày giảm từ 460 ms của M5 xuống 282 ms, API cũng giảm từ 465 xuống 321 ms. Máy có tải nền cho kết quả khác đáng kể, chưa thể cô lập đóng góp của từng thay đổi. PDF cao hơn M4.2 58 ms. Không dùng kết quả này để dự báo thời gian trên VPS.

Thời gian ghi trong bảng sau thuộc lần đo trước khi tiếp quản. Hai lần bấm **Chạy lại** sau lưu kế hoạch tháng 10 đều nhận phản hồi và bản mới. Hai yêu cầu dài trong đoạn tương ứng của `logs/pw-business.log` mất 19.136,74 và 11.878,71 ms theo máy chủ. Log không ghi đường dẫn nên đây là đối chiếu theo thời điểm, không phải phép đo riêng từ nút bấm đến khi bảng dựng xong. Số mẫu ít và chưa thích hợp để suy ra cam kết thời gian xử lý.

### Dashboard CEO và xuất báo cáo

Đơn vị ms. Ba cột mốc cũ là P90. “Đo lại M5” là bản trước khi áp dụng M5.1 có tải nền, chỉ dùng làm tham chiếu. Các cột từ n trở đi thuộc M5.1.

| Thao tác | M4.2 | M5 | Đo lại M5 | n | P50 | P90 | P95 | Max |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| Mở | 896 | 1103 | 1268 | 30 | 551 | 705 | 815 | 1125 |
| Mở · API | 271 | 364 | 313 | 30 | 154 | 217 | 250 | 385 |
| Mở · sau API | 374 | 435 | 489 | 30 | 210 | 313 | 393 | 478 |
| Đổi ngày | 641 | 1224 | 2134 | 30 | 561 | 627 | 655 | 748 |
| Đổi ngày · API | 327 | 465 | 600 | 30 | 255 | 321 | 344 | 351 |
| Đổi ngày · sau API | 319 | 460 | 1490 | 30 | 248 | 282 | 319 | 340 |
| Đà Nẵng | 423 | 450 | 546 | 30 | 209 | 344 | 513 | 598 |
| Hà Nội | 323 | 347 | 343 | 30 | 178 | 248 | 368 | 381 |
| Quy Nhơn | 246 | 263 | 361 | 30 | 161 | 223 | 247 | 363 |
| Hồ Chí Minh | 245 | 280 | 375 | 30 | 165 | 210 | 231 | 246 |
| Về toàn công ty | 429 | 550 | 792 | 30 | 298 | 398 | 464 | 634 |
| PDF | 1522 | 1632 | 1453 | 10 | 798 | 1580 | 1636 | 1636 |
| XLSX | 1293 | 1447 | 1764 | 10 | 688 | 1176 | 1243 | 1243 |

210 yêu cầu báo cáo, mỗi thao tác một yêu cầu, thêm 20 lượt tải tệp. Không có lỗi hoặc hủy ngoài dự kiến. DOM sau các vòng đầu và cuối 7953 và 7953 phần tử. Heap JavaScript quan sát 8–39 MiB. Không kết luận về rò rỉ bộ nhớ dài hạn chỉ từ 30 vòng. Các phân vị thành phần không cộng trực tiếp.

### Các màn hình M5 và lọc Hàng hóa

| Thao tác | n | P50 | P90 | P95 | Max | Yêu cầu API |
| --- | --- | --- | --- | --- | --- | --- |
| Kế hoạch | 30 | 248 | 312 | 365 | 546 | 60 |
| Lịch sử | 30 | 166 | 250 | 252 | 282 | 30 |
| Hàng chờ | 30 | 244 | 275 | 283 | 434 | 60 |
| Hộp phê duyệt | 30 | 83 | 86 | 151 | 181 | 0 |
| Hàng hóa | 30 | 859 | 877 | 912 | 1623 | 90 |
| Lọc chi nhánh | 30 | 400 | 450 | 783 | 1164 | 30 |
| Tìm kiếm | 30 | 417 | 550 | 766 | 1002 | 30 |
| Còn tồn | 30 | 417 | 486 | 640 | 1149 | 30 |
| Chi tiết | 30 | 400 | 901 | 916 | 1134 | 30 |
| Chất lượng | 30 | 855 | 887 | 900 | 1520 | 90 |
| Cài đặt | 30 | 266 | 367 | 400 | 513 | 90 |
| Về Dashboard | 30 | 406 | 493 | 766 | 866 | 60 |
| Lưu kế hoạch | 5 | 439 | 913 | 913 | 913 | 15 |
| Lưu phân bổ | 5 | 428 | 875 | 875 | 875 | 15 |
| HN | 30 | 344 | 431 | 725 | 776 | 31 |
| DN | 30 | 332 | 564 | 661 | 1078 | 30 |
| QN | 30 | 350 | 583 | 665 | 757 | 30 |
| HCM | 30 | 329 | 581 | 694 | 762 | 30 |
| Bỏ lọc | 30 | 433 | 807 | 1290 | 1291 | 30 |
| Trang tiếp | 30 | 430 | 729 | 1261 | 1337 | 33 |
| Người thu mua | 30 | 328 | 547 | 579 | 873 | 31 |
| Kiot | 30 | 332 | 599 | 1251 | 1316 | 30 |
| Nhóm | 30 | 348 | 762 | 1305 | 1329 | 30 |
| Có dấu | 30 | 349 | 743 | 866 | 1131 | 30 |
| Không dấu | 30 | 379 | 812 | 1396 | 1445 | 31 |
| Không có kết quả | 30 | 346 | 743 | 895 | 909 | 31 |
| Kết hợp | 30 | 363 | 663 | 907 | 920 | 32 |
| Hết tồn | 30 | 378 | 697 | 862 | 1262 | 30 |
| Tồn âm | 30 | 299 | 509 | 681 | 924 | 30 |
| Thiếu ảnh | 30 | 299 | 381 | 959 | 1077 | 31 |
| Lưu kế hoạch tháng 10 | 2 | 241 | 250 | 250 | 250 | 2 POST chính |
| Duyệt và phát hành | 3 | 15473 | 16221 | 16221 | 16221 | 3 POST chính |

Số yêu cầu đo trong khoảng mỗi thao tác, gồm xác thực và tải lại khi có. Hộp chọn nhóm dùng dữ liệu sẵn có, bước xác nhận cần gọi xem trước riêng. Các lượt lọc mở rộng chờ đúng phản hồi rồi đối chiếu tất cả mã trên trang và tổng số mã. Hai dòng cuối chỉ đếm POST ghi chính. Dữ liệu thô ở `benchmarks/`, `performance/actions.json` và `regression/benchmarks/`.


## Bằng chứng và cách kiểm tra lại

Gốc đường dẫn cục bộ là `data/m5-1/`. Tránh trộn ID giữa các cơ sở dữ liệu. Giữ bản sao mã nguồn chưa commit, Git diff và bằng chứng hồi quy trước tiếp quản trong `recovery/backup-20261216-034946/`. Môi trường sau tiếp quản dùng bản sao riêng, không chuyển phiên đăng nhập. Máy chủ PostgreSQL hoàn tất phần khôi phục sau khi tiến trình gọi bị ngắt. Trước khi dùng, đã so danh mục ràng buộc, chỉ mục, số bản chụp, số dòng V1, tổng tiền bán và tồn, lịch sử và trạng thái báo cáo ở `logs/resume-db.log`. Đối chiếu lại số liệu và tệp bằng `logs/plan-db-final.log`.

| Thư mục hoặc tệp | Dùng để kiểm tra |
|---|---|
| `screens/danh-muc.csv` | 64 ảnh nghiệp vụ có vai trò, ngày, DB, kích thước, kỳ vọng, kết quả quan sát và SHA-256. Bộ trước tiếp quản không có mã build riêng trên từng ảnh. |
| `regression/screens/danh-muc-final.csv` | 44 ảnh hồi quy CEO, gồm cả dữ liệu một ngày của bài kiểm tra phân nhóm và bộ 71 ngày cho các màn hình còn lại. |
| `comparisons/session-images.csv` | 6 ảnh kiểm tra lại phân quyền, sao chép và 1 ảnh sau khi đăng xuất. Đây là bằng chứng lặp lại có chủ đích, không cộng vào 64 kịch bản gốc. |
| `comparisons/old.sha256`, `logs/sha-recheck.log` | 4.055 đường dẫn cũ khớp từng SHA. Năm bộ ảnh M4, M4.1, M4.2, M5, hồi quy M5 có 14, 23, 44, 42, 44 ảnh. 332 tệp ngoài danh mục lúc kiểm tra là bộ đệm Python. |
| `comparisons/first.json`, `comparisons/second.json` | Hai kết quả kiểm tra seed trùng nhau. Bản chuẩn vẫn có 27 mã đang chờ. |
| `exports/`, `regression/exports/` | Đối chiếu bản trước kế hoạch, 10 tỷ, 11 tỷ, hết W001, sau BLOCK và nhóm theo quyền. |
| `logs/pw-business.log`, `pw-resume.log`, `pw-post-sql.log`, `pw-block.log` | Trước BLOCK, 8/10 ca qua ở lượt đầu. Hai ca còn lại được kiểm tra tiếp sau khi sửa kỳ vọng phạm vi và truy vấn chậm. Sau BLOCK 7/7 ca qua. Không tính kết quả nối tiếp thành một lượt chạy trọn bộ. |

Chromium đã thao tác trên 320×568, 360×800, 375×812, 390×844, 430×932, 768×1024, 820×1080, 844×390, 1024×768, 1280×720, 1366×768, 1440×900, 1536×864 và 1920×1080. Đối chiếu kích thước trên cả hai danh mục ảnh. Ảnh của một thẻ KPI không được tính là một kích thước màn hình. Có kiểm tra nhập kỳ, tiền, thao tác chạm, phím, focus, cuộn, lỗi, chờ, thử lại và hai ngôn ngữ trình duyệt vi-VN, en-US. Đây là kiểm tra mô phỏng, không thay thế việc dùng thiết bị thật.

Khi soát ảnh, `navigation-mobile-end.png` có lần chụp thanh trống vì bài thử ép tới cuối trước khi quán tính vuốt kết thúc. Kiểm tra vị trí thực cho thấy liên kết bị kéo ra ngoài khung. Đã giữ ảnh này trong `recovery/before-end-check/screens/`, chờ sự kiện kết thúc cuộn rồi kiểm tra độ hiển thị, thao tác, vị trí và nút biên trước khi chụp lại. 14 cỡ qua ở `logs/nav-swipe.log`. Sau lần chụp lại, hai ảnh thay đổi là ảnh cuối thanh và `sales-820.png`. Đã mở lại cả hai và lập danh mục mới.

M8 cần đo lại trong điều kiện VPS, gồm bộ nhớ, đồng thời, thời gian chờ khóa, giới hạn proxy và khôi phục dữ liệu. Giai đoạn B cần đối chiếu danh mục nhân sự, sản phẩm, Kiot, dữ liệu đối tác, giá vốn và tồn cuối kỳ với nguồn chính thức trước khi dùng cho vận hành. Chỉ dùng dữ liệu giả và bản sao cách ly để làm lại các bước ghi trong [hướng dẫn kiểm tra](m5-nghiep-vu.md).

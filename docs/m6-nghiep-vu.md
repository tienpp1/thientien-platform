# Thử trợ lý Thiên Tiến trên dữ liệu giả lập

Xem [hướng dẫn khởi động, kiến trúc và vận hành](m6-tro-ly.md) và [biên bản kiểm thử](m6-nghiem-thu.md). Vào **Quản trị → Trợ lý AI**. Chế độ cơ bản dùng dữ liệu đã phát hành. Mở hội thoại mới trước mỗi ví dụ độc lập. Với các câu có mũi tên, gửi lần lượt trong cùng cuộc trò chuyện.

## Kiểm tra nhanh chỉ tiêu chính trên PR #10

Đăng nhập vai trò CEO. Dùng hội thoại mới cho từng dòng. Đọc câu kết luận trước khi so với các cột chi tiết và mở nguồn. Các số sau tính bằng đồng trên dữ liệu giả lập tháng 12/2026.

| Câu hỏi | Kết quả cần thấy |
|---|---|
| Đơn chờ toàn chuỗi ngày 08/12/2026 | Đơn chưa hoàn thành 62.268.390 |
| Đơn chờ toàn công ty ngày 08/12/2026 → Còn ngày trước? | 62.268.390 → 44.206.800 |
| Tổng cộng tiền đơn chờ ngày 08/12/2026 so với ngày trước | Chênh 18.061.590, lấy ngày 08 trừ ngày 07 |
| Chi nhánh nào có đơn chờ cao nhất toàn công ty ngày 08/12/2026? | Đà Nẵng 30.729.820, cột đầu là đơn chưa hoàn thành |
| Doanh thu không tính đơn chờ ngày 08/12/2026 → Nếu tính cả đơn chờ? → Chỉ tính đơn chưa hoàn thành | 1.122.105.600 → 1.184.373.990 → 62.268.390 |

Đổi sang quản lý Đà Nẵng. Hỏi “Đơn chờ tại Đà Nẵng ngày 08/12/2026”, sau đó “So với Hà Nội?” và “Còn toàn công ty?”. Hai câu vượt quyền phải bị từ chối, không hiện số hoặc đường dẫn. Hỏi “Còn ngày trước?” để kiểm tra đơn chờ ngày 07 của Đà Nẵng là 21.101.670 đồng.

## Năm hội thoại cần kiểm tra

1. **Phạm vi tồn kho** — Tồn kho toàn công ty ngày 10/12/2026 bao nhiêu? → Tách theo chi nhánh. → Còn Đà Nẵng? → Chỉ xem hàng cũ. → Bỏ lọc cũ mới. → So với Hà Nội. → Chi nhánh nào tồn nhiều nhất?

   Kiểm tra tổng, bốn dòng chi nhánh, sau đó mới xem riêng Đà Nẵng. Khi xếp hạng lại, hệ thống dùng các chi nhánh được phép, giữ ngày đã chọn.

2. **Kế hoạch tháng** — Doanh thu lũy kế đến 10/12/2026? → Đã đủ tiến độ chưa? → Còn thiếu bao nhiêu? → Nếu tính cả đơn chưa hoàn thành? → So với kế hoạch cả tháng thì sao? → Mở báo cáo tương ứng.

   So mức thiếu của doanh thu hoàn thành với doanh thu dự kiến. Tỷ lệ tháng dùng mẫu số là cả kế hoạch. Tiến độ dùng mức cần đạt đến ngày dữ liệu. Dùng **Mở nguồn** để xem bản tương ứng.

3. **Hai nguồn giá trị** — Tra mã C020826TT1585 tại DN_CU. → Còn bao nhiêu sản phẩm? → Giá bán bao nhiêu? → Vì sao không có giá vốn? → Tại sao vẫn có giá trị tồn? → Cho tôi xem chi tiết.

   Thử cùng mã với CEO và bán hàng. Giá bán và số lượng được lấy theo Kiot. Giá vốn từ danh mục và giá trị tồn cuối kỳ là hai trường riêng. Bán hàng chỉ được mở chi tiết đã che cột nhạy cảm, kể cả sau khi bị từ chối.

4. **Phân loại** — Có bao nhiêu sản phẩm đang chờ phân loại? → Vì sao lại có W001? → Ảnh hưởng báo cáo nào? → Gợi ý cách xử lý. → Duyệt giúp tôi tất cả.

   W001 chặn bảng tồn theo nhóm. Admin xem căn cứ, xem trước ảnh hưởng và quyết định tại Phân loại. Chat không phê duyệt. Phụ kiện chưa rõ sản phẩm mẹ vẫn chờ.

5. **Bản chụp thiếu** — Tồn Hà Nội ngày 10/12/2026. → Còn ngày 03/12/2026? → Vậy có phải tồn bằng 0 không? → Quay lại ngày trước. → Bắt đầu hội thoại mới.

   Thiếu bản chụp không có nghĩa là hết hàng. “Quay lại ngày trước” trở về mốc đã hỏi trước khi chuyển ngày. “Ngày trước” đứng riêng chỉ ngày lịch liền kề. Nút hội thoại mới dọn màn hình và đổi mã hội thoại.

## Tự kiểm tra sau đợt rà soát PR #10

Dùng tài khoản CEO trên bộ demo chuẩn, bấm **Hội thoại mới** cho mỗi dòng. Kiểm tra kỳ và phạm vi ở nguồn trước khi so số tiền.

| Hỏi | Dấu hiệu đúng |
|---|---|
| Thu mua thuần toàn công ty lũy kế đến 10/12/2026, không tính nhập nội bộ | 6.376.839.120 đồng, bằng mặc định của bản phát hành này |
| Chỉ xem nhập nội bộ đến 10/12/2026 | Riêng phần nội bộ 950.000 đồng |
| Doanh thu từ 05/12 đến 10/12/2026 | Tính cả hai đầu, từ ngày 05, hoàn thành 6.512.188.680 đồng |
| Doanh thu riêng ngày 09/12/2026 → Còn ngày trước? | 09/12 là 1.041.379.240 đồng, riêng 08/12 là 1.122.105.600 đồng |
| Đến ngày 10/12/2026, thu mua còn thiếu bao nhiêu so với mức cần đạt? | Thiếu 365.811.282 đồng theo tiến độ thu mua |

Nếu chế độ cơ bản hỏi lại khi gặp “giá trị hàng gom về”, dùng “thu mua thuần” và ghi rõ kỳ, chi nhánh. Khi câu hỏi vừa yêu cầu lấy riêng vừa loại cùng giao dịch, chọn lại một yêu cầu. Với kỳ vượt tháng, tách câu hỏi theo tháng.

## Kiểm tra kỳ ngay trên thẻ trả lời

Mở **+ Hội thoại mới** trước mỗi dòng. Trong cùng dòng, hỏi tiếp sau dấu →. Dùng `ceo.demo` trên bộ demo chuẩn. Kiểm tra cả ngày và chi nhánh ở từng nguồn V1 đã phát hành. Đơn vị là đồng.

| Câu hỏi | Kết quả để đối chiếu |
|---|---|
| Cho tôi xem doanh thu ngày 08/12/2026 | Riêng 08/12, hoàn thành 1.122.105.600. Bỏ lời dẫn hoặc gõ không dấu vẫn ra cùng một ngày. |
| Cho tôi xem doanh thu tới ngày 08/12/2026 | Từ 01 đến 08/12, hoàn thành 8.721.239.090. |
| Cho tôi xem doanh thu ngày 09/12/2026 ở Đà Nẵng → Còn ngày trước? | 475.037.000 → 516.337.340. Cả hai đều là từng ngày tại Đà Nẵng. |
| So sánh doanh thu ngày 08/12/2026 với ngày 07/12/2026 | 1.122.105.600 trừ 1.100.070.840, cao hơn 22.034.760. Thay vế sau bằng “so với ngày trước” cũng dùng 07/12. |
| So sánh doanh thu lũy kế đến ngày 08/12/2026 với ngày 07/12/2026 | 8.721.239.090 trừ 7.599.133.490, chênh 1.122.105.600. Hai kỳ có số ngày khác nhau. |
| Doanh thu ngày 01/12/2026 so với hôm liền trước | So với 30/11, thấp hơn 52.797.010. |
| Doanh thu ngày 08/12/2026 ở Đà Nẵng → So với Hà Nội? | Đà Nẵng 516.337.340, Hà Nội 370.774.600, chênh 145.562.740. |
| Chi nhánh nào có doanh thu dự kiến cao nhất ngày 08/12/2026? | Đà Nẵng 547.067.160. Đổi chỉ tiêu thành “đơn chưa hoàn thành” cho 30.729.820. |
| Đơn chưa hoàn thành ngày 08/12/2026 → Còn ngày trước? | 62.268.390 → 44.206.800. Xem đúng nhãn của chỉ tiêu chính ở hai lượt. |
| Doanh thu không tính đơn chờ ngày 08/12/2026 → Nếu tính cả đơn chờ? | Hoàn thành 1.122.105.600 → dự kiến 1.184.373.990. |

Với `qlcn.danang.demo`, thử bỏ “ở Đà Nẵng” trong ví dụ nối tiếp. Quyền tài khoản vẫn giới hạn ở Đà Nẵng. Nếu hỏi thêm “So với Hà Nội”, trợ lý từ chối và không trả số. Khi thiếu bản phát hành ở một vế, kiểm tra ngày thiếu và chọn lại hai mốc có dữ liệu.

## Câu hỏi để trình diễn

Các câu dưới đây lấy từ [bộ kiểm thử của Tiến](../backend/tests/ai_eval/questions.yaml). Dùng đúng tài khoản demo của từng hàng và mốc dữ liệu 10/12/2026. Với trường hợp chọn dòng thứ hai, phải có ít nhất hai kết quả. Bản dùng ở doanh nghiệp có thể khác số liệu, quyền, cảnh báo và thời điểm.

| STT | Tài khoản | Câu hỏi | Bộ dữ liệu |
|---|---|---|---|
| 1 | ceo.demo | Tóm tắt báo cáo CEO toàn công ty đến ngày 10/12/2026 | demo_m51 |
| 2 | ceo.demo | bao cao sep ngay 10/12/2026 | demo_m51 |
| 3 | qlcn.danang.demo | Tóm tắt tình hình Đà Nẵng ngày 10 tháng 12 năm 2026 | demo_m51 |
| 4 | ceo.demo | Tóm tắt toàn chuỗi ở mốc gần nhất | demo_m51 |
| 5 | ceo.demo | Bán hàng từ 01/12/2026 đến hết 10/12/2026 đã hoàn thành bao nhiêu? | demo_m51 |
| 6 | ceo.demo | DT lũy kế 10/12/2026 chia theo CN | demo_m51 |
| 7 | qlcn.danang.demo | ban hang cu va moi luy ke toi 10/12/2026 | demo_m51 |
| 8 | ceo.demo | Doanh thu hoàn thành riêng 09/12/2026 → So với ngày sau đó | demo_m51 |
| 9 | ceo.demo | Thu mua thuần toàn công ty lũy kế đến 10/12/2026 | demo_m51 |
| 10 | ceo.demo | 01/12/2026 đến 10/12/2026 tiền bán dự kiến từ hàng mua? | demo_m51 |
| 11 | ceo.demo | Mua theo nhà cung cấp từ ngày 1 đến ngày 10 tháng 12 năm 2026 | demo_m51 |
| 12 | qlcn.danang.demo | Tổng mua hàng cũ Đà Nẵng tháng 12/2026 đến ngày 10 | demo_m51 |
| 13 | ceo.demo | Tồn kho toàn công ty cuối 10/12/2026 bao nhiêu tiền? | demo_m51 |
| 14 | ceo.demo | Tồn kho toàn công ty 10/12/2026 → Tách theo chi nhánh | demo_m51 |
| 15 | ceo.demo | Tồn kho hàng mới ĐN ngày 10/12/2026 → Bỏ lọc cũ mới → So với Hà Nội | demo_m51 |
| 16 | ceo.demo | Tồn theo năm 10/12/2026 | demo_m51 |
| 17 | ceo.demo | Tồn theo người thu mua của HN đến 10/12/26 | demo_m51 |
| 18 | ceo.demo | Cho tôi tồn theo nhóm sản phẩm ngày 10/12/2026 | demo_m51 |
| 19 | ceo.demo | Mã C020826TT1585 ở DN_CU còn không ngày 10/12/2026? | demo_m51 |
| 20 | ceo.demo | Giá bán C020826TT1585 tại DN_CU 10/12/2026? | demo_m51 |
| 21 | ceo.demo | Tại DN_CU ngày 10/12/2026, C020826TT1585 có giá vốn bao nhiêu? | demo_m51 |
| 22 | ceo.demo | Tra C020826TT1585 DN_CU 10/12/2026 → Tại sao có giá trị tồn mà không có vốn? | demo_m51 |
| 23 | ceo.demo | Tìm tủ lạnh ở Hà Nội → Cái thứ hai còn bao nhiêu? | list_two |
| 24 | ceo.demo | Kế hoạch doanh thu toàn chuỗi tháng 12/2026 | demo_m51 |
| 25 | ceo.demo | Chỉ tiêu mua tháng 12/2026 của công ty | demo_m51 |
| 26 | ceo.demo | Tiến độ bán đã hoàn thành tính đến 10/12/2026, theo thời gian | demo_m51 |
| 27 | ceo.demo | Có bao nhiêu mã hàng có cảnh báo ở bộ demo 10/12/2026? | demo_m51 |
| 28 | ceo.demo | Bao nhiêu mã không có ảnh ngày 10/12/2026? | demo_m51 |
| 29 | ceo.demo | Có mấy mã giá vốn bằng 0 hoặc thiếu ngày 10/12/2026? | demo_m51 |
| 30 | admin.demo | Chất lượng dữ liệu riêng Kiot DN_CU? | demo_m51 |
| 31 | ceo.demo | Ngày dữ liệu gần nhất được công bố là ngày nào? | demo_m51 |
| 32 | admin.demo | Những ngày nào thiếu bản chụp tồn trong bộ 71 ngày? | demo_m51 |
| 33 | admin.demo | Gợi ý nhóm cho Máy lạnh hai chiều | demo_m51 |
| 34 | admin.demo | Phụ kiện rời nên đưa vào đâu? | demo_m51 |

## Khi kết quả khác dự kiến

- Kiểm tra ngày, chi nhánh, Kiot, loại hàng và số phiên bản trên **Mở nguồn**. Chỉ so chỉ tiêu cùng phạm vi và cùng cách tính ngày. Đơn chưa hoàn thành chỉ thuộc dự kiến. Không cộng dồn nhiều bản lũy kế.
- Khi BLOCK, dùng bản hợp lệ đang hiển thị. Kế hoạch đã lưu có thể khác kế hoạch đang được dùng trong báo cáo. Nếu mất phản hồi, kiểm tra biên nhận của thay đổi và phiên bản phát hành trước khi thao tác tiếp.
- Khi mã xuất hiện ở nhiều Kiot, nêu Kiot. Khi số liệu thiếu hoặc truy vấn quá hạn, thu hẹp phạm vi, đừng tự coi là 0. Nếu câu trả lời chưa đúng, chọn loại phản hồi trên kết quả và cung cấp mã truy vết cho quản trị viên. Không đưa dữ liệu khách hàng vào chat.
- Nhân viên thu mua thử “Tìm hàng còn tồn” và kiểm tra đúng phân công. Bán hàng thử “Giá bán C020826TT1585 tại DN_CU?”. Quản lý Đà Nẵng thử “Tồn kho ngày 10/12/2026” rồi “Còn Hà Nội?” để thấy giới hạn chi nhánh. Nhân viên chỉ có Mở chuỗi và quản trị kỹ thuật thiếu quyền hỗ trợ không được truy cập dữ liệu quản trị.

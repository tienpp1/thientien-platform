# Dùng thử góc nhìn giám đốc

Dành cho bản chạy thử sau M8. Đăng nhập ở máy thử, kiểm tra dải **DỮ LIỆU GIẢ LẬP**. Mọi thay đổi dưới đây chỉ dùng tên, số và tài liệu giả lập. Dùng một cửa sổ riêng tư khác cho quản trị viên để hai phiên độc lập.

## Kịch bản 12 phút cho Tiến

**Phút 0–2 · Nhìn cả năm.** Đăng nhập mới bằng `ceo.demo`. Kiểm tra thứ tự Tổng quan, Trợ lý AI, Kế hoạch, Báo cáo CEO, Mở chuỗi. Nhấn tên nhóm hoặc dùng Tab và Enter để mở mục con. Trong Tổng quan năm, đọc dòng phạm vi trước khi đọc số. Bộ mẫu gốc có tháng 10, 11 và 12/2026, trong đó tháng 12 mới đến ngày 10. Doanh thu hoàn thành ba tháng là **76.133.909.960 đ**. Toàn công ty chưa đủ kế hoạch để tính tiến độ cả ba tháng. Xem từng lần phát hành trong **Đối chiếu từng kỳ và nguồn kế hoạch**. Dấu gạch ngang cho biết thiếu dữ liệu hoặc chưa tính được tỷ lệ.

**Phút 2–4 · Xác định khoản thiếu.** Chọn T12 trên đồ thị. Doanh thu hoàn thành là **10.887.256.770 đ**, còn thiếu **2.215.392.449 đ** so tiến độ. Tổng dự kiến đã gồm đơn chờ. Thanh ngang biểu diễn tỷ lệ hoàn thành cả tháng. Tỷ lệ so tiến độ lấy mức cần đạt sau 10 trong 31 ngày. Bảng chi nhánh cho biết nơi cần xem trước. Chọn Đà Nẵng và mở báo cáo ngày 10/12. Kiểm tra phạm vi, tồn vốn **14.456.689.470 đ**. Nhấn Quay lại rồi tải lại, vẫn phải thấy đúng tháng và chi nhánh.

**Phút 4–6 · Kiểm tra nguồn và tệp.** Chọn toàn công ty trong Báo cáo CEO. Đọc tình trạng bản phát hành, cảnh báo và các bảng I–IV. Mở **Đối soát V3** dưới bảng tồn. Tồn vốn là số cuối kỳ, giá bán tồn là giá tham chiếu của lượng tồn. Khi thiếu giá, xem số mã còn thiếu trước khi dùng tổng. W001 trên mẫu gốc ngăn xác nhận đầy đủ và giữ bảng nhóm ở trạng thái chờ. Xem dòng nguồn bằng bộ lọc, đối chiếu Kiot và mã. Tải PDF Đà Nẵng, kiểm tra chỉ tiêu mua chỉ gồm hàng mới. So sánh hai bản Hà Nội, bản Nghĩa chỉ công bố tồn giá bán. Mỗi hồ sơ chỉ thu hẹp thông tin xuất ra, không đổi quyền của tài khoản.

**Phút 6–7 · Hỏi trợ lý.** Mở cuộc trò chuyện mới trong Trợ lý AI. Hỏi “Tổng quan năm 2026 toàn công ty”, tiếp “Còn tháng 12?”. Kiểm tra tiền, mốc chốt và liên kết nguồn. Trong cuộc mới, hỏi “Đơn chờ toàn công ty ngày 08/12/2026”, rồi “Còn ngày trước?”. Đúng hai ngày riêng lần lượt là 62.268.390 và 44.206.800 đ. Đây là chế độ cơ bản dùng dữ liệu nội bộ giả lập. Trợ lý chỉ đọc.

**Phút 7–10 · Thử kế hoạch.** Từ Kế hoạch năm chọn 2027 trên máy đã chuẩn bị mẫu. So hai lần lưu V1.1 và V1.2, xem chi nhánh, tỷ trọng, lợi nhuận gộp (LNG), tải Excel và PDF hai trang. CEO chỉ xem. Dùng `admin.demo` riêng để thử đổi cách phân bổ. Chọn phạm vi, tháng, nội dung và số tiền. Dùng **Áp dụng** để xem kết quả hoặc **Thêm điều chỉnh** cho nhiều dòng rồi áp dụng danh sách. Số lẻ giữ đến đồng khi nhập trực tiếp. Trọng số nhập theo phần trăm. Chọn tháng còn mở theo ngày Việt Nam. Thử tăng tổng bán, kiểm tra tháng ngoài lựa chọn, chuyển chế độ, lưu **thành bản mới** có tên dễ nhận biết. Mở lịch sử. Khi gặp xung đột, đối chiếu lại bản hiện hành trước khi sửa tiếp.

Tại Kế hoạch tháng chọn 12/2026. Mở **Đối chiếu nguồn báo cáo**, chọn phiên bản 2026 có tháng 12. Lưới M5, bản năm và bộ đã xác nhận có thể khác nhau. Ví dụ dán dạng dài, thay tên bằng người đang hoạt động đúng chi nhánh trong lưới thử.

```text
Tháng;Chi nhánh;Mã nhân viên;Họ tên;Nhóm;KPI
2026-12;DN;;Hoàng;Thu mua cũ;100000000
```

Ma trận dùng cột `2026-12` thay cặp Tháng và KPI. Dùng tiền nguyên, bỏ trống nếu chưa giao, nhập 0 nếu giao bằng 0. Tên trùng hoặc không rõ người nhận sẽ bị chặn. Ô không gửi lấy từ lưới đã lưu. Mở xem trước, đọc chênh lệch và dừng tại đó nếu chỉ đang tham quan. **Xác nhận** lưu nguồn cho lần phát hành kế tiếp. Để kiểm tra đầy đủ trên bản sao khác, người có quyền phát hành mới chạy lại ngày, xem nguồn mới rồi xác nhận V3 nếu đủ điều kiện. Không tự gán nhóm cho mã chưa rõ. Lưu nội bộ không ghi Google.

**Phút 10–12 · Theo dõi công việc.** Trong Mở chuỗi → Lộ trình, lọc chi nhánh, mở đầu việc, xem người phụ trách, hạn và lịch sử. Thử cập nhật một bước bằng tài khoản có quyền. Quay lại bằng CEO và tải lại để kiểm tra. Chỉ tài liệu được giao mới có liên kết. Mở **Bộ tài liệu mở chuỗi**, tìm “chup anh”, xem phiên bản và hạn đọc. Xác nhận đã đọc và cập nhật tiến độ công việc là hai thao tác độc lập. Các bước là ví dụ để anh Huỳnh góp ý. Đăng xuất cả hai tài khoản.

## Khác biệt theo tài khoản

Quản lý chi nhánh chỉ được xem báo cáo trong phạm vi được cấp. Kế hoạch năm toàn công ty yêu cầu đầy đủ quyền kế hoạch, thu mua, biên và phạm vi. Màn hình hàng hóa vẫn dành cho tài khoản có quyền qua đường dẫn tương thích. Menu riêng của CEO đã bỏ hai lối tắt hàng hóa và chất lượng. Khi chuyển người dùng hoặc bị thu hồi quyền, đăng nhập lại đúng tài khoản. Xem [hướng dẫn M8](user-guide.md) cho các luồng cũ và [biên bản đối chiếu](ceo-nghiem-thu.md) cho phạm vi đã thử.

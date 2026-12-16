# Hàng hóa, kế hoạch và phân loại

## Dùng thử

Dùng môi trường demo đã có dữ liệu theo [README](../README.md). Chạy `make migrate` trên DB demo cần nâng cấp trước khi khởi động ứng dụng. Để thử ghi, dùng một bản sao riêng, giữ nguyên bộ 71 ngày dùng đối soát. Mở `http://localhost:3000`, đăng nhập bằng tài khoản demo và mật khẩu demo đã đặt cục bộ. Không dùng thông tin đăng nhập thật.

1. Vào **Hàng hóa**. Mặc định là ngày phát hành mới nhất. Chọn ngày, chi nhánh, Kiot hoặc nhóm rồi bấm **Áp dụng**. Mở **Bộ lọc chi tiết** để chọn nhiều người thu mua, khoảng giá, tình trạng tồn, ảnh, năm hoặc cảnh báo. Có thể đánh dấu URL để xem lại bộ lọc. Chọn mã để xem lịch sử. **Xuất Excel** lấy toàn bộ kết quả của bộ lọc đang áp dụng.
2. Vào **Chất lượng dữ liệu**. Chọn một cảnh báo để lọc. Một mã có thể thiếu ảnh và thiếu giá vốn cùng lúc nên không cộng các bộ đếm. Tìm theo mã hoặc tên không dấu. Kiểm tra từng mã trong Kiot tương ứng.
3. Vào **Kế hoạch tháng**, chọn kỳ và chi nhánh. Nhập bốn chỉ tiêu. Chọn **Bán hàng** hoặc **Thu mua cũ** để giao chỉ tiêu từng người. Dùng **Chỉ xem người chưa được giao** để rà soát. Đối chiếu số liệu trước khi bấm **Lưu kế hoạch** và **Xác nhận lưu**. Có thể giữ chênh lệch sau khi kiểm tra nguyên nhân.
4. Để nhập nhiều dòng, chọn **Tải mẫu Excel**. Giữ nguyên tên trang, hàng kỹ thuật, bốn cột nhận diện và toàn bộ các dòng. Chỉ sửa cột E. Dán số nguyên, có thể phân cách hàng nghìn bằng dấu chấm. Để văn bản cho số dài vì Excel chỉ lưu chính xác 15 chữ số có nghĩa. Không dùng công thức. Chọn **Nhập Excel**, xem lại lưới và xác nhận lưu. Tệp sai kỳ, trùng dòng, cũ phiên bản hoặc sai cấu trúc sẽ bị từ chối.
5. **Sao chép tháng trước** đưa những chỉ tiêu đã có sang lưới đang sửa, gồm cả số 0. Các ô khác giữ nguyên. Thao tác này chưa ghi vào cơ sở dữ liệu. **Hoàn tác** trả về lần tải gần nhất. **Lịch sử** hiển thị người thực hiện, ngày giờ Việt Nam, chỉ tiêu, chi nhánh và số tiền trước, sau theo từng lần lưu.
6. Kế hoạch có hiệu lực cho lần phát hành tiếp theo. Để xem ngay một ngày đã phát hành, quản trị viên mở **Báo cáo CEO**, chọn đúng ngày và **Chạy lại**. Xác nhận phạm vi toàn công ty. Đối chiếu số bản, kế hoạch tháng và tiến độ trước khi xuất. Việc chỉnh lưới không sửa bất kỳ bản chụp cũ nào.
7. Vào **Phân loại**. Lọc theo mã, họ, chi nhánh hoặc nguyên nhân. Chọn **Xem và phân loại**, kiểm tra Kiot và căn cứ, chọn phạm vi rồi chọn nhóm. Chỉ duyệt khi đủ căn cứ. Xác nhận ở bước cuối sẽ tính lại **ngày phát hành mới nhất**. Kiểm tra số mã còn chờ, số bản và bảng tồn theo nhóm trên Dashboard. Không duyệt mã trong demo chuẩn để xóa cảnh báo.
8. **Quy tắc và lịch sử** cho phép đổi nhóm hoặc vô hiệu hóa quy tắc. Mỗi lần sửa giữ lại quyết định trước. **Cài đặt nghiệp vụ** quản lý tiền tố người thu mua và đối tác nội bộ. Tên đối tác khớp gợi ý chỉ được dùng để xác nhận thủ công. Kiểm tra đúng Kiot, loại đối tác và chi nhánh đối ứng. Gỡ xác nhận làm thay đổi cách tách giao dịch ở lần xử lý mới. Xem **Lịch sử thay đổi** để đối chiếu.
9. Đăng xuất và thử lại bằng các tài khoản trong bảng dưới. Nếu gặp xung đột khi lưu, giữ lại giá trị dự định nhập, xem lịch sử ở cửa sổ khác và tải lại sau khi đối chiếu. Với lỗi đường truyền, thử lại cùng thao tác trước khi thay đổi nội dung.

## Quyền mặc định

| Tài khoản demo | Hàng hóa và chất lượng | Giá vốn, biên | Kế hoạch | Lịch sử sửa kế hoạch | Duyệt, quy tắc, cài đặt và lịch sử | Xuất |
|---|---|---|---|---|---|---|
| `admin.demo` | Toàn công ty | Cả hai | Xem, nhập, xóa ô, sao chép, phân bổ, nhập mẫu | Có | Có | Có, gồm mẫu |
| `ceo.demo` | Toàn công ty | Cả hai | Xem | Không | Không | Hàng hóa, báo cáo |
| `qlcn.danang.demo` | Đà Nẵng | Cả hai | Xem Đà Nẵng | Không | Không | Trong phạm vi |
| `thumua.hoang.demo` | Người thu mua được gán | Giá vốn | Không | Không | Không | Không |
| `sales.demo` | Phạm vi được gán, bán của bản thân | Không | Không | Không | Không | Không |
| `nhanvien.demo` | Không | Không | Không | Không | Không | Không |

Quyền thực tế lấy lại ở backend mỗi yêu cầu. Vai trò kỹ thuật không có quyền kinh doanh mặc định. Truy vấn hàng hóa dùng `scope_filter` trước tổng và phân trang. Chi tiết mua, bán và lịch sử có điều kiện riêng. Không dùng giá vốn làm bộ lọc khi thiếu quyền xem. Xuất cần `export_data`. Đọc kế hoạch cấp chi nhánh cần `see_plan`, `see_purchase` và đủ phạm vi người, Kiot của chi nhánh. Ghi và xem lịch sử sửa cần thêm `manage_plans`. Thay quy tắc tác động toàn công ty và đồng thời phát hành nên yêu cầu quyền đọc báo cáo toàn công ty, `manage_rules` và điều kiện phát hành admin của M4. Không thêm vai trò mới.

## Cách đối chiếu

- Mỗi mã tính một lần trong Kiot. Cùng mã tại hai Kiot là hai dòng. Lưới lấy nguồn nhập xuất tồn của kỳ, kể cả âm và mã không còn trong danh mục. Lịch sử chỉ liệt kê ngày đã chụp có dòng tồn V1 phù hợp. Ngày không có bản chụp vẫn có thể có nguồn kỳ. Không nội suy số tồn lịch sử. Giá trị tồn lấy giá trị cuối kỳ. Biên dự kiến của mã là (giá bán − giá vốn) / giá bán. Thiếu dữ liệu hoặc không chia được hiển thị dấu gạch.
- Tuổi tồn theo ngày nhập hợp lệ. Hàng mới chỉ có ngày tạo mã hiển thị ước tính. Dòng chỉ có năm tách riêng. Cấu hình `setting.inventory_age_limits` nhận dãy số ngày nguyên dương tăng dần. Mặc định 30, 90, 180, 365 theo §9.2. Bộ lọc này độc lập với chỉ tiêu tồn trên 180 ngày.
- Kế hoạch chỉ có kỳ tháng. Tổng công ty lấy từ các chi nhánh, không có ô nhập riêng. Thiếu thành phần thì chưa có tổng đầy đủ. Bán so với cũ cộng mới. Thu mua cá nhân chỉ so với hàng cũ. Chênh lệch bằng tổng đã giao trừ mục tiêu tương ứng. Không tự chia đều, bù trừ hoặc chặn vì lệch phân bổ. Ô trống gỡ chỉ tiêu. Số 0 vẫn là số đã giao, không tạo mẫu số để chia. Không có bước duyệt kế hoạch riêng.
- Phạm vi **mã** dùng cặp Kiot và mã. **Họ** và **từ khóa** áp dụng xuyên Kiot, kể cả mã đã có nhóm nếu quy tắc ưu tiên cho phép. Bộ lọc tìm kiếm không thu hẹp phạm vi này. Nhóm khác phải có căn cứ. R58 không bỏ qua C073. Hãy sửa quy tắc sai thay vì tiếp tục thêm quy tắc trùng.
- Còn W001 hoặc C073 thì giữ chặn phần nhóm. Khi đủ điều kiện, bảng nhóm hiện bốn nhóm và các tổng. Ngày trước chưa phát hành bảng nhóm vẫn trống. BLOCK toàn cục giữ bản hợp lệ trước. M5 không tự cập nhật hàng loạt các ngày lịch sử.

## API và cơ sở dữ liệu

| Đường dẫn | Hành vi |
|---|---|
| `GET /api/products`, `/options`, `/detail`, `/export` | Trang 15, 30 hoặc 60 dòng, bộ lọc, chi tiết, Excel. `quality=true` lọc cảnh báo. Truyền ngày và mã bản khi xem chi tiết, xuất. |
| `GET /api/plans`, `/history`, `/template` | Kỳ dùng ngày đầu tháng. Lưới trả phiên bản, chỉ tiêu hiện tại và tháng trước. Lịch sử phân trang 100 ô. |
| `POST /api/plans/preview`, `POST /api/plans` | Đọc mẫu vào lưới, sau đó lưu riêng danh sách thay đổi. Gửi tiền dạng chuỗi chữ số hoặc null. |
| `GET /api/classification`, `/settings` | Hàng chờ phân trang 15, quy tắc, đối tác, tiền tố, lịch sử cấu hình 50 thay đổi mỗi trang. |
| `POST /api/classification` | Duyệt, sửa, ngừng quy tắc hoặc thay cấu hình. Cần số bản đang áp dụng. |
| `POST /api/reports/ceo` | Nghiệp vụ chạy lại có sẵn ở M4. Tái dựng từ nguồn, kiểm tra, phát hành phiên bản mới. |

Hợp đồng chi tiết nằm trong OpenAPI của FastAPI. Chạy `make api-client` để sinh lại TypeScript. Cookie phiên và CSRF dùng chung M1. Mã 403 báo thiếu quyền, 409 báo xung đột hoặc chặn, 422 báo dữ liệu không hợp lệ. Các thao tác ghi dùng UUID do giao diện cấp cho một nội dung. Gửi lại cùng nội dung và UUID trả biên nhận cũ. Đổi nội dung với cùng UUID bị từ chối. Khóa giao dịch chung với phát hành rồi kiểm tra phiên bản để tránh ghi đè giữa hai phiên.

Alembic `0006` bổ sung `business_change` cho người thực hiện, dấu thời gian, khóa yêu cầu, dấu kiểm tra nội dung, hành động, chi tiết và liên kết bản phát hành. `plan_change_log` lưu từng ô trước và sau với khóa ngoại tới thay đổi và chi nhánh. Hai bảng chỉ thêm. Nhật ký M1 trỏ đến ID thay đổi, không chứa nội dung biểu mẫu. Cột `product_group_rule.kiot_code` cho phép giới hạn theo Kiot, quy tắc cũ không có Kiot vẫn giữ phạm vi cũ. Thêm chỉ mục tra nguồn tồn theo lần chạy và mã. Không sửa migration đã phát hành. Hạ cấp làm mất lịch sử mới và phạm vi Kiot nên chỉ thử hạ cấp trên DB dùng một lần trước khi nhập liệu.

Xem [ma trận nghiệm thu M5](m5-nghiem-thu.md) để biết giới hạn đã kiểm tra.

### Xử lý gián đoạn

Khi thấy **Đang đối soát và kiểm tra phát hành**, đợi kết quả. Nút gửi và đóng hộp thoại được khóa để tránh gửi thêm. Nếu mất phản hồi, giữ nguyên nội dung và chọn **Thử lại** trong hộp xác nhận. Với lưới kế hoạch, bấm lưu và xác nhận lại khi chưa sửa thêm ô. Nếu dữ liệu đã được ghi, hệ thống trả lại biên nhận. Nếu đã thoát trang, kiểm tra lịch sử và số bản đang dùng trước khi quyết định nhập lại. Khi bản mới bị chặn, rà soát nguyên nhân trên Báo cáo CEO. Không tự đổi nhóm để bỏ cảnh báo.

Nếu cần kiểm tra việc đổi tài khoản, dùng hai tab cùng trình duyệt. Quay lại tab cũ sau khi đăng xuất hoặc đổi người dùng ở tab kia. Dữ liệu bị ẩn trong lúc xác minh lại. Kiểm tra tên tài khoản, chi nhánh được phép và các nút thao tác trước khi tiếp tục. Với nội dung đã nhập nhưng chưa lưu, nên lưu hoặc hoàn tác trước khi đăng xuất.

## Bổ sung M5.1

Trên màn hình hẹp, mở nút mang tên trang hiện tại ở đầu trang để chọn chức năng. Dùng Escape để đóng. Trên Hàng hóa, nhập mã hoặc tên trực tiếp, mở **Bộ lọc** để chọn thêm, sau đó **Áp dụng**. Ngày dùng DD/MM/YYYY, kỳ kế hoạch dùng MM/YYYY. Giá trị tồn và giá vốn lấy từ hai trường nguồn độc lập. Nếu thiếu giá vốn hoặc nguồn báo vốn bằng 0, kiểm tra danh mục trước khi diễn giải biên dự kiến. Không chia giá trị tồn cho số lượng để điền giá vốn. Excel hàng hóa ghi thêm số bản ở cột cuối.

### Tư cách nhận chỉ tiêu

Giai đoạn A chưa có danh mục nhân sự kèm ngày hiệu lực. Để giao mới cần liên kết duy nhất với tài khoản đang hoạt động trong phạm vi chi nhánh qua bí danh thu mua hoặc bán hàng. Tên trùng chưa phân giải, không có liên kết, tài khoản nghỉ hay ngoài phạm vi, nhãn chưa xác định, nhóm Đồ gia dụng và bộ phận Kho kiểm hoặc Kiểm hàng chỉ dùng đối chiếu. Tiền tố dùng để đọc mã. Sửa tiền tố không cấp quyền nhận chỉ tiêu. Đây là giới hạn an toàn của demo, cần thay bằng danh mục nhân sự có định danh ổn định trước khi dùng thật.

- Số cá nhân chưa giao chỉ đếm người đủ điều kiện. Tổng phân bổ giữ tất cả khoản đã ghi trong kỳ, kể cả dòng chỉ xem. Nhân viên mới không kế thừa chỉ tiêu khác tên. Khi tái sử dụng cùng tên qua nhiều kỳ, cần đối chiếu lịch sử nhân sự trước khi sao chép.
- Sao chép xem trước kỳ nguồn, kỳ đích, ô thay đổi và số ô có nguy cơ bị thay thế. Giữ nguyên ô đích khi nguồn trống hoặc dòng bị khóa. Số 0 có thể thay thế giá trị cũ. Đóng hộp thoại để hủy, hoặc chọn sao chép vào lưới rồi rà soát chênh lệch trước khi lưu.
- Tệp mẫu chỉ chứa các dòng được sửa. Cột E có định dạng văn bản. Từ 16 chữ số, dán **văn bản gốc**. Nếu bảng tính đã làm tròn, đổi định dạng sau đó không khôi phục được số ban đầu. API từ chối ô kiểu số từ 10¹⁵, công thức, số âm, số lẻ, định dạng sai và giá trị quá 18 chữ số.
- Lưu lại lưới sau khi sửa quyền hoặc khi xuất hiện xung đột cần tải phiên bản mới, xem lịch sử và nhập lại những ô còn cần đổi. Không ghi đè tự động.

### Duyệt và kiểm tra kết quả

1. Bắt đầu với một mã tại một Kiot. Đối chiếu nguồn và sản phẩm mẹ cho phụ kiện. Chưa có căn cứ thì để chờ. Khi dùng họ hoặc từ khóa phải có căn cứ cho cả phạm vi. Không chọn Nhóm khác để hết cảnh báo.
2. Chọn **Tiếp tục**. Đọc phạm vi trên bản phát hành mới nhất, Kiot liên quan, số mã khớp, đổi nhóm, chờ được xử lý, có nhóm bị thay đổi, giữ theo ưu tiên và ví dụ trước/sau. So khớp theo mã rồi họ rồi cụm từ. Cùng cấp xét ưu tiên giảm dần rồi mã quy tắc tăng dần. Phạm vi còn có thể ảnh hưởng mã mới ở các lần xử lý sau. Căn cứ sản phẩm mẹ do người duyệt chịu trách nhiệm đối chiếu.
3. Đổi nhóm hoặc ngừng quy tắc cũng phải xem trước và ghi lý do. Quy tắc cũ được lưu ở trạng thái ngừng. Không có nút tự kích hoạt lại. Xem **Cài đặt nghiệp vụ → Lịch sử thay đổi** để tra người thực hiện, thời gian, căn cứ và bản phát hành.
4. Chờ biên nhận. Tính lại và phát hành trong một giao dịch. Khi bị chặn, xem lý do và số bản vẫn còn hiệu lực, kiểm tra nguồn và chạy lại khi đã xử lý xong. Khi mất phản hồi, giữ nguyên nội dung và thử lại để tra biên nhận trước. Không tạo yêu cầu mới khi chưa xác định kết quả yêu cầu cũ.

| API bổ sung | Điều kiện và ý nghĩa |
|---|---|
| POST /api/classification/preview | Cùng quyền với phê duyệt, cùng yêu cầu CSRF. Trả phạm vi và dấu kiểm tra nội dung. Không ghi quy tắc. |
| POST /api/classification | Quyết định nhóm gửi lại nội dung cùng dấu kiểm tra ở trường `preview`. Tính lại sau khi lấy khóa. Trả 409 khi cũ, 422 khi thiếu căn cứ bắt buộc. |
| POST /api/plans/receipt và /api/classification/receipt | Cùng quyền ghi, người thực hiện, khóa và nội dung yêu cầu. Tra trong khóa phát hành. Biên nhận đã có trả lại với `repeated=true`. Không tìm thấy trả null. |
| GET /api/products?negative=true | Lọc số lượng tồn âm. Quyền xem giá trị tồn và giá vốn vẫn kiểm tra riêng. |

Không thêm migration sau 0006. Thông tin căn cứ và phạm vi lưu tại `business_change.detail`.

### Phiên đăng nhập và nhiều tab

Khi đăng xuất, chờ máy chủ xác nhận. Các tab cùng trình duyệt đang dùng phiên chung sẽ đóng cả chi tiết và biểu mẫu chưa lưu. Nên lưu trước khi thoát. Mở lại trang cũ bằng nút Quay lại vẫn yêu cầu đăng nhập. Khi mất quyền, hệ thống che nội dung trong lúc kiểm tra. Nếu lần kiểm tra thất bại, chọn **Thử lại** sau khi có kết nối. Khi đổi tài khoản hoặc phạm vi, các màn hình trước đó bị gỡ khỏi giao diện.

Tab đang hiện kiểm tra quyền mỗi 20 giây, thêm một lần khi quay lại tab. Việc kiểm tra định kỳ không kéo dài hạn phiên. Trình duyệt có thể trì hoãn hẹn giờ khi thiếu tài nguyên. Máy chủ vẫn kiểm tra quyền trên từng yêu cầu và trước khi ghi biên nhận.

# Mở chuỗi · Hướng dẫn trình diễn và vận hành

## Nạp kho trên bản demo có sẵn

Trong Ubuntu, dùng cấu hình demo hiện có. Kiểm tra mình đang ở đúng bản demo và PostgreSQL đã hoạt động. Nếu đây là lần đầu trên máy mới, chuẩn bị môi trường theo README và dùng `make demo-seed` để nạp cả Quản trị và kho. Trên demo đã có tài khoản, lệnh dưới chỉ nâng migration và thêm kho mẫu một lần. Giữ nguyên mật khẩu, dữ liệu và quyền của các tài khoản hiện có.

```bash
cd ~/thientien-platform
export COREPACK_ENABLE_DOWNLOAD_PROMPT=0
uv sync --locked --project backend
docker compose --env-file infra/.env -f infra/docker-compose.yml up -d --wait postgres
make demo-documents
make dev
```

Mở http://localhost:3000. Dùng mật khẩu thử nghiệm đã đặt riêng. Có thể chạy lại `make demo-documents` mà không đặt lại hạn đọc, tệp, lịch sử hoặc bản nháp đã sửa. Lệnh cần sáu tài khoản mẫu và phạm vi demo phù hợp. Khi đã có kho, không dùng seed để xử lý tệp mất.

## Thử trong 5–10 phút

1. Vào bằng **admin.demo**, chọn **Quản lý tài liệu**. Tìm “Chụp ảnh hàng hóa”, chọn bản hiện hành và **Tải tệp**. Đây là PDF minh họa tự tạo. Dùng tệp này để thử giao riêng một tài liệu mới.
2. Bấm **Tạo tài liệu**, đặt tên “Thực hành cửa hàng Sao Mai”, chọn Bộ quy chuẩn, người phụ trách, hôm nay, bắt buộc đọc trong hai ngày. Đính PDF vừa tải. Bấm **Thêm điều kiện**, chọn đích danh Nhân viên, giữ trống hai ô còn lại. Lưu nháp. Chọn **Xem trước phát hành**, **Kiểm tra người nhận**. Phải có đúng một người thuộc Đà Nẵng. Bấm **Xác nhận phát hành**.
3. Mở cửa sổ riêng tư bằng **nhanvien.demo**. Trang đầu là **Mở chuỗi**. Trong Thư viện nhập `sao mai tray xuoc`, bấm Tìm kiếm. “Trầy xước” chỉ có trong thân PDF. Mở kết quả, sao chép địa chỉ chi tiết. Bấm **Tải tệp**, đọc và quay lại. Trước khi bấm **Tôi đã đọc và hiểu**, báo cáo vẫn có một người chưa xác nhận. Bấm nút rồi kiểm tra ngày giờ được ghi.
4. Dùng hồ sơ trình duyệt khác hoặc đăng xuất rồi đăng nhập **ceo.demo**. Dán đường dẫn vừa sao chép. Không hiện tiêu đề, tên tệp hay nội dung. Tìm cùng cụm từ cũng không ra tài liệu này. Không chia sẻ phiên đăng nhập bằng cách chỉ mở thêm một tab.
5. Quay về quản trị, mở hồ sơ vừa tạo. Xem **Theo dõi xác nhận**, bấm **Đã xác nhận** và kiểm tra đúng Nhân viên. Quay lại, chọn **Thêm phiên bản**, ghi thay đổi, thử đính DOCX mẫu tải từ “Gắn nhãn sản phẩm”. Chọn hiệu lực hôm nay, giữ người nhận, kiểm tra rồi phát hành. Nhân viên mở lại thấy bản 2, cần xác nhận mới. Bản 1 giữ người và giờ cũ, bản 2 có một người chưa xác nhận. Bấm Đà Nẵng rồi Hà Nội để thấy lần lượt một và không người.
6. Có thể lưu trữ hồ sơ vừa thử. Thao tác này dừng giao và giữ lịch sử. Tránh lưu trữ tài liệu mẫu đang được dùng để trình diễn.

## Hướng dẫn người dùng

- Cần tôi đọc ưu tiên quá hạn, rồi tới hạn gần nhất. Bấm xem tất cả nếu còn nhiều tài liệu. Thư viện lọc theo thư mục và cả thư mục con, thẻ, yêu cầu và trạng thái. Tìm theo các từ có hoặc không dấu. Phần mềm tìm được trong văn bản PDF và DOCX. Bản quét không lớp chữ, hình ảnh, XLSX và PPTX chỉ tìm theo thông tin tài liệu.
- Mở tệp dùng trình đọc PDF hoặc ảnh của thiết bị. Nếu không xem được, hãy dùng Tải tệp. Tệp Office cần ứng dụng tương thích. Kiểm tra đúng phiên bản trước khi xác nhận. Nếu tab cũ báo thay đổi, tải lại trang và đọc bản mới.
- Hạn đọc tính theo lịch Việt Nam, kể cả ngày đầu được giao. Nhận ngày 10, hạn hai ngày thì từ 00 giờ ngày 12 là trễ. Vẫn có thể xác nhận sau hạn. Đã mở hoặc tải chưa được tính là xác nhận. Xác nhận thể hiện lời khai của người đọc. Tài liệu tham khảo không phát sinh nợ đọc.
- Người quản lý danh mục toàn hệ thống dùng **Sửa danh mục**, chọn mục cha và nhập số thứ tự. Không có lệnh xóa cây. Muốn giao hai cặp chi nhánh và vai trò hãy thêm hai dòng. Các ô trên cùng dòng phải cùng khớp. Người khớp nhiều dòng chỉ tính một lần. Có thể thu quyền ngay bằng Điều chỉnh người nhận, kiểm tra và xác nhận lại. Với lịch phát hành tương lai, kiểm tra riêng cả bản hiện hành và bản đã hẹn. Muốn dừng toàn bộ, chọn lưu trữ.
- Chỉ người có quyền quản lý tài liệu và đủ phạm vi mới được xem lịch sử và báo cáo. Bộ lọc chi nhánh thống kê theo chi nhánh giao. Bấm thẻ thống kê để xem người tương ứng. Quá hạn nằm trong chưa xác nhận. Xác nhận trễ nằm trong đã xác nhận. Không cộng hai nhóm con này thêm lần nữa. Xem các [quy ước cần chốt](adr/ADR-020.md).

## Quản lý danh mục và giao đúng người

1. Vào **Quản lý tài liệu → Sửa danh mục**. Trong **Danh mục cần sửa**, chọn **Tạo mới** hoặc một mục đã có. Nhập tên, chọn **Mục cha** hoặc **Cấp gốc**. Dùng số nhỏ hơn để xếp trước trong cùng cấp, rồi bấm **Lưu danh mục**. Không chọn chính nó hoặc mục con làm cha.
2. Khi tạo hồ sơ, kiểm tra phạm vi chi nhánh trước khi lưu nháp. Phạm vi này cố định sau khi tạo. Muốn giao cho toàn bộ nhân viên bán hàng Đà Nẵng và người thu mua Hà Nội, thêm hai dòng điều kiện. Dòng đầu chọn Đà Nẵng và vai trò bán hàng. Dòng sau chọn Hà Nội và vai trò thu mua. Chỉ chọn chi nhánh nếu mọi vai trò trong chi nhánh đều cần nhận. Để giao riêng một người, chọn đích danh trên một dòng riêng.
3. Kiểm tra từng tên và chi nhánh ở bước xem trước, kể cả khi tổng người nhận đã đúng. Một người khớp nhiều dòng vẫn chỉ xuất hiện một lần. Khi không có người nhận hợp lệ, kiểm tra quyền Mở chuỗi, trạng thái tài khoản và phạm vi chi nhánh. Không mở rộng quyền để bỏ qua cảnh báo.
4. Bản nháp hoặc bản hẹn ngày chưa thay thế bản đang đọc. Khi cần thay đổi nội dung đã phát hành, thêm phiên bản và mô tả thay đổi. Sau khi bản mới có hiệu lực, chọn đúng số bản khi theo dõi. Bấm **Chưa xác nhận** để xem toàn bộ người cần nhắc hoặc **Trong đó quá hạn** để ưu tiên người đã lỡ hạn.

## Xử lý sự cố

| Hiện tượng | Cách xử lý |
|---|---|
| Không tìm được tài liệu | Xóa bộ lọc, kiểm tra tài khoản, ngày hiệu lực, bản hiện hành và danh sách giao. Với ảnh hoặc bản quét, thử tìm bằng tên, mô tả hoặc thẻ. |
| Tab cũ báo tài liệu thay đổi | Tải lại hồ sơ, kiểm tra bản vừa lưu trước khi nhập lại thay đổi. Người đọc cần mở đúng bản hiện hành trước khi xác nhận. |
| Đã lưu nháp nhưng tệp bị từ chối | Mở lại nháp, kiểm tên tệp, định dạng và giới hạn. Chọn lại tệp hợp lệ rồi kiểm tra nội dung trước khi phát hành. |
| Mất kết nối lúc lưu hoặc xác nhận | Mở lại đúng hồ sơ và số phiên bản. Kiểm tra lịch sử hoặc giờ xác nhận trước khi thử lại. |
| Liên kết tải không còn mở được | Trở lại thư viện để kiểm tra quyền và bản đang áp dụng. Nếu vẫn được giao mà hệ thống báo không xác minh được tệp, báo quản trị viên kiểm tra bản lưu. |

## Lưu trữ và kiểm tra

Migration 0008 thêm sáu bảng, khóa và chỉ mục tìm kiếm. PostgreSQL dùng unaccent đã có trong nền. Tệp riêng ở `data/files` mặc định, cấu hình bằng DOCUMENT_ROOT tuyệt đối ngoài webroot. Container dùng volume riêng tại `/data/files`, tiến trình 10001. Giới hạn 25.000.000 byte. Chỉ nhận PDF, DOCX, XLSX, PPTX, PNG và JPG. Cần xóa liên kết ngoài hoặc xuất bản tĩnh nếu tài liệu chứa chức năng chủ động. Khi ứng dụng từ chối tệp, giữ bản cũ và kiểm tra bản gốc. Không tự đổi đuôi để tải lên.

Kiểm tra kho trên demo bằng `(cd backend && uv run --locked python tests/verify_library.py)`. Công cụ liệt kê số dòng và dấu kiểm từng bảng, đọc lại tệp để đối chiếu SHA-256. Dùng lệnh trước và sau khôi phục, khi chưa có ghi mới. Với tệp mất hoặc sai dấu kiểm, chặn phục vụ tệp đó, kiểm tra quyền đọc volume, truy vết bằng ID phiên bản và request_id rồi khôi phục đúng byte từ bản lưu cùng thời điểm. Không sửa giá trị SHA trong DB cho khớp tệp sai.

## Sao lưu và phục hồi thử trên demo

Chọn một khoảng dừng ghi cho cả API và worker, chờ giao dịch tải lên hoàn tất. Giữ kho sao lưu riêng, hạn chế quyền đọc và mã hóa trước khi chuyển sang lưu trữ dài hạn. Trong shell có sẵn PGHOST, PGPORT, PGUSER, PGDATABASE và xác thực riêng, dùng công cụ PostgreSQL cùng phiên bản. Nếu dùng Docker, có thể chạy các lệnh PostgreSQL qua `docker exec` và truyền bản sao bằng stdin, stdout. Luôn tạo đích mới.

```bash
set -eu
umask 077
mkdir -p data/m7
save=$(mktemp -d "$PWD/data/m7/snapshot.XXXXXXXX")
root=${DOCUMENT_ROOT:-"$PWD/data/files"}
pg_dump -Fc -d "${PGDATABASE:?}" > "$save/db.pg"
cp -a "$root" "$save/files"
(cd backend && uv run --locked python tests/verify_library.py) > "$save/source.txt"
(cd "$save" && sha256sum db.pg files/* > hashes && sha256sum -c hashes)
```

Đảm bảo cấu hình ứng dụng và PGDATABASE cùng chỉ đến nguồn. Sau khi đã sao lưu nhất quán có thể tiếp tục ghi ở nguồn. Tách môi trường thử, đặt tên DB mới chưa tồn tại và biến DATABASE_URL tương ứng trong phiên riêng. Không truyền URL chứa thông tin xác thực lên dòng lệnh hay in ra. Phục hồi ở cùng phiên bản phần mềm.

```bash
target="tt_restore_$(date +%Y%m%d%H%M%S)"
createdb "$target"
pg_restore --exit-on-error -d "$target" < "$save/db.pg"
cp -a "$save/files" "$save/recovered"
export DOCUMENT_ROOT="$save/recovered"
export DATABASE_URL="postgresql+psycopg:///$target"
(cd backend && uv run --locked python tests/verify_library.py) > "$save/target.txt"
cmp "$save/source.txt" "$save/target.txt"
```

Trước khi cho dùng lại, kiểm tra thêm bằng tài khoản có quyền và ngoài quyền, phiên bản có hiệu lực, tìm kiếm, tải lại, xác nhận và danh sách chưa đọc. Bản sao thiếu hoặc lệch phải được cách ly. Không hạ migration 0008 trên kho có dữ liệu cần giữ. Việc hạ migration xóa các bảng này. Nếu phải quay lại, giữ nguyên kho và phục hồi cặp DB, tệp đã kiểm tra tại đích mới.

## Sau bản demo

- Giai đoạn D cần anh Huỳnh duyệt cây, người phụ trách, phạm vi giao và xem lịch sử, cách tính hạn khi giao lại hoặc chuyển chi nhánh và thời gian giữ bản cũ. Việc đồng bộ danh sách nhân viên và nhập tài liệu thật cần kế hoạch riêng sau khi duyệt quyền.
- Trước khi nhận tài liệu doanh nghiệp, cần bổ sung quét mã độc, hạn mức dung lượng, quy trình sao lưu vận hành và kiểm tra thiết bị thực. Triển khai, giám sát hạ tầng và kết nối KiotViet thật nằm ngoài đợt này.
- Hỏi đáp quy chế bằng AI và kiểm đếm tồn kho thực tế thuộc giai đoạn sau. M7 không gửi tài liệu cho trợ lý AI hay dịch vụ đọc tệp bên ngoài.

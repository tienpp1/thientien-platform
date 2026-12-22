# Nâng bản demo M8 lên bản CEO

Áp dụng riêng cho bản demo có sẵn sáu tài khoản, schema 0008, năm nguồn giả lập và kho tài liệu M7. Xem [ADR-022](adr/ADR-022.md), [đối chiếu nghiệp vụ](ceo-nghiem-thu.md) và [hướng dẫn vận hành nền](runbook.md). Giữ nguyên máy chủ nếu chưa đáp ứng đủ điều kiện. Không dùng quy trình khởi tạo máy mới cho máy đang có dữ liệu.

## Các điểm dừng

1. Đối chiếu nhánh, lịch sử, cây mã và CI cho đúng SHA đã merge vào main. Đối chiếu tên máy, người vận hành, thư mục demo, cấu hình đích, tên miền và chứng thư, định danh PostgreSQL, ảnh, mã băm Compose, Caddy, phiên bản hiển thị và khóa triển khai. Dùng xác thực đã cấp qua kênh tin cậy. Xác minh trước khả năng đăng nhập từng vai trò và đường quản trị dự phòng.
2. Chạy `bash infra/scripts/deploy.sh preflight` với môi trường demo đã cấu hình. Kiểm tra dung lượng đủ cho đồng thời bản cũ, ảnh mới, dữ liệu khôi phục và vùng tạm. Lưu mốc dữ liệu bằng `infra/scripts/check-baseline.sql`, kiểm thêm các phạm vi, tệp và lịch sử thực tế trên máy đó. Không lấy số liệu từ máy phát triển làm mốc thay thế.
3. Cần có kho restic ngoài máy đã xác thực, mã kho đã ghim và cấu hình phục hồi được bảo vệ riêng. Với S3, chạy `backup` rồi `restore offsite` qua cùng công cụ để kiểm kho, giải mã, khôi phục độc lập và khởi động thử. Mỗi đích có biên nhận riêng. Bản sao cấu hình riêng lẻ không thay thế cơ sở dữ liệu và tệp. Nếu chưa cấu hình S3, chỉ dùng phương thức ổ E được ủy quyền riêng bên dưới. Thiếu điều kiện thì giữ nguyên bản đang chạy, kể cả cấu hình SHA.
4. Sau các bước trên mới sao lưu cấu hình kín và cập nhật nguyên tử riêng trường `approved_sha` bằng SHA đầy đủ đã kiểm. Giữ quyền, chủ sở hữu và mọi giá trị khác. Dùng cây sạch đúng SHA và nhãn ứng viên chưa sử dụng với `build`. Đối chiếu nhãn revision và ID của ba ảnh, kiểm lại SHA, phiên bản, khóa và nguồn đang chạy. Chế độ `--work` chỉ dành cho diễn tập trên máy phát triển.
5. Dùng tiến trình có giám sát độc lập với phiên SSH, ghi nhật ký bảo mật. Chạy `upgrade` với **tên phiên bản đầy đủ do lệnh build trả về**. Nếu chưa bảo đảm tiếp tục chạy khi mất SSH, dừng trước khi chuyển.

## Luồng chuyển và quay lại

- `release.py` giữ khóa độc quyền. `upgrade.py` kiểm quyền triển khai, khôi phục thử ngoài máy rồi kiểm lại đích đang chạy. Khi ngừng ghi, công cụ dừng cổng web, worker và ứng dụng, kiểm các phiên DB còn lại rồi chụp bản cuối. Không ghi thủ công trong thời gian này.
- `archive.py` lấy DB và đúng tệp tham chiếu trong cùng ảnh PostgreSQL, kiểm SHA-256 và so dữ liệu tại một dự án phục hồi mới. Với đường nâng cấp, công cụ giữ lại ổ dữ liệu và tệp sau khi kiểm. Lệnh khôi phục kiểm tra thông thường vẫn chỉ dọn đích tạm của chính nó.
- Alembic chạy trên **bản phục hồi**. Kiểm một head 0009, kiểm sai khác mô hình, đối chiếu các bảng cũ và yêu cầu ba bảng mới trống. Giữ nguyên các volume M8. Sau khi chuyển, bản ghi phát hành dùng trường `storage` để chọn đúng cặp volume đã nâng. Lần phục hồi sau luôn cấp đích mới, tách khỏi cặp đang chạy.
- Caddy chặn thao tác ghi nghiệp vụ với HTTP 503 khi kiểm. Chỉ cho phép đăng nhập, đăng xuất và hỏi AI nội bộ bên cạnh các yêu cầu đọc. Worker demo chỉ gửi tín hiệu hoạt động. Lưu ý có nhật ký và phiên thử. Đối chiếu số liệu, tài liệu, vai trò, tệp xuất được phép bằng GET, HTTPS, giao diện, trợ lý và nhật ký. Không dùng thao tác thay đổi dữ liệu để thử trực tuyến.
- Công cụ chờ tối đa 15 phút ở bước kiểm trực tuyến. Chỉ sau khi kiểm thành công mới tạo tệp xác nhận `verified-<storage>` trong thư mục demo qua kênh quản trị tin cậy, ghi nguyên tử với mode 0600 bằng tài khoản vận hành. JSON chỉ gồm `sha` đầy đủ và `storage` khớp chính xác `candidate.json`. Không chuẩn bị trước tệp này. Nếu kiểm thất bại, không cấp xác nhận. Hết hạn, sai xác nhận hoặc lỗi trong lúc chuyển sẽ kích hoạt đường quay lại.
- Khi còn khóa ghi, công cụ dừng ứng dụng thử, gắn lại DB và kho cũ nếu đã chuyển, kiểm schema, đưa M8 trở lại rồi kiểm HTTPS. Xác minh từ ngoài, đăng nhập, đối chiếu dữ liệu và phục hồi cấu hình phê duyệt nếu hủy. Không dùng riêng lệnh rollback để chạy M8 trên DB 0009. Không hạ schema có lịch sử.
- Sau khi xác nhận và mở ghi, kiểm lại qua Internet, theo dõi dịch vụ và làm bản sao mới kèm kiểm phục hồi. Nếu có lỗi sau khi mở ghi, giữ cả hai bộ, cô lập ghi khi cần và đối soát trước khi quyết định. Không tự động phục hồi đè. Nếu tiến trình bị ngắt bất thường, đối chiếu container, volume đang gắn, phiên bản, `current.json`, `previous.json`, `candidate.json` và lịch sử trước mọi thao tác tiếp theo.

## Kiểm thử trên máy phát triển

Chỉ dùng đích vòng lặp riêng đã bật cổng diễn tập và đang chạy M8 với schema 0008. Lệnh `rehearse-rollback` trên bản dựng mới tiêm lỗi sau khi đã khởi động bản nâng và kiểm chặn ghi, trước khi mở ghi. Kiểm lại HTTPS, đăng nhập, số liệu và tài liệu M8. Chạy `upgrade` trong cùng môi trường cách ly. Kiểm kế hoạch năm chưa có dữ liệu, quyền tạo bản, ghi thử các lần sửa và liên kết tháng qua API, kiểm W001. Dùng `backup` và `restore local` cho 0009. Danh mục kiểm gồm `plan_edition`, `plan_confirmation`, `report_confirmation`, kể cả bảng trống. Một diễn tập local không chứng minh có kho ngoài máy hay đã triển khai trực tuyến.

## M9 · Nhận kho mã hóa về ổ E theo đợt

Áp dụng [ADR-023](adr/ADR-023.md) cho đợt chuyển demo có người trực. Giữ các điểm dừng, xác minh SSH, CI, khóa, quyền riêng và quy trình kiểm HTTPS ở trên. Không khai báo S3 giả, không dùng lệnh này để tắt kiểm tra định kỳ. Khi chưa có S3, kiểm giám sát S3 vẫn có thể báo thiếu.

### Trước bảo trì

1. Trên WSL của chủ máy, chạy `python3 -B infra/scripts/windows_drive.py` trong phiên Windows của chính người vận hành. Kiểm tra ổ cố định, NTFS, ánh xạ WSL, chia sẻ, điểm chuyển hướng, chủ sở hữu, quyền kế thừa, ghi và đọc thực tế. Chỉ tạo thư mục mới với quyền riêng. Nếu có thư mục không an toàn thì dừng. Kiểm thêm dung lượng vật lý của ổ chứa WSL, Docker và dữ liệu tạm. Không dùng C cho bản dựng hoặc kho.
2. Dùng SHA đầy đủ của main đã kiểm trên cả hai máy. Trên VPS phải dùng đúng môi trường triển khai demo đã có. Đối chiếu định danh máy, tên miền, TLS, khóa SSH đã tin cậy, đường cứu hộ, trạng thái hiện tại và cấu hình M8. Kiểm số liệu và tài liệu theo quy trình trên. Xác minh tệp khôi phục GPG ở WSL khớp bản đã bảo vệ. Giữ mật khẩu riêng. Không đưa dữ liệu khôi phục vào câu lệnh hay bằng chứng.
3. Với mỗi cặp lệnh bên dưới, tạo mã phiên riêng bằng `python3 -c 'import secrets; print(secrets.token_hex(16))'`. Đặt cùng mã trong `RUN` ở hai đầu. Dùng máy trạm nhận hoạt động trước hoặc ngay khi bắt đầu phía VPS. Đặt `ACTION` bằng `trial`, `upgrade`, rồi `after` tương ứng. `SHA` là SHA của công cụ đã merge. `SOURCE_SHA` là SHA đầy đủ đang phục vụ, dùng SHA M8 cho trial và upgrade, dùng chính SHA mới cho after. Địa chỉ máy, cổng, đường dẫn khóa SSH và tệp GPG lấy từ hướng dẫn kín của chủ máy. Lời nhắc GPG và sudo chỉ nhập trong cửa sổ riêng. Không ghi màn hình.
4. Trên VPS dùng phiên độc lập với đường SSH, ví dụ tmux đã kiểm sống sau ngắt kết nối. Đăng nhập đúng tài khoản vận hành và xác thực sudo ở chính phiên chạy khi cần. Giữ khóa triển khai suốt từng thao tác. Dừng nếu chưa chắc tiến trình độc lập, hết quyền hoặc có người vận hành khác. Đủ dung lượng cho cả hai thế hệ, bản phục hồi thử, dump, WAL, các kho mới và hai chiều truyền. Kiểm riêng phân vùng Docker. Giới hạn gói 12 GiB, kiểm tra ban đầu phía nhận tối thiểu 8 GiB và khi truyền cần dư ít nhất 1 GiB sau khi ghi.

Máy trạm WSL chạy một lần cho mỗi phiên, giữ máy bật và mạng ổn định.

```bash
python3 -B infra/scripts/receive_demo.py "$RUN" "$SHA" "$ACTION" \
  --source "$SOURCE_SHA" --server "$OPERATOR_HOST" --port "$SSH_PORT" --key "$SSH_IDENTITY" \
  --recovery "$RECOVERY_GPG"
```

Phía máy chủ dùng từng lệnh ở đúng thời điểm.

| Giai đoạn | Lệnh trên VPS | Cần xác minh trước bước tiếp |
|---|---|---|
| trial | `bash infra/scripts/deploy.sh backup --operator-run "$RUN"` | M8 đang chạy, đối chiếu cả hai đầu, phục hồi độc lập và sáu vai trò. Có kết quả mới được phê duyệt SHA và build theo bước 4 ở trên. |
| upgrade | `bash infra/scripts/deploy.sh upgrade "$VERSION" --operator-run "$RUN"` | Bản thử mới khi M8 còn chạy, xác nhận máy nhận còn trực, không còn phiên khách, ngừng ghi, bản cuối, khôi phục, migration, kiểm trực tuyến với TT_REVIEW và xác nhận đúng thế hệ. |
| after | `bash infra/scripts/deploy.sh backup --operator-run "$RUN"` | Website và worker đúng bản mới sau mở ghi. Kiểm lại bản sao 0009, ba bảng lịch sử, M7 và đăng nhập trên đích thử. |

Thông báo dự kiến gián đoạn trước `upgrade`. Xác minh khách không thao tác trước khi chạy. Khi không xác định được, hẹn lại giờ. Công cụ từ chối cả phiên chưa hết hạn dù đang rảnh. Không cưỡng bức đăng xuất. Không lặp lại lệnh sau mất mạng khi chưa kiểm tra phiên cũ, khóa, HTTPS và hai thế hệ.

### Xác minh và xử lý lỗi

- Kho ở `E:\ThienTien-Backup\<RUN>\<phase>-<nonce>`. Chỉ giữ làm bằng chứng đạt khi `vault.zip` và `offer.json` đã ghi xong, đọc lại, mã băm khớp và máy chủ xác minh phục hồi đúng mô tả trong `attended-<RUN>/<phase>/restored.json`. Thư mục `.part`, thông báo tải xong, hoặc tệp GPG riêng không đủ. Ghi mã băm và mốc thời gian vào nhật ký riêng.
- Mỗi chiều truyền giới hạn 380 giây, máy chủ đợi gói trả về tối đa 900 giây. Trước ngừng ghi cần thử thách mới trong 60 giây. Một lần kiểm độc lập hoặc giai đoạn chuyển có giới hạn 60 phút, trong đó chờ nghiệm thu trực tuyến tối đa 15 phút. Đây là giới hạn dừng, không phải dự kiến gián đoạn. Mất SSH trước khi chuyển thì giữ M8. Nếu đang khóa ghi mà quá hạn hoặc sai dữ liệu, tiến trình độc lập trên VPS quay lại bộ cũ. Kiểm tra lại HTTPS, đúng schema, tài liệu, sáu tài khoản và cấu hình trước khi kết luận. Các hạn chờ này không thay thế đường cứu hộ khi máy chủ hoặc Docker bị treo.
- Sau khi đã ghi nhận thế hệ mới, giữ nguyên cả hai bộ nếu gặp lỗi. Không phục hồi chồng lên dữ liệu đang sử dụng. Giữ riêng bản GPG và bí mật mở khóa, mã nguồn và bộ ảnh đúng phiên bản. Chưa có chính sách tự động xóa bản cũ.
- Để kiểm lại ngoại tuyến, trên máy cách ly có đủ dung lượng, đối chiếu SHA-256 gói và mô tả với nhật ký gốc. Dùng `attended.unpack` với thư mục mới. Cấp mật khẩu kho bằng cơ chế kín đọc từ cấu hình GPG, đối chiếu mã kho qua `restic cat config`, chạy `restic check --read-data`, khôi phục đúng ID dài bằng `restic restore --verify` vào thư mục trống. So SHA-256 manifest và từng tệp trước khi dùng. Khôi phục db.pg vào DB mới, kiểm `archive.summary`, bản phát hành, quyền và tệp tham chiếu đúng phiên bản. Không dùng bản khác từ VPS thay thế.

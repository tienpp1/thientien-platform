# Vận hành bản dùng thử Thiên Tiến

Phạm vi là máy chủ **demo biệt lập** với dữ liệu tổng hợp. Chưa có địa chỉ Internet để bàn giao. Không sử dụng máy cá nhân làm máy chủ. Không áp dụng hướng dẫn này vào production. Xem [biên bản](m8-nghiem-thu.md), [hướng dẫn người dùng](user-guide.md) và [ADR-021](adr/ADR-021.md).

## 1. Điều kiện trước khi làm

- Tiến xác nhận bằng văn bản định danh máy demo, chủ máy, IP, tên miền phụ demo, tài khoản SSH, đường khôi phục, cách chuyển mã hoặc image, SHA được duyệt và thời điểm bảo trì. Đối chiếu bằng bảng điều khiển nhà cung cấp. Thiếu thông tin thì chỉ chạy thử cục bộ.
- Trên VPS Ubuntu 24.04 riêng tại Việt Nam, chuẩn bị Git, Bash, Python 3.12, curl, dữ liệu múi giờ, Docker Engine với BuildKit và plugin Compose v2 từ nguồn chính thức. Kiểm tra bằng `docker version`, `docker compose version`, `python3 --version`, `df -h`, `docker system df`, `timedatectl`. Dự trù chỗ cho ảnh cũ, kho, một bản dump, hai bộ tệp, DB tạm và WAL. Mốc chặn 3 GiB của công cụ chỉ là giới hạn tối thiểu.
- Dùng quản trị viên kỹ thuật riêng, quyền Docker tương đương quyền quản trị máy. Kiểm tra khóa máy chủ và SSH key, mở được phiên thứ hai và console cứu hộ trước khi siết SSH. Hạn chế SSH theo IP, tắt đăng nhập root và mật khẩu khi an toàn. Bật cập nhật bảo mật, chống đăng nhập bất thường và đồng bộ thời gian. Vai trò admin trong ứng dụng không cấp quyền máy chủ.
- Chỉ cho phép Internet tới TCP 80 và 443. Kiểm tra cả quy tắc nhà cung cấp, [cách Docker chuyển tiếp cổng](https://docs.docker.com/engine/network/packet-filtering-firewalls/), IPv6 và kết quả `docker ps --format '{{.Names}} {{.Ports}}'`. Không công khai 3000, 5432, 8000 hoặc quản trị Caddy.
- Tạo bản ghi A trỏ đến VPS. Chỉ tạo AAAA khi đường IPv6 thực sự tới đúng máy. Xác minh từ mạng ngoài bằng trình phân giải độc lập. Đợi DNS và hai cổng sẵn sàng cho [Caddy cấp chứng thư](https://caddyserver.com/docs/automatic-https). Không dùng chứng thư tự ký với khách. Giữ volume caddy-data và caddy-config qua nâng cấp.
- Sao lưu thông số đích, mã truy cập kho và khóa khôi phục vào Bitwarden có phân quyền. Không chép chúng vào kho restic đang cần chính khóa đó. Không dùng biến kết nối thật. Để riêng tài khoản hệ thống, cổng demo và máy production.

## 2. Chuẩn bị bản dựng

Chạy ở gốc bản mã sạch của đúng SHA đã qua CI, lấy bằng Git theo quyền đọc hoặc gói mã được duyệt. Xác minh `git rev-parse HEAD`, `git status --porcelain`. Không dùng mã sửa tay trên máy chủ. Các lệnh dưới dùng thư mục riêng của tài khoản vận hành, có thể dùng đường dẫn khác. Không đặt trong thư mục web. Dùng một tên dự án mới duy nhất, không tái sử dụng volume đã có.

```bash
umask 077
export APP_MODE=demo
export TT_DEMO_DIR="$HOME/tt8-local"
bash infra/scripts/validate.sh
infra/scripts/deploy.sh init tt8-local
infra/scripts/deploy.sh preflight
infra/scripts/deploy.sh build 0.8.0-rc.4
```

- Lệnh trên mặc định chỉ dùng localhost. Khi đã có VPS được phép, **thay** lệnh init bằng `infra/scripts/deploy.sh init tt8-vps --host "$DEMO_FQDN"` ở thư mục đích mới trên VPS đó. Tên phải bắt đầu bằng demo. Cấu hình đích sẽ bị từ chối cho đến khi đối chiếu đúng máy, tên miền và SHA. Trong trình soạn thảo kín đặt approved_host trùng host, approved_sha bằng SHA đầy đủ, ssh_recovery_checked và enabled thành true sau khi đã kiểm. Kiểm lại quyền thư mục 700 và target.json 600. Không in cấu hình bằng docker inspect hay compose config không có -q.
- target.json lưu định danh máy và dự án, mật khẩu PostgreSQL riêng cho quản trị và ứng dụng, khóa ứng dụng và mật khẩu restic. Các trường kết nối được chuyển vào đúng dịch vụ bằng Compose. Không truyền vào build. Cấu hình không đọc tệp .env phát triển. Luôn dùng mock, tắt kết nối ngoài. API và worker chỉ vào mạng nội bộ.
- Chép lại định danh **phiên bản** ở dòng cuối bước build vào RELEASE_ID, bao gồm phần SHA. Thư mục phiên bản chứa images.json, digest của image, bản Compose và Caddyfile. Lưu gói cùng bản sao image bất biến bằng cơ chế được phép. Không dùng lại tên phiên bản đã tạo. Tùy chọn --work chỉ dành cho thử máy riêng và bị chặn trên VPS.

## 3. Khởi tạo và nâng cấp

### Cài trắng

```bash
infra/scripts/deploy.sh install "$RELEASE_ID"
infra/scripts/healthcheck.sh
infra/backup/backup.sh
infra/backup/restore-test.sh local
```

Công cụ tạo PostgreSQL, vai trò, dấu đích, nâng schema, nạp dữ liệu mẫu, khởi tạo kho M7 và cấp lại tài khoản trước khi mở Caddy. Nếu bị ngắt trước khi tạo bảng, kiểm tra đúng định danh và dùng `infra/scripts/deploy.sh resume "$RELEASE_ID"`. Nếu đã có bảng, dừng và đối chiếu số lần phát hành, trạng thái tạo tài khoản, tệp và bản sao. Không chạy lại install, không xóa volume. Riêng máy cục bộ đã nạp đủ 71 ngày, 21 phiên bản M7 và 6 tài khoản nhưng bị ngắt trước khi ghi current.json, kiểm lại đích và gọi `infra/scripts/deploy.sh finish-local "$RELEASE_ID"` để nối tiếp phần khởi động HTTPS. Nếu cần thử lại từ trắng thì dùng dự án riêng mới.

### Tiếp nhận M7

Chỉ sử dụng bản M7 demo đã xác minh nguồn. Dừng ghi trên bản sao M7, dùng [quy trình M7](m7-mo-chuoi.md) tạo dump -Fc và sao chép đúng bộ tệp. Ghi SHA-256 nguồn trước khi chuyển. Kiểm tra nguồn không có tệp thật, thông tin xác thực dịch vụ thật hoặc tài khoản ngoài dự kiến. Không nạp dump không rõ nguồn.

Ở đích **mới**, sau init và build, đặt bản sao riêng trong TT_DEMO_DIR/transfer với db.pg, files/ và index.json. Trong index.json đặt mode bằng demo, target bằng id của đích mới và sha256 bằng mã SHA-256 đã xác minh của dump. Chỉ tài khoản kỹ thuật đọc được. Dùng `infra/scripts/deploy.sh import-m7 "$RELEASE_ID"` thay install. Lệnh kiểm schema 0008, năm nguồn demo, đối chiếu bảng và tệp, không seed lại, cấp mật khẩu mới và thu hồi phiên. Đối chiếu m7-check.json, đăng nhập và tải tệp. Không chuyển lưu lượng cho đến khi vượt qua thử nghiệm. Bản M7 gốc và bản sao trước nâng cấp vẫn được giữ.

### Cập nhật và quay lại

1. Trong cửa sổ bảo trì, chờ xong mọi ghi và tải tệp. Ghi thông tin bản hiện tại, kiểm dung lượng, kho và SHA mới. Dùng lại đúng TT_DEMO_DIR. Kiểm tra preflight rồi build phiên bản khác. Xác nhận image cũ còn nguyên.
2. Chạy `infra/scripts/deploy.sh upgrade "$RELEASE_ID"`. Lệnh khóa thao tác, kiểm đích, sao lưu có xác minh trước migration, kiểm dịch vụ và HTTPS. Không đặt lại tài khoản hay dữ liệu. Không chạy lịch khác trong lúc khóa.
3. Thử `infra/scripts/healthcheck.sh`, đăng nhập, so ngày và số tiền, tải tài liệu riêng, xác minh phiên bản chân trang. Kiểm tra `infra/scripts/deploy.sh restart` trong thời gian cho phép, đăng nhập mới và kiểm quyền lại.
4. Nếu cập nhật lỗi, kiểm tra kết quả tự quay lại. Có thể dùng `infra/scripts/rollback.sh` sau khi kiểm previous.json và schema. Lệnh chỉ đưa image và cấu hình cũ trở lại khi schema khớp. Không tự downgrade hoặc phục hồi đè. Nếu schema khác, cô lập đích, phục hồi vào máy mới trước khi chọn chuyển lưu lượng.

Để diễn tập lỗi, chỉ dùng bản sao localhost riêng với tên dự án khác. Đặt rehearsal_ports bằng true trong target.json ngay sau init và trước khi cài, dùng cổng 28080 và 28443. Nạp bản trước, ghi phiên bản và số liệu, dựng bản mới và chạy `infra/scripts/deploy.sh rehearse-rollback "$RELEASE_ID"` với mã bản mới. Phép thử gây lỗi sau migration, phải trả về bản trước với HTTPS và image đúng. So lại dữ liệu, sau đó upgrade bình thường. Không diễn tập lỗi trên bản có người dùng.

## 4. Kiểm tra HTTPS và cấp tài khoản

- Trên máy thử, chỉ dùng chứng thư gốc local.crt của dự án trong hồ sơ thử riêng. Xác minh bằng `curl --cacert "$TT_DEMO_DIR/local.crt" https://localhost:18443/health` ở cấu hình mặc định. Không bỏ xác minh TLS. Cổng 18080 chuyển hướng. Không gửi đường dẫn này cho khách.
- Trên VPS dùng mạng khác, kiểm HTTP chuyển sang đúng hostname HTTPS, chứng thư hợp lệ, `/health` trả ready, trang đăng nhập có dải mẫu và phiên bản trùng bản dựng. Thử phiên sạch, tải PDF/Excel, đổi chi nhánh, kiểm một quyền bị từ chối, hỏi trợ lý, đọc tài liệu, đăng xuất nhiều tab. Lặp lại sau restart trên điện thoại thật với 4G hoặc 5G. Không dùng riêng HTTP 200 để kết luận.
- issued.json chỉ tên tệp tài khoản riêng. Chuyển mật khẩu từng người qua kênh bí mật do Tiến quản lý sau khi xác minh đúng người. Không gửi cùng tên đăng nhập trong một tin. Không sử dụng liên kết chứa mật khẩu. Tài khoản dư bị khóa khi cấp cho VPS. Cất và kiểm soát mọi bản cấp cũ. Kiểm tra TOTP theo chính sách hiện hành, không tắt bảo vệ để xử lý sự cố.
- Khóa một tài khoản bằng Quản lý người dùng và kiểm phiên cũ bị từ chối. Nếu hết thời gian khóa tạm vẫn lỗi, xem nhật ký, kiểm vai trò, đồng hồ và mã xác thực. Chỉ chạy `infra/scripts/deploy.sh rotate` khi đã duyệt cấp lại toàn bộ nhóm demo vì lệnh thay mật khẩu nhóm, mở lại tài khoản mẫu được cấp, khóa tài khoản khác và thu hồi phiên. Đóng đợt thử bằng `infra/scripts/deploy.sh close` sau khi xác nhận kho hoạt động. Kiểm tra sao lưu, tài khoản đã khóa và Caddy đã dừng. Việc hủy dữ liệu cần phê duyệt riêng.
- Chỉ cho người được ủy quyền tải tệp mẫu. Giới hạn nội dung 25.000.000 byte, proxy dành thêm chỗ cho phần bao multipart. M7 kiểm nội dung và MIME nhưng chưa có máy quét mã độc. Hạn chế người tải lên, đối chiếu [hướng dẫn OWASP](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) trước khi dùng hồ sơ thật.

## 5. Sao lưu và phục hồi

- Chạy `infra/backup/backup.sh`. Công cụ lấy khóa kho Mở chuỗi trước khi mở giao dịch nhất quán. Danh sách khóa tệp, SHA-256, số liệu đối chiếu và pg_dump dùng cùng ảnh PostgreSQL. Chỉ nhả khóa tệp sau khi lấy đủ nội dung. Phần dữ liệu tạm nằm trong thư mục đích riêng. Dùng ổ mã hóa, kiểm lại tệp tạm nếu máy bị ngắt. Không khởi tạo lại kho khi mất khóa hoặc khi sai định danh.
- Kiểm tra bản ghi latest-local và trạng thái trong ứng dụng. Lệnh thực hiện restic check --read-data, kiểm tra ID kho và giữ nhãn riêng. Chính sách giữ 14 bản ngày, 8 tuần và 12 tháng ở chế độ xem trước đến khi Tiến xác minh đúng kho riêng, chấp thuận bằng retention_approved trong cấu hình đích. Không dùng prune hoặc xóa kho dùng chung.
- Trên VPS được phép, tạo kho S3-compatible độc lập khác nhà cung cấp. Dùng tài khoản chỉ có quyền với tiền tố riêng, HTTPS hợp lệ, khóa cấp qua trình quản lý bí mật. Khởi tạo **một lần** bằng restic init vào đúng kho mới, dùng cùng mật khẩu restic đã lưu ngoài máy. Xác minh restic cat config tại máy vận hành, lưu riêng trường id vào id-offsite. Tạo offsite.json quyền 600 với target trùng id đích, repository dạng `s3:https://<endpoint>/<bucket>/tt-demo-<id>`, access và secret. Chạy backup rồi restore-test.sh offsite. Kiểm từng đích độc lập. Thư mục rehearsal trong đích localhost chỉ dùng thử kho thứ hai trên cùng ổ, không chứng minh có bản ngoài máy.
- `infra/backup/restore-test.sh local` xác minh snapshot, hash dump và bộ tệp, tạo dự án PostgreSQL và volume mới trống, so cấu hình, quyền, báo cáo, tổng V1, phiên bản, người nhận, lịch sử và hash khi đọc lại. Dự án phục hồi tạm được thu hồi sau phép thử. Bản đang phục vụ không bị ghi đè. Xem [cách khôi phục restic](https://restic.readthedocs.io/en/stable/050_restore.html). Ghi thời gian thật của mỗi lần. Mục tiêu mất tối đa 24 giờ và phục hồi trong 4 giờ. Chưa dùng lịch chụp KiotViet 23:50 ở demo.
- Sự cố mất máy cần một VPS demo trắng. Đóng đường vào cũ, giữ nguyên bằng chứng, lấy khóa từ Bitwarden. Xác nhận ID kho và snapshot của đích cũ, khôi phục vào thư mục riêng trống bằng restic restore với --verify. So SHA dump và các tệp với manifest, kiểm schema và SHA ứng dụng. Với schema 0008 dùng quy trình nhập bản sao ở mục 3, xác nhận đích mới, mã hóa và cấp lại tài khoản. Giữ khóa ứng dụng gốc an toàn nếu có dữ liệu mã hóa phụ thuộc khóa. Kiểm tra người nhận và người ngoài quyền, một file tải thực, xác nhận đã đọc, báo cáo và lần sao lưu mới. Chỉ chuyển DNS khi được duyệt. Diễn tập toàn máy trước khi dùng dữ liệu thật và mỗi quý.

## 6. Lịch và giám sát

Trên VPS được phép, cấu hình bộ lập lịch của tài khoản vận hành chạy mỗi phút. Ví dụ crontab sau khi thay các đường dẫn bằng vị trí thật và xác nhận người chạy có Docker. Thư mục nhật ký phải riêng tư, có xoay vòng. Không chạy lệnh từ thư mục người dùng khác có quyền ghi.

```cron
* * * * * cd /opt/thientien && APP_MODE=demo TT_DEMO_DIR=/srv/tt8-demo infra/scripts/deploy.sh schedule >>/srv/tt8-demo/monitor.log 2>&1
```

- Lịch tính theo giờ Việt Nam. Sao lưu từ 01:30 mỗi ngày. Chủ nhật từ 03:00 thử phục hồi. Nếu dịch vụ trở lại muộn trong ngày, thực hiện lượt còn thiếu. Không lặp job lỗi mỗi phút. Đối chiếu scheduled.json và nhật ký. Sau lỗi phải tự kiểm tra, chạy bù và kiểm tra lịch hôm sau. Khóa chung với deploy ngăn hai lệnh chồng nhau.
- Dùng `infra/scripts/deploy.sh monitor` để kiểm ngay. Cấu hình bộ giám sát độc lập ngoài máy gọi HTTPS /health mỗi phút, kiểm cả chứng thư và kết quả ready. Mở trang Trạng thái bằng quyền phù hợp để chẩn đoán. Tiến trình nền trong demo chỉ phát tín hiệu, không phát hành theo đồng hồ. Các job đọc KiotViet, chi phí OpenAI và đồng bộ thật không áp dụng.
- Telegram chỉ cho kênh kỹ thuật DEMO đã được duyệt. Tạo telegram.json quyền 600 gồm target trùng định danh máy, demo_only bằng true, token và chat_id riêng. Thử một cảnh báo vô hại và thông báo phục hồi theo quy trình được cấp. Không đưa khóa vào URL trong log. Kiểm tra kênh và thời điểm nhận, không coi cấu hình thành công là bằng chứng giao tin. Máy thử chỉ chạy với bộ nhận giả.

## 7. Xử lý sự cố

| Dấu hiệu | Hành động và cách xác minh |
| --- | --- |
| Báo cáo bị chặn | Ghi ngày và mã đối chiếu. Giữ bản hợp lệ, đối chiếu nguồn và biến đổi gần nhất. Chỉ thực hiện lại sau khi đã tìm nguyên nhân. So mã bản phát hành và tổng theo chi nhánh. Không ép trạng thái. |
| Worker mất tín hiệu | Kiểm tra sức khỏe PostgreSQL, thời gian máy và tiến trình. Nếu cần, restart đúng dự án trong cửa sổ bảo trì. Chờ tín hiệu mới và kiểm tra /health. |
| Kho lỗi hoặc quá 26 giờ | Kiểm dung lượng, quyền, đồng hồ, định danh đích, khóa và đường mạng tới S3. Không tạo kho thay thế lên cùng đường dẫn. Chạy bù, thử khôi phục và xem từng mốc thành công. |
| Ổ đĩa trên 80% | Dừng tác vụ lớn, kiểm tra phân bổ bằng df và docker system df, xin thêm tài nguyên hoặc chuyển dữ liệu theo kế hoạch được duyệt. Không xóa volume hay bản sao để chữa cháy. |
| Tệp thiếu | Dừng ghi kho, xác định phiên bản và SHA-256, khôi phục sang đích mới, kiểm lại quyền và byte trước khi chuyển. Không chạy lại seed. |
| HTTPS lỗi | So DNS, giờ, cổng 80/443 và quyền volume Caddy. Kiểm từ mạng ngoài sau sửa. Không dùng HTTP hoặc bỏ kiểm tra chứng thư. |
| Nhiều lần đăng nhập sai | Xem nhật ký đã lọc, kiểm khóa tạm và dấu hiệu bất thường. Khóa tài khoản nghi bị lộ, thu hồi phiên và cấp lại riêng. Xác nhận phiên cũ mất quyền. |
| Cần đổi bí mật | Đổi từng loại trong thời gian bảo trì. Lưu khóa cũ theo thời hạn bản sao, kiểm khôi phục trước khi bỏ khóa. Không chỉ đổi giá trị PostgreSQL trong tệp khi role cũ còn tồn tại. Không rút quyền quản trị cuối cùng. |
| Thêm người hoặc quy tắc | Dùng Quản lý người dùng và cấu hình nghiệp vụ theo phạm vi, xem trước thay đổi, thử quyền bằng tài khoản mẫu và xem nhật ký. Không sửa công thức hoặc thêm tiền tố chưa được duyệt. |
| Yêu cầu nguồn thật, lỗi 401 hay bảo trì KiotViet | Demo không có kết nối đó. Nếu thấy yêu cầu ra ngoài, cô lập và kiểm tra chế độ. Việc thêm chi nhánh, Kiot và xác nhận lại ủy quyền đọc thuộc giai đoạn sau. |

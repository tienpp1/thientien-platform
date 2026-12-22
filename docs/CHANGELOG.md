# Nhật ký thay đổi

## M9 · Sao lưu ngoài máy chủ cho đợt chuyển demo CEO

- Thêm lựa chọn sao lưu có người trực, kiểm ổ NTFS, chuyển kho mã hóa qua SSH hai chiều và phục hồi trong môi trường riêng. Kiểm đăng nhập cả sáu vai trò trên bản thử.
- Chặn chuyển khi mất liên lạc trước khi dừng, còn phiên đăng nhập, sai cấu hình khôi phục hoặc bản trả về không khớp. Chỉ nâng bản phục hồi đã đối chiếu. Không đổi lịch S3, quyền ứng dụng, công thức, schema hay cấu hình dịch vụ khách.
- [ADR-023](adr/ADR-023.md) và [hướng dẫn chuyển bản](ceo-phat-hanh.md) mô tả các chốt an toàn, giới hạn và cách quay lui.

## Bản thử sau M8 · Tổng quan CEO và kế hoạch

- Dùng các lần phát hành đã kiểm tra để tổng hợp năm, tháng và trả lời câu hỏi tiếp nối. Thêm menu riêng CEO và lộ trình làm việc gắn tài liệu được phép xem.
- Bổ sung phiên bản kế hoạch 192 ô, liên kết tháng, bộ KPI, xác nhận V3, giá bán tồn, nguồn và hồ sơ PDF. [ADR-022](adr/ADR-022.md) giải thích cách bảo toàn lịch sử và giới hạn dữ liệu.
- Không tính phần trăm cả năm khi bản so sánh mới lập một số tháng. Chỉ đếm người đủ điều kiện nhận KPI và giữ số tiền trên các dòng lịch sử trong tổng đối chiếu.
- Schema 0009 bổ sung ba bảng. Không đổi phiên bản phần mềm theo số hiệu tài liệu khách. Xem [quy trình phát hành](ceo-phat-hanh.md).
- Nâng cấp trên bản phục hồi, giữ bộ M8 và chặn ghi nghiệp vụ đến khi kiểm xong. Kiểm cả lịch sử kế hoạch, KPI và xác nhận V3 trong bản sao 0009. Hỗ trợ quét Gitleaks tại cây Git liên kết.

## Chưa phát hành · M8

- Gói demo chạy HTTPS qua Caddy, cố định phiên bản, tách mạng, tài khoản riêng và kiểm tra sẵn sàng. Thêm quy trình cài, tiếp nhận M7, cập nhật, quay lại, sao lưu nhất quán và phục hồi sang đích tạm. Schema vẫn là 0008.
- CEO vào báo cáo gần nhất, nhân viên vào thư viện. Các màn hình và bản xuất đánh dấu dữ liệu mẫu. Thêm Trạng thái hệ thống, mô phỏng ngày có kiểm tra phát hành và Kiểm đếm xem trước.
- Siết phạm vi kiểm đếm theo cả Kiot và chi nhánh, che giá vốn, giữ quyền ở API. Worker demo không tự chạy theo lịch thật.
- Bổ sung [nghiệm thu M8](m8-nghiem-thu.md), [vận hành](runbook.md) và [hướng dẫn khách](user-guide.md). Việc mời khách còn phụ thuộc kiểm tra hạ tầng riêng và điện thoại.

## M7 · Đã nhập vào main qua PR #11

- Thêm Mở chuỗi, danh mục nhiều cấp, tìm kiếm tiếng Việt trong thông tin tài liệu, PDF và DOCX, danh sách cần đọc và xác nhận theo từng phiên bản.
- Quản trị có thể xem trước từng người nhận, hẹn ngày hiệu lực, sửa điều kiện giao, lưu trữ và xem người chưa xác nhận, quá hạn hoặc xác nhận trễ theo chi nhánh.
- Migration 0008 thêm sáu bảng. Tệp riêng được kiểm định dạng, dung lượng và SHA-256. Phải sao lưu PostgreSQL cùng kho tệp. Xem [cách nâng demo và thử phục hồi](m7-mo-chuoi.md).
- Bổ sung 20 tài liệu minh họa và lệnh `make demo-documents`. Không cấp thêm quyền cho tài khoản hiện có.

## M6 · Đã nhập vào main qua PR #10

- Sửa chọn số chính khi hỏi tiền đơn chờ, tổng cộng, doanh thu dự kiến và kế hoạch. Dùng cùng chỉ tiêu cho tiêu đề, xếp hạng, tỷ trọng và cả hai vế so sánh.
- Giữ phạm vi toàn công ty khi xếp hạng. Sau yêu cầu vượt quyền, chỉ dùng lại ngữ cảnh đã được phép và kiểm quyền lại ở lượt kế tiếp.
- Thêm 96 ca độc lập, đối chiếu tiêu đề với số liệu nguồn và kiểm tra lượt qua HTTP mô phỏng trên Chromium. Giữ nguyên bộ đề 125 tình huống.
- Điều tiết các lượt đăng nhập Playwright theo giới hạn 30 lần mỗi phút trên cùng IP. Kiểm tra mã phản hồi trước khi kiểm tra chuyển trang.

- Sửa kỳ của trợ lý trên PR #10 sau `62a4a50`. Lời dẫn “cho tôi xem” giữ nguyên ngày được hỏi. Khi so sánh, tính hai ngày riêng hoặc hai kỳ lũy kế theo yêu cầu. Nêu ngày thiếu dữ liệu, hỏi lại nếu thiếu vế và từ chối chi nhánh ngoài quyền trước khi xử lý câu mơ hồ.

- Giữ chỉ tiêu qua câu hỏi nối tiếp về ngày và chi nhánh. Phân biệt “không tính đơn chờ”, “đơn chưa hoàn thành” và “tính cả đơn chờ”. So sánh đúng chỉ tiêu trên hai nguồn và kiểm quyền khi hỏi tiền bán dự kiến của hàng mua.
- Sửa xếp hạng và tỷ trọng theo chỉ tiêu đã chọn. Ví dụ, yêu cầu doanh thu dự kiến dùng cả phần đơn chờ khi tìm chi nhánh đứng đầu.
- Bổ sung đối chiếu SQL nguồn cho tìm kiếm không dấu và danh sách xếp theo giá. Kiểm tổng trước khi phân trang, thứ tự và cảnh báo giới hạn.
- Rà soát PR #10. Phân biệt loại trừ với chỉ xem giao dịch nội bộ, giữ ngày bắt đầu của kỳ viết tắt, kế thừa riêng ngày hay lũy kế và tách tiến độ kế hoạch khỏi so sánh hai ngày.
- Chấm từng lượt theo phạm vi và nguồn đã xác định trước. Thêm kiểm thử tráo bộ lọc, bản phát hành và mốc so sánh. Giữ nguyên đề 125 tình huống.
- Cho mô hình chọn nghiệp vụ từ tín hiệu đã lọc khi đủ quyền, kiểm tra hướng giao dịch và tham chiếu trước khi trả số. Tôn trọng `LLM_ALLOW_EXTERNAL=false` cả trong demo. Đã thử SDK bằng HTTP mô phỏng.

- Lọc mã hàng và Kiot trước khi ghép danh mục, kiểm soát truy vấn quá hạn. Giữ ngữ cảnh trong quyền khi hỏi lại, phân biệt W001 và ngày thiếu tồn. Khi mất phản hồi phát hành, Dashboard đọc lại cùng ngày và nhắc đối chiếu phiên bản.
- Thêm Trợ lý AI quản trị bằng tiếng Việt. Chín công cụ dùng dữ liệu trong quyền, giữ kỳ và phạm vi khi hỏi tiếp, có đường dẫn về nguồn và phản hồi theo mã tra cứu.
- Thêm chế độ cơ bản ngoại tuyến và bộ kết nối OpenAI Responses cấu hình tại backend. Bảo vệ hạn mức, lọc dữ liệu trước khi gọi, kiểm tra tham chiếu và dựng số liệu tại máy chủ.
- Migration `0007_assistant` lưu trạng thái hội thoại có thời hạn và thông tin vận hành. Không thay đổi V1, báo cáo lịch sử hoặc quy tắc tính tiền.
- Bổ sung kiểm tra quyền, HTTP giả, Playwright, bộ đánh giá 125 ca và [hướng dẫn bàn giao](m6-tro-ly.md). Tách đầu ra hồi quy khỏi thư mục bằng chứng các mốc cũ.

## M5.1 trong PR M5 · đã merge #9

- Kiểm tra tư cách nhận phân bổ, khóa giao mới cho nhãn chưa xác minh, giữ số liệu cũ. Rà soát bản sao kế hoạch và dữ liệu số lớn khi nhập Excel.
- Xem trước theo mã, họ và từ khóa. Kiểm tra lại tác động và quyền khi lưu. Đối soát biên nhận nếu mất phản hồi.
- Phân biệt ngày chưa phát hành, thiếu tồn và chưa có bảng nhóm. Cải thiện bộ lọc, hiển thị mã, giải thích thiếu giá vốn, điều hướng, phiên và ngày tháng.
- Đồng bộ đăng xuất trên nhiều tab, gỡ dữ liệu phiên cũ, tránh gửi yêu cầu sau khi thoát và xử lý nhiều phản hồi hết phiên cùng lúc.
- Sửa truy vấn Hàng hóa bị chậm sau phát hành khi PostgreSQL chưa có thống kê của bản mới.
- Không có migration mới sau 0006. [Báo cáo kiểm toán M5.1](m5-1-nghiem-thu.md).

## Chưa phát hành · M5

- Tra cứu hàng hóa theo Kiot, lịch sử, cảnh báo chất lượng và Excel có kiểm tra quyền. Phân trang phía máy chủ theo bộ lọc trên URL.
- Nhập kế hoạch tháng theo chi nhánh và nhân viên bằng lưới hoặc mẫu Excel. Hỗ trợ sao chép, rà soát chênh lệch và truy vết từng ô. Chỉ tiêu mới áp dụng khi phát hành.
- Duyệt theo mã tại Kiot, họ hoặc cụm từ. Lưu phiên bản khi sửa quy tắc, tiền tố hoặc đối tác nội bộ. Xử lý lại nguồn ngày mới nhất qua CHECK GATE trong cùng giao dịch.
- Alembic 0006 thêm lịch sử và biên nhận thao tác, phạm vi Kiot của quy tắc và chỉ mục nguồn tồn. Duy trì sáu tài khoản demo, W001, C073 và bản phát hành trước.
- Ẩn dữ liệu khi kiểm tra lại quyền sau khi quay về tab, hủy kết quả cũ khi đổi người dùng hoặc phạm vi. Kiểm tra gửi lại lệnh sau khi mất phản hồi.
- Làm rõ chỉ báo dòng đầu, điều hướng ngang và căn số chênh lệch KPI trên Dashboard. Tách bằng chứng hồi quy vào `data/m5/`.
- Xem [hướng dẫn](m5-nghiep-vu.md) và [ma trận nghiệm thu](m5-nghiem-thu.md).

## M4.2 · PR #8

- Hoàn thiện Dashboard CEO sau M4.1. Đánh dấu mục đang xem khi cuộn, thêm phím điều hướng và nút cuộn hai chiều riêng cho mục và bảng. Giữ bộ lọc khi đang tải và bỏ qua phản hồi cũ.
- Phân biệt kế hoạch trống, bằng 0, thiếu thành phần và thực hiện bằng 0. Giữ màu §8.4, làm rõ tiến độ ngày, doanh thu hoàn thành và dự kiến.
- Đồng bộ tên bảng trên web, bản in và tệp xuất. Nêu phạm vi W001/C073, số tồn hợp lệ, nhãn năm ở Đà Nẵng, dòng con và tồn âm. Giữ nguyên số tiền, dữ liệu mẫu, lịch sử, quyền, schema và cổng phát hành.
- Thêm đối chiếu đầu ra, kiểm thử biên, trình duyệt và số đo. [Xem bằng chứng và giới hạn](m4-2-nghiem-thu.md).

## M4.1 · PR #7

- Cảnh báo có tóm tắt và chi tiết theo quyền. Làm rõ W001, C073, bản bị chặn và bản đang xem. So sánh tổng giao cho nhân viên với kế hoạch của chi nhánh theo §10.
- Bổ sung chênh lệch theo Ngày dữ liệu, chú thích tiến độ, nhãn phân cấp tồn kho và nút cuộn trong bảng. Thu gọn thanh tài khoản và thao tác xuất trên điện thoại.
- Đồng bộ thuật ngữ trên màn hình, in, PDF và Excel. Bổ sung kiểm thử phân bổ và bảng tồn đã phân nhóm trên database riêng. Không đổi dữ liệu mẫu, công thức, quyền hoặc schema PostgreSQL.

## M4 · PR #6

- Bổ sung [báo cáo quản trị CEO](reports-ceo.md) có bộ lọc ngày và chi nhánh, ba KPI, tiến độ bán và mua, chi tiết mua bán, thu mua, Sales, nội bộ và lịch sử tồn. Có in A4, PDF nhúng phông và Excel chín trang tính.
- Migration `0005` tạo `report_snapshot_part` và cấu hình báo cáo. Kiểm tra C015–C017 trên bản chụp trước khi phát hành. Các nguồn vẫn qua cùng cổng kiểm tra M3. W001 hoặc C073 giới hạn riêng bảng tồn theo nhóm.
- API áp dụng quyền xem, phạm vi, cột, in, tải và phát hành ở máy chủ. Bổ sung thông báo, chạy lại, xác nhận cảnh báo và lịch 06:00. Từ chối xác nhận WARN khi lần xử lý mới nhất của ngày đã bị chặn.
- Thêm đối chiếu PostgreSQL 71 ngày, kiểm thử phân quyền, Playwright, đọc lại bản in, PDF, Excel và đo thời gian báo cáo. Không đổi quy tắc M2 hoặc dữ liệu nguồn M3.

## M3

- Thêm `SourceBundle`, `DemoSource` và lệnh `make demo-seed` dùng lại bộ quy tắc M2 trên dữ liệu ảo. Có kế hoạch tháng 11 và 12, tài khoản demo, SVG và DOCX mẫu.
- Migration `0004` lưu nguồn, V1, cấu hình đối tác nội bộ, danh sách hàng ngừng kinh doanh, hàng chờ phân loại, kế hoạch, ảnh chụp tồn, lần xử lý, kết quả đối chiếu và bản chụp phát hành bất biến.
- Kiểm tra từng dòng, từng tổ hợp và tổng tiền theo §14. Khi chênh 1 đồng hoặc xuất hiện năm tương lai từ mã thì lần chạy mới bị chặn. W001 và C073 giới hạn phần tồn theo nhóm. C018 và C020 tiếp tục chạy trong CI.
- Bổ sung kiểm thử PostgreSQL, kiểm tra seed hai lượt trên database trống và [hướng dẫn đo](../README.md). Phần đối chiếu UI, PDF và Excel chờ M4.

## M2

- Thêm bộ quy tắc Quản trị dùng chung cho các nguồn. Phân loại cũ/mới, người thu mua, năm và ngày nhập, nhóm sản phẩm và cảnh báo. Có tra giá chính xác, xử lý mã tạm, gắn cờ dịch vụ và đối chiếu ngữ nghĩa C073.
- Migration `0003` tạo cấu hình có phiên bản, quy tắc phân nhóm và phân loại chung theo Kiot, mã hàng, phiên bản. Seed mặc định từ YAML. Giữ lại lịch sử cấu hình.
- Thêm [bộ golden](../backend/tests/golden/README.md), kiểm thử Hypothesis và tích hợp PostgreSQL. CI kiểm tra schema sau migration. Xem [nhật ký quy tắc](rulebook-changelog.md).
- Đối chiếu lại [25 lỗi gốc và C001–C022, C073](rule-coverage.md). Giữ 289 ca, thêm 21 ca. Siết kiểm tra ID, trường kỳ vọng, cảnh báo, BLOCK, thiếu khóa và chênh 1 đồng kể cả khi tổng các chiều khớp.
- Thêm hàm thuần chọn cột tiền nguồn, cộng theo nhóm động, loại điều chuyển khỏi doanh thu, tính tổng công ty và quyết định C021 trên metadata. Từ chối thiếu cột tiền trong đối chiếu.
- Đính chính [ADR-018](adr/ADR-018.md) theo Quy tắc 22 dòng 24. Khi lệch người hoặc năm, ưu tiên mã thu mua rõ ràng ở đầu tên. E026 đổi từ 19/06/2025 sang 20/06/2026. E027 vẫn ưu tiên ngày có thực trước năm suy đoán. Giữ C019 và các nhãn đặc biệt.
- Bổ sung cảnh báo ngày không hợp lệ trong tên và trường hợp chỉ lệch ngày trong cùng năm. Giữ đủ 310 ID, thêm 19 ca thành 329 golden, thêm kiểm thử Hypothesis và PostgreSQL. Không thay đổi schema sau `0003`.
- Nâng `cryptography` từ 49.0.0 lên 50.0.2 theo cảnh báo Dependabot GHSA-g6cj-pr64-35w5.
- Chưa chạy pipeline V1 hoặc phát hành báo cáo. Hai phần này thuộc M3 và M4.

## M1 · Đã merge qua PR #3

- Đăng nhập, quản lý người dùng, phân quyền theo phạm vi, nhật ký, sáu tài khoản demo và migration `0002`.

## 0.1.0 — M0

- Khởi tạo cấu trúc dự án và chép `AGENTS.md` vào gốc repo.
- Thêm FastAPI, kiểm tra sức khỏe PostgreSQL, logging JSON và tiện ích tiền, tỷ lệ.
- Thêm Next.js, trang đăng nhập khung, dải dữ liệu giả lập và định dạng tiếng Việt.
- Thêm môi trường PostgreSQL 16 cho dev, Alembic, Makefile, pre-commit và CI.
- Lưu nhật ký quyết định kiến trúc theo AGENTS.md §24.

# M7 · Biên bản thử nghiệm kho tài liệu

Ngày 18/12/2026 trên Ubuntu WSL, PostgreSQL 16 trong Docker cục bộ. Mốc nền của [PR M6](https://github.com/tienpp1/thientien-platform/pull/10) là `1a4ab63` trên main. Dùng dữ liệu minh họa, không nhập tệp doanh nghiệp. [Hướng dẫn sử dụng và khôi phục](m7-mo-chuoi.md) · [Quyền và mặc định](adr/ADR-020.md).

Các bằng chứng riêng trên máy nằm trong `data/m7/`. Thư mục `1812-0555` giữ các bước khởi tạo và phục hồi. Thư mục `1812-1053` giữ kiểm tra sau khi tiếp quản. Xem tên lần chạy trong `RESUME.md`, tệp `.log` và mã thoát `.exit` tương ứng. Không đưa dump, tệp thử, ảnh hay thông tin đăng nhập lên Git. Trang kiểm tra PR là nguồn kết quả cho phiên bản GitHub cuối cùng.

## Đối chiếu độc lập

Dùng API qua HTTPS của TestClient và PostgreSQL thật. Các mã người trong [fixture](../backend/tests/integration/test_documents.py) được ấn định riêng cho từng ca. Kiểm cả ID, số bản, tệp và tập người, kể cả khi tổng vẫn đúng. Test tự tráo người, phiên bản xác nhận và byte nội dung để kiểm tra khả năng phát hiện sai của phép so sánh.

| Nhóm | Kỳ vọng | Kết quả quan sát và bằng chứng |
|---|---|---|
| A | (Bán hàng Đà Nẵng hoặc thu mua Hà Nội) và thêm đích danh A, chỉ A và B nhận | Hai ID đúng, bỏ một đường của A vẫn còn A. C và D không tìm, tải hay xác nhận. Xem `test_crossed_audience_search_and_rollover`. |
| B | Chỉ tìm trong bản được giao đang áp dụng | `dong goi kinh` tìm trong PDF khi DOCX còn nháp hay hẹn ngày. Đến ngày mới, chỉ `dem goc ban` tìm được DOCX. Kiểm thẻ, phân trang, dạng Unicode và tệp không lớp chữ. Xem ca A và `test_formats_hash_and_failure`. |
| C | Mở và tải chưa tính đã đọc. Đổi bản yêu cầu đọc lại | Xác nhận lặp cùng thời điểm, DB một dòng. Tab cũ bị từ chối. Cả hai cần đọc bản 2, sau xác nhận còn B chưa đọc, bản 1 giữ giờ cũ. Xem ca A và `test_one_document`. |
| D | Bốn người, hai đã, hai chưa, một quá hạn và một trễ | Đà Nẵng 1/3 đã đọc, 1 quá hạn. Hà Nội 1/1 đã đọc trễ. Khớp từng người, hạn qua 00 giờ, thu quyền, giao lại, chuyển chi nhánh, khóa, mẫu số rỗng và lưu trữ. Xem `test_deadlines_history_and_reassignment`. |
| E | Quyền thực tế có hiệu lực ở yêu cầu kế tiếp | Tài khoản kỹ thuật và quản lý chi nhánh không có quyền mặc nhiên. Thu quyền, đổi vai trò, sai cặp ID, liên kết ngoài quyền và thiếu quyền quản lý đều bị chặn. Xem `test_scope_revocation_and_conflicts`, `test_live_role_and_file_revocation` và [Chromium](../frontend/e2e/documents.e2e.ts). |
| F | Kiểm định dạng, biên byte và giữ bản cũ khi lỗi | PDF, DOCX, XLSX, PPTX, PNG, JPG. Chấp nhận 24.999.999 và 25.000.000 byte, chặn 25.000.001. Từ chối tệp giả, hỏng, macro, PDF mã hóa và hành động nguy hiểm. Lỗi ghi và giao dịch không làm hỏng bản cũ. Tệp thiếu, liên kết tượng trưng hoặc sai SHA bị chặn. Xem ca B và `test_physical_limit_mime_and_pdf_destination`. |
| G | Không ghi đè, không phát hành hoặc xác nhận trùng | [Hai phiên độc lập](../backend/tests/verify_document_race.py) cùng sửa và phát hành. Mỗi cặp chỉ một thành công, yêu cầu xung đột trả 409. Đổi bản không chuyển xác nhận cũ. |
| H | Tải XLSX vào kho không thay Quản trị | Dấu kiểm trước và sau khớp ở lượt chạy, bản phát hành và thành phần, kế hoạch, hàng chờ phân loại, quy tắc nhóm, phạm vi quyền, tồn V1 và danh sách công cụ M6. Xem `1812-0555/race.log` và bộ hồi quy. |

## Dữ liệu và lưu bền

- Trên bản sao schema 0007 đã có Quản trị, nâng bằng Alembic tới 0008. Thử hạ và nâng lại chỉ trên DB bỏ được. Không hạ migration trên kho cần giữ. `migration`, `init` và `inventory` thoát 0. Không có chênh lệch metadata. CI kiểm thêm nâng DB trống.
- Hai lần nạp riêng bằng `make demo-documents` khớp kết quả `tests/verify_library.py` với sáu danh mục, 20 tài liệu, 21 phiên bản, 21 điều kiện giao, 47 lượt giao, hai xác nhận và 21 tệp. So `first` và `second` trước khi chạy các ca ghi của Chromium.
- `1812-0555/before.json`, `after.json` và `1812-1053/current.json` khớp. Có 71 ngày, 69 ngày có tồn, 25.000 sản phẩm, 688.144 dòng V1, 27 mã chờ phân loại, tồn 33.114.461.760 đ. Giữ hai ngày không có tồn và cảnh báo W001. Không gộp C073 vào các cổng chặn toàn bộ báo cáo.
- Phục hồi cặp bản sao PostgreSQL và tệp vào đích khác. `1812-0555/first` khớp `recovered` trên sáu bảng và 21 tệp đã kiểm SHA-256. `recoverRead` kiểm nhân viên tải đúng byte và CEO bị từ chối đối với tài liệu chỉ giao đích danh. Container đọc lại tệp từ volume nhóm riêng sau khi thay tiến trình, UID 10001, không công bố cổng. Xem `image` và `volume`.
- Khi thử lại dùng DB tạm hoàn toàn riêng và thư mục tệp riêng. Chỉ bật `M7_DISPOSABLE=1` cho thử nghiệm có ghi trên bản sao. [Quy trình CI](../.github/workflows/ci.yml) quy định tên DB được phép và thứ tự kiểm. Không chạy kịch bản tạo sai lệch báo cáo hay tài khoản thử trên demo thường dùng.

## Lỗi phát hiện khi kiểm

- Sửa đọc tệp ở bước xem trước để kiểm được byte và giữ chặn liên kết tượng trưng. Cho phép đích mở trang PDF nội bộ hợp lệ, kiểm tham chiếu trang và tham số. Vẫn cấm hành động thực thi.
- Chuẩn hóa giờ trả về khi gửi lại xác nhận và bảo toàn dấu xác nhận trễ khi tái giao cùng bản. Tách tên hợp đồng xác nhận khỏi hợp đồng M5.
- Chặn yêu cầu gửi tệp sai kiểu vận chuyển, kiểm độc lập cấu trúc nội dung. Từ chối trường chỉ định người khác trong yêu cầu xác nhận. Trước sửa API chỉ ghi cho chính người đăng nhập nhưng báo thành công với cả trường thừa. Xem `red` rồi `m7test`.
- Ký tự NUL trong tên danh mục từng gây lỗi 500. Chặn trước khi ghi PostgreSQL, trả 422 và thử lại bằng dữ liệu hợp lệ. Xem `metadata-red` và `metadata`.
- Dùng HTTPS trong TestClient để gửi đúng cookie Secure. Phân biệt thông báo của ứng dụng trong vùng chính với thông báo điều hướng của Next.js. Không dùng kết quả bị ngắt hoặc lần lỗi làm bằng chứng đạt.

## Giao diện

Đã kiểm tra trên Chromium cục bộ qua hai hành trình [giao và đọc lại, thử chuyển phiên](../frontend/e2e/documents.e2e.ts). Trong `1812-1053/screens/review2/` có 22 ảnh. Kiểm tra rộng 360, 390, 768, 820, 1024, 1366, 1440 và 1920 px, câu lệnh kiểm tràn trang có ở từng lần chụp. Đã mở xem ảnh và kiểm lại ô nhập ngày, chọn tệp trên điện thoại. Không thấy lỗi JavaScript hoặc HTTP 5xx trong hai luồng này.

| Cần xem | Tên ảnh trong thư mục |
|---|---|
| Cây, phân trang, danh sách ưu tiên | `library-360.png` đến `library-1920.png`, `todo-mobile.png` |
| Soạn nháp, chọn người, xem trước | `editor-mobile.png`, `editor.png`, `manage-1.png`, `audience-1.png` |
| Tìm theo chữ trong thân PDF, tải đúng byte và xác nhận | `body-search.png`, `confirmed.png` |
| Chặn người ngoài, tải chậm, tìm không có kết quả | `denied.png`, `loading.png`, `empty.png` |
| Thay bản, đọc lại, lọc người chưa xác nhận | `manage-2.png`, `audience-2.png`, `reread.png`, `report.png`, `report-mobile.png` |

Hai lần kiểm tra riêng đều tạo tài liệu mới trong DB dùng thử. Số hồ sơ trên ảnh quản lý có thể lớn hơn 20. Lượt `ui` đầu phát hiện bộ kiểm tra chọn sai ô chi nhánh và đọc cả chữ “Quá hạn” trong tùy chọn bộ lọc. Lượt `ui2` thoát 0 sau khi kiểm theo tên và vai trò của ô, đối chiếu đúng bốn tên tài liệu tham khảo. Không dùng lại DB này làm bằng chứng đếm kho mẫu.

## Giới hạn

Các phép thử dùng dữ liệu giả, đồng hồ Việt Nam và trình duyệt mô phỏng kích thước thiết bị. Không có OCR, không quét virus và không gửi tệp tới trợ lý. Nội dung Office cần mở bằng phần mềm thích hợp. Ghi “đã xác nhận” phản ánh thao tác của người dùng. Không thu hồi được bản đã tải về thiết bị. Quyền xem lịch sử, mẫu giao, thời hạn và chính sách lưu giữ cần được doanh nghiệp duyệt trước khi dùng tài liệu thật. Chưa thử tải dài hạn trên máy chủ hay thiết bị vật lý.

## Đối chiếu sau khi tích hợp

- `make e2e` với M4_DISPOSABLE và M7_DISPOSABLE trên thientien_e2e đạt 35/35, sáu tài khoản, một worker. Bao gồm hai luồng M7, đăng xuất nhiều tab, phản hồi đến muộn và khách ngoài quyền. Không ghi nhận HTTP 429 hay 5xx trong log. Không cộng thêm hai bài chạy riêng ở trên. Bản sao mã nguồn dùng để tách đầu ra M6 cũ ở `1812-1053/mirror`.
- `block` tăng một đồng ở bản nháp 72, C015 và C022 cùng phát hiện, giữ bản 71. `tests/verify_exports.py` thoát 0, đọc lại bản PDF 24 trang, Excel 9 trang tính, bản in 22 trang, bản lọc Đà Nẵng và các ngày đối chiếu. Doanh thu hoàn thành ngày dữ liệu 10/12 là 10.887.256.770 đ, doanh thu dự kiến 11.455.912.670 đ và thu mua thuần 6.376.839.120 đ.
- `1812-1053/race` thoát 0. Gửi đồng thời hai yêu cầu xác nhận đầu tiên, gửi lại để mô phỏng mất phản hồi rồi đổi bản. Hai phiên nhận lại cùng giờ. DB chỉ ghi một xác nhận và hai phiên bản. Dấu kiểm Quản trị trước và sau thử XLSX khớp nhau.
- `restore3` thoát 0. Phục hồi bổ sung riêng sáu bảng M7 cùng các bảng tài khoản, quyền, Kiot và chi nhánh vào `thientien_m7_replay_1053` trống đã nâng schema. Đối chiếu `restore-final/first` với `restore-final/recovered` sau khi chạy cả các tình huống ghi. Trùng 24 tài liệu, 29 phiên bản, 29 tệp theo SHA-256, 67 lượt giao và 6 xác nhận. Tìm “Trưng bày bàn ghế” và tải qua phiên mới đúng byte với nhân viên. CEO và quản lý Đà Nẵng không tìm thấy và cùng nhận 404 khi tải trực tiếp. Đây là kiểm tra thêm cho phần dữ liệu thay đổi sau lần phục hồi đầy đủ trước đó.
- Bộ gốc M6 dùng HTTP mô phỏng trên bản sao riêng, `python -m ai_eval.runner` trong backend với PYTHONPATH gồm thư mục hiện hành và tests, M6_DISPOSABLE=1. Lượt `ai` thoát 0, không có ca sai trên 100 tình huống phát triển, 25 tình huống hồi quy, 146 lượt hỏi, chín công cụ. Giữ SHA-256 bộ đề `5d1e724f1d90a210f52d05f584e7da0d81b3fc468a0b29e582cccc62537decef`.
- `make api-client` sinh lại đúng tệp TypeScript. `build2` biên dịch Next.js thành công. Kiểm tra cả Compose production bằng config và Compose riêng cho kho. Không chạy dịch vụ production.

## Hồi quy trước khi gửi PR

| Lệnh hoặc bằng chứng | Kết quả |
|---|---|
| `make test` trên PostgreSQL tạm, `test3.log` và `pytest3.xml` | Thoát 0. 884 Pytest, trong đó 329 ca golden, 96 ca độc lập M6, 81 ca trong thư mục quyền, 10 ca tích hợp M7. 42 Vitest trên 4 tệp. |
| `make lint`, `lint2.log` và kiểm tra khi commit | Ruff, Ruff format, mypy strict, ESLint, Prettier, TypeScript. Còn cảnh báo có sẵn của React Compiler về bảng dữ liệu và cảnh báo Starlette TestClient ở Pytest. |
| `make api-client`, `pnpm build`, `make e2e`, `tests/verify_exports.py` | Các lượt `schema2`, `build2`, `e2e`, `exports` đều thoát 0. |
| `docker compose config`, Gitleaks và thử volume | `compose` thoát 0. `docker2` chạy chính đoạn CI đọc nội dung DOCX trong image và kiểm byte từ container khác, thoát 0. |
| `git diff --check` | Không phát hiện lỗi khoảng trắng. |

Lần đầu chạy toàn bộ bị ngắt với mã 143. Lần thứ hai 883 ca đạt, một ca Hypothesis M2 vượt 200 ms rồi không tái hiện khi chạy lại. `determinism` đạt 40/40, `slowcase` kiểm đúng đầu vào 100 lần, chậm nhất 8,47 ms. Chưa xác định được nguyên nhân của lần trễ. Giữ nguyên test, dữ liệu và ngưỡng. Chỉ tính kết quả toàn bộ của `test3`. Xem trạng thái các job và SHA chính xác tại [PR theo nhánh M7](https://github.com/tienpp1/thientien-platform/pulls?q=is%3Apr+head%3Afeat%2Fm7-mo-chuoi).

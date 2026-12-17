# M6 · Trợ lý quản trị Thiên Tiến

## Cách dùng bản demo

### Đọc số chính trên thẻ

Khi hỏi bán hàng, xem dòng kết luận, kỳ tính và chi nhánh ở đầu thẻ. Trợ lý đặt chỉ tiêu được hỏi trước hai số đối chiếu. “Toàn công ty” và “toàn chuỗi” cùng chỉ phạm vi. “Tổng cộng tiền đơn chờ” chỉ tính đơn chưa hoàn thành. Để cộng thêm doanh thu đã hoàn thành, hỏi “Doanh thu tính cả đơn chờ”. Phiếu trả âm vẫn nằm trong doanh thu hoàn thành.

Khi hỏi tiếp “Còn ngày trước?” hoặc “So với Hà Nội?”, trợ lý giữ chỉ tiêu ở lượt hợp lệ gần nhất. Chênh lệch lấy vế đầu trừ vế sau. Tỷ trọng dùng tổng trong phạm vi đã chọn trước khi giới hạn số dòng. Tài khoản chỉ xem một chi nhánh không thể xếp hạng các chi nhánh. Câu bị từ chối không đổi phạm vi của lượt hợp lệ trước đó. Dùng **Hội thoại mới** để bỏ ngữ cảnh.

Hỏi “Kế hoạch doanh thu tháng 12/2026” để xem mức giao cả tháng, “Tiến độ bán đến 10/12/2026” để xem tỷ lệ theo thời gian và “Còn thiếu bao nhiêu?” để xem số tiền. “Nếu tính cả đơn chờ?” giữ kỳ tiến độ. Nếu muốn chuyển sang riêng tiền đơn chờ, hãy nêu “Chỉ tính tiền đơn chờ ngày 08/12/2026”.

### Đăng nhập và bắt đầu

Làm theo [cài đặt cục bộ](../README.md). Với bản M5.1 đã có dữ liệu, dừng dịch vụ dev của repo trước khi cập nhật thư viện, chạy `cd backend && uv sync --locked` trong terminal riêng, rồi chạy `make migrate` và `make dev` từ gốc repo. Không cần seed lại DB đã có báo cáo. Mặc định không cần khóa. Muốn buộc mọi câu xử lý nội bộ, đặt `LLM_PROVIDER=mock` ở backend.

Đăng nhập bằng tài khoản demo với mật khẩu đã đặt cục bộ. Mở **Trợ lý AI** trong menu hoặc theo liên kết từ trang nghiệp vụ. Kiểm tra ngày, phạm vi, tên chỉ tiêu, cảnh báo và bản phát hành dưới từng câu trả lời. Dùng **Mở nguồn** để đối chiếu. Trang nguồn kiểm tra quyền lại và có thể đã chuyển sang phiên bản khác. Không nhập thông tin khách, nhân sự thật, thông tin đăng nhập hay khóa.

Dùng **Hội thoại mới** trước mỗi chuỗi. Enter gửi, Shift+Enter xuống dòng. Có thể dùng gợi ý, dừng khi đang chờ, gửi phản hồi theo mã tra cứu. Khi đường truyền đứt, thử lại giữ mã yêu cầu. Nếu máy chủ đã nhận hoặc hội thoại đã thay đổi, bắt đầu lượt mới theo hướng dẫn. Đóng trang hoặc tải lại sẽ mất phần chat đang hiển thị.

| Người thử | Gửi lần lượt từng câu | Cần quan sát |
|---|---|---|
| ceo.demo | Tồn kho toàn công ty cuối ngày 10/12/2026? → Tách theo chi nhánh → Còn Đà Nẵng? → Chỉ xem hàng cũ → Bỏ lọc cũ mới → So với Hà Nội | Ngày giữ nguyên. Sau khi bỏ lọc, Đà Nẵng cao hơn Hà Nội 2.370.080.960 đ trên bộ demo chuẩn. Thử hỏi tiếp ngày 03/12/2026 để xem thông báo thiếu tồn. |
| ceo.demo | Tóm tắt bán hàng lũy kế đến 10/12/2026 → Đã đủ tiến độ chưa? → Còn thiếu bao nhiêu? → Nếu tính đơn chưa hoàn thành thì sao? → Mở báo cáo | Kiểm tra mức thiếu so với tiến độ và phần dự kiến ở đúng ngày. Đơn đang chờ chưa phải doanh thu hoàn thành. |
| admin.demo rồi sales.demo | Mã C020826TT1585 ở DN_CU còn không? → Vì sao có giá trị tồn mà không có giá vốn? → Mở chi tiết | Cả hai thấy số lượng và giá bán. Giá vốn danh mục và giá trị cuối kỳ đến từ hai nguồn riêng. Bán hàng không được nhận giá vốn, tình trạng thiếu vốn, giá trị tồn hay biên. |

Quản lý Đà Nẵng thử “Tồn kho” rồi “Còn Hà Nội?”. Thu mua thử “Thu mua thuần”. Hai tài khoản chỉ nhận dữ liệu thuộc phạm vi được cấp. Tài khoản nhân viên không có mô-đun Quản trị không được sử dụng. Giao diện không có lệnh phê duyệt, sửa số hay phát hành qua chat.

## Chọn kỳ và so sánh

- Với doanh thu và thu mua, ghi “ngày 08/12/2026” để hỏi số phát sinh trong ngày. Ghi “tới ngày 08/12/2026” hoặc “lũy kế đến ngày 08/12/2026” để tính từ đầu tháng. “Từ 05/12 tới 08/12/2026” tính cả hai đầu.
- “Ngày trước” và “ngày sau” theo mốc đầu của phép so sánh hoặc ngày đã chọn trong hội thoại. “Hôm qua” và “hôm nay” theo lịch Việt Nam. Khi hỏi lại, kiểm tra tên chi nhánh trên thẻ số liệu.
- “Không tính đơn chờ” chọn doanh thu hoàn thành. “Tính cả đơn chờ” chọn doanh thu dự kiến. “Đơn chưa hoàn thành” chỉ xem phần chờ. Hỏi tiếp “Còn ngày trước?” để giữ chỉ tiêu. Khi so sánh hãy kiểm tra cả nhãn chỉ tiêu và hai mốc trên thẻ.
- Mỗi vế dùng bản phát hành tương ứng. Chênh lệch bằng vế đầu trừ vế sau. Với hai kỳ lũy kế, mỗi kỳ bắt đầu từ ngày 01 tháng của chính mốc đó. Khi thiếu bản phát hành, mốc gần nhất là gợi ý để hỏi lại.
- Nên nêu rõ ngày, tháng và năm ở cả hai vế khi qua năm. Nếu muốn đối chiếu một khoảng nhiều ngày với một ngày riêng, hãy hỏi thành hai câu độc lập. Nguồn V1 hiện phục vụ câu hỏi theo ngày, không tách ca sáng hoặc tối. Xem [các cặp số trên demo](m6-nghiep-vu.md#kiểm-tra-kỳ-ngay-trên-thẻ-trả-lời).

## Dữ liệu, quyền và giới hạn

Áp dụng AGENTS §§0, 3–10, 12–14 và ADR-005. Backend nhận `POST /api/quan-tri/ai/ask` với cookie phiên, CSRF, UUID hội thoại, số lượt tăng dần, UUID yêu cầu, câu hỏi tối đa 600 ký tự và ngữ cảnh trang tùy chọn. OpenAPI sinh kiểu ở `frontend/src/lib/schema.ts`. Ý định đóng trong `ai/contracts.py`, kiểm quyền trong `policy.py`, điều phối trong `router.py`. Chỉ chạy các truy vấn đọc đã định nghĩa trong `tools.py`. Kiểm lại phiên, phạm vi và mốc thay đổi dữ liệu trước khi trả kết quả. Trường tiền là chuỗi đồng, tỷ lệ tính bằng Decimal. Không có SQL do mô hình tạo.

| Công cụ | Dữ liệu và cách hiểu | Quyền mặc định |
|---|---|---|
| get_ceo_summary | Báo cáo M4 theo bản công bố, KPI, đơn chờ, cảnh báo và chi nhánh | CEO, admin, quản lý trong chi nhánh |
| get_sales | V1 bán, hoàn thành, dự kiến, hoàn trả âm, nội bộ theo yêu cầu | Nhóm xem báo cáo và bán hàng trong phạm vi doanh số |
| get_purchases | V1 mua thuần theo cấu hình bản phát hành, nhập nội bộ, giá bán dự kiến hàng mua | Quyền xem thu mua, gồm thu mua theo tên được gán |
| get_inventory | Bản chụp cuối kỳ, số lượng hoặc giá trị, năm, tuổi, người, nhóm | Cần quyền xem vốn, lọc phạm vi trước tổng hợp |
| search_products | Lưới M5, tối đa 50 kết quả trên lượt, tổng trên tập phù hợp, chi tiết theo Kiot và mã | Người được xem hàng hóa. Che giá trị vốn và biên theo quyền riêng |
| get_plan_progress | Tách kế hoạch đã lưu với KPI đã phát hành. Phân bổ thu mua đối chiếu hàng cũ | Người được xem báo cáo và kế hoạch theo chi nhánh |
| get_data_quality | Đếm mã theo Kiot, các loại cảnh báo có thể giao nhau | Như Hàng hóa, lọc cảnh báo nhạy cảm |
| get_data_status | Lịch bản hợp lệ, bản chụp thiếu, BLOCK | Như báo cáo |
| suggest_product_group | Quy tắc phân loại và lý do. Hỏi thêm sản phẩm mẹ khi thiếu căn cứ | Quản trị có quyền quy tắc và phát hành, chỉ gợi ý |

Quyền tùy chỉnh thay thế mẫu vai trò. Phạm vi SELF cần tên được gán. Quyền kỹ thuật không mở dữ liệu quản trị. Chỉ nguồn đã phát hành qua SOURCE_GATE, V1 và CHECK GATE được dùng cho chỉ tiêu báo cáo. Lưới kế hoạch đang lưu có nhãn riêng. Phiên bản bị BLOCK giữ số của bản hợp lệ, W001 chỉ ngăn bảng nhóm. Định nghĩa và hướng dẫn có nguồn trong `knowledge.py`. Cache chỉ dùng cho từ điển tĩnh, xóa khi khởi động lại. Mỗi câu số liệu truy vấn lại theo quyền và phiên bản, kể cả sau lưu và phát hành.

Ngày tương đối tính theo Việt Nam. Khi không có ngày cụ thể, dùng ngày được chọn từ trang, hội thoại hoặc ngày phát hành gần nhất. Nếu hỏi đúng ngày thiếu dữ liệu, trợ lý nêu giới hạn. Không cộng tồn nhiều ngày. Với luồng mua bán, chọn một khoảng trong tháng. So sánh hai mốc riêng bằng câu hỏi so sánh. Khi mã trùng, nêu rõ Kiot. Trợ lý xử lý một tập ý định kinh doanh hữu hạn, có thể hỏi lại khi cách diễn đạt lạ. Các nhãn “Chưa xác định”, “Đồ gia dụng”, “Kho kiểm” trong lịch sử vẫn theo quy định M5.1. Không dùng trợ lý để quyết định tư cách nhân viên. Các mặc định §25 và ADR-018 giữ nguyên. Đề xuất máy giặt theo đặc tính thiết bị dùng mô-tơ ở §6.6 chỉ áp dụng trong lời gợi ý. Không có thay đổi quy tắc phân loại hay danh mục.

## Vận hành và kết nối OpenAI

1. **Kiểm tra chính sách**. Chủ tài khoản doanh nghiệp xét quyền xử lý và nơi lưu dữ liệu, giới hạn chi phí, model hỗ trợ Responses API, function calling strict và đầu ra có cấu trúc. Phiên này chỉ kiểm chứng giao thức giả. Không truyền dữ liệu thật để kiểm thử. Đặt rõ `LLM_ALLOW_EXTERNAL=false` để chặn xử lý ngoài cả trong demo. Nếu bỏ biến, mặc định demo cho phép khi có khóa, model và chế độ phù hợp, còn ngoài demo phải bật tường minh. Tệp cấu hình mẫu đặt `false`. Khi được phép, đặt `LLM_ALLOW_EXTERNAL=true` tại backend. Chỉ người được ủy quyền mới bật sau khi duyệt chính sách.
2. **Cấp khóa phía máy chủ**. Dùng secret manager hoặc tệp môi trường backend bảo vệ quyền đọc như `infra/.env` khi chạy cục bộ. Cấp `OPENAI_API_KEY`, `LLM_MODEL` đúng định danh được phép và `LLM_PROVIDER=auto`. Không ghi khóa vào Git, log, trình duyệt, NEXT_PUBLIC, URL hoặc câu hỏi. `auto` ưu tiên xử lý nội bộ, dùng mô hình cho ý định chưa chắc, giải thích và nhiều công cụ. `openai` yêu cầu mô hình cho lượt hợp lệ, vẫn kiểm quyền và giới hạn. Thiếu model có thông báo cho quản trị. `mock` tắt mọi yêu cầu mô hình.
3. **Đặt hạn mức**. Theo mẫu `infra/.env.example`, mặc định 200 câu/người/ngày và 100.000 token/ngày chung theo giờ Việt Nam. Đặt giá USD trên một triệu token vào/ra và ngày hiệu lực bằng `LLM_INPUT_PER_MILLION`, `LLM_OUTPUT_PER_MILLION`, `LLM_PRICE_DATE`. Khi thiếu giá chi phí chưa xác định. Nếu đặt `LLM_DAILY_USD` mà chưa có giá hợp lệ, dừng gọi ngoài. Hạn mức ứng dụng chỉ ước tính, cần kiểm tra chi phí thực ở tài khoản cung cấp.
4. **Nạp lại cấu hình**. Khởi động lại riêng tiến trình API bằng `make dev-backend` sau khi dừng tiến trình API dev cũ. Không cần build lại frontend. Kiểm tra ngoại tuyến trong `backend` bằng `uv run --locked python -m app.modules.quan_tri.ai`. Lệnh chỉ cho biết cấu hình, không kiểm tra khóa với nhà cung cấp.
5. **Xác minh sau khi được cấp phép trả phí**. Chỉ quản trị chạy lệnh trên với thêm `--smoke --confirm-cost` trong demo. Lệnh có phí dùng dữ liệu tổng hợp, ngoài hội thoại và bộ đếm ứng dụng. Cần thông báo đã xác minh lời gọi và tham chiếu. Thử thêm câu nhiều chỉ tiêu và kiểm tra nhãn “Đang dùng OpenAI”, mã tra cứu và usage. Trả được bằng chế độ cơ bản chưa xác minh kết nối thật.
6. **Đổi khóa và quay lui**. Cấp khóa mới, cập nhật bí mật, khởi động lại API, kiểm tra, thu hồi khóa cũ. Khi nghi lộ, thu hồi ngay. Để ngắt, đặt `LLM_PROVIDER=mock`, tắt `LLM_ALLOW_EXTERNAL`, bỏ khóa khỏi môi trường và khởi động lại API. Khi đổi model, giá, prompt, tri thức hay công cụ, ghi phiên bản và chạy lại bộ đánh giá. Nếu giảm chất lượng, quay về bản phát hành đã kiểm chứng cùng cấu hình tương ứng.

SDK chính thức gọi tối đa hai lượt, không retry tự động. Máy chủ chỉ gửi mô tả ý định từ danh mục, trục tổng hợp, cờ ngữ nghĩa, schema công cụ hợp quyền và tham chiếu ẩn danh. Không gửi nguyên chat, giá trị kinh doanh, tên sản phẩm, hàng DB, cookie hay hồ sơ người dùng. Máy chủ xác minh tên và đối số, ghép call_id, kiểm tra danh sách tham chiếu rồi dựng câu bằng số liệu nội bộ. `store=false` không cam kết không có lưu giữ. Tham khảo [Quickstart](https://developers.openai.com/api/docs/quickstart), [Function calling](https://developers.openai.com/api/docs/guides/function-calling), [Data controls](https://developers.openai.com/api/docs/guides/your-data) và [thực hành đánh giá](https://developers.openai.com/api/docs/guides/evaluation-best-practices).

### Khi nào mô hình chọn nghiệp vụ

Với prompt `tt-assistant-2`, `auto` ưu tiên bộ phân tích cục bộ. Nếu đã hiểu ý định, bước gọi mô hình khi cần vẫn phải khớp kế hoạch công cụ. Với câu hỏi giá trị hàng chưa xác định được nghiệp vụ nhưng có cụm từ trong danh sách cho phép, backend có thể gửi cặp tín hiệu như `["giá trị tiền", "gom về"]`. Lúc này mô hình có thể chọn `get_sales`, `get_purchases` hoặc không chọn. Backend giữ ngày, chi nhánh, Kiot, bộ lọc và ánh xạ mã tạm tới tham số thật. Phải có quyền với cả hai ứng viên trước khi gửi. Tín hiệu không đủ, hướng giao dịch trái nghĩa hoặc tham chiếu không hợp lệ sẽ không tạo ra số liệu phỏng đoán. Lượt hỏi rõ ràng vẫn dùng được ngoại tuyến.

Để kiểm tra không phát sinh phí, dùng bản sao demo `thientien_m4` trên 127.0.0.1 đã chuẩn bị cho Playwright và frontend đã build. Dùng môi trường kiểm thử riêng, bỏ khóa thật. Trong `frontend` chạy

```sh
M4_DISPOSABLE=1 M6_HTTP_FIXTURE=1 APP_MODE=demo LLM_PROVIDER=auto LLM_ALLOW_EXTERNAL=true pnpm exec playwright test assistant.e2e.ts -g 'hai tín hiệu'
```

Chạy lại cùng bản dựng với `mock`, `openai` và `openai` kèm `LLM_ALLOW_EXTERNAL=false`. Mỗi lượt khởi động backend kiểm thử riêng. `tests.ai_eval.http_app` tạo cấu hình giả và chặn tại HTTP bằng `MockTransport`. So cả tên công cụ, kỳ, phạm vi, số liệu, nhãn và trường hợp hỏi lại. Nhãn OpenAI trong thử nghiệm này chỉ chỉ ra đường đi qua SDK. Cần thử riêng sau khi được cấp phép để biết model thực có hiểu các cách diễn đạt này hay không.

## Truy vết và bảo trì

Migration `0007_assistant` thêm `chat_session` và `chat_message`. Trạng thái chuẩn hóa giữ bộ lọc, từ tìm hàng, mã và Kiot cho câu tiếp theo trong 20 phút, ràng buộc người dùng, phiên, quyền và lượt. Không lưu nguyên hội thoại. Mã yêu cầu duy nhất theo người dùng. Dùng khóa giao dịch PostgreSQL khi giữ chỗ hạn mức, dự phòng 12.000 token mỗi lượt ngoài, kết thúc giao dịch trước khi chờ mạng. Nếu thiếu usage do lỗi, giữ dự phòng để tránh chi quá hạn mức. Ngân sách xử lý 29 giây, từng cuộc gọi SDK tối đa 9 giây, giao diện ngừng chờ sau 30 giây. Lỗi hoặc mất kết nối không tự thử lại. Trường hợp 409 nên mở hội thoại mới.

Tra theo `trace_id` trong `chat_message.trace` để kiểm tra provider, model, prompt, phiên bản tri thức, công cụ, mốc dữ liệu, thời gian, số token, trạng thái dự phòng và mã phản hồi. Cấu hình `LLM_TRACE_DAYS` mặc định 180. Dọn trạng thái hết hạn khi hoàn tất lượt tiếp theo. `POST /api/quan-tri/ai/feedback` chỉ nhận mã lý do định sẵn trên trace của chính người gửi. Không tự học từ phản hồi. Khi có lỗi, tái hiện bằng ví dụ giả, thêm ca hồi quy, kiểm tra dữ liệu và quyền, sửa đúng lớp rồi chạy lại [bảng kiểm M6](m6-nghiem-thu.md). Không hạ schema trên DB có lịch sử cần giữ.

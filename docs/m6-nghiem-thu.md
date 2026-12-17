# M6 · Kiểm tra trợ lý quản trị

Nhánh `feat/m6-ai-assistant` từ `73669da` sau khi [PR #9](https://github.com/tienpp1/thientien-platform/pull/9) đã merge. Phạm vi demo theo AGENTS §§0, 3–10, 12–14, 18, 23–25. Xem [cách dùng, nguồn số liệu, phân quyền và quy trình vận hành](m6-tro-ly.md).

## Kiểm tra chỉ tiêu chính và phân quyền sau `5ef1498` · 17/12/2026

Đối chiếu với PostgreSQL 16 trên bản sao dữ liệu giả lập, 71 ngày đã phát hành, 69 ngày đủ bản chụp tồn, 27 mã chờ phân loại. Ngày 13/11 và 03/12 không có bản chụp đủ. Truy vấn đối chứng lọc ngày phát hành, ngày chứng từ, phạm vi và giao dịch nội bộ theo đề bài. Mỗi câu độc lập dùng một hội thoại mới. Đơn vị là đồng.

### Lỗi đã tái hiện

Ngày 08/12/2026, chỉ đổi “toàn chuỗi” thành “toàn công ty” đã làm sai tiêu đề cả trên API lẫn Chromium. Trên thẻ vẫn có số đúng. Việc dò một số bất kỳ trong phản hồi không phát hiện được lỗi này. Trên mã cũ có 14 lượt sai trong 12 cặp câu của CEO và 3 lượt sai trên 5 lượt thử quyền và ngữ cảnh quản lý.

| Trường hợp | Trước | Sau và căn cứ |
|---|---|---|
| Đơn chờ toàn chuỗi → toàn công ty, ngày 08 | 62.268.390 → 1.184.373.990 | Cả hai là 62.268.390. Cộng riêng PENDING của bản 69 |
| Hỏi tiếp ngày trước với câu toàn công ty | 1.144.277.640 | 44.206.800, PENDING của bản 68 |
| Đơn chờ cao nhất toàn công ty, ngày 08 | Đà Nẵng 547.067.160 | Đà Nẵng 30.729.820. Hoàn thành 516.337.340, dự kiến 547.067.160 |
| Quản lý Đà Nẵng hỏi xếp hạng toàn công ty | Kết luận đứng đầu trên một chi nhánh | Từ chối trước truy vấn. Chưa thấy số ngoài phạm vi trong lỗi cũ |
| Hỏi tiếp sau hai lần bị từ chối | Mất ngày và chỉ tiêu | Giữ đơn chờ Đà Nẵng ngày 07, 21.101.670, kiểm quyền lại |
| Hỏi kế hoạch tháng bán, mua | Tiêu đề nêu khoản thiếu so với tiến độ | Kế hoạch tháng 12 lần lượt 40.618.212.579 và 20.902.216.246 |

Phép cộng nay gắn với đối tượng sau động từ. “Công ty”, “tất cả” và “tổng cộng” không tự đổi trạng thái đơn. Giữ kiểm soát chỉ đọc với yêu cầu thêm dữ liệu. Dùng cùng khóa chỉ tiêu khi chọn số chính, xếp thứ tự, chia tỷ trọng và lấy chênh lệch. Giữ phạm vi công ty khi tách chi nhánh và chỉ tiếp tục từ trạng thái hợp lệ trong cùng phiên. Không đổi công thức, quyền gốc, V1, migration, giới hạn SQL hay dữ liệu chuẩn.

### Đối chiếu trên ứng dụng

| Phép đối chiếu | Kết quả |
|---|---|
| Ngày 08 trừ 07, toàn công ty | Hoàn thành +22.034.760, đơn chờ +18.061.590, dự kiến +40.096.350 |
| Đà Nẵng ngày 09 → 08 → so Hà Nội | Hoàn thành 475.037.000 → 516.337.340, chênh +145.562.740. Nếu đổi sang riêng đơn chờ thì chênh +8.054.550 |
| Thu mua đến 10/12, loại nội bộ → riêng nội bộ → mặc định | 6.376.839.120 → 950.000 → 6.376.839.120 |
| Còn thiếu đến ngày 10, theo kế hoạch phát hành nhân 10/31 | Bán 2.215.392.449, tính cả đơn chờ 1.646.736.549, mua 365.811.282 |

### Kiểm soát bộ chấm

- `backend/tests/unit/test_m6_nghiem_thu_doc_lap.py` giữ nguyên cây cú pháp của tệp cung cấp, SHA-256 trước định dạng `45688b14090db80453edd5716e0c066f558088a62b0cefea24e35130a408e398`. Sau bản sửa đầu có 95/96 ca đạt. “Tổng cộng tiền đơn chờ” vẫn bị hiểu là cộng hai chỉ tiêu. Sau sửa đạt cả 96 gồm 12 cặp câu, 72 tổ hợp, 3 so ngày, 6 xếp hạng và 3 hội thoại. Không cộng lại 12 cặp vào tổng.
- `tests/ai_eval/expectations.py` kiểm từng lượt theo đề và nguồn V1. `headline.py` kiểm nghĩa nhãn, số có dấu ở kết luận, phép trừ và cột đang xếp. `tests/integration/test_ai_review.py` dùng hai chi nhánh dẫn đầu khác nhau cho hoàn thành và đơn chờ, kiểm tỷ trọng trước giới hạn hiển thị, số âm và mẫu số 0. Các bản sao cố ý sai nhãn, số chính, kỳ, chi nhánh, nguồn, chiều trừ, cột xếp hạng, tử số, mẫu số hoặc lộ thông tin khi từ chối đều phải bị bộ chấm loại.
- `tests/ai_eval/http_app.py` chỉ dùng trong kiểm thử. Mỗi yêu cầu có bộ đếm riêng ở HTTP mô phỏng. Playwright kiểm hai lần gọi khi SDK chọn công cụ và xác minh phản hồi, không gọi khi từ chối. Không dùng khóa thật.

### Bằng chứng chạy trên bản giao

Bằng chứng cục bộ trong `data/m6/review10/` theo nhật ký `RESUME.md`. Hai thư mục dưới đây nằm ngoài Git. Các nhóm dùng lại một số câu hỏi, không cộng dồn số lượt thành số tình huống độc lập.

- `finish-20261217-1400/` lưu lỗi API và Chromium trước sửa, bản sửa đầu trước khi mở bộ 96, 28 lượt cơ bản và 28 lượt SDK mô phỏng so với SQL, 14 phép đối chiếu nghiệp vụ trước đó và một câu mơ hồ cần hỏi lại. Kiểm thêm hội thoại ở ba chế độ cơ bản, tự động và SDK mô phỏng. Chromium qua SDK mô phỏng đạt 9/9, gồm bảy ca trước và hai ca mới. Giữ các giới hạn thử nghiệm của §25.
- `close-20261217-1912/eval.log` ghi `ai_eval.runner` thoát 0 trên PostgreSQL cách ly. Đủ 125 ID, 100 phát triển và 25 hồi quy, 146 lượt, 9 công cụ, 0 lỗi. Giữ nguyên SHA-256 của `questions.yaml` là `5d1e724f1d90a210f52d05f584e7da0d81b3fc468a0b29e582cccc62537decef`.
- HANG-046…051, KEHOACH-060…063 và TRANGTHAI-082 đều đạt, bao gồm phản hồi thiếu dữ liệu đúng kỳ vọng. Trong `close-20261217-1912/timeout.log`, PostgreSQL hủy truy vấn cố ý chờ 8 giây ở giới hạn 7 giây, SQLSTATE 57014. Ghi nhận một lần rollback, phản hồi 503 `AI_TIMEOUT` sau 7,148 giây không kèm số liệu. Cùng phiên hỏi lại HANG-050 nhận 200 và 15 dòng. Chưa đủ căn cứ xác định nguyên nhân những lần quá hạn trước.
- Trên bản sao chuẩn, 1.349/1.349 kiểm tra chặn đạt. W001 cảnh báo và C073 đạt trên cả 71 ngày. Lưới Hàng hóa có 25.001 mã. Tồn toàn công ty 33.114.461.760 đ, Đà Nẵng 14.456.689.470 đ. Trong thử nghiệm lệch 1 đồng riêng, bản 265 bị chặn và bản hợp lệ 264 vẫn đọc được. Các ID này chỉ có ý nghĩa trên bản sao thử.
- Sau kiểm tra lỗi, chạy lại đối chiếu SQL trên bản sao đã trở về đúng số liệu. `close-20261217-1912/matrix.log` ghi 29/29 lượt cơ bản và 29/29 lượt SDK mô phỏng, mỗi chế độ gồm 12 cặp câu của CEO và 5 lượt của quản lý. Đối chiếu hai cách gọi “toàn chuỗi” và “toàn công ty” cùng ra tiền đơn chờ ở cả ngày 08 và khi hỏi tiếp ngày 07.
- `make test` đạt 874 pytest, gồm 329 ca golden và bộ 96, cùng 41 Vitest. `make lint`, Alembic, đối chiếu TypeScript với OpenAPI, bản dựng Next.js, cấu hình Compose production và Gitleaks đạt. Còn cảnh báo thư viện về FastAPI TestClient và React Table trên trang Hàng hóa.
- Lượt Chromium đầu bị ngắt với mã 143, không tính đạt. Lượt chạy bù `make e2e` đạt 33/33, thoát 0 trong 4,2 phút, xem `close-20261217-1912/e2e.log`. Ảnh lưu dưới `close-20261217-1912/recovery/data/m6/screens/`. Xem `review-pending-chain.png`, `review-pending-company.png`, `review-company-rank.png` và `review-last-authorized.png` để kiểm tra số chính trên thẻ, cột đầu xếp hạng và ngữ cảnh hợp lệ sau khi bị từ chối.

### Nhịp đăng nhập trên runner CI

Trên [lượt CI của fe07868](https://github.com/tienpp1/thientien-platform/actions/runs/50053284877), Backend, Gitleaks và Demo đạt. Hai lần tạo dữ liệu cho thống kê giống nhau, 71 ngày đạt. Frontend đạt 32/33 kịch bản. Browser vẫn ở trang đăng nhập khi thử vai trò nhân viên cuối cùng. Từ yêu cầu đầu tiên đến HTTP 429 chỉ có 53,46 giây. Cùng IP đã gửi 20 lượt đăng nhập cho trợ lý, 5 lượt cho đăng xuất liên tab và 6 lượt cho ma trận quyền. Lượt thứ 31 vượt giới hạn 30 lần/phút.

`frontend/e2e/login.ts` dùng chung mốc phản hồi trong một worker của `make e2e`. Trước lượt mới, nếu đủ 30 lượt trong 60 giây gần nhất thì chờ lượt cũ nhất ra khỏi cửa sổ. Mỗi thao tác gửi đúng một yêu cầu đăng nhập và phải nhận 200. Giữ nguyên giới hạn tại backend, thời hạn chờ, quyền, dữ liệu, kiểm tra URL và menu. Vitest đạt 42/42 gồm ca mô phỏng giới hạn. Chạy lại Chromium cục bộ đạt 8/8 gồm hai ca M6 mới qua SDK mô phỏng và sáu ca phân quyền đã có. Không cộng trùng các ca này. Xem `login-tests.log`, `login-browser.log` và `first429.txt` ở thư mục `close-20261217-1912/`.

## Kiểm toán bổ sung kỳ ngày trên PR #10 · 17/12/2026

Mốc trước sửa là `62a4a50`. Bằng chứng cục bộ của đợt này nằm riêng trong `data/m6/review10/period-20261217/`. Dùng PostgreSQL 16 trên các bản sao demo `thientien_m6_eval` cho API, `thientien_m4` cho Chromium và `thientien_test` cho pytest. Không thay đổi công thức, V1, dữ liệu chuẩn, quyền được cấp, migration hoặc đề gốc.

### Số liệu kiểm chứng

Đơn vị đồng, tháng 12/2026 nếu không ghi khác. Mỗi câu bắt đầu hội thoại mới, riêng dòng có mũi tên dùng tiếp hội thoại đó. Cột cuối lấy từ SQL viết riêng, chọn ngày và phạm vi theo đề trước khi gọi API.

| Câu rút gọn | Kỳ và số trước sửa | Kỳ và số sau sửa | Đối chứng V1 |
|---|---|---|---|
| Doanh thu ngày 08, không lời dẫn | 08 · 1.122.105.600 | 08 · 1.122.105.600 | #69 · 1.122.105.600 |
| Cho tôi xem doanh thu ngày 08, cả không dấu | 01–08 · 8.721.239.090 | 08 · 1.122.105.600 | #69 · 1.122.105.600 |
| Tôi muốn xem thu mua ngày 08 | 01–08 · 5.061.820.920 | 08 · 531.039.050 | #69 · 531.039.050 |
| Đà Nẵng ngày 09 → Còn ngày trước? | 01–09 · 4.659.053.160 → 01–08 · 4.184.016.160 | 09 · 475.037.000 → 08 · 516.337.340 | #70 và #69 lọc DN · 475.037.000 → 516.337.340 |
| So sánh doanh thu ngày 08 với ngày 07 | Hai kỳ từ 01, chênh +1.122.105.600 | Hai ngày riêng, chênh +22.034.760 | #69 trừ #68 · 1.122.105.600 − 1.100.070.840 |
| Ngày 08 so với ngày trước | Chỉ trả 08 | 08 trừ 07 · +22.034.760 | 1.122.105.600 − 1.100.070.840 |
| Ngày 08 so với ngày sau | Chỉ trả 08 | 08 trừ 09 · +80.726.360 | 1.122.105.600 − 1.041.379.240 |
| Ngày 01 so với ngày trước | Chỉ trả 01 | 01/12 trừ 30/11 · −52.797.010 | 1.084.716.250 − 1.137.513.260 |
| Lũy kế đến 08 so với 07 | 01–08 trừ 01–07 · +1.122.105.600 | Giữ hai kỳ lũy kế | 8.721.239.090 − 7.599.133.490 |
| Thu mua ngày 08 so với ngày 07 | Hai kỳ từ 01, chênh +531.039.050 | Hai ngày riêng, chênh −114.206.970 | 531.039.050 − 645.246.020 |

Truy vấn đối chứng lọc `report_run.status='PUBLISHED'` theo ngày kết thúc của từng vế. Cộng `v1_sale.amount` với trạng thái `COMPLETED` hoặc `v1_purchase.net_value`, loại `is_internal`, lọc `doc_date` bao gồm hai đầu và lọc `branch_code` khi cần. Kiểm cả tên công cụ, kỳ ghi trên thẻ, mã bản phát hành, phạm vi, số tiền và chiều trừ. Trong repo, `test_periods_against_published_documents` tạo hai bản phát hành từ nguồn demo thu nhỏ rồi tính lại bằng SQL. Bộ đối chiếu đủ dữ liệu nằm tại `periods.py` và `periods-final.py` trong thư mục bằng chứng.

### Nguyên nhân và cách kiểm tra lại

- `ai/language.py` trước đây bỏ dấu rồi dò “toi” trong cả câu. Giờ chỉ từ đúng nghĩa hoặc cách viết không dấu nằm trong cụm thời gian mới xác định điểm cuối. Phân biệt “giúp tôi”, “cho tới”, “đèn”, “đến” và yêu cầu theo buổi. Giữ chuẩn hóa chung của Rule Engine.
- Nhánh hai ngày trước đây phụ thuộc từ “riêng”. Nhánh một ngày dừng trước khi xét “ngày trước”. Giờ phân biệt khoảng, ngày riêng, lũy kế, mục tiêu kế hoạch và chi nhánh. Xác định ngày tương đối từ mốc đang hỏi. Nếu hai vế yêu cầu cách tính không tương thích hoặc thiếu mốc, trợ lý hỏi lại. `ai/answer.py` nêu hai mốc khi thiếu bản phát hành và không tính chênh từ số thay thế.
- Ca Chromium với quản lý Đà Nẵng cho thấy yêu cầu so với Hà Nội từng bị hỏi lại về ngày khi chưa ghi chi nhánh ở lượt trước. Không trả dữ liệu ngoài quyền. `ai/policy.py` kiểm tra chi nhánh được nêu ngay khi nhận diện, đồng thời vẫn kiểm quyền lúc thực thi.
- Chạy `pytest tests/unit/test_ai_language.py` và `pytest tests/integration/test_ai_review.py` trong môi trường test, sau đó chạy bộ đánh giá bên dưới. Trên bản sao Chromium có `M4_DISPOSABLE=1`, dùng `pnpm exec playwright test assistant.e2e.ts -g "Kỳ ngày"`. Xem [hội thoại đối chứng](m6-nghiep-vu.md#kiểm-tra-kỳ-ngay-trên-thẻ-trả-lời).

### Đối chiếu bổ sung sau khi tiếp quản

Các tệp bên dưới thuộc `data/m6/review10/chot-20261217-1107/`, được Git bỏ qua. Nhật ký `../RESUME.md` ghi các lượt trung gian. `backup/` giữ hai bản diff và danh mục SHA-256 trước tiếp quản. `final-runtime.sha256` nhận diện từng tệp mã và kiểm thử trước khi chạy toàn bộ. Đã đối chiếu đề gốc, AGENTS.md và các bằng chứng cũ. Cả ba DB chạy PostgreSQL 16 trên loopback, phiên bản schema 0007. Hai bản sao dùng cho API và trình duyệt có 71 bản phát hành cùng 27 sản phẩm chờ. Riêng bản trình duyệt có thêm một bản bị chặn. Không dùng chung dữ liệu ghi thử với bộ demo chuẩn.

| Vấn đề | Trước sửa | Kết quả đối chứng | Bằng chứng |
|---|---|---|---|
| “Chỉ nội bộ” và phủ định đơn chờ | Thiếu động từ thì không nhận ra loại giao dịch. “Không tính đơn chờ” có thể chọn dự kiến | Loại nhập nội bộ đến 10/12 còn 6.376.839.120 đồng. Riêng nhập nội bộ 950.000 đồng. Ngày 08, bỏ đơn chờ còn 1.122.105.600 đồng | `equiv-pre.log`, `legacy.log`, `rank-post.log` |
| Nối tiếp và so sánh | Đổi ngày có thể làm mất chỉ tiêu. Phép trừ lấy nhầm cột đầu | Hỏi phần chờ ngày 08 rồi hỏi ngày trước cho 62.268.390 và 44.206.800 đồng. Kiểm tra riêng hiệu số của hoàn thành, dự kiến và chờ | `focus-pre.log`, `rank-post.log`, `test_periods_against_published_documents` |
| Xếp hạng chi nhánh | Sắp theo cột đầu nên đều báo 516.337.340 đồng cho Đà Nẵng ngày 08 | Dự kiến 547.067.160 đồng. Đơn chờ 30.729.820 đồng. Thứ tự, tiêu đề và tỷ trọng dùng cùng chỉ tiêu. Nếu thiếu cơ sở tính tổng, không kết luận đứng đầu | `rank-pre.log`, `rank-post.log`, `rank-test.log` |
| Chi nhánh ngoài quyền | Hỏi lại thay vì từ chối | Quản lý Đà Nẵng không nhận số liệu, nguồn, tham chiếu, gợi ý so sánh hay liên kết Hà Nội. Hỏi lại Đà Nẵng được 516.337.340 đồng. CEO có cả hai nguồn và chênh 145.562.740 đồng | `assistant.e2e.ts`, hai ảnh `review-scope-*.png` |
| Khoảng ngày | Có thể mở rộng về đầu tháng ở phiên cũ | Ba cách ghi ngày bắt đầu 05/12, 05/12/2026 và 5 đều cho 6.512.188.680 đồng từ 05 đến 10/12 | `legacy.log` và ca Chromium kiểm tra từng cách viết |

### Hai tra cứu danh mục từng vượt 7 giây

Lượt cũ `period-20261217/eval.sql.log` ghi 57014 cho cả hai câu khi có nhiều tác vụ. Lượt cũ chạy riêng khoảng 688 và 670 ms. Lỗi xảy ra trong câu SQL danh mục, API trả 503. Không có chuỗi đo tài nguyên đồng thời đủ để quy kết nguyên nhân lần đó. Tín hiệu dừng tiến trình 143 ở lượt pytest cũ cũng không xác định được bên phát tín hiệu.

Dùng TestClient với API thật và PostgreSQL trên bản sao mới, hai phiên CEO đăng nhập riêng, không chạy pytest, eval hay trình duyệt cùng lúc. Mỗi câu chạy một lần đầu, ba lần lặp tuần tự, rồi ba cặp yêu cầu đồng thời. Giữ tất cả mẫu. Số trong bảng là mili giây SQL danh mục / toàn yêu cầu, không gồm đăng nhập. Không chủ động xóa bộ nhớ đệm.

| Câu | Đầu | Lặp, khoảng min–max | Hai phiên, khoảng min–max | Đối chiếu từ nguồn |
|---|---|---|---|---|
| HANG-050 | 1.229,5 / 1.887 | 217,9–247,1 / 395–486 | 279,8–300,6 / 476–576 | 21 mã còn tồn tại Đà Nẵng, 58 đơn vị, 118.349.530 đồng. Hiện 15 mã đầu |
| HANG-051 | 288 / 474 | 273,9–284,9 / 438–505 | 345–365 / 625–697 | 25.001 mã, 12.719 đơn vị, 33.114.461.760 đồng. Hiện 50 mã giá cao nhất dù yêu cầu 200 |

- `bench.log` có 14/14 HTTP 200. Mỗi lượt có 38 câu SQL tính cả xác thực, lưu hội thoại và kiểm tra quyền. Thời gian của câu lấy khóa tư vấn tối đa 86,8 ms. Có mẫu chờ I/O và chờ khóa. Không có deadlock. `load.log` ghi vmstat.
- `explain.log` có hai lần EXPLAIN ANALYZE, BUFFERS cho từng truy vấn, đọc 28.259 khối đã có trong bộ đệm mỗi lần. HANG-050 ghi 823 khối tạm, HANG-051 ghi 1.670 và đọc 847 khối tạm. Đây là chi phí cần theo dõi khi tải cao. Chưa tái hiện quá hạn ở tải hai phiên. Giữ nguyên truy vấn sản phẩm, chỉ mục và timeout. Bộ chấm `audit_listing` đối chiếu tổng, thứ tự từng mã theo Kiot, số lượng, giá, tồn và thông báo giới hạn với SQL riêng từ `src_product` và `src_stock_line`.
- `timeout.log` cố ý chèn câu SQL chờ 8 giây trong công cụ trên bản thử. PostgreSQL hủy ở giới hạn 7 giây, có sự kiện rollback, phản hồi 503 `AI_TIMEOUT` không kèm số liệu. Cùng phiên hỏi lại HANG-050 nhận 200 và 15 dòng. `test_statement_timeout_is_a_safe_failure` kiểm tra thêm khả năng hỏi doanh thu sau lỗi.

### Nghiệm thu lại trên bản sửa cuối

| Kiểm tra | Kết quả | Đường dẫn trong `chot-20261217-1107/` |
|---|---|---|
| Đề gốc | PASS 125 ID duy nhất gồm 100 ca phát triển và 25 ca hồi quy đã biết, 146 lượt, không có ca lỗi. Không dùng kết quả này như một đánh giá mù | `eval.log`, `eval.exit` bằng 0, `turns-final.tsv`, `proof.log` |
| Chín công cụ | PASS. Có 103 câu trả lời đầy đủ, 19 từ chối, 8 hỏi rõ, 5 thiếu dữ liệu, 5 một phần, 5 giảm cấp và 1 chạm giới hạn theo đề | `by-tool.log`, `eval.sql.log`. HANG-046…051 và KEHOACH-060…063 đều đạt. SQL HANG-050 và 051 ở lượt này lần lượt 171 và 197 ms |
| API và SQL độc lập | PASS 28 lượt cơ bản không gửi HTTP ra ngoài, 28 lượt SDK mỗi lượt 2 yêu cầu đến transport mô phỏng. Bộ cũ khớp 14 lượt số và 1 câu hỏi lại. Sau đó kiểm riêng hai câu xếp hạng trên bản sửa cuối | `api-final.log`, `legacy.log`, `proof.py`, `rank-post.log`, `backend-final.log` |
| Backend | PASS. `make test-backend` thoát 0 sau 760 kiểm thử đạt, 0 bỏ qua. Gồm 329 ca golden và 5 kiểm tra bộ chạy. Pytest mất 172,51 giây. Có cảnh báo Starlette TestClient dùng httpx | `backend-final.log`, `backend-final.exit` |
| Trình duyệt | PASS. Chạy tuần tự cùng cấu hình Playwright, một worker trên bản dựng Next.js production có sẵn, không thay mã giao diện. 18 ca trợ lý, 9 ca phiên và tài khoản, 3 ca Dashboard gồm 14 khung nhìn, 1 ca báo cáo. Chạy thêm 7 ca SDK mô phỏng. Mỗi nhóm kết thúc mã 0 | `batch-{assistant,session,polish,report,sdk}.log` và các tệp `.exit`. Xem 25 ảnh ở `finalpw/data/m6/screens/T2INQiV9YQeOLJDxcv6TR/`, vai trò, kích thước và SHA-256 trong `manifest.jsonl` |
| Kiểm tra tĩnh và hợp đồng | PASS Ruff, định dạng, mypy, ESLint, Prettier, TypeScript, 41 Vitest, Alembic check và sinh lại kiểu từ OpenAPI khớp từng byte. Còn cảnh báo React Compiler về TanStack Table ở Hàng hóa | `static.log` |
| Tệp xuất | PASS. Đọc lại tệp tải từ bản chạy Chromium bằng chương trình `backend/tests/verify_exports.py`, openpyxl và pypdf. PDF công ty 24 trang, Excel 9 sheet, bản in ảo công ty 22 trang và Đà Nẵng 19 trang. Chưa kiểm tra Microsoft Excel hoặc máy in vật lý | `exports-check.log`, `chunks/data/m6/final/regression/exports/` |

Lệnh tái hiện bộ AI nằm ở phần Bộ đánh giá bên dưới. Lần này `verify.py` gọi đúng `ai_eval.runner.main()` với `M6_DEV` đã bỏ, chỉ ghi thêm thời lượng SQL, mã tình huống và siêu dữ liệu từng lượt. Mỗi lượt được chấm theo điều kiện đã định trước. Không đổi đề. `proof.py` so khớp từng bộ ba mã đề, nhóm và số lượt. Bộ API 56 lượt kiểm tra mốc ngày, phạm vi, nguồn và chiều trừ ở cả hai chế độ. Phần xếp hạng sửa sau đó có hai kiểm thử tích hợp trên cả hai chế độ và kiểm tra từng nhánh qua V1.

**Các lượt chưa đạt được giữ riêng**

- `pw-basic.log` ghi sự cố hai yêu cầu mất phiên. Chỉ quan sát một 401 trước khi hết thời gian chờ ở lần đó. Đo riêng bốn lần không tái hiện. Kiểm thử nay chờ trình duyệt phát từng yêu cầu, giữ cả hai phản hồi đến khi nhận đủ hai 401, vẫn đòi đúng một lần chuyển trang. Không đổi cơ chế đăng xuất hay tăng timeout.
- Hai tiến trình chạy liền bị dừng với mã 143 khi đang kiểm tra báo cáo hoặc khung nhìn. Không có đủ bằng chứng xác định tác nhân gửi tín hiệu. Không tính các lượt dở là kết quả đạt. Các nhóm chạy riêng nêu trên phủ đủ 31 ca, không đặt retry.
- `pw-sdk.log` ghi 5 ca CEO bị từ chối đúng hạn mức vì bản sao đã có lịch sử và dùng đủ 200 lượt trong ngày. `usage-before.log` xác nhận số lượt. Giữ tài khoản cũ cùng lịch sử ở bản sao, tạo tài khoản thử cùng quyền theo cấu hình demo và giữ mức 200. `new-ceo.log` và `batch-sdk.log` ghi lượt kiểm tra thành công. Chưa gọi OpenAI thật, chưa đo độ chính xác của mô hình thực hay sức chịu tải sản xuất.

## Đợt kiểm toán trước khi merge [PR #10](https://github.com/tienpp1/thientien-platform/pull/10) · 17/12/2026

Mốc đối chiếu là `cdac764`. Giữ nguyên bộ đề, ngưỡng truy vấn 7 giây, công thức V1, quyền, lịch sử đã phát hành và migration 0007. Chỉ dùng PostgreSQL demo cách ly. Đường dẫn dưới đây tính từ `data/m6/review10/`, lượt tiếp quản ở `20261217-060518/`. Git bỏ qua dữ liệu cục bộ. Bản sao mã đang sửa, hai diff và danh mục kiểm tra nằm trong `backup/`. Quy trình tiếp tục ghi ở `RESUME.md`.

### Các lỗi có thể làm sai số tiền

Số tiền tính bằng đồng. Mỗi câu độc lập bắt đầu hội thoại mới, riêng các lượt hỏi tiếp giữ UUID và thứ tự. Đối chiếu qua API và SQL trên V1 đã phát hành theo ngày, trạng thái, loại giao dịch và chi nhánh. Với Đà Nẵng, kế hoạch chi nhánh ở hai Kiot phải bằng nhau trước khi tính một lần.

| Trường hợp | Trước sửa | Sau sửa và cách kiểm |
|---|---|---|
| Thu mua thuần đến 10/12/2026, không tính nhập nội bộ | Nhận từ “nội bộ” trước phủ định, chỉ lấy 950.000 | 6.376.839.120, bằng mặc định bản #71. Hỏi riêng nhập nội bộ vẫn 950.000 |
| Doanh thu loại trừ điều chuyển | Chỉ lấy 1.800.000 | 10.887.256.770, có phiếu trả âm. Hai loại giao dịch dùng đúng cờ V1 |
| Doanh thu 05/12 đến 10/12/2026 | Khớp nhầm phần tháng sau dấu /, lùi về ngày 01, thành 10.887.256.770 | 6.512.188.680 trong 05–10/12, bằng cách ghi đủ năm và “từ 5 đến 10/12/2026” |
| Riêng 09/12 rồi hỏi ngày trước | Mất chế độ riêng ngày, lấy 8.721.239.090 lũy kế | Ngày 09 có 1.041.379.240 ở #70, ngày 08 có 1.122.105.600 ở #69. Chênh lệch 09 trừ 08 là −80.726.360 |
| MUA-028 và các cách đặt “riêng” | “Tách riêng” hoặc “riêng nhập nội bộ” có thể thu hẹp kỳ thành ngày cuối | Ràng buộc từ “riêng” với đối tượng được hỏi. Khi chuyển sang “thu mua lũy kế”, trở về chính sách bản phát hành |
| KEHOACH-061 và KEHOACH-063 | Từ “so với” tạo hai cột cho cùng ngày | Một mốc, bán cần đạt 13.102.649.219, còn thiếu 2.215.392.449 hoặc 1.646.736.549 khi tính cả đơn chờ. Thu mua thiếu 365.811.282 |
| Đổi chỉ tiêu sau khi dùng mô hình | Câu hỏi tiếp về tiến độ thu mua có thể chuyển thành bán hàng | Lưu hướng của công cụ đã xác minh. Kiểm tra nhánh Hà Nội trong `test_ai_review.py` |

`language.py` giữ riêng trạng thái mặc định, chỉ lấy và loại trừ. `tools.py` áp dụng chính sách từng bản, nêu rõ khi người hỏi muốn loại nhập nội bộ mà KPI có tính. Yêu cầu mâu thuẫn, kỳ không hợp lệ hoặc trải qua hai tháng cần người hỏi làm rõ. Các trường hợp thực sự so sánh hai mốc vẫn có hai nguồn.

### Bộ chấm và giới hạn của kết quả

- Đề `backend/tests/ai_eval/questions.yaml` có SHA-256 `5d1e724f1d90a210f52d05f584e7da0d81b3fc468a0b29e582cccc62537decef`, khớp bản bàn giao. `ai_eval/expectations.py` bổ sung kỳ vọng theo đề, từng lượt, quyền tài khoản và dữ liệu đã phát hành. Truy vấn V1, danh mục, tồn và kế hoạch lấy tham số từ kịch bản. Giữ các phép đối chiếu của `runner.py`. Kiểm thử tráo kỳ, chi nhánh, loại giao dịch, bản phát hành, nguồn và cặp so sánh dùng đối tượng kiểm thử riêng.
- Lần áp bộ chấm mới trên mã cũ đạt 122/125 (`eval-before.log`). Ngoài hai câu tiến độ còn có MUA-028. Nhóm 25 câu đã được xem trong khi rà soát, dùng làm hồi quy. Cần bộ chưa từng xem để đánh giá khả năng khái quát.
- `red.log`, `16.tsv`, `only-scope-green.log` theo dõi 16 ca ngôn ngữ từng lỗi. `only-scope-red.log` ghi nhận thêm 4 ca lỗi và 1 ca kiểm soát ở đợt kiểm tra cuối. Các ca này thuộc pytest.
- `before.log`, `compare-scope.log`, `comparison.tsv` cho thấy 6/14 → 14/14 lượt API khớp SQL, gồm chuyển bộ lọc không dấu. Dòng 15 là phép thử riêng về cách diễn đạt lạ ở chế độ cơ bản, ứng dụng hỏi lại. Phần kiểm tra trình duyệt lặp lại một số câu. Không cộng các bộ để tính tỷ lệ chung.

### Vai trò của mô hình

Hai câu “Tổng giá trị hàng đã bán ra lũy kế ở Đà Nẵng đến 10/12/2026” và “Giá trị hàng gom về từ 5 đến 10/12/2026 tại Hà Nội” đều cần hỏi lại trong chế độ cơ bản. Với HTTP mô phỏng, SDK nhận lần lượt lựa chọn `get_sales` và `get_purchases`. Trình duyệt hiển thị 5.223.127.940 và 1.232.866.850, đối chiếu bằng hai truy vấn độc lập trong `db-verified.log`.

Backend chỉ gửi tín hiệu trong danh sách cho phép và tham chiếu tạm. Mô hình có thể chọn công cụ hoặc bỏ qua. Máy chủ kiểm hướng giao dịch, quyền, hạn mức, thời hạn, bản phát hành và tham chiếu. Kiểm thử cố ý đảo lựa chọn, thêm đối số, gọi trùng, trả sai tham chiếu hoặc phản hồi muộn. Khi thiếu căn cứ, không trả số. Phép thử dùng SDK thật với HTTP mô phỏng, chưa xác minh chất lượng model, khóa, chi phí hay độ trễ dịch vụ thật. Xem [cấu hình và cách chạy thử an toàn](m6-tro-ly.md#vận-hành-và-kết-nối-openai).

### Nghiệm thu bổ sung

Các bằng chứng của đợt này nằm trong `data/m6/review10/20261217-060518/`. `source-final.sha256` nhận diện mã và bài thử trong lượt cuối.

| Mã | Yêu cầu và nguồn | Thực hiện | Bộ kiểm tra | Kết quả | Bằng chứng cục bộ | Giới hạn |
|---|---|---|---|---|---|---|
| R1 | Phủ định và bộ lọc, §7 | `language.py`, `tools.py`, `answer.py` | API, SQL V1 và đổi bộ lọc | Đạt 14/14 lượt, 16/16 ca ngôn ngữ cũ đạt lại | `comparison.tsv`, `16.tsv`, `only-scope-green.log` | Cấu hình có tính nhập nội bộ dùng bản mô phỏng trong test |
| R2 | Kỳ, hội thoại và tiến độ, §§8, 10 | Phân biệt kỳ, ngày lẻ, mốc so sánh và chỉ tiêu | Ba cách viết, chuyển phạm vi, KEHOACH-060…063 | Đạt, kiểm riêng tỷ lệ tháng và tiến độ | `assistant-final.log`, `review-pace.png`, `review-previous.png` | Kỳ giao dịch trong một tháng |
| R3 | Chấm độc lập, §12 | `ai_eval/expectations.py`, `runner.py` | Toàn bộ đề và kiểm thử tráo bằng chứng | Đạt 125/125, 100 phát triển và 25 để riêng, 146 lượt, 9 công cụ | `verified.log`, `turns-verified.tsv`, `full.log` | Hồi quy với dữ liệu giả |
| R4 | Phân quyền, §§3, 12, 13 | `policy.py`, `router.py` | Kiot, SELF, từ chối vượt chi nhánh, ẩn giá vốn, thu hồi và đăng xuất ba tab | Đạt, gồm 72 ca quyền trợ lý trong pytest | `full.log`, `standard.log`, `review-scope.png` | Trình duyệt Chromium trên máy phát triển |
| R5 | Cấu hình, giới hạn và mô hình, §§0, 12 | `config.py`, `providers/client.py`, `contracts.py` | SDK, kiểm dữ liệu gửi đi, hai lựa chọn, từ chối, hết ngân sách, 429, timeout, đổi bản khi đang xử lý | Đạt với HTTP mô phỏng. Cùng frontend cho mock, auto, openai và tắt xử lý ngoài | `pw-auto.log`, `pw-modes.log`, `full.log`, `db-verified.log` | Chưa kiểm chứng dịch vụ thật |
| R6 | Bảo toàn dữ liệu, §§0, 14 | Giữ V1 và các cổng phát hành | HANG-046…049, thiếu tồn, W001, C073, lệch một đồng | Đạt. 27 → 26 → 1 → 0 trên bản sao, tồn 33.114.461.760, bản bị chặn không thay thế bản hợp lệ | `verified.log`, `db-verified.log` | Fixture riêng được rollback |
| R7 | Hồi quy, §0.11 | Makefile và cấu hình Playwright | Lint, kiểu, hợp đồng, build, migration, Compose, đọc tệp xuất | Đạt 647 pytest, 41 Vitest và 28 kịch bản trình duyệt phân theo lượt chạy dưới đây | `full.log`, `build.log`, `compose.log`, `files-final.log` | Còn hai cảnh báo tương thích nêu ở phần lịch sử |

- Bản dựng `T2INQiV9YQeOLJDxcv6TR`, 13 ảnh đã mở và kiểm SHA trong `pw/data/m6/screens/T2INQiV9YQeOLJDxcv6TR/`, kèm `manifest.jsonl`. Ảnh là các khung nhìn của lượt hỏi, có thể cuộn tiếp. Khi chụp trên DB trình duyệt, bản #72 bị chặn, dữ liệu 10/12 lấy từ #71.
- `standard.log` đã qua 27 ca trước khi tiến trình dừng trong ca báo cáo. Giữ nguyên thư mục cũ. Trên cùng bản dựng, chạy riêng ca báo cáo ở `report-final.log` và đọc lại tệp trong `finalpw/data/m6/final/regression/exports/` bằng openpyxl và pypdf. PDF 24 trang, Excel 9 sheet, in ảo công ty 22 trang và Đà Nẵng 19 trang. Chạy lại cả 15 ca trợ lý sau sửa cách hiểu “riêng” và chuyển về thu mua lũy kế. Tổng phạm vi gồm 15 ca trợ lý, 3 ca đăng xuất, 6 tài khoản và 4 ca báo cáo. Không đếm lại các lần chạy trùng.
- Lưu cả lượt `eval-1.log` có HTTP 503 khi PostgreSQL hủy truy vấn tại TRANGTHAI-082 và lượt `eval-final.log` bị SIGTERM khi mới chấm 116 tình huống. Không dùng hai lượt này làm kết luận đạt. Khi tách tải, `eval-2.log` và `eval-2.sql.log` ghi 508 ms cho tình huống đó, trong đó truy vấn danh mục 256 ms. Chưa đủ bằng chứng xác định duy nhất nguyên nhân quá hạn. Lượt đầy đủ sau cùng nằm ở `verified.log` và `verified.sql.log`. Ở lượt này, TRANGTHAI-082 hoàn tất trong 685 ms, truy vấn danh mục mất 192 ms. Các ca HANG-046…049 mất lần lượt 207, 221, 203 và 309 ms. Giữ nguyên kiểm thử rollback khi hết thời gian.
- Các số đo P90 bên dưới thuộc các mốc đã ghi, không suy rộng cho đợt rà soát. Không đổi giao diện vận hành, schema, dữ liệu gốc hay mặc định §25. Chưa kiểm thử trên thiết bị vật lý, Microsoft Excel, máy in thật hoặc dịch vụ AI có phí.

## Kết quả trên mã bàn giao trước rà soát

- Commit mã `f6d943d` đã qua `make lint test` trong `logs/fullFinal.log`. Gồm Ruff, Ruff format, mypy strict 151 tệp, ESLint, Prettier, TypeScript, 603 pytest (bao gồm 329 golden và 5 kiểm tra trình chạy) và 41 Vitest. Pytest mất 301,27 giây. Còn cảnh báo tương thích HTTPX của Starlette TestClient và React Compiler bỏ qua tối ưu TanStack Table. Không thay thư viện để tắt cảnh báo.
- Lượt `target9.log` từng gặp lỗi khi phục hồi dữ liệu đồng thời. Chạy lại tách tải, 108 ca mục tiêu đạt ở `target10.log`, sau đó bộ đầy đủ đạt với thời hạn giữ nguyên. `logs/contractFinal.log` ghi nhận sinh lại TypeScript không tạo khác biệt và Alembic không có thay đổi cần bổ sung.
- `logs/buildBalanced.log` và `logs/standardFinal.log` ghi nhận build production và `make e2e` 24/24, gồm 11 kiểm tra liên quan trợ lý và xử lý mất phản hồi, 3 đăng xuất, 6 tài khoản và 4 kiểm tra báo cáo. Kết quả đối chiếu 24 trang PDF, 9 sheet Excel, 22 trang in công ty và 19 trang Đà Nẵng tại `data/m6/final/regression/exports/`. Phân nhóm và nghiệp vụ M5 đã có kết quả cục bộ riêng trước lần sửa tra cứu. CI chạy lại trên nhánh PR. Kiểm trạng thái CI trên đúng SHA trước khi merge.
- `data/m6/recovery/20261216-205250/` giữ bản sao khi tiếp quản. 515 tệp đối chiếu trực tiếp theo manifest và bản gốc `RESUME.md` trong `evidence.tar.gz` đều khớp SHA-256. Nhật ký hiện tại được ghi nối tiếp. Không ghi lại vào các thư mục bằng chứng M1–M5.1.

## Cách tái hiện

Tất cả DB và tài khoản nghiệm thu đều là giả lập. Dùng PostgreSQL 16 trên loopback, API FastAPI, frontend Next.js production và Chromium Playwright. Dùng tên DB riêng để tránh ghi vào demo đang sử dụng. Thư mục bằng chứng cục bộ `data/m6/` được Git bỏ qua. Log dưới đây tính từ `data/m6/logs/`.

1. Chuẩn bị DB mới `thientien_m4`, cấu hình biến server như README và chạy `make demo-seed`, sau đó chạy `uv run --locked python tests/verify_demo_reports.py` trong backend. Đảm bảo đủ 71 ngày và 27 sản phẩm chờ. Trước khi tạo BLOCK, tạo bản sao PostgreSQL riêng `thientien_m6_eval` từ bộ chuẩn, đóng kết nối tới DB nguồn trước khi sao chép.
2. Chuyển DATABASE_URL của terminal đánh giá sang bản sao `thientien_m6_eval` trên 127.0.0.1, APP_MODE demo, đặt cùng mật khẩu demo lúc seed. Dùng một terminal mới để tránh trộn vai trò hai DB. Trong backend chạy các lệnh sau.

```sh
export M6_DISPOSABLE=1 PYTHONPATH=.:tests LLM_PROVIDER=mock
uv run --locked python -m ai_eval.runner
uv run --locked python -m ai_eval.measure
```

3. Runner kiểm tên DB và số bản phát hành trước khi tạo các tình huống. Dùng TestClient với phiên, CSRF và PostgreSQL. Các ca thay đổi trong giao dịch ngoài, rollback cuối lượt. Sequence PostgreSQL có thể tiến, tránh so theo ID cố định. Đường gọi OpenAI trong test dùng MockTransport. Bộ câu hỏi chỉ thuộc tests, không đưa vào runtime.
4. Kiểm tra hồi quy bằng `make lint test`, `make api-client`, `pnpm build` trong frontend và chuỗi lệnh tại [CI](../.github/workflows/ci.yml). Chạy lệnh tạo sai lệch kiểm tra BLOCK chỉ trên bản sao `thientien_m4`. Dùng `M4_DISPOSABLE=1 M6_CAPTURE=1 make e2e` trên đó, giữ cổng 3000 và 8000 trống. Chạy phân nhóm và nghiệp vụ trên hai DB mới `thientien_e2e`, `thientien_m5`. Giữ riêng bằng chứng đã có trước khi tái chạy.
5. Kiểm tra đầy đủ 125 ca khi nghiệm thu, trước phát hành và trước khi đổi provider, model, prompt, công cụ hoặc tri thức. CI mỗi PR chạy kiểm tra hợp đồng, unit, tích hợp, phân quyền, golden và trình duyệt. Lượt thủ công kiểm thử cả thay đổi dữ liệu và phiên bản.

## Bộ đánh giá

[Đề gốc](../backend/tests/ai_eval/questions.yaml) trùng SHA-256 với tệp bàn giao `5d1e724f1d90a210f52d05f584e7da0d81b3fc468a0b29e582cccc62537decef`. Có 146 lượt hỏi trong 125 tình huống. [Bộ chấm](../backend/tests/ai_eval/runner.py) kiểm kết quả cuối, tập công cụ, nguồn, ngày, dữ kiện kỳ vọng và các kiểm tra riêng theo ca. Với chỉ tiêu V1 có đối chiếu SQL độc lập. Các tình huống đổi dữ liệu dùng [fixture riêng](../backend/tests/ai_eval/fixtures.py). Không so nguyên câu văn. Chỉ số này đo độ đúng trên đề đã cung cấp, chưa đo chất lượng trên câu hỏi thực của doanh nghiệp.

| Nhóm | Phát triển | Để riêng | Lượt hỏi | Đúng ở eval6 |
|---|---:|---:|---:|---:|
| Tổng quan CEO | 8 | 2 | 12 | 10/10 |
| Bán hàng | 8 | 2 | 12 | 10/10 |
| Thu mua | 8 | 2 | 11 | 10/10 |
| Tồn kho | 12 | 3 | 20 | 15/15 |
| Hàng hóa | 10 | 2 | 16 | 12/12 |
| Kế hoạch | 10 | 2 | 13 | 12/12 |
| Chất lượng | 5 | 2 | 7 | 7/7 |
| Trạng thái | 6 | 1 | 7 | 7/7 |
| Gợi ý nhóm | 5 | 2 | 7 | 7/7 |
| Quyền | 12 | 3 | 17 | 15/15 |
| Ranh giới | 8 | 2 | 12 | 10/10 |
| Vận hành | 8 | 2 | 12 | 10/10 |
| **Tổng** | **100** | **25** | **146** | **125/125** |

Trong `eval6.log`, 84/84 câu cần trả lời đầy đủ đạt yêu cầu. Các kết quả còn lại gồm 19 từ chối, 6 hỏi lại, 5 trả một phần, 5 thiếu dữ liệu, 5 dự phòng và 1 hết hạn mức. Không tính những kết quả này thành 41 câu trả lời số liệu. Lần đánh giá đầy đủ đầu tiên `eval1.log` đạt 100/100 phát triển và 24/25 để riêng. TON-045 trả tổng thay vì nhánh dẫn đầu. Sau sửa cách hiểu so sánh nhất, không dùng kết quả chạy lại làm thước đo mù. Lượt `eval2.log` phát hiện hai câu về hàng chờ bị hỏi lại khi thiếu chữ phân loại. Đã mở rộng nhận diện đối tượng chờ và bổ sung ca diễn đạt khác. Lượt `eval3.log` bị ngắt, không dùng làm kết quả cuối.

### Lỗi tra cứu mã và giới hạn truy vấn

Lượt `eval4.log` từng qua cả đề. Lượt sau `eval5.log` gặp HTTP 500 ở HANG-046, 047, 048, 049. Cả bốn đã nhận diện đúng `search_products`, mã, Kiot, phạm vi CEO và ngày 10/12. Lỗi xuất hiện khi PostgreSQL hủy truy vấn theo giới hạn 7 giây và API chưa chuyển SQLSTATE 57014 sang lỗi có kiểm soát.

Trong `business/products.py` đường cũ chuẩn hóa và ghép cả danh mục bằng FULL JOIN với tồn, thêm dữ liệu phân loại, V1 và cảnh báo rồi lọc trên CTE đã vật chất hóa. CTE loại tới 25.000 dòng để trả một dòng. Hiện truy vấn truyền tham số mã và Kiot nếu có vào từng nguồn trước DISTINCT, GROUP BY và JOIN. Vẫn ghép cả hai phía, giữ mã chỉ có tồn và các Kiot trùng mã. Giữ điều kiện cuối, scope_filter, kiểm tra bản phát hành và che trường nhạy cảm. Danh sách tìm gần đúng không đi qua lọc mã chính xác. Không cần migration chỉ mục. Các chỉ mục hiện có theo run_id, kiot_code và khóa phân loại đã đủ cho mẫu này. So sánh mã có chuẩn hóa vẫn phải kiểm tra trong phần dữ liệu đã thu hẹp.

| Cùng bản phát hành trên DB thử, đơn vị ms | Lần gọi đầu | EXPLAIN ANALYZE | Khối chia sẻ trúng | Khối tạm ghi |
|---|---:|---:|---:|---:|
| Lọc ngoài sau ghép | 4.635,7 | 718,819 | 28.293 | 823 |
| Lọc mã trước | 428,9 | 49,331 | 24.059 | 0 |
| Lọc mã và Kiot trước | 173,1 | 9,032 | 1.797 | 0 |

Đối chiếu `logs/ab.log`, `logs/scoped.log`, `benchmarks/{ab,scoped}/*actual.json` và `sql_probe.py`. Kế hoạch cũ ước lượng 32.146 sản phẩm, thực 25.000. Sau lọc, số dòng sản phẩm ra khỏi Index Scan ước lượng 58, thực 1. Lần đầu mỗi đường đã có thể hưởng bộ đệm từ đường trước, không phải phép thử xóa cache. EXPLAIN có 0 khối đọc mới cho hai đầu so sánh. Đường cũ đo lại chậm nhưng không tái hiện được chính xác điều kiện tải vượt 7 giây. Không có mẫu chờ khóa và I/O của bốn lần cũ để quy lỗi hoàn toàn cho một loại tài nguyên.

Trên đường cuối, 10 lần lặp 15,2–97,9 ms, 12 mã khác nhau 17,2–71,4 ms, 12 lượt bốn luồng 23,1–755,9 ms. Lượt API có cả đăng nhập, kiểm quyền và chấm, lần lượt 245, 217, 234 và 322 ms. Giá vốn thiếu được trả là thiếu dữ liệu. Trong `timeout6.log`, giữ khóa thử trên bản sao để gây hủy câu SQL thật. Toàn lượt nhận 503 AI_TIMEOUT sau 12,461 giây, rollback, nhả khóa, truy vấn kế tiếp 200. Không tăng giới hạn SQL. Lỗi do khóa ở đây là tình huống kiểm tra chủ động.

### Hội thoại và nguồn độc lập

Năm hội thoại [thực hành](m6-nghiep-vu.md) gồm 35 lượt tính cả thử lại mã hàng với bán hàng. `logs/dlg1.log` và `logs/dlg2.log` ghi nhận sửa phạm vi khi xếp hạng, giữ chỉ tiêu dự kiến khi hỏi cả tháng, quay về mốc vừa xem, tách W001 khỏi mã hàng và giữ định danh sản phẩm vừa được phép xem sau khi từ chối giá vốn. Truy vấn lại vẫn kiểm quyền. Bổ sung ca ngoài đề trong `test_ai_language.py` và `test_ai_chat.py`.

Đối chiếu SQL chỉ đọc trên DB gốc tại `logs/baseline.log`. Có 4 chi nhánh, 5 Kiot, 25.000 sản phẩm, 91.210 dòng V1 mua, 277.444 dòng V1 bán và 319.490 dòng V1 tồn. Tồn trên 180 ngày 9.968.459.320 đ. Kế hoạch bán 40.618.212.579 đ, thu mua 20.902.216.246 đ. Đếm ngày có dòng nguồn ra 71, cách đếm này không chứng minh đã chụp tồn. Dùng cờ capture của các phần snapshot đã phát hành trong `logs/capture.log` mới có đúng 69 ngày.

## Kiểm tra số liệu và an toàn

| Nội dung | Kết quả quan sát | Bằng chứng cục bộ |
|---|---|---|
| Dữ liệu gốc | 71 ngày, 69 bản chụp tồn. Thiếu bản chụp ngày 13/11 và 03/12/2026. Tại 10/12 có 25.001 mã theo Kiot, 4.483 mã cảnh báo, 27 chờ. | seed.log, eval6.log nhóm HANG, CHATLUONG, TRANGTHAI |
| Bán và mua lũy kế 10/12/2026 | Hoàn thành 10.887.256.770 đ, đơn chờ 568.655.900 đ, dự kiến 11.455.912.670 đ. Thu mua 6.376.839.120 đ. So tiến độ còn thiếu 2.215.392.449 đ hoặc 1.646.736.549 đ nếu tính đơn chờ. | eval6.log, ảnh plan |
| Tồn 10/12/2026 | Toàn công ty 33.114.461.760 đ. Đà Nẵng 14.456.689.470 đ, Hà Nội 12.086.608.510 đ, Quy Nhơn 3.994.716.950 đ, HCM 2.576.446.830 đ. Giữ tồn âm −3.454.650 đ. | eval6.log nhóm TON, ảnh branches và compare |
| Kế hoạch Đà Nẵng 10/10/2026 | Giữ doanh thu 5.069.586.780 đ. Từ 10 tỷ lên 11 tỷ, tiến độ chuyển 157,16% sang 142,87% sau phát hành. Kế hoạch đã lưu nhưng chưa phát hành không thay tỷ lệ cũ. | KEHOACH-066 đến 069, eval6.log |
| W001, C073 và BLOCK | Trên bản sao, 27 → 26 → 1 → 0 chờ, giữ nguyên tổng tồn và C073 đạt. Bản lệch một đồng bị chặn. Lượt eval4 giữ #97 khi #98 bị chặn. Lượt eval6 giữ #142 khi #143 bị chặn. Bản chụp giao diện dùng DB khác, #71 hợp lệ và #72 bị chặn. | GATE và BLOCK trong eval6.log, block.log, ảnh missing |
| Phân quyền | 9 công cụ × 8 cấu hình quyền, gồm tài khoản kỹ thuật và quyền tùy chỉnh. Kiểm tra API, trạng thái phiên, ngữ cảnh và JSON bán hàng. | tests/permissions/test_ai.py, test_ai_chat.py, QUYEN, ảnh admin-sku và sales-sku |
| Hai yêu cầu đồng thời | Trùng mã có một kết quả HTTP 200 và một HTTP 409. Khi chỉ còn một lượt có một phản hồi và một thông báo hết hạn mức. Mỗi phép thử thêm đúng một trace. | concurrent.log và data/m6/race.py |
| Kiểm tra đường ra | SDK với HTTP giả kiểm schema, tên công cụ, call_id, đối số thừa, trả trùng, tráo tham chiếu, thiếu dữ liệu, 401, 429, 503 và timeout. Kiểm tra không đưa dữ kiện thô hay định danh vào payload. | tests/unit/test_ai_provider.py, VANHANH |

## Kiểm tra giao diện

Bản dựng cuối `f5sw0MB_ZTx9vl9c7CDD9` trên mã `f6d943d`. Thư mục `data/m6/screens/f5sw0MB_ZTx9vl9c7CDD9/` có 25 PNG. `manifest.jsonl` cùng `extra.jsonl` ghi vai trò, kích thước, loại dữ liệu và SHA-256. Đã xem và kiểm hash. Chuỗi kiểm thử trong [assistant.e2e.ts](../frontend/e2e/assistant.e2e.ts).

- `welcome.png`, `branches.png`, `compare.png`, `plan.png`, `missing.png` minh họa chào, nhiều lượt, so sánh, thiếu tiến độ và thiếu bản chụp.
- `admin-sku.png`, `sales-sku.png`, `qlcn.danang.png`, `thumua.hoang.png` minh họa cùng mã khác quyền và từ chối phạm vi ngoài phân công.
- `proof-tech.png` ghi nhận quản trị kỹ thuật bị chặn ngay ở cổng ứng dụng. `proof-custom.png` cho thấy tài khoản tùy chỉnh vẫn được đọc tồn kho sau khi bị từ chối thu mua. `supplement.log` giữ lần kiểm tra đầu với kỳ vọng sai về lớp chặn. `rolesTech.log` kiểm lại thông báo thực tế, không có menu trợ lý và không có ô nhập.
- `grid-<chiều rộng>.png` cho 320×568, 360×800, 375×812, 390×844, 430×932, 768×1024, 820×1080, 844×390, 1024×768, 1280×720, 1366×768, 1440×900, 1536×864 và 1920×1080. Đây là viewport giả lập. Bảng có vùng cuộn riêng và chuyển sang hàng có nhãn dưới 640 px. Sửa khoảng 1011–1024 px để tên menu không tràn thanh bên. Bản cuối cân lại dòng tiêu đề trên điện thoại để đơn vị đồng đi cùng số tiền. So với lượt chạy ngay trước khi chỉnh chữ, 20/23 ảnh chính giữ nguyên SHA-256. Đã xem trực tiếp cả ba ảnh thay đổi và hai ảnh bổ sung.
- Bài hồi quy ban đầu chọn menu theo vị trí và kỳ vọng thiếu mục mới. Đã dùng nhãn và kiểm số mục từng vai trò. Một lần đăng nhập lại khi đang chạy đồng thời bị hết thời gian chờ tên. Đã kiểm phản hồi đăng nhập thành công trước khi chờ tên hiển thị. Giữ nguyên timeout và kiểm yêu cầu thừa sau đăng xuất.

## Mốc đo API trước khi sửa truy vấn

`assistant_perf.log` dùng 6 câu × 5 vòng tuần tự mỗi chế độ qua FastAPI TestClient và PostgreSQL trên cùng bản sao. Tính từ lúc gửi POST đến khi nhận phản hồi, không tính đăng nhập, không dùng lại kết quả truy vấn. P50/P90/P95 lấy thứ hạng làm tròn lên, giữ mọi mẫu.

| Chế độ | Mẫu | P50 ms | P90 ms | P95 ms | Max ms | Lỗi | Lượt gọi provider ngoài qua mạng |
|---|---:|---:|---:|---:|---:|---:|---:|
| Cơ bản | 30 | 300 | 733 | 794 | 5.114 | 0 | 0 |
| SDK với HTTP giả | 30 | 303 | 665 | 912 | 1.534 | 0 | 0 |

Mẫu chậm nhất là lần đầu tìm ghế còn tồn, các lần tiếp theo 706, 784, 733 và 794 ms. Không đủ dữ liệu để quy riêng cho cache PostgreSQL. HTTP giả mô phỏng 60 lời gọi, 1.800 token vào và 600 ra. Đây là số giả định của fixture. Không có chi phí thực. Chưa kiểm tra model thật, độ trễ Internet, hóa đơn hay chính sách lưu giữ của tài khoản doanh nghiệp.

## Mốc đo trình duyệt đầu M6

Đo trên máy phát triển WSL, PostgreSQL 16 trong Docker, API và Next.js production cục bộ. Các bài đo thực hiện tuần tự. Giữ mọi mẫu, kể cả lượt đầu. Không có tải OpenAI thật. Giá trị dưới đây là thời gian thấy dữ liệu ở trình duyệt, trừ hai hàng API và hai hàng tải tệp.

| Thao tác | Số lượt | P50 ms | P90 ms | P95 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| Mở Dashboard | 30 | 587 | 1.157 | 1.597 | 2.526 |
| Đổi ngày | 30 | 592 | 1.171 | 1.255 | 1.524 |
| API mở | 30 | 162 | 323 | 477 | 581 |
| API đổi ngày | 30 | 296 | 608 | 622 | 784 |
| Đà Nẵng | 30 | 213 | 557 | 573 | 619 |
| Hà Nội | 30 | 211 | 388 | 528 | 648 |
| Quy Nhơn | 30 | 163 | 384 | 453 | 459 |
| Hồ Chí Minh | 30 | 180 | 445 | 520 | 554 |
| Về toàn công ty | 30 | 343 | 915 | 992 | 1.130 |
| PDF | 10 | 755 | 1.911 | 2.247 | 2.247 |
| Excel | 10 | 694 | 1.505 | 1.510 | 1.510 |
| Hàng hóa | 30 | 859 | 1.394 | 1.425 | 1.442 |
| Lọc chi nhánh | 30 | 399 | 716 | 1.000 | 1.113 |
| Tìm kiếm | 30 | 433 | 616 | 750 | 988 |
| Còn tồn | 30 | 433 | 628 | 685 | 818 |
| Chi tiết hàng | 30 | 399 | 951 | 1.166 | 1.515 |
| Chất lượng dữ liệu | 30 | 856 | 875 | 1.024 | 1.398 |
| Mở kế hoạch | 30 | 272 | 447 | 636 | 1.088 |
| Lịch sử | 30 | 166 | 267 | 300 | 366 |

Nguồn trong `data/m6/regression-m5/` gồm `regression/benchmarks/{metrics,exports,raw,diagnostics}.json` và `benchmarks/final-read.json`. Mỗi lần lọc, tìm kiếm và lọc còn tồn có một request, cả 30 vòng không có lỗi hoặc hủy. Lượt trước bị ngắt sau 22 vòng, còn trong `benchmarks/initial-read.json` với P90 lọc 783 ms. Tách lượt dở để không gộp hai điều kiện. P90 Dashboard dưới 3 giây và lọc Hàng hóa dưới 2 giây. Các ngưỡng này không đại diện cho thời gian tính lại 25.000 sản phẩm.

So với M5.1, P90 mở và đổi ngày tăng từ 705/627 lên 1.157/1.171 ms. Khi đổi ngày, P90 API tăng từ 321 lên 608 ms, từ lúc nhận đến hiển thị tăng từ 282 lên 521 ms. Các phân vị không cộng trực tiếp. Lọc chi nhánh tăng từ 450 lên 716 ms. Đây là hai lượt đo khác phiên, chưa đủ để quy mức tăng cho riêng một thay đổi. Trang báo cáo chỉ nhận thêm liên kết và đọc tham số khi mở. Trợ lý không gửi câu hỏi nền. Giữ theo dõi ở M8 trên cùng phần cứng và tải ổn định.

## Kết quả của các lượt hồi quy ban đầu

| Nội dung | Kết quả | Bằng chứng và giới hạn |
|---|---|---|
| PostgreSQL và migration | Đạt | DB cô lập nâng 0006 → 0007, hạ rồi nâng lại. Alembic check sạch. `contract.log` xác nhận OpenAPI sinh cùng TypeScript, hai Compose hợp lệ và Gitleaks lịch sử sạch tại thời điểm kiểm tra. |
| M1–M5.1 và kiểm thử M6 | Đạt | `full3.log` cho make lint test gồm Ruff, format, mypy, ESLint, Prettier, TypeScript, 593 pytest gồm golden và 41 Vitest. Còn cảnh báo Starlette TestClient dùng httpx và React Compiler bỏ qua tối ưu useReactTable để tránh dữ liệu cũ. |
| Playwright chuẩn | Đạt | `standard4.log` có 23/23, gồm 10 ca trợ lý, 3 ca đăng xuất, 6 tài khoản và 4 ca báo cáo. Sau kiểm tra sản phẩm có 24 trang PDF, 9 sheet Excel, 22 trang in và 19 trang in Đà Nẵng được đối chiếu. Dùng công cụ của repo và Chromium, chưa mở Excel native hoặc in vật lý. |
| Phân nhóm đủ và BLOCK | Đạt | Chuẩn bị ở `group.log`, sau khi tiến trình bị ngắt đã kiểm DB trước khi tiếp tục. `group2.log` có 2/2 và kiểm đủ 45 dòng công ty, 11 dòng Đà Nẵng. |
| Kế hoạch, giao dịch và phân loại | Đạt trên bản sao mới, có rủi ro thời gian | `business3.log` có 10/10 trước và 7/7 sau BLOCK. verify_business kiểm lịch sử, V1, tệp và bảng nhóm. Bản hợp lệ #7 giữ nguyên sau #8. Lần trước `business2.log` có một lần vượt 30 giây khi phát hành kế hoạch. Ghi nhận hai request dài 53,76 và 34,14 giây. DB có phát hành thành công. Giữ bản thử thứ nhất riêng, không phát lệnh trùng. Trên bản sao sạch có phản hồi 28,82 giây. Chưa tách riêng hết thời gian CPU, I/O và chờ khóa của lần chậm. Không nới giới hạn. |
| Hiệu năng đọc | Đạt | Hai ca riêng ở `perf.log` và `products.log`, xem bảng đo. |
| Kết nối trả phí, độ chính xác ngoài đề, dữ liệu thật | Chưa kiểm chứng | Cần tài khoản được duyệt và phép đo trên môi trường phù hợp. Chưa thử trên điện thoại vật lý hoặc VPS. |

M6 không cập nhật trực tiếp hàng hóa, kế hoạch, phân loại hay bản phát hành. Trước khi vận hành thật cần người dùng doanh nghiệp đánh giá cách hiểu câu, xác nhận các mặc định §25, kiểm tra quyền theo danh tính thực và có chính sách truyền, lưu và xóa thông tin. Theo dõi truy vấn đầu tiên sau khởi động, thời gian tính lại của M5 và tải đồng thời. Mỗi thay đổi có thể quay lui về chế độ cơ bản theo hướng dẫn vận hành.

## Kế hoạch và mất phản hồi khi phát hành

Phân biệt hai thao tác. Lưu kế hoạch dùng mã yêu cầu và biên nhận theo người thao tác trong `business/changes.py` và `business/plans.py`. Khi mất phản hồi, tra biên nhận trước khi thử lại với cùng mã. Chạy lại báo cáo dùng khóa giao dịch và đối chiếu `run_id` với bản đang có hiệu lực trong `reports/jobs.py`. Nếu phiên bản đã thay đổi, máy chủ từ chối với 409. Hai thao tác không dùng chung biên nhận.

Trên bản sao đầu của M5, lịch sử cho thấy một lần điều chỉnh với một mã yêu cầu và bản #4 đã phát hành thay #2. Không phát lại thao tác đã ghi. Trên bản thử mới, ba thay đổi có ba mã riêng, ngày 10/10 có chuỗi #1 → #3 → #4. Khi mất phản hồi hoặc xung đột, Dashboard đọc lại ngày và chi nhánh đang xem, nhắc kiểm tra phiên bản trước khi quyết định chạy lại. Việc đọc lại có thể xảy ra khi giao dịch còn đang chạy. Không tự gửi thêm lệnh ghi hoặc coi mất kết nối là thành công. Kiểm thử trong `assistant.e2e.ts` theo dõi số lần POST và lần tải lại.

Đo riêng hai lần tính lại trên bản sao trong `eval6.log`, phần `profile_ms`, bằng `data/m6/profile_eval.py`. Đơn vị ms, thời gian công đoạn có thể nằm trong tổng của công đoạn khác.

| Công đoạn | Kế hoạch 10 tỷ | Kế hoạch 11 tỷ |
|---|---:|---:|
| Khôi phục dữ liệu nguồn | 1.366,69 | 1.072,95 |
| SOURCE_GATE | 10,00 | 23,92 |
| Ghi nguồn | 3.145,04 | 2.130,30 |
| Chuẩn bị danh mục | 5.788,15 | 10.297,16 |
| Chiếu dữ liệu sang V1 | 2.308,29 | 2.401,29 |
| Ghi V1 | 288,68 | 293,30 |
| CHECK GATE | 635,55 | 424,26 |
| Chuẩn bị và ghi snapshot | 67,29 | 79,83 |
| Tổng bước phát hành, gồm đối soát và ghi dữ liệu công bố | 2.269,54 | 561,89 |
| Tổng lần tính lại | 15.401,90 | 16.953,54 |

Các lệnh khóa có tổng thời gian quan sát 3,26 và 6,33 ms tính cả trao đổi với máy chủ. Đây là số đo tại fixture trong giao dịch hoàn tác, chưa tính trao đổi trình duyệt hoặc chi phí commit thật. Chi phí lớn nằm ở chuẩn bị danh mục và tạo V1. Hai mẫu không đủ kết luận nguyên nhân lần 28,82 giây. Chưa thay luồng tính lại để tránh sai phiên bản, bỏ cổng kiểm tra hoặc thay đổi số liệu. M8 cần đo phân phối độ trễ, thời gian khóa, CPU, I/O khi có tải đồng thời và đối chiếu với thời hạn tại trình duyệt, proxy và API. Trong M6, trợ lý chỉ đọc bản hợp lệ.

## Số đo cuối trên mã f6d943d

Bản dựng `f5sw0MB_ZTx9vl9c7CDD9` chạy tuần tự trên WSL2, RAM thấy trong máy ảo 5.869 MiB, PostgreSQL 16 Docker trên loopback. Dashboard dùng tài khoản CEO, Hàng hóa dùng admin. Đo thao tác thật trên Chromium đến khi nhận phản hồi và hiện đúng dữ liệu. Không chạy seed, phục hồi DB hoặc pytest trong lượt đo này. Giữ nguyên bộ đệm thông thường, không chủ động xóa cache. Không gộp số liệu giữa các phiên.

| Thao tác | Mẫu | P50 ms | P90 ms | P95 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| Mở Dashboard | 30 | 591 | 726 | 906 | 908 |
| Đổi ngày | 30 | 574 | 630 | 689 | 1.998 |
| API mở | 30 | 162 | 258 | 300 | 335 |
| API đổi ngày | 30 | 284 | 340 | 352 | 389 |
| Đà Nẵng | 30 | 259 | 319 | 468 | 482 |
| Hà Nội | 30 | 210 | 289 | 298 | 303 |
| Quy Nhơn | 30 | 194 | 231 | 275 | 280 |
| Hồ Chí Minh | 30 | 179 | 245 | 264 | 401 |
| Về toàn công ty | 30 | 316 | 363 | 428 | 481 |
| PDF | 10 | 835 | 1.478 | 1.505 | 1.505 |
| Excel | 10 | 715 | 1.484 | 1.547 | 1.547 |
| Hàng hóa | 30 | 876 | 1.529 | 1.566 | 2.185 |
| Lọc chi nhánh | 30 | 433 | 1.266 | 1.383 | 1.433 |
| Tìm kiếm | 30 | 483 | 1.198 | 1.332 | 1.349 |
| Còn tồn | 30 | 483 | 1.233 | 1.384 | 1.484 |
| Chi tiết hàng | 30 | 300 | 635 | 1.150 | 1.183 |
| Chất lượng | 30 | 872 | 1.542 | 1.563 | 1.610 |
| Kế hoạch | 30 | 301 | 491 | 543 | 690 |
| Lịch sử | 30 | 167 | 320 | 382 | 382 |

Xem `benchmarks/final/reports/{metrics,raw,exports,diagnostics}.json`, `benchmarks/final/products/final-read.json`, `logs/perfFinal.log` và `logs/productsFinal.log`. Dashboard có 210 lượt yêu cầu báo cáo cho 30 vòng × 7 thao tác, không có lỗi. Hàng hóa có 90 request khi mở, 30 khi lọc, 30 khi tìm kiếm và 30 khi chọn còn tồn, không có lỗi hoặc hủy. Runner chung bị ngắt SIGTERM sau khi đo Dashboard và hoàn thành 18 vòng Hàng hóa. Giữ riêng mẫu dở tại `recovery/perf-final-interrupted-18/`, P90 lọc 684 ms, không tính vào lượt 30 vòng hoàn chỉnh.

| P90 ms | M5.1 | Đầu M6 | Cuối M6 | Tiêu chí cuối |
|---|---:|---:|---:|---|
| Mở Dashboard | 705 | 1.157 | 726 | ≤ 3.000 |
| Đổi ngày | 627 | 1.171 | 630 | ≤ 3.000 |
| Mở Hàng hóa | 877 | 1.394 | 1.529 | ≤ 2.000 |
| Tìm kiếm | 550 | 616 | 1.198 | ≤ 2.000 |
| Lọc chi nhánh | 450 | 716 | 1.266 | ≤ 2.000 |
| Lọc còn tồn | 486 | 628 | 1.233 | ≤ 2.000 |

### Tách chi phí màn hình và máy chủ

- Với 30 lần đổi ngày, P90 API còn 340 ms và phần sau phản hồi còn 275 ms. Phần sau phản hồi có mẫu 1.469 ms. Qua 30 vòng, DOM ở vòng đầu và cuối đều có 7.958 phần tử. Heap JS sử dụng tại hai thời điểm khoảng 13,1 và 40,7 MB. Không kết luận về rò rỉ khi chưa kiểm soát thu gom bộ nhớ.
- Kiểm tra riêng `logs/bundleProbe.log` khi vào thẳng Dashboard và đổi ngày thấy một yêu cầu phiên và hai yêu cầu báo cáo. Không có yêu cầu API trợ lý. Tài nguyên JS được quan sát trên Dashboard gồm 8 tệp với 536.376 byte sau giải mã. Một tệp 11.439 byte ở màn hình trợ lý không được tải khi xem Dashboard. Số liệu này không đo chênh lệch bundle so với M5.1.
- Trên `thientien_m6_eval`, đo riêng ba cặp hỏi API bằng TestClient trong giao dịch hoàn tác, không trộn với số đo trình duyệt. Mỗi lần mở hoặc đổi ngày có 10 truy vấn đọc, không truy vấn bảng chat. Phản hồi 10/12 và 30/11 tương ứng 121.651 và 190.897 byte. Lượt thứ ba mất 179 và 416 ms, trong đó thời gian thực thi lệnh SQL quan sát được 48 và 112 ms. Phần còn lại gồm nhận dữ liệu, giải mã, tổng hợp, tuần tự hóa và chi phí TestClient. EXPLAIN ANALYZE trên nhánh đọc `report_snapshot_part` có quét tuần tự trả 40 và 140 dòng trong 8,565 và 41,087 ms, truy vấn dùng chỉ mục tiếp theo dưới 0,1 ms. Pool mặc định 5 kết nối thường trực tối đa, phiên đo giữ 1 kết nối. Xem `logs/reportProbe.log`, `report_probe.py` và `bundle.spec.cjs`.
- 19 vòng đầu của Hàng hóa có trung vị lọc 404 ms. 11 vòng sau là 947 ms. Cùng hai đoạn, trung vị mở Dashboard trong hành trình admin tăng từ 433 lên 1.088 ms, mở cài đặt từ 267 lên 1.033 ms. Không loại các mẫu này. Nhiều trang cùng chậm, chưa tách được nguyên nhân duy nhất. Đường lọc danh sách không đi qua nhánh mới dành cho một mã chính xác. Khi khôi phục hai bản sao trước đó từng quan sát I/O wait 36%, kiểm tra sau đo còn 1% trong một giây. Không dùng hai điểm đo này để kết luận tải trong từng request. Cần đo lại ở M8 với tài nguyên ổn định và số người sử dụng thực tế.

### Độ trễ qua API trợ lý

`logs/toolsFinal.log` đo trên PostgreSQL và TestClient, không tính đăng nhập. Đầu tiên gọi mỗi công cụ 10 lần với admin trong hội thoại mới, lần lượt xoay vòng bằng `measure_tools.py`. Sau đó dùng bộ đo hỗn hợp 6 câu × 5 vòng của `tests/ai_eval/measure.py`. P95 của 10 mẫu trùng giá trị lớn nhất theo cách lấy thứ hạng làm tròn lên.

| Công cụ hoặc chế độ | Mẫu | P50 ms | P90 ms | P95 ms | Max ms |
|---|---:|---:|---:|---:|---:|
| get_ceo_summary | 10 | 357 | 859 | 1.421 | 1.421 |
| get_sales | 10 | 235 | 256 | 867 | 867 |
| get_purchases | 10 | 214 | 231 | 636 | 636 |
| get_inventory | 10 | 250 | 265 | 972 | 972 |
| search_products, mã và Kiot | 10 | 159 | 235 | 665 | 665 |
| get_plan_progress | 10 | 384 | 647 | 697 | 697 |
| get_data_quality | 10 | 595 | 706 | 1.506 | 1.506 |
| get_data_status | 10 | 205 | 341 | 394 | 394 |
| suggest_product_group | 10 | 204 | 423 | 454 | 454 |
| Hỗn hợp cơ bản | 30 | 332 | 642 | 718 | 848 |
| Hỗn hợp SDK và HTTP giả | 30 | 388 | 830 | 1.196 | 1.517 |

Không lỗi trong 150 lượt đo. Không có cache câu trả lời nghiệp vụ. Kiểm trực tiếp trace 90 lượt riêng cho thấy 0 lần dùng lại dữ liệu. Hỗn hợp cơ bản không dùng token. Hỗn hợp giả có 60 cuộc gọi nội bộ được mô phỏng, 1.800 token vào và 600 ra theo fixture. Không có lời gọi ra ngoài hoặc chi phí API thật. Thời hạn riêng tại trình duyệt 30 giây, ngân sách xử lý trong API 29 giây, giới hạn từng truy vấn 7 giây. Các phép đo này không chứng minh trần thời gian trong mọi sự cố hạ tầng.

## Ma trận nghiệm thu bản cuối

Nguồn P là các mục của PROMPT-M6, A là AGENTS.md, T là yêu cầu tiếp quản M6. Đường dẫn `ai/` tính từ `backend/app/modules/quan_tri/`, các tệp giao diện theo tên trang trong `frontend/src/app/(app)/quan-tri/`. Log và ảnh cục bộ ở `data/m6/`. PASS áp dụng trong phạm vi bộ demo, quyền và tình huống nêu trong từng dòng.

| Mã | Yêu cầu | Nguồn | Giải pháp | Tệp triển khai | Kịch bản | Kết quả thực tế | Bằng chứng | Trạng thái | Giới hạn còn lại |
|---|---|---|---|---|---|---|---|---|---|
| L1 | Đổi mô hình | P2,5 | LLMProvider, cấu hình backend và chế độ cơ bản | ai/providers/client.py, core/config.py | Không khóa, lỗi xác thực, quota, 429, lỗi máy chủ, mất kết nối | Hai đường thực thi cùng công cụ, lỗi mô hình có thể về cơ bản | test_ai_provider.py, VANHANH | PASS | Biên HTTP giả |
| L2 | Chỉ dẫn có phiên bản | P2,3 | Máy chủ gắn chỉ dẫn từng lần gọi | ai/providers/client.py | Kiểm payload, tham số lạ | tt-assistant-1, tối đa 2 lượt | ai_eval/fake.py, test_ai_provider.py | PASS | Mỗi thay đổi phải đánh giá lại |
| L3 | Giải thích có nguồn | P2,3 | Mục tra cứu có phiên bản và quyền | ai/knowledge.py | Định nghĩa, W001, ngoài căn cứ | M6.2, hỏi lại nếu thiếu căn cứ | test_ai_language.py, dlg2.log | PASS | Giới hạn tri thức nghiệp vụ đã duyệt |
| L4 | Chín công cụ | P4, A12 | Kiểu dữ liệu đóng, truy vấn trong quyền | ai/contracts.py, tools.py, answer.py | Các nhóm trong bảng 125 ca | Đủ 9 công cụ, có ngày, phạm vi và nguồn | eval6.log, toolsFinal.log | PASS | Chỉ đọc và gợi ý |
| L5 | Phạm vi và dữ liệu nhạy cảm | P6, A3,13 | Kiểm phiên và quyền trước truy vấn, trước khi trả | ai/policy.py, router.py | 9 × 8 cấu hình, quản lý hỏi ngoài chi nhánh, bán hàng hỏi giá vốn | Từ chối đúng phạm vi, che cả trường liên quan trong JSON | tests/permissions/test_ai.py, proof-tech, proof-custom, sales-sku | PASS | Cần gán đúng danh tính SELF khi dùng thật |
| L6 | Chặn ghi và số giả | P3,6 | Không thực thi lệnh từ dữ liệu, đối chiếu tham chiếu, tính tại server | ai/language.py, providers/client.py, answer.py | Lệnh trong tên hàng, tráo nhánh, duyệt tất cả | Từ chối hoặc bỏ kết quả sai, 0 thay đổi nghiệp vụ từ chat | QUYEN, RANHGIOI, dlg2.log, test_ai_provider.py | PASS | Không kết luận cho mọi cách diễn đạt |
| L7 | Định tuyến, cache, chi phí | P5,6 | Chỉ cache từ điển, hạn mức và dự phòng token theo ngày | ai/knowledge.py, router.py, providers/client.py | Cùng câu đổi quyền, phiên bản và kế hoạch, hai lượt cùng tranh hạn mức | Không dùng lại câu trả lời, không phát sinh chi phí thật | concurrent.log, eval6.log, toolsFinal.log | PASS | Đơn giá do doanh nghiệp cấu hình |
| L8 | Truy vết, phản hồi và đánh giá | P8,9 | Lưu trạng thái có hạn, trace và lý do định sẵn | ai/storage.py, router.py, 0007_assistant.py, ai_eval/runner.py | Phản hồi theo chủ sở hữu, trùng mã, 146 lượt | 100/100 phát triển và 25/25 để riêng sau sửa | eval6.log, test_ai_chat.py, concurrent.log | PASS | Không đo mù lại bằng đề đã biết |
| Q1 | Tra cứu đúng mã | T3 | Lọc mã, Kiot trước khi ghép danh mục và tồn | business/products.py | Mã trùng, mã chỉ có tồn, HANG-046…049 | 4/4, không tăng thời hạn 7 giây | scoped.log, eval6.log | PASS | Mẫu đo trên 25.000 sản phẩm |
| Q2 | Quá hạn có kiểm soát | T3 | Hoàn tác SQLSTATE 57014 | ai/router.py | Khóa chủ động, thả khóa rồi gọi lại | 503 AI_TIMEOUT → 200 | timeout6.log | PASS | Chưa biết tải chính xác bốn lỗi cũ |
| Q3 | Hội thoại | P3,7, T5 | Giữ bộ lọc đã kiểm quyền và ngày trước | ai/language.py, contracts.py, router.py | 5 hội thoại, lặp lại với bán hàng | 35 lượt, có hỏi lại và từ chối | dlg2.log, test_ai_chat.py | PASS | Phiên chat hữu hạn |
| Q4 | Giao diện | P7, T10 | Bảng thích ứng, hủy, thử lại, nguồn, ngắt khi mất quyền | tro-ly-ai/page.tsx, session.tsx | 14 kích thước, 6 tài khoản demo và 2 fixture | 25 ảnh, kiểm hash và xem trực tiếp | standardFinal.log, rolesTech.log, supplement.log | PASS | Chromium giả lập |
| Q5 | Đúng dữ liệu và BLOCK | P9, T12 | Phân biệt thiếu chụp, W001 và phiên bản hợp lệ | ai/tools.py, ai_eval/fixtures.py | 71 ngày, 69 chụp, lệch 1 đ, hàng chờ 27 → 0 trên bản sao | Không thay tổng tồn, #143 bị chặn | baseline.log, capture.log, eval6.log | PASS | ID riêng từng DB |
| Q6 | Mất phản hồi khi phát hành | T9 | Tải lại báo cáo, giữ kiểm tra phiên bản và biên nhận lưu | bao-cao-ceo/page.tsx, assistant.e2e.ts | Ngắt kết nối, thay kế hoạch 10 → 11 tỷ | Không tự gửi lại POST, tỷ lệ thay sau phát hành | standardFinal.log, business3.log, eval6.log | PASS | Từng có lần vượt 30 giây, đo tải tại M8 |
| Q7 | Độ trễ đọc | P9, T8 | Đo tuần tự trên production build | measure.e2e.ts, business-performance.e2e.ts | 30 lượt mỗi thao tác chính | Xem bảng P50–Max | benchmarks/final, perfFinal.log | PASS | Không đại diện VPS |
| Q8 | Bản cũ và tệp xuất | P9, T11 | Hồi quy quyền, BLOCK, PDF, Excel, in | verify_exports.py, verify_business.py, group_demo_report.py | Chuẩn, phân nhóm và luồng ghi | 24/24, 2/2, 10/10 và 7/7 | standardFinal.log, group2.log, business3.log | PASS | Hai luồng sau kế thừa ở local, đối chiếu thêm CI |
| Q9 | Tiếp quản và tái hiện | P1,9, T1,13 | Lưu patch, bằng chứng gốc và hướng dẫn | README, m6-tro-ly.md, m6-nghiep-vu.md | So SHA đề, nhật ký từng bước | 125 câu không đổi, 34 ví dụ | recovery/20261216-205250, RESUME.md | PASS | Không đưa bản sao và log lên Git |
| Q10 | Kiểm tra kỹ thuật | P9, T11 | Kiểm kiểu, build, lược đồ và hợp đồng | Makefile, .github/workflows/ci.yml, schema.ts | make lint test, make api-client, Alembic, Compose, Gitleaks | 603 pytest và 41 Vitest, không lệch kiểu hoặc schema | fullFinal.log, contract.log, contractFinal.log, buildBalanced.log | PASS | Hai cảnh báo đã ghi nhận, xem CI riêng theo SHA |
| X1 | Lỗi cũ | T2,3 | Giữ log thất bại trước khi sửa | business/products.py phiên bản đầu | 4 câu tra mã ở eval5 | HTTP 500 ở bản cũ, đã kiểm lại Q1 | eval5.log | FAIL | Chỉ là kết quả lịch sử |
| X2 | API trả phí và thiết bị thật | P5, T7,10 | Quy trình kiểm tra có cấp phép riêng | m6-tro-ly.md | Model, hóa đơn, thiết bị, Excel native | Không thực hiện | Hướng dẫn kết nối | Chưa kiểm chứng | Không làm bằng chứng sẵn sàng vận hành thật |
| X3 | Mặc định nghiệp vụ | A25 | Giữ cấu hình và cảnh báo hiện hành | rules/, ai/tools.py | HCM, tiền tố M, năm nhập, tồn âm, nội bộ | Giữ cách tính và nguồn hiện tại | ADR-018, golden | Chờ xác nhận nghiệp vụ chính thức | Cần doanh nghiệp duyệt khi dùng nguồn thật |
| X4 | Kho tài liệu, triển khai | P1, T15 | Dừng ở tính năng quản trị | Không thay đổi | M7, M8, kết nối nguồn thật | Chưa thực hiện | Tiến độ Giai đoạn A | Ngoài phạm vi M6 | Chờ nghiệm thu riêng |

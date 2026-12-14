# Nhật ký bộ quy tắc Quản trị

## M3 · Tích hợp cấu hình 1 · 14/12/2026

Giữ nguyên đặc tả M2, 329 golden và quyết định R22 trong ADR-018. E026 và E027 đi qua cả ba bảng V1. Xem [đối chiếu theo mã](rule-coverage.md#kiểm-tra-m3-trên-postgresql).

- R28, R33 và C013. Lượt kiểm thử đầu của `test_sales_without_sku_keep_distinct_source_rows` trả BLOCKED cho hai dòng bán HN trống mã. Cổng nguồn đã coi ô mã trống là lỗi chung, trước cả khi tra giá. Nay giữ hai tham chiếu độc lập, bảo toàn tiền, chạy M2 riêng cho từng dòng, báo PRICE_NOT_FOUND và để trống vốn. Chạy lại PASS với hai kết quả cũ và mới khác nhau. Với mã có giá trị, khóa dùng chung vẫn là Kiot và mã chuẩn hóa.
- C001 giữ cả giao dịch nội bộ. Đối tác được nhận dạng theo Kiot, loại, mã và xác nhận. ⚠️ TODO(verify) §25.6 mặc định không cộng nhập nội bộ. E020 đối chiếu đa biến cả trước và sau ghi PostgreSQL. C019 chặn toàn ngày. C073, W001 chỉ chặn phần phụ thuộc nhóm.

## M2 · Cấu hình 1 · 13/12/2026

### Đối chiếu lại sheet “Lỗi” trên PR #4

Chủ dự án cung cấp danh mục E001–E025 sau khi đối chiếu Rule Book. [Bảng truy vết](rule-coverage.md) ghi rõ kiểm tra M2 và phần còn chờ. Không truy cập tệp Excel của khách hàng. So với `3bf95e9`, giữ 289 ca với dữ kiện và kỳ vọng ban đầu, thêm 21 ca vào [YAML](../backend/tests/golden/rule_cases.yaml).

| Mã | ID giữ tình huống cũ | Kiểm chứng đúng mã gốc |
|---|---|---|
| E006 | model-vs-name | Bỏ file tạm trước khi đọc, ghi sự kiện |
| E007 | dn-new-pk, thuộc E014 | Đơn 02b ở cả hai Kiot DN và tổng chi nhánh |
| E008 | buyer-code-name-mismatch | Thuần theo từng NCC, giữ cả người chưa xác định |
| E011 | hn-sp-name-date | File thường đọc lỗi chặn cả lô, nêu tên file |
| E016 | qn-ghele-generic | Chuyển TU080623 từ E020 sang E016, thêm E016-subtotals kiểm Tùng và Trung |
| E018 | stock-year-labels | Mua cũ nhiều chi nhánh, đủ nhóm phát sinh và dòng cuối |
| E019 | sale-return-pending | Tồn cũ gồm năm chưa rõ, ngừng KD, nhãn đặc biệt và số âm |
| E020 | E016 | Bốn tập đối chiếu đa biến với sai lệch bù trừ |
| E023 | dynamic-sellers | Đồ gia dụng vẫn có khóa khi tổng nhóm bằng 0 |
| E025 | large-dn-purchase | Tổng bán công ty theo chi nhánh, trạng thái, trả hàng và nội bộ |

### Đính chính E026 theo Quy tắc 22 trước khi merge

- Căn cứ mới do chủ dự án trích từ **Bộ quy tắc cho công cụ báo cáo (2).xlsx**, sheet “Tách tên thu mua và năm trên mã”, dòng 24. Quy tắc 22 ưu tiên mã rõ ràng ở đầu tên khi người **hoặc năm** khác nhau. [ADR-018](adr/ADR-018.md) trước đây chỉ xét sự khác biệt về người và áp dụng thứ tự dự phòng cho E026.
- **E026 nội bộ** dùng một dòng mua giả lập DN_CU, mã H190625, tên H200626 Ghế. Kỳ vọng cũ tại `774a2d5` là Hoàng, 19/06/2025, năm 2025. Kỳ vọng đúng là Hoàng, 20/06/2026, năm 2026. Cả hai giữ YEAR_CODE_NAME_MISMATCH và không BLOCK.
- Chỉ sửa kỳ vọng và tham chiếu E026 trước khi sửa logic. `uv run --locked --offline pytest -q 'tests/golden/test_rules.py::test_golden[E026]' --tb=short` tại `backend` báo **FAIL**, `assert '2025' == '2026'`. PostgreSQL lưu 19/06/2025 trong thử nghiệm trước sửa. Sau sửa, E026 **PASS** đúng ngày và năm mới. Xem [kết quả kiểm tra](progress/giai-doan-a.md).
- **E027 nội bộ** giữ nguyên kỳ vọng. Mã H310224 không có ngày hợp lệ, tên H190625 Ghế cho ngày 19/06/2025 với INVALID_CODE_DATE. R24 và R25 vẫn dự phòng khi thiếu ngày hợp lệ. C019 vẫn chặn năm tương lai tách từ mã.
- So sánh đủ 310 ID cũ, 309 ca giữ nguyên toàn bộ nội dung. Thêm 19 ca, tổng 329. Phân bổ theo người và năm ở V1, báo cáo, lọc ngày và tuổi tồn sẽ dùng kết quả đã sửa. Không thay tổng tiền nguồn hay báo cáo đã phát hành.
- ⚠️ TODO(verify) §25.11. Khi chỉ lệch ngày trong cùng năm, cùng người, giữ ngày trong mã và cảnh báo, có cấu hình chọn tên. Cần xác nhận thêm năm đứng riêng và ngày sai ở đầu tên.

### Bổ sung logic và kiểm thử

- Cột tiền thuần theo NCC, tồn cuối kỳ khác 0, trạng thái bán, điều chuyển nội bộ, tổng động và so sánh từng khóa được kiểm trên tập nhỏ. Thử truyền thiếu cột tiền cho 02a, 02b và tồn cho thấy giá trị mặc định 0 của dòng phân loại có thể che thiếu dữ liệu. Hàm đối chiếu C001 nay từ chối trường bị thiếu, vẫn nhận số 0 khai báo rõ.
- C021 chỉ nhận metadata và kết quả đọc giả lập. Kiểm thử bổ sung cho giá, ảnh, giới hạn năm, ngừng kinh doanh, chuẩn hóa, số nguyên đồng và Decimal. Chưa có phát hành dữ liệu.

### Kết quả rà soát trước phát hành

- Hai kiểm thử phát hiện “Vật tư” bị nhận thành “tủ” sau bỏ dấu. Đã tách cụm chung trước khi xét nhóm. Bổ sung kiểm tra chức năng chính của kệ tivi, bàn máy tính, bếp từ có LED và phụ kiện.
- Các ca chồng chéo kiểm tra C019 trước dự phòng R43, ngoại lệ phụ kiện Đà Nẵng và mâu thuẫn C013. Tất cả dùng dữ liệu ảo, chưa có báo cáo phát hành.
- Cấu hình mặc định tại [v1.yaml](../backend/app/modules/quan_tri/rules/config/v1.yaml). Giữ tệp này cố định sau khi merge vì migration 0003 dùng để seed. Thay đổi về sau cần phiên bản mới.

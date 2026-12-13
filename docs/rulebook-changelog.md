# Nhật ký bộ quy tắc Quản trị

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

### Lỗi tái hiện được trong logic năm nhập

- **E026 nội bộ**. Một dòng mua, mã H190625, tên H200626 Ghế. Trước sửa trả ngày 19/06/2025 nhưng không báo mâu thuẫn. Giữ ngày và thêm YEAR_CODE_NAME_MISMATCH.
- **E027 nội bộ**. Một dòng mua, mã H310224, tên H190625 Ghế. Trước sửa lấy năm 2024 từ ngày không có thực. Dùng ngày 19/06/2025 và báo INVALID_CODE_DATE. Khi thiếu ngày hợp lệ vẫn duy trì R24, R25. Năm tương lai tách từ mã vẫn chặn C019.
- Hai ca đã thất bại trước sửa và đạt sau sửa. Dữ liệu giả chỉ kiểm ngày, không gắn số tiền hoặc báo cáo thật. ⚠️ TODO(verify) [ADR-018](adr/ADR-018.md) ghi cách áp dụng §0.8 và §6.5 cần anh Huỳnh xác nhận.

### Bổ sung logic và kiểm thử

- Cột tiền thuần theo NCC, tồn cuối kỳ khác 0, trạng thái bán, điều chuyển nội bộ, tổng động và so sánh từng khóa được kiểm trên tập nhỏ. Thử truyền thiếu cột tiền cho 02a, 02b và tồn cho thấy giá trị mặc định 0 của dòng phân loại có thể che thiếu dữ liệu. Hàm đối chiếu C001 nay từ chối trường bị thiếu, vẫn nhận số 0 khai báo rõ.
- C021 chỉ nhận metadata và kết quả đọc giả lập. Kiểm thử bổ sung cho giá, ảnh, giới hạn năm, ngừng kinh doanh, chuẩn hóa, số nguyên đồng và Decimal. Chưa có phát hành dữ liệu.

### Kết quả rà soát trước phát hành

- Hai kiểm thử phát hiện “Vật tư” bị nhận thành “tủ” sau bỏ dấu. Đã tách cụm chung trước khi xét nhóm. Bổ sung kiểm tra chức năng chính của kệ tivi, bàn máy tính, bếp từ có LED và phụ kiện.
- Các ca chồng chéo kiểm tra C019 trước dự phòng R43, ngoại lệ phụ kiện Đà Nẵng và mâu thuẫn C013. Tất cả dùng dữ liệu ảo, chưa có báo cáo phát hành.
- Cấu hình mặc định tại [v1.yaml](../backend/app/modules/quan_tri/rules/config/v1.yaml). Giữ tệp này cố định sau khi merge vì migration 0003 dùng để seed. Thay đổi về sau cần phiên bản mới.

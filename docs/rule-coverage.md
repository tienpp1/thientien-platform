# Truy vết Rule Book · M2 và M3

Căn cứ vào AGENTS.md v2.1 và danh mục sheet “Lỗi” do chủ dự án đối chiếu ngày 13/12/2026. Chỉ dùng dữ liệu giả lập. [Dữ kiện và kỳ vọng](../backend/tests/golden/rule_cases.yaml) được kiểm tra bởi [backend/tests/golden/test_rules.py](../backend/tests/golden/test_rules.py). Cột tệp ghi tên tệp và hàm xử lý của `test_golden[ID]`. C018 áp dụng cho toàn bộ bảng.

Chạy `cd backend && uv run --locked pytest tests/golden -v` để xem từng ID. CI chạy qua `make test-backend`. **Hai bảng M2 giữ phạm vi kiểm tra tại thời điểm PR #4.** Xem [kết quả tích hợp M3](#kiểm-tra-m3-trên-postgresql) để tra cứu phần đã thực hiện tiếp. M4 đối chiếu báo cáo, giao diện và bản xuất. Giai đoạn B kiểm thử adapter Excel.

## 25 lỗi gốc

| Mã | Nghiệp vụ gốc | § AGENTS | Kiểm tra | ID golden | Tệp và hàm | M2 | Phạm vi đã kiểm tra | Tích hợp còn chờ |
|---|---|---|---|---|---|---|---|---|
| E001 | DN_MOI khóa theo nguồn | 6.3.1 | C013 | E001 | test_rules.py · classification | PASS | SP00 và tên có tiền tố vẫn mới | M3 đồng nhất V1 |
| E002 | Nhóm mới HN trước N | 6.3.3 | C013 | E002 | test_rules.py · classification | PASS | N-dnKSV02 không gán Nhẫn | M3 danh mục chung |
| E003 | QN SP00 có dấu mới | 6.3.4 | C013 | E003 | test_rules.py · classification | PASS | Tên ghi mới 100% thắng SP00 | M3 nguồn hỗn hợp |
| E004 | QN SP00 thiếu dấu mới | 6.3.4, 6.5 | C008, C013 | E004 | test_rules.py · classification | PASS | Cũ, 2024, không suy từ đuôi 99 | M3 V1 tồn |
| E005 | Năm nhập tương lai | 6.5.5 | C019 | E005, future-no-fix, year-boundary | test_rules.py · classification | PASS | Năm 2027 chặn ở 2026, hợp lệ ở 2027 | M3 chặn phát hành |
| E006 | File tạm ~$ | 5.3, 14 | C021 | E006 | test_rules.py · workbooks | PASS | Ghi tên hai file bị bỏ qua, chỉ tra kết quả hai file thường | B mở workbook thực |
| E007 | Đơn DN chưa hoàn thành | 5.1, 6.3 | C001, C010, C017 | E007 | test_rules.py · reconcile | PASS | 02b cũ 18, mới 42, DN 60 dù tên và mã gây nhiễu | M3 V1, M4 tổng DN |
| E008 | Mua theo giá trị thuần NCC | 5.1, 5.2, 6.4 | C001, C003, C005, C006 | E008 | test_rules.py · reconcile | PASS | Nhập 297, trả 37, thuần 260, cùng SKU khác NCC, có người chưa xác định | M3 V1, M4 tổng mua, B cột Excel |
| E009 | Cùng Kiot và mã nhất quán | 6.3.6 | C013 | E009 | test_rules.py · subtotals | PASS | Mua, bán, tồn cùng loại ở QN, độc lập với DN | M3 dùng chung phân loại V1 |
| E010 | Không xác định được người | 6.4 | C003, C006 | E010, E008 | test_rules.py · classification, reconcile | PASS | Cảnh báo và giữ dòng trong tổng | M3 V1, M4 nhóm con |
| E011 | File Excel thường bị hỏng | 5.3, 14 | C021 | E011 | test_rules.py · workbooks | PASS | Chặn tại kho-hong.xlsx, dừng đọc, không nhận lô dở | B tệp hỏng và lỗi đọc thật |
| E012 | Trạng thái theo nguồn | 5.1 | C010 | E012, E012-completed | test_rules.py · classification | PASS | 02a và 02b có mã chứng từ gây nhiễu | M3 chuẩn hóa nguồn |
| E013 | Danh sách nhóm mới HN | 6.3.3 | C013 | E013, E002, hn-group-66, hn-group-long, hn-group-anh, hn-group-30 | test_rules.py · classification | PASS | Sáu nhóm và khoảng trắng thừa | M3 danh mục vào V1 |
| E014 | DN_MOI mã đặc biệt | 6.3.1 | C013 | E014, dn-new-pk | test_rules.py · classification | PASS | 112BHTEG và pk đều là hàng mới | M3 V1 |
| E015 | NCC chung không là người thu mua | 6.4 | C004 | E015, E008 | test_rules.py · classification, reconcile | PASS | Giữ Chưa xác định và số tiền | M3 V1 |
| E016 | TU trước T ở DN | 6.2, 6.5 | C020, C017 | E016, E016-subtotals | test_rules.py · classification, reconcile | PASS | Tùng 2023, Trung 2024, người mới, chưa rõ, tổng 18 | M3 V1, M4 phân rã |
| E017 | Hàng cũ gồm mọi người | 6.4, 8.3 | C003, C006, C017 | E017, E018 | test_rules.py · subtotals, reconcile | PASS | Năm nhóm gồm Bình, Đồ gia dụng, Chưa xác định và kiểm thêm thuần nhiều chi nhánh | M3 V1, M4 báo cáo |
| E018 | Không mất dòng cuối, nhóm mới | 6.4, 8.3 | C002, C003, C017 | E018 | test_rules.py · reconcile | PASS | Ba chi nhánh, tổng 178, phát hiện bỏ Mai An cuối tập | M3 V1, M4 subtotal |
| E019 | Tồn có năm Không xác định | 5.1, 6.5 | C007, C008, C009, C017 | E019, stock-year-labels | test_rules.py · reconcile, subtotals | PASS | Tổng 43 gồm năm chưa rõ 6, ngừng KD, nhãn DN, tồn âm, loại tồn 0 | M3 V1, M4 phân rã năm |
| E020 | Đối chiếu chéo đa biến | 14 | C003, C008, C012, C016, C017 | E020, E020-stock, E020-supplier, E020-sales | test_rules.py · reconcile | PASS | Bốn ma trận sai cả bốn ô dù tổng từng chiều đúng | M3 chặn sai lệch, M4 V1 với báo cáo |
| E021 | Hàng cũ có nhãn năm đặc biệt | 6.3.2, 6.5 | C009 | E021, next-year | test_rules.py · classification | PASS | Vẫn cũ, nhãn 2026 - Hàng mới hợp lệ và chuyển năm | M3 dòng tồn, M4 nhãn riêng |
| E022 | Mã dgd | 6.4, 6.5 | C006 | E022 | test_rules.py · classification | PASS | Đồ gia dụng, năm không xác định | M3 V1 |
| E023 | Nhóm Đồ gia dụng động | 6.4, 8.3 | C006, C017 | E023 | test_rules.py · reconcile | PASS | 12 và −12 triệt tiêu, thiếu khóa vẫn báo sai dù tổng 53 đúng | M3 V1, M4 hiển thị đủ nhóm |
| E024 | Mẫu 0 hoặc trống | 8.2 | C022 | E024, missing-plan | test_rules.py · division | PASS | Cả hai trả None | M4 dấu gạch ngang ở web và bản xuất |
| E025 | Tổng công ty bán hàng | 5.1, 7, 8.2 | C010, C011, C012, C015, C017 | E025 | test_rules.py · reconcile | PASS | Bốn chi nhánh, gồm trả âm, nguồn 292, loại nội bộ 130, hoàn thành 107, chờ 55, dự kiến 162 | M3 đối tác, V1, M4 CEO và bản xuất |

## Kiểm tra số liệu

Cột M2 ghi bằng chứng từng phần. Chưa nghiệm thu cổng phát hành, dữ liệu V1, báo cáo hay đọc tệp thật.

| Mã | Đối tượng đối chiếu | Logic đã kiểm tra ở M2 | Phần còn chờ |
|---|---|---|---|
| C001 | Nguồn theo Kiot và phân hệ | E007, E008, E019, E025 kiểm từng dòng, cột tiền và tổng, kể cả nội bộ | M3 đếm và so từng nguồn với V1 |
| C002 | Mua theo chi nhánh và loại | E018 tổng trực tiếp và cộng ngược | M3 toàn bộ V1 |
| C003 | Mua cũ theo người và năm | E008, E018, E020 đối chiếu từng tổ hợp | M3 dữ liệu từng ngày |
| C004 | Dòng mua cũ | E015, E026, E027 và kiểm số dòng, thứ tự | M3 khớp định danh, thiếu và thừa dòng nguồn |
| C005 | Mua mới theo NCC | E008 hai NCC cùng SKU, E020-supplier | M3 đối chiếu nguồn và V1 |
| C006 | Mua theo người hoặc NCC, loại và chi nhánh | E008, E017, E023 nhóm phát sinh và tổng 0 | M3 V1, M4 phân rã |
| C007 | Tồn theo chi nhánh và loại | E019 lấy cuối kỳ khác 0, giữ âm | M3 nguồn và V1 |
| C008 | Tồn theo năm và người | E019, E020-stock cộng ngược từng chiều | M3 V1, M4 bảng tồn |
| C009 | Dòng tồn và ngoại lệ năm | E019, E021, inactive, inactive-positive, inactive-zero | M3 định danh dòng và danh mục đầy đủ |
| C010 | Bán theo trạng thái và loại | E007, E012, E025 cả 02a và 02b | M3 đối chiếu V1 |
| C011 | Bán theo nhân viên, trạng thái | dynamic-sellers, E025 có dòng âm | M3 V1, M4 phân rã |
| C012 | Bán bốn chiều | E020-sales, E025 so từng khóa | M3 V1, M4 báo cáo |
| C013 | Nhất quán cũ/mới | E009 và test_c013_retains_evidence_of_conflicting_source | M3 kiểm sau lưu V1 |
| C014 | Người và năm giữa mua với tồn | Chưa đối chiếu liên bảng này | M3 kiểm cùng mã và ngoại lệ theo dòng |
| C015 | Chỉ tiêu theo chi nhánh và loại | E025 số tiền theo chi nhánh và loại trên tập nhỏ | M3 V1, M4 tất cả chỉ tiêu |
| C016 | Đối chiếu đa biến | E020 và ba biến thể phát hiện thiếu, thừa, chuyển tiền và bù trừ | M3 cổng kiểm tra, M4 V1 với báo cáo |
| C017 | Tổng cha và nhóm con | Mọi tập reconciliation so tổng trực tiếp với các cách gộp, thử ±1 đồng | M3 toàn tập, M4 mọi khối |
| C018 | Hồi quy | PASS 329 ca YAML và 5 kiểm thử trình chạy, gồm E001–E025 và E026–E027 nội bộ | Chạy lại trong CI mỗi PR |
| C019 | Năm tương lai từ mã | E005, future-no-fix, year-boundary, r22-future-code, r22-temp-block | M3 lưu BLOCK và bảo toàn bản trước |
| C020 | Tiền tố dài nhất | PASS E016, E016-subtotals và Hypothesis về TU | Duy trì CI |
| C021 | File tạm và lỗi đọc | E006, E011 và kiểm thiếu kết quả đọc qua metadata | B mở tệp, nhận diện header, kiểm đủ nguồn |
| C022 | Tổng hợp BLOCK và hiển thị | E024 và missing-plan chỉ kiểm phép chia | M3 chặn phát hành, M4 hiển thị và xuất |
| C073 | Xung đột ngữ nghĩa | conflict, conflict-mixer trả CHỜ và C073 | M3 ghi kết quả, M4 chặn đúng phần báo cáo |

## Rà soát Quy tắc 22 và hai lỗi nội bộ

Quy tắc 22 ở dòng 24 sheet “Tách tên thu mua và năm trên mã” áp dụng khi khác người **hoặc** khác năm. [ADR-018 đã đính chính](adr/ADR-018.md) lưu trích dẫn, kỳ vọng cũ và mới, bằng chứng lỗi và tác động. Các ca dưới đây chạy qua `test_rules.py` với dữ liệu giả lập. So với `774a2d5`, giữ 310 ID, chỉ đổi kỳ vọng ngày và năm của E026, thêm 19 ca.

| Căn cứ | Tình huống và ID golden | Kết quả M2 |
|---|---|---|
| R22, C004 | E026 cùng người khác năm | PASS Hoàng, 20/06/2026, YEAR_CODE_NAME_MISMATCH |
| R22, §0.8 | r22-buyer-year, r22-buyer-only, buyer-code-name-mismatch | PASS lấy người và ngày từ tên khi đổi người, giữ cả hai cảnh báo khi lệch cả năm |
| R22, §6.1 | r22-identical, r22-only-code | PASS ngày trùng hoặc chỉ mã có ngày, không cảnh báo giả |
| R22, R23, R37 | model-vs-name, r22-nonleading, r22-prefix-unknown | PASS model nhường cho mã rõ trong tên, mã giữa tên và tiền tố ngoài bảng không lấn át mã hợp lệ |
| R9, C019 | E005, future-name, future-no-fix, r22-future-code, r22-future-name, r22-temp-block | PASS chỉ năm tương lai tách từ mã gây C019, nhãn mã tạm không xóa BLOCK |
| §6.5, R24, R25 | E027, leap, last2-invalid, r22-leap | PASS 31/02 trong mã nhường cho 19/06/2025 trong tên, nhận 29/02/2024 |
| §6.3, ADR-017 | E001, E002, E004, r22-dn-label, r22-hcm, r22-temp | PASS giữ khóa nguồn, ưu tiên riêng HN và QN, nhãn DN, cảnh báo HCM và mã tạm |
| ⚠️ §25.11 | r22-same-year, r22-same-year-config | PASS mặc định lấy ngày trong mã, tùy chọn lấy ngày trong tên, cùng báo DATE_CODE_NAME_MISMATCH |
| ⚠️ §25.11 | r22-invalid-name, r22-not-leap, r22-year-only, r22-code-year-only | PASS ngày sai trong tên không đổi người, năm đứng riêng không tạo ngày, giữ ngày đầy đủ cùng năm nếu có |

[Hypothesis](../backend/tests/unit/test_rule_properties.py) kiểm tra lựa chọn ngày với các cặp ngày hợp lệ từ năm 2018 đến ngày báo cáo. [Kiểm thử PostgreSQL](../backend/tests/integration/test_rule_repository.py) kiểm tra ngày, người, nguồn, cảnh báo và dấu vết R22 trong danh mục, sau đó phân loại dòng mua, bán và tồn thiếu tên. M3 kiểm tra ba bảng V1. Phần kiểm tra báo cáo ở cuối tài liệu.

## Bằng chứng bổ sung

- E020 có các ô Hoàng 2025, 2026 và Hùng 2025, 2026 lần lượt 10, 20, 30, 40. Đổi thành 11, 19, 29, 41 vẫn cho tổng người 30 và 70, tổng năm 40 và 60, tổng chung 100. So sánh theo khóa phát hiện cả bốn sai lệch theo hai chiều. Các tập tồn, NCC và bán cũng giữ tổng 81, 26 và 10.
- [Kiểm thử đơn vị](../backend/tests/unit/test_reconciliation.py) giữ nguyên các dòng bán thiếu giá, thiếu giá vốn, không có ảnh hoặc trùng giá, kể cả tiền âm, 0 và trên 2⁵³. [Kiểm thử thuộc tính](../backend/tests/unit/test_rule_properties.py) xác nhận tra chính xác, độc lập theo Kiot và cảnh báo INTERNAL_TRANSFER, NO_IMAGE. M3 nhận diện đối tác đã xác nhận và ánh xạ danh sách ảnh từ nguồn.
- [E026 và E027](adr/ADR-018.md) là hai hồi quy nội bộ đã PASS trong `test_rules.py`. Đã tái hiện riêng từng lỗi trước khi sửa. Xem [nhật ký](rulebook-changelog.md) và [lệnh nghiệm thu](progress/giai-doan-a.md).


## Kiểm tra M3 trên PostgreSQL

[Đọc nguồn](../backend/app/modules/quan_tri/pipeline/source_gate.py) → [chiếu qua Rule Engine](../backend/app/modules/quan_tri/pipeline/build_v1.py) → [đọc lại V1](../backend/app/modules/quan_tri/pipeline/gate.py) → [các hàm kiểm tra thuần](../backend/app/modules/quan_tri/checks/registry.py) → [phát hành](../backend/app/modules/quan_tri/pipeline/publish.py). Với 71 ngày chuẩn, C001–C017, C019, C022 và C073 đều đạt 71/71. W001 cảnh báo 71/71. W002 và W003 đạt 71/71. Dữ liệu chưa kiểm tra mang trạng thái `NOT_RUN` khi lô đã lỗi từ đầu.

| Mã | Phép đối chiếu trong M3 | Ca kiểm tra hoặc giới hạn |
|---|---|---|
| C001 | So số dòng và đồng theo Kiot, nguồn 01, 02a, 02b, 03. Gồm nội bộ, bỏ tồn cuối kỳ 0 | E007, E008, E012, E019, E025. Sửa 1 đồng tại nguồn và V1, bỏ dòng thuần 0 |
| C002 | Mua theo chi nhánh và loại | E018, E020 giữ nguyên tổng này khi sửa bốn ô |
| C003 | Mua cũ theo chi nhánh, người, năm | E016–E018, E020 chặn bốn ô sai |
| C004 | Mọi cột mua theo Kiot và tham chiếu | E015, E026, E027 kiểm người, ngày, cảnh báo và phiên bản |
| C005 | Mua mới theo từng NCC | E008 dùng giá trị thuần, gồm cả NCC mới |
| C006 | Người hoặc NCC theo chi nhánh, loại | E010, E022, E023 giữ Chưa xác định và Đồ gia dụng |
| C007 | Tồn theo chi nhánh và loại | E019 giữ giá trị âm |
| C008 | Tồn cũ theo chi nhánh, năm và người | E019, E020 giữ cả nhãn đặc biệt, phát hiện sai phân bổ |
| C009 | Từng tham chiếu tồn khác 0 | E019, E021 giữ Không còn KD, Không xác định và nhãn ngoại lệ Đà Nẵng |
| C010 | Từng dòng và tiền bán theo chi nhánh, trạng thái, loại | E007, E012, E025 giữ trả hàng âm và đơn chưa hoàn thành. R28 và R33 giữ cả dòng bán trống mã theo tham chiếu |
| C011 | Bán theo nhân viên và trạng thái | Tên đã tách điện thoại |
| C012 | Tiền bán theo tổ hợp bốn chiều | E020, E025. Xem đối chiếu M4 với khối III |
| C013 | Kiot và mã chuẩn hóa có cùng loại qua ba phân hệ | E001–E004, E009, E013, E014. Thử xung đột danh mục và sửa V1 trực tiếp |
| C014 | Người và năm của mua cũ so với tồn cũ | Giữ ngoại lệ R32 và nhãn ngừng kinh doanh, thử đổi sai người |
| C015 | Số mua, tồn, bán theo chi nhánh và loại, bán theo trạng thái | E025. M4 đối chiếu các chỉ tiêu tính thêm |
| C016 | Người và năm, tồn theo năm và người, NCC theo loại, nhân viên theo trạng thái và loại | E020. M4 đối chiếu V1 với các khối hiển thị và bản xuất |
| C017 | Gộp mọi tổ hợp con về từng tổng cha, gồm toàn công ty | E017–E020, E023, E025. Xem đối chiếu M4 theo từng khối |
| C018 | CI, 329 golden và 5 test trình chạy | Không ghi kết quả giả cho từng ngày |
| C019 | Lỗi năm tương lai từ mã trong danh mục hoặc dòng nguồn | E005 chặn phát hành |
| C020 | CI, tiền tố dài nhất | E016 và Hypothesis, không chạy theo ngày |
| C021 | Không áp dụng cho DemoSource | E006, E011 chỉ kiểm metadata ở M2. Giai đoạn B kiểm Excel thật |
| C022 | Chặn khi thiếu nguồn hoặc có BLOCK toàn cục | E024 đã có kiểm thử phép chia. M4 kiểm NaN, Infinity và lỗi hiển thị |
| C073 | Xung đột trả về CHỜ và chặn phần tồn theo nhóm | Thử gán ghế vào G2. Các số liệu khác vẫn phát hành |
| W001 | Họ chờ phân loại trong danh mục hoặc dữ liệu | `group_stock_available=false`, M4 áp dụng khi trình bày |
| W002 | Nguồn chưa bù trả NCC | Cảnh báo khi `returns_complete=false` |
| W003 | Nguồn cũ, thiếu Kiot, thiếu tham chiếu phân hệ, sai ngày | Nguồn cũ cảnh báo, thiếu nguồn chặn cả ngày |

[Kiểm thử tích hợp](../backend/tests/integration/test_pipeline.py) chèn sai lệch vào PostgreSQL, xác nhận trạng thái và nội dung bản chụp. [Kiểm thử nguồn](../backend/tests/unit/test_demo_source.py) kiểm ngày, tháng, chuyển động tồn, đơn và tài liệu. [Bằng chứng theo kỳ](progress/giai-doan-a.md) ghi số lần chạy và kết quả thực tế. Kiểm thử file thật, nguồn API và G001 chờ giai đoạn B và C.

## M4 · Từ V1 đến báo cáo CEO

[Đặc tả, API và lệnh nghiệm thu](reports-ceo.md). Giữ 329 ca vàng và ADR-018. Cổng chạy ngay trong giao dịch phát hành, trước khi ghi phần chi tiết của bản chụp.

| Mã | Phạm vi kiểm tra bổ sung | Bằng chứng |
|---|---|---|
| C001–C014, C019 | Giữ nguyên cơ chế đối chiếu nguồn và V1 của M3, cả dòng trả âm, thiếu giá, nội bộ và năm tương lai. | `test_pipeline.py`, `app.demo.stats` |
| C015 | Đọc đúng khóa chi nhánh × trạng thái × loại hàng. Đối chiếu bảng I và số tồn của bảng IV. | `reports/checks.py`, `verify_demo_reports.py` và kiểm thử ±1 đồng |
| C016, E020 | So tập khóa và giá trị ở từng Kiot, chi nhánh, người, NCC, năm, loại hàng, nhân viên, trạng thái. Bốn ô mua có chênh +1, −1, −1, +1 giữ nguyên mọi tổng một chiều. | `test_gate_checks_actual_multivariate_cells`, `test_e020_compensated_errors` |
| C017, E017–E019, E023, E025 | Tổng trực tiếp, gộp ngược các dòng con, cả người mới, Đồ gia dụng, Không xác định và Chưa xác định. Không cộng các ngày lũy kế. | `test_missing_buyer_blocks_even_when_other_branches_are_complete`, `test_not_double_count_and_history` |
| C018, C020, C021 | Giữ nguyên golden trong CI và kiểm tra metadata. | Đọc workbook nguồn thật chờ giai đoạn B. Tệp Excel M4 là đầu ra. |
| C022, E024 | Ngăn phát hành khi lỗi, từ chối ID bị chặn cho API và tệp, giữ bản trước. Kiểm tra mẫu số trống và 0. | `test_one_dong_preserves_views_and_exports`, `test_calendar`, `report.e2e.ts`, `verify_exports.py` |
| C073, W001 | Chỉ chặn phần tồn theo nhóm. Giữ tổng năm và người khi có 27 mã chờ phân loại. Kiểm thử riêng khi đủ bốn nhóm. | `test_group_block_and_warnings`, `test_complete_groups_and_gap` |
| W002, W003 | Cảnh báo trả NCC chưa đầy đủ và nguồn cũ. Thiếu nguồn chặn phát hành. | `test_daily_source_and_alert`, `test_missing_source_worker` |
| E026, E027 | Duy trì ngày 20/06/2026 và 19/06/2025 trên V1. | `test_rule_book_pipeline` và đối chiếu 71 ngày |

Lượt kiểm tra trên PostgreSQL cách ly sau sửa thứ tự C015 đạt 71/71 ngày cho từng mã C001–C017, C019 và C022. C073, W002 và W003 đạt 71/71. W001 cảnh báo 71 ngày theo thiết kế. Đã thử 17 trường hợp tích hợp báo cáo, cả cho phép lẫn từ chối thao tác. Xem [số liệu và giới hạn nghiệm thu](reports-ceo.md#đối-chiếu-demo-ngày-10122026).

### M4.1 · Phân bổ và tồn theo nhóm

| Phạm vi | Đối chiếu | Kết quả cục bộ |
|---|---|---|
| §8.2, §10 | `tests/verify_demo_reports.py` dựng mục tiêu từ V1 bằng SQL độc lập, so với từng khóa trong `plan_month` và bản chụp từng ngày. `test_allocations_preserve_monthly_scope_and_sign` kiểm tra cả hai dấu, thiếu kế hoạch và phạm vi. | PASS 71/71 ngày, tháng 10 trống, 8 phép so sánh mỗi ngày tháng 11 và 12. |
| C015–C017, C022, E020 | `test_one_dong_preserves_views_and_exports` và `test_e020_compensated_errors` trong PostgreSQL. | PASS cả ±1 đồng và bù trừ. Bản nháp sai bị chặn. |
| C073, W001 | `test_group_block_and_warnings` phân biệt xung đột ngữ nghĩa và thiếu nhóm. `group_demo_report.py` và `group.e2e.ts` kiểm tra bản đủ bốn nhóm, gồm tổng và từng chi nhánh, so V1 với API, trình duyệt và tệp xuất. | PASS. Tổng công ty 45 dòng, quản lý Đà Nẵng 11 dòng. Nguồn chuẩn vẫn có 27 mã chờ. |
| §6.5, §8.3 IV | `test_not_double_count_and_history` giữ nhãn gốc và kiểm tra chú thích dòng con. | PASS. Không gộp dòng cha và chi tiết “Hàng mới”. |

# Cấu hình quy tắc

Migration 0003 nạp `v1.yaml` vào `rule_config_version`. Khi đổi mặc định, tạo phiên bản mới. Chỉ một phiên bản có thể hoạt động tại một thời điểm.

Ở biên giao dịch PostgreSQL, gọi `classification.repository.load_engine(db, report_date)` với ngày báo cáo địa phương, rồi `catalog = save_catalog(db, engine, products)` cho các dòng `PRODUCT`. Dùng lại `engine.classify_batch(lines, catalog=catalog, prices=prices)` cho các dòng mua, bán và tồn. Lập `PriceIndex` từ toàn bộ danh mục để phát hiện cả mã thiếu và mã trùng. Giá bán bằng 0 phát cảnh báo `PRICE_NOT_FOUND`. Giá mâu thuẫn trả về `None` cho trường bị ảnh hưởng.

C013 dừng lô khi dữ kiện mâu thuẫn. `Classification.blocks` mang C019 và C073 để bên gọi xử lý theo phạm vi §14. CHỜ thông thường mang cảnh báo `PRODUCT_GROUP_PENDING`. M3 chịu trách nhiệm ghi V1, chuyển các tín hiệu này thành kết quả kiểm tra và kiểm soát phát hành.

R56 ưu tiên quy tắc đã xác nhận theo mã, họ rồi từ khóa. Trong cùng phạm vi, ưu tiên số lớn hơn trước, cùng mức thì ID nhỏ hơn trước. Khi có xung đột ngữ nghĩa, C073 vẫn áp dụng. M5 quản lý quy tắc qua giao diện.

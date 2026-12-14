"""§18. Tạo tệp DOCX giả lập độc lập với chức năng quản lý tài liệu M7."""

from hashlib import sha256
from io import BytesIO
from json import dumps
from pathlib import Path
from xml.sax.saxutils import escape
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

CATEGORIES = ("Bộ quy chuẩn", "Quy chế quy định", "Kho tài liệu")
TOPICS = (
    ("Tiếp nhận hàng cũ", "Ghi mã lô, người thu mua và tình trạng thực tế trước khi xếp hàng."),
    ("Gắn nhãn sản phẩm", "Đặt tem ở vị trí dễ nhìn. Đối chiếu mã trên tem với phiếu nhập."),
    ("Chụp ảnh hàng hóa", "Chụp mặt trước, mặt bên và chỗ trầy xước trên nền sáng."),
    ("Trưng bày bàn ghế", "Gom bộ theo chất liệu, dán giá và chừa lối đi."),
    ("Mô tả hàng điện lạnh", "Ghi dung tích, kích thước và phụ kiện kèm theo."),
    ("Đóng gói đồ dễ vỡ", "Bọc riêng từng món và đánh dấu mặt trên của kiện."),
    ("Đối chiếu tồn cuối ca", "So số lượng theo mã, ghi lại chênh lệch trước khi bàn giao."),
    ("Bàn giao ca", "Liệt kê đơn đang chờ, hàng giữ cho khách và người tiếp nhận."),
    ("Tiếp nhận phiếu trả", "Đối chiếu số hóa đơn và ghi lý do khách gửi trả hàng."),
    ("Điều chuyển giữa kho", "Ghi rõ kho gửi, kho nhận và số lượng từng mã trên phiếu."),
    ("Phân quyền theo chi nhánh", "Đề nghị quản trị viên kiểm tra khi chuyển nơi công tác."),
    ("Bảo vệ tài khoản", "Dùng tài khoản riêng và đăng xuất khi rời máy dùng chung."),
    ("Sửa kế hoạch tháng", "Ghi lý do thay đổi và đối chiếu tổng với quản lý chi nhánh."),
    ("Xác nhận đọc tài liệu", "Đọc đủ các mục thay đổi trước khi xác nhận phiên bản mới."),
    ("Tra cứu mã hàng", "Chọn đúng chi nhánh và nhập trọn mã để đối chiếu giá."),
    ("Theo dõi phiếu tạm", "Lọc đơn chưa hoàn thành rồi đối chiếu ngày hẹn giao."),
    ("Lọc hàng tồn lâu", "Chọn khoảng tuổi tồn và so sánh từng lô cùng nhóm."),
    ("Hàng chờ phân loại", "Kiểm tra tên và ảnh trước khi đề xuất nhóm cho cả họ."),
    ("Đọc báo cáo ngày", "Kiểm tra Ngày dữ liệu, trạng thái phát hành và cảnh báo đầu trang."),
    ("Ghi nhận sai số", "Ghi mã hàng, ngày và giá trị chênh lệch để quản lý đối chiếu."),
)


def docx(paragraphs: list[str]) -> bytes:
    buffer = BytesIO()
    body = "".join(f"<w:p><w:r><w:t>{escape(p)}</w:t></w:r></w:p>" for p in paragraphs)
    with ZipFile(buffer, "w") as archive:
        for path, xml in {
            "[Content_Types].xml": (
                '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
                '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.'
                'relationships+xml"/><Override PartName="/word/document.xml" '
                'ContentType="application/vnd.openxmlformats-officedocument.'
                'wordprocessingml.document.main+xml"/></Types>'
            ),
            "_rels/.rels": (
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/'
                '2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>'
            ),
            "word/document.xml": (
                '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                f"<w:body>{body}</w:body></w:document>"
            ),
        }.items():
            archive.writestr(ZipInfo(path), xml, compress_type=ZIP_DEFLATED)
    return buffer.getvalue()


def write_once(path: Path, content: bytes) -> None:
    if path.exists():
        if path.read_bytes() != content:
            raise ValueError("Tệp mẫu đã thay đổi, giữ nguyên tệp đang có.")
    else:
        with path.open("xb") as stream:
            stream.write(content)


def generate_documents(root: Path) -> None:
    root.mkdir(parents=True, exist_ok=True)
    manifest = []
    for i, (title, instruction) in enumerate(TOPICS):
        category = CATEGORIES[i // 7]
        for version in range(1, 3 if i % 5 == 0 else 2):
            parts = ["TÀI LIỆU GIẢ LẬP", category, title, instruction]
            if version == 2:
                parts.append("Bổ sung bước ghi người kiểm tra và thời điểm hoàn tất vào sổ ca.")
            data = docx(parts)
            name = f"mau-{i + 1:02}-v{version}.docx"
            write_once(root / name, data)
            manifest.append(
                dict(
                    title=title,
                    category=category,
                    must_read=i % 4 == 0,
                    version=version,
                    file=name,
                    sha256=sha256(data).hexdigest(),
                )
            )
    write_once(root / "manifest.json", dumps(manifest, ensure_ascii=False, indent=2).encode())

"""§18. Sổ vận động giả lập theo ngày, không tạo sẵn phân loại hay số báo cáo."""

from collections import Counter
from datetime import date, datetime, time, timedelta
from random import Random
from zoneinfo import ZoneInfo

from ..classification.defaults import load_defaults
from .base import SourceBundle, SrcProduct, SrcPurchase, SrcSale, SrcStock

START = date(2026, 10, 1)
END = date(2026, 12, 10)
SIZES = {"DN_CU": 9000, "DN_MOI": 2000, "HN": 9000, "QN": 3000, "HCM": 2000}
INVOICES = {"DN_CU": 60, "DN_MOI": 58, "HN": 80, "QN": 20, "HCM": 32}
ORDERS = {"DN_CU": 8, "DN_MOI": 8, "HN": 11, "QN": 3, "HCM": 5}
TRANSFERS = {date(2026, m, 4) for m in (10, 11, 12)}
GAPS = {date(2026, 11, 13), date(2026, 12, 3)}
ZONE = ZoneInfo("Asia/Ho_Chi_Minh")

SPECIAL = {
    "DN_CU": [
        ("H190625", "H200626 Ghế"),
        ("H310224", "H190625 Ghế"),
        ("H010125", "H010125 Kệ"),
        ("H010126", "H010126 Bàn"),
        ("HL010125", "HL010125 Tủ"),
        ("HL010126", "HL010126 Sofa"),
        ("dgd", "Chén dĩa"),
        ("LXK", "Ghế nhựa"),
        ("P-A", "Bàn gỗ"),
        ("S160426", "S160426 Tủ (Hàng mới)"),
        ("Mã tạm", "Mã tạm tính"),
        ("TU190625", "TU190625 Xe đẩy"),
        ("T190625", "T190625 Máy POS"),
        ("A16018xv0", "L050523 Bếp từ"),
        ("K260826", "H260826 Bàn"),
        ("C1808726", "Tivi"),
        ("T8920", "Bàn buffet"),
        ("HN-H300623", "HN-H300623 Ghế"),
        ("CP300626", "CP300626 Ghế"),
        ("NK", "Xe đẩy"),
        ("NK2", "Phụ kiện"),
        ("DV", "Dịch vụ vận chuyển"),
        ("GH-CU", "Ghế đẩu"),
    ],
    "DN_MOI": [("112BHTEG", "H190625 Tủ"), ("pk", "Máy tính"), ("SP000009", "VD160526 Kệ")],
    "HN": [
        ("N-dnKSV02", "Kệ sắt"),
        ("SP000009", "VD160526 Ghế"),
        ("310523ktb", "Bàn"),
        ("X-T", "Ghế"),
        ("X-N", "Ghế"),
    ],
    "QN": [
        ("GHELE", "Ghế"),
        ("BANLE", "Bàn"),
        ("HANGHOA", "Xe đẩy"),
        ("SP001234", "Ghế"),
        ("SP002345", "Kệ (Hàng MỚI 100%)"),
        ("SP007111", "Tivi"),
    ],
    "HCM": [("HCM-H190625", "H190625 Ghế"), ("HCM-X", "Bàn")],
}
CATALOG = (
    (
        "Bàn gỗ",
        "Ghế inox",
        "Sofa vải",
        "Giường gỗ",
        "Kệ sắt",
        "Két sắt",
        "Xe đẩy",
        "Chén dĩa",
        "Tủ nhựa",
    ),
    ("Máy tính", "Tivi", "Máy POS", "Camera"),
    ("Tủ lạnh", "Tủ đông", "Máy lạnh", "Bếp gas", "Bếp từ"),
    ("Phế liệu", "Phế liệu inox"),
)
SELLERS = (
    "An",
    "Bảo",
    "Cẩm",
    "Dương",
    "Giang",
    "Hà",
    "Khôi",
    "Lan",
    "Minh",
    "Như",
    "Phát",
    "Quỳnh",
    "Sang",
    "Tâm",
    "Uyên",
    "Vũ",
    "Xuân",
    "Yến",
    "Đạt",
    "Lộc",
)
NAMES = ("Nguyễn Minh", "Đinh Hà", "Trần Gia", "Lê Ngọc", "Vũ Hồng", "Phan Kim")


def person(i: int) -> str:
    return f"{NAMES[i // len(SELLERS) % len(NAMES)]} {SELLERS[i % len(SELLERS)]}"


def products(seed: int, kiot: str, size: int) -> tuple[list[SrcProduct], list[int]]:
    rng = Random(f"{seed}:{kiot}")
    config = load_defaults()
    prefixes = tuple(config.buyer_prefix.get(kiot, config.buyer_prefix["DN"]))
    items = []
    valuations = []
    live = min(size, max(60, size * 18 // 100))
    for i in range(size):
        age = rng.randint(110, 177) if rng.randrange(10) < 7 else rng.randint(185, 1790)
        created = END - timedelta(days=age)
        group = rng.choices(range(4), weights=[56, 17, 25, 2])[0]
        title = rng.choice(CATALOG[group])
        color = rng.choice(("trắng", "đen", "xám", "nâu", "xanh"))
        title += f" {color} - {rng.randrange(40, 185)} cm"
        category = "Hàng cũ"
        prefix = rng.choice(prefixes)
        stamp = created.strftime("%d%m%y")
        other = prefixes[(prefixes.index(prefix) + 1) % len(prefixes)]
        label = other if i % 85 == 0 else prefix
        code, name = f"{prefix}{stamp}TT{i}", f"{label}{stamp} {title}"
        if kiot == "DN_MOI" or (kiot in ("HN", "QN", "HCM") and i % 4 == 1):
            code, name = f"SP00{i:05}", title
            category = (
                rng.choice(config.hn_new_categories)
                if kiot == "HN"
                else "NEW"
                if kiot == "QN"
                else "Hàng mới"
            )
        if i % 987 == 52:
            name = "Phụ kiện rời"
        if i < len(SPECIAL[kiot]):
            code, name = SPECIAL[kiot][i]
            category = {
                "N-dnKSV02": "19-Kệ sắt V",
                "SP007111": "NEW",
                "X-T": "Thiệp-HN",
                "X-N": "Ngân-HN",
            }.get(code, "Hàng cũ")
        price = rng.randint(50, 8800) * 1000 if i % 200 else rng.randint(12000, 40000) * 1000
        cost = price * rng.randint(35, 80) // 100
        if i == 40:
            code, name, price, cost = "DC-GO", "Kệ gỗ sồi", 1800000, 950000
        qty = rng.randint(2, 4) if i < live else 0
        if code == "GH-CU":
            qty = -1
        if code == "DV":
            qty = 0
        items.append(
            SrcProduct(
                code=code,
                name=name,
                category_path=category,
                brand=f"Mẫu {i % 16}",
                cost=None if i % 33 == 1 else cost,
                base_price=price,
                on_hand=qty,
                images=[] if i % 20 == 3 else [f"/demo/nhom-{group + 1}.svg"],
                is_active=code != "GH-CU",
                created_at=datetime.combine(created, time(9), ZONE),
            )
        )
        valuations.append(cost)
    return items, valuations


class Ledger:
    def __init__(self, seed: int, kiot: str, size: int) -> None:
        self.seed, self.kiot = seed, kiot
        self.items, self.costs = products(seed, kiot, size)
        self.live = [i for i, p in enumerate(self.items) if p.on_hand > 0]
        self.day = START - timedelta(days=1)
        self.purchases: list[SrcPurchase] = []
        self.sales: list[SrcSale] = []
        self.opening: list[int] = []
        self.incoming: Counter[int] = Counter()
        self.outgoing: Counter[int] = Counter()

    def buy(self, i: int, qty: int, partner: int, internal: bool = False) -> None:
        p, cost = self.items[i], self.costs[i]
        n = len(self.purchases)
        returned = int(n % 41 == 6 and not internal)
        self.purchases.append(
            SrcPurchase(
                product_code=p.code,
                product_name=p.name,
                category_path=p.category_path,
                brand=p.brand,
                doc_code=f"PN{self.day:%Y%m}-{n}",
                doc_date=self.day,
                supplier_code="NCC-DN" if internal else f"NCC{partner}",
                supplier_name="Kho mẫu Đà Nẵng" if internal else person(partner),
                qty=qty,
                gross_value=cost * (qty + returned),
                return_value=returned * cost,
                net_value=qty * cost,
            )
        )
        self.incoming[i] += qty

    def sell(self, i: int, number: int, kind: str, internal: bool = False) -> None:
        p = self.items[i]
        qty = -1 if kind == "TH" else 1
        price = p.base_price
        assert price
        staff = (list(SIZES).index(self.kiot) * 4 + number % 4) % len(SELLERS)
        customer = (number + 17 * self.day.day) % 120
        self.sales.append(
            SrcSale(
                status="PENDING" if kind == "DH" else "COMPLETED",
                doc_code=f"{kind}{self.day:%Y%m%d}-{number}",
                doc_date=self.day,
                seller_raw=f"{SELLERS[staff]} - 0900.000.{staff:03}",
                customer_code="KH-QN" if internal else f"KH{customer}",
                customer_name="Kho mẫu Quy Nhơn" if internal else person(customer),
                product_code=p.code,
                product_name=p.name,
                category_path=p.category_path,
                qty=qty,
                list_value=price * qty,
                amount=qty * (price - price * (number % 5) // 100),
            )
        )
        if kind != "DH":
            self.outgoing[i] += qty

    def advance(self) -> None:
        self.day += timedelta(days=1)
        if self.day.day == 1:
            self.opening = [item.on_hand for item in self.items]
            self.incoming.clear()
            self.outgoing.clear()
            self.purchases.clear()
            self.sales.clear()
        rng = Random(f"{self.seed}:{self.kiot}:{self.day}")
        # Đơn đã hoàn thành trong ngày chỉ xuất hiện ở nguồn 02a.
        count = INVOICES[self.kiot]
        units = rng.choices(self.live, k=count)
        if self.day.day == 1:
            units[:2] = [0, 1]
            for i in range(len(SPECIAL[self.kiot])):
                if i in self.live:
                    self.buy(i, 1, i)
        before = len(self.purchases)
        for n, i in enumerate(units):
            self.sell(i, n, "HD")
        for n in rng.sample(range(count), (count + 12) // 25):
            self.sell(units[n], n, "TH")
        pending = (ORDERS[self.kiot] * 2 + self.day.day % 5) // 5
        for n in range(pending):
            self.sell(rng.choice(self.live), n, "DH")
        if self.day in TRANSFERS and self.kiot == "DN_CU":
            self.sell(40, 100, "DH", True)
        if self.day - timedelta(days=1) in TRANSFERS:
            if self.kiot == "DN_CU":
                self.sales = [s for s in self.sales if s.customer_code != "KH-QN"]
                self.sell(40, 100, "HD", True)
            if self.kiot == "QN":
                self.buy(40, 1, 0, True)
        # Nhập bù theo số xuất thực sau khi tính phiếu trả.
        for i in sorted(set(units) | {40}):
            qty = self.balance(i)
            if qty < 2:
                self.buy(i, rng.randint(3, 4) - qty, rng.randrange(64))
        if len(self.purchases) == before:
            self.buy(min(self.live, key=self.balance), 1, rng.randrange(64))
        # Một mã bán đã rời danh mục sản phẩm đang kinh doanh.
        if self.day.day == 1 and self.kiot == "DN_CU" and self.day <= END:
            self.sell(22, 101, "HD")
            self.sales[-1] = self.sales[-1].model_copy(update={"product_code": "FIN-SERIE"})
            self.outgoing[22] -= 1

    def balance(self, i: int) -> int:
        return self.opening[i] + self.incoming[i] - self.outgoing[i]

    def sale_ref(self, sale: SrcSale) -> str:
        # Đơn đã xong liên kết hóa đơn, không còn tính vào số đang chờ.
        n = int(sale.doc_code.split("-")[-1])
        if sale.doc_code.startswith("HD"):
            day = sale.doc_date
            pending = (ORDERS[self.kiot] * 2 + day.day % 5) // 5
            if n < ORDERS[self.kiot] - pending:
                return f"DH{day:%Y%m%d}-{n + pending}/{sale.doc_code}"
            if sale.customer_code == "KH-QN":
                return f"DH{day - timedelta(days=1):%Y%m%d}-100/{sale.doc_code}"
        return sale.doc_code

    def read(self, day: date) -> SourceBundle:
        if day < START:
            raise ValueError("Ngày nằm ngoài kỳ giả lập.")
        while self.day < day:
            self.advance()
            if self.day.day == 1 or self.day == day or (self.day + timedelta(days=1)).day == 1:
                for i in self.live:
                    self.items[i] = self.items[i].model_copy(update={"on_hand": self.balance(i)})
        stock = []
        for i, p in enumerate(self.items):
            a, b, c = self.opening[i], self.incoming[i], self.outgoing[i]
            if not (a or b or c):
                continue
            cost = self.costs[i]
            stock.append(
                SrcStock(
                    product_code=p.code,
                    product_name=p.name,
                    category_path=p.category_path,
                    brand=p.brand,
                    open_qty=a,
                    open_value=a * cost,
                    in_qty=b,
                    in_value=b * cost,
                    out_qty=c,
                    out_value=c * cost,
                    close_qty=a + b - c,
                    close_value=(a + b - c) * cost,
                )
            )
        if self.kiot == "DN_CU" and day.year == 2026:
            a = 13 - day.month
            price = self.costs[22]
            stock.append(
                SrcStock(
                    product_code="FIN-SERIE",
                    product_name=self.items[22].name,
                    category_path=self.items[22].category_path,
                    brand=self.items[22].brand,
                    open_qty=a,
                    open_value=a * price,
                    in_qty=0,
                    in_value=0,
                    out_qty=1,
                    out_value=price,
                    close_qty=a - 1,
                    close_value=(a - 1) * price,
                )
            )
        return SourceBundle(
            kiot_code=self.kiot,
            data_date=day,
            source_type="demo",
            products=self.items,
            purchase_lines=self.purchases,
            sale_lines=self.sales,
            stock_lines=stock,
            capture_stock=day not in GAPS,
            source_refs={
                "products": [p.code for p in self.items],
                "purchase_lines": [p.doc_code for p in self.purchases],
                "sale_lines": [self.sale_ref(s) for s in self.sales],
                "stock_lines": [r.product_code for r in stock],
            },
        )


class DemoSource:
    def __init__(self, seed: int = 2026, sizes: dict[str, int] | None = None) -> None:
        self.seed = seed
        self.sizes = sizes or SIZES
        self.ledgers: dict[str, Ledger] = {}

    def load(self, kiot_code: str, data_date: date) -> SourceBundle:
        ledger = self.ledgers.get(kiot_code)
        if ledger is None or ledger.day > data_date:
            ledger = Ledger(self.seed, kiot_code, self.sizes[kiot_code])
            self.ledgers[kiot_code] = ledger
        return ledger.read(data_date)

    def day(self, day: date) -> list[SourceBundle]:
        return [self.load(k, day) for k in self.sizes]

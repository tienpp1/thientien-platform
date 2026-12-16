from app.modules.quan_tri.business.roster import MappingRow, Person, restrictions


def test_roster_requires_single_active_identity_even_without_prefix() -> None:
    names = ["Chưa xác định", "Kho kiểm", "Đồ gia dụng", "Lịch sử", "Trùng", "Đổi", "Nghỉ"]
    people: set[Person] = {("DN", "BUYER", name) for name in names}
    links: list[MappingRow] = [
        ("DN", "BUYER", "Kho kiểm", 1, True),
        ("DN", "BUYER", "Nghỉ", 2, False),
        ("DN", "BUYER", "Trùng", 3, True),
        ("DN", "BUYER", "Trùng", 4, True),
        ("HN", "BUYER", "Đổi", 5, True),
        ("DN", "BUYER", "Mới", 6, True),
        ("DN", "SELLER", "Mới", 6, True),
        ("DN", "SELLER", "Mới", 6, True),
    ]
    assert set(restrictions(people, links)) == {("DN", "BUYER", n) for n in names}
    assert ("DN", "SELLER", "Mới") in people and ("HN", "BUYER", "Đổi") in people

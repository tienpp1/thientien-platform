"""§13 · Every role must pass both tool and argument authorization."""

import pytest

from app.modules.quan_tri.ai.contracts import Intent, Stop, Tool
from app.modules.quan_tri.ai.policy import available, check
from app.platform.permissions.policy import AuthContext, Role, template

ALL = set(Tool)
LOOK = {Tool.SEARCH, Tool.QUALITY}
CASES: list[tuple[Role, bool, set[Tool]]] = [
    ("ceo", False, ALL - {Tool.GROUP}),
    ("admin", False, ALL),
    ("branch_manager", False, ALL - {Tool.GROUP}),
    ("buyer", False, LOOK | {Tool.BUY, Tool.STOCK}),
    ("sales", False, LOOK | {Tool.SALE}),
    ("staff", False, set()),
    ("tech_admin", False, set()),
    ("ceo", True, LOOK | {Tool.SALE}),
]


@pytest.mark.parametrize("role,custom,expected", CASES)
@pytest.mark.parametrize("tool", list(Tool))
def test_tool_matrix(role: Role, custom: bool, expected: set[Tool], tool: Tool) -> None:
    s = template(role, ["DN"])
    if custom:
        s.flags = {}
        s.kiot_codes = ["DN_CU"]
    c = AuthContext(
        user_id=3,
        username="demo",
        full_name="",
        role=role,
        scope=s,
        buyers=[("DN", "An")],
        sellers=[("DN_CU", "Lan")],
    )
    shops = {"HN": "HN", "DN_CU": "DN", "DN_MOI": "DN"}
    assert available(c) == expected
    request = Intent(tools=[tool], branch="DN")
    if tool in expected:
        check(c, request, shops)
    else:
        with pytest.raises(Stop):
            check(c, request, shops)
    with pytest.raises(Stop):
        check(c, Intent(tools=[tool], kiot="UNKNOWN"), shops)
    if s.branch_codes is not None or s.kiot_codes is not None:
        for query in (
            Intent(tools=[tool], branch="HN"),
            Intent(tools=[tool], kiot="HN"),
            Intent(tools=[tool], company=True),
            Intent(tools=[tool], branch="DN", compare_branch="HN"),
        ):
            with pytest.raises(Stop):
                check(c, query, shops)
    if not s.flags.get("see_cost"):
        with pytest.raises(Stop):
            check(c, Intent(tools=[tool], cost=True), shops)

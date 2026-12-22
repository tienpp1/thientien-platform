"""§12. Public contracts and bounded instructions owned by the application."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from ..reports.models import display
from ..rules.models import Kind


class Tool(StrEnum):
    CEO = "get_ceo_summary"
    SALE = "get_sales"
    BUY = "get_purchases"
    STOCK = "get_inventory"
    SEARCH = "search_products"
    PLAN = "get_plan_progress"
    QUALITY = "get_data_quality"
    STATUS = "get_data_status"
    GROUP = "suggest_product_group"


class Movement(StrEnum):
    """Only these canonical phrases may be submitted for semantic routing."""

    SOLD = "bán ra"
    COLLECTED = "gom về"
    CONSUMED = "tiêu thụ"
    DISPATCHED = "xuất bán"
    PURCHASED = "mua về"


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", validate_assignment=True)


class Question(Closed):
    question: str = Field(min_length=1, max_length=600)
    request_id: UUID
    conversation: UUID
    turn: int = Field(ge=1, le=1000)
    page: Literal["plans", "report", "products"] | None = None
    day: date | None = None
    branch: str = Field(default="", max_length=32)


class Feedback(Closed):
    trace_id: UUID
    reason: Literal["helpful", "intent", "numbers", "scope", "unclear"]


type Axis = Literal[
    "branch", "cu_moi", "buyer", "supplier", "seller", "product_group", "year_label", "age_bucket"
]


class Intent(Closed):
    summary_year: int | None = None
    summary_month: int | None = None
    tools: list[Tool] = Field(default_factory=list, max_length=3)
    day: date | None = None
    start: date | None = None
    branch: str = ""
    kiot: str = ""
    company: bool = False
    kind: Kind | None = None
    axis: Axis | None = None
    quantity: bool = False
    internal: bool | None = None
    forecast: bool = False
    cost: bool = False
    margin: bool = False
    allocation: bool = False
    people: bool = False
    buying: bool = False
    aged: bool = False
    inactive: bool = False
    compare_branch: str = ""
    compare_day: date | None = None
    prior_day: date | None = None
    monthly: bool = False
    plan_view: Literal["plan", "pace", "gap", "required"] = "gap"
    limit: int = Field(default=15, ge=1, le=50)
    rank: bool = False
    q: str = Field(default="", max_length=180)
    sku: str = Field(default="", max_length=100)
    stocked: bool | None = None
    photo: bool | None = None
    negative: bool = False
    lo: int | None = Field(default=None, ge=0, lt=10**18)
    hi: int | None = Field(default=None, ge=0, lt=10**18)
    sort: Literal["code", "price", "age"] = "code"
    names: list[str] = Field(default_factory=list, max_length=8)
    items: list[tuple[str, str]] = Field(default_factory=list, max_length=50)
    listing_run: int | None = None
    history: bool = False
    explain: bool = False
    uncertain: bool = False
    movement: Movement | None = Field(default=None, exclude=True)
    focus: Literal[
        "NO_IMAGE", "COST_MISSING", "PRODUCT_GROUP_PENDING", "types", "resale", "pending", ""
    ] = ""
    concept: Literal["outflow", "inflow", "balance", "overview", ""] = ""

    def measure(self, tool: Tool) -> str:
        """One key per tool for the headline, both operands and ranking."""
        if tool in (Tool.SALE, Tool.CEO):
            if self.focus == "pending":
                return "pending"
            return "forecast" if self.forecast else "sales"
        if tool == Tool.BUY:
            return "resale" if self.focus == "resale" else "purchases"
        if tool == Tool.STOCK:
            return "quantity" if self.quantity else "inventory"
        if tool == Tool.PLAN:
            segment = "purchase" if self.buying else "forecast" if self.forecast else "sales"
            return segment + "_" + ("month" if self.monthly else self.plan_view)
        return self.focus


class Fact(Closed):
    key: str
    label: str
    value: str | None
    unit: str
    formatted: str


class Item(Closed):
    label: str
    data: list[Fact]
    href: str | None = None


class Evidence(Closed):
    tool: Tool
    title: str
    scope_applied: str
    period: str
    data_date: date
    run_id: int
    source: str
    group_by: Axis | None = None
    filters: dict[str, str] = Field(default_factory=dict)
    data: list[Fact] = Field(default_factory=list)
    rows: list[Item] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    href: str | None = None


type Outcome = Literal["answer", "clarify", "deny", "limited", "fallback", "partial", "missing"]


class Answer(Closed):
    trace_id: UUID
    outcome: Outcome
    message: str
    provider: Literal["mock", "openai"] = "mock"
    evidence: list[Evidence] = Field(default_factory=list)
    suggestions: list[str] = Field(default_factory=list)
    notice: str = ""
    reference: str = ""
    next_turn: int = 1


def fact(key: str, label: str, value: int | Decimal | str | None, unit: str = "đ") -> Fact:
    """§8.2. Integer VND on the wire, rounding only at presentation."""
    raw = None if value is None else str(value)
    shown = raw or "—"
    if value is not None and unit in ("đ", "%", "mã", "ngày", "đơn vị", "dòng", "người", "loại"):
        n = Decimal(value)
        if unit != "%":
            raw = str(n.quantize(Decimal(1), rounding=ROUND_HALF_UP))
        shown = display(n, "ratio" if unit == "%" else "vnd")
        if unit != "%":
            shown += " " + unit
    return Fact(key=key, label=label, value=raw, unit=unit, formatted=shown)


class Stop(Exception):
    def __init__(self, outcome: Outcome, message: str, reference: str = ""):
        self.outcome = outcome
        self.message = message
        self.reference = reference

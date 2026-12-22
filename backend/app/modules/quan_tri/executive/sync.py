"""Word §§2.6, 3.9. Port only. The demo never connects to a spreadsheet."""

from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from ..business.changes import invalid, stale
from .annual import Plan


@dataclass(frozen=True)
class Block:
    marker: str
    year: int
    revision: int
    label: str
    cells: tuple[tuple[int, ...], ...]
    totals: tuple[int, ...]


class Sheet(Protocol):
    def kpi_revision(self) -> str: ...
    def find(self, marker: str) -> list[Block]: ...
    def replace(self, previous: Block | None, item: Block, kpi: str) -> None:
        """Atomically reject stale KPI, revision or duplicate marker."""


def write_verified(
    port: Sheet, key: UUID, year: int, revision: int, label: str, plan: Plan, kpi: str
) -> None:
    if not kpi or kpi != port.kpi_revision():
        raise stale()
    block = Block(
        "TT-KH:" + str(key),
        year,
        revision,
        label,
        tuple(tuple(row) for row in plan.cells),
        tuple(plan.totals()),
    )
    items = port.find(block.marker)
    if len(items) > 1:
        raise invalid("Trùng khóa kế hoạch trên bảng đích.")
    old = items[0] if items else None
    if old != block:
        if old and (old.year != year or old.revision >= revision):
            raise stale()
        port.replace(old, block, kpi)
    if port.find(block.marker) != [block] or port.kpi_revision() != kpi:
        raise invalid("Chưa đối chiếu được số sau khi ghi hoặc nguồn KPI đã đổi.")

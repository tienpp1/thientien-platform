"""§5.3 R49, C021. Quyết định theo tên file và kết quả đọc do adapter cung cấp."""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class WorkbookBatch:
    accepted: tuple[str, ...]
    skipped: tuple[str, ...]  # Mỗi tên là một sự kiện bỏ qua file tạm.
    blocked: str | None = None

    @property
    def blocks(self) -> tuple[str, ...]:
        return ("C021",) if self.blocked is not None else ()


def is_temporary(filename: str) -> bool:
    """Adapter phải kiểm tra tên trước khi mở workbook."""
    return filename.replace("\\", "/").rsplit("/", 1)[-1].startswith("~$")


def evaluate_workbooks(names: Iterable[str], readable: Mapping[str, bool]) -> WorkbookBatch:
    """C021. Dừng ngay khi thiếu kết quả hoặc đọc lỗi, không nhận một phần lô."""
    accepted: list[str] = []
    skipped: list[str] = []
    for name in names:
        if is_temporary(name):
            skipped.append(name)
        elif readable.get(name) is not True:
            return WorkbookBatch((), tuple(skipped), name)
        else:
            accepted.append(name)
    return WorkbookBatch(tuple(accepted), tuple(skipped))

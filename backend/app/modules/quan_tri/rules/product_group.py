"""R51, R53, R56-59, R73-78, R81-82. Chức năng chính trước từ khóa chung."""

import re
from dataclasses import dataclass

from .models import GroupRule, ProductGroup, RuleConfig, RuleLine
from .normalize import clean, fold, terms, words
from .semantic_check import conflicts


@dataclass(frozen=True)
class GroupDecision:
    group: ProductGroup
    family: str
    rule: str
    learned_id: int | None = None
    is_service: bool = False
    conflict: bool = False


def family_key(name: str) -> str:
    """R57. Bỏ mã đầu tên, kích thước, phần mô tả sau dấu phân cách."""
    value = re.sub(r"^(?:[a-z]+-)?[a-z]{0,4}[0-9]{4,}\w*[\s-]+", "", fold(name))
    value = re.sub(r"^(?:[a-z]{1,2}|[0-9]+)\s*-\s*", "", value)
    value = re.split(r"[,;(/+]|\s+-\s+|\s+[0-9]+(?:[.,x ]|cm|mm|m|$)", value)[0]
    return words(value)


def matches(rule: GroupRule, kiot: str, code: str, family: str, title: str) -> bool:
    if rule.kiot_code and rule.kiot_code != kiot:
        return False
    if rule.scope == "code":
        return clean(rule.pattern).upper() == clean(code).upper()
    pattern = words(rule.pattern)
    return bool(pattern) and (
        pattern == family if rule.scope == "family" else f" {pattern} " in f" {title} "
    )


class GroupClassifier:
    def __init__(self, config: RuleConfig, learned: tuple[GroupRule, ...]) -> None:
        # Thứ tự cố định kể cả sau khi lưu JSONB.
        self.specific = [(g, terms(config.specific[g])) for g in sorted(config.specific)]
        self.electronics = terms(config.electronics)
        self.electrical = terms(config.electrical)
        self.furniture = terms(config.furniture)
        self.services = terms(config.services)
        self.other = terms(config.other)
        rank = {"code": 0, "family": 1, "keyword": 2}
        self.learned = sorted(
            (rule for rule in learned if rule.active),
            key=lambda rule: (rank[rule.scope], -rule.priority, rule.id),
        )

    def _learned(self, kiot: str, code: str, family: str, title: str) -> GroupRule | None:
        for rule in self.learned:
            if matches(rule, kiot, code, family, title):
                return rule
        return None

    def _match(self, title: str) -> tuple[ProductGroup, str]:
        # R75. "tư" trong "vật tư" không phải "tủ" khi bỏ dấu.
        title = re.sub(r"\bvat tu\b", " ", title).strip()
        for group, pattern in self.specific:
            if pattern.search(title):
                return group, "R56.specific"
        if self.furniture.search(title) and re.search(
            r"\b(?:co |gan |kem )?(?:o cam|led|cong sac|loa)\b", title
        ):
            return "G1", "R56.auxiliary"
        if self.electronics.search(title):
            return "G2", "R56.IT"
        if self.electrical.search(title):
            return "G3", "R56.electric"
        if self.furniture.search(title):
            return "G1", "R56.furniture"
        if self.other.search(title):
            return "G4", "R56.other"
        return "PENDING", "R57"

    def classify(self, row: RuleLine, temporary: bool) -> GroupDecision:
        """R56, R75-76. Xét từng thành phần độc lập rồi kiểm tra C073."""
        title = words(row.name)
        family = family_key(row.name)
        service = bool(self.services.search(title))
        if service or temporary:
            return GroupDecision("G4", family, "R78", is_service=service)
        main = re.split(r"\b(?:di kem|kem theo|kem)\b", fold(row.name))[0]
        parts = (
            re.split(r"\s*\+\s*|\s+va\s+|[,;]", main)
            if "combo" in title.split() or "+" in main
            else [main]
        )
        normalized = [words(part) for part in parts]
        learned = self._learned(row.kiot, row.code, family, title)
        if learned:
            group: ProductGroup = learned.group_code
            rule = "R58"
        else:
            group, rule = self._match(normalized[0])
            if len(parts) > 1:
                if any(self._match(item)[0] != group for item in normalized[1:]):
                    group = "PENDING"
                rule = "R76"
            elif group == "PENDING" and re.search(
                r"\b(?:phu kien|linh kien|hang dat xuong|vat tu|do dung)\b", title
            ):
                group, _ = self._match(words(row.category))
                if group == "PENDING":
                    group, _ = self._match(words(row.code))
                rule = "R75"
        conflict = any(conflicts(part, group) for part in normalized)
        return GroupDecision(
            "PENDING" if conflict else group,
            family,
            rule,
            learned.id if learned else None,
            conflict=conflict,
        )

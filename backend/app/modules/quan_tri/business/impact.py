"""§6.6. Dự báo bằng chính bộ phân nhóm, không ghi bản nháp khi xem trước."""

import json
import re
from collections import defaultdict
from datetime import date
from hashlib import sha256
from typing import Literal

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..classification.repository import load_engine
from ..pipeline import tables as t
from ..rules.models import Group, GroupRule, RuleLine
from ..rules.normalize import words
from ..rules.prices import product_key
from ..rules.product_group import GroupClassifier, family_key, matches
from .changes import invalid


class Proposal(BaseModel):
    scope: Literal["code", "family", "keyword"]
    pattern: str
    kiot_code: str | None
    old: int | None
    group: Group | None
    priority: int
    origin: str
    selected: tuple[str, str] | None


class Example(BaseModel):
    branch: str
    kiot: str
    code: str
    name: str
    before: list[str]
    after: list[str]
    changed: bool
    protected: bool
    conflict: bool


class Impact(BaseModel):
    scope: Proposal
    token: str
    locations: dict[str, str]
    matched: int
    changed: int
    resolved: int
    replaced: int
    protected: int
    conflicts: int
    accessories: int
    examples: list[Example]


def assess(db: Session, run: int, day: date, proposal: Proposal, signature: str) -> Impact:
    engine = load_engine(db, day)
    current = engine.groups
    # Quy tắc mới đứng sau quy tắc hiện hành cùng mức ưu tiên.
    marker = max((rule.id for rule in current.learned), default=0) + 1
    candidate = GroupRule(
        id=marker,
        scope=proposal.scope,
        pattern=proposal.pattern,
        kiot_code=proposal.kiot_code,
        group_code=proposal.group or "G1",
        priority=proposal.priority,
    )
    rules = [r for r in current.learned if r.id != proposal.old]
    if proposal.group:
        rules.append(candidate)
    future = GroupClassifier(engine.config, tuple(rules))
    entries: dict[tuple[str, str], set[tuple[str, str, str]]] = defaultdict(set)
    master = {}
    for table in (t.product, t.purchase, t.sale, t.stock):
        c = table.c
        sku_col, name = (c.code, c.name) if table is t.product else (c.product_code, c.product_name)
        stmt = select(c.kiot_code, sku_col, name, c.category_path).where(c.run_id == run)
        if proposal.kiot_code:
            stmt = stmt.where(c.kiot_code == proposal.kiot_code)
        for k, sku, label, category in db.execute(stmt):
            key = product_key(k, sku)
            if table is t.product:
                master[key] = (label, category)
            default = master.get(key, ("", ""))
            entries[key].add((sku, label or default[0], category or default[1]))
    pending = set(
        db.execute(
            select(t.queue.c.kiot_code, t.queue.c.product_code).where(t.queue.c.status == "PENDING")
        ).tuples()
    )
    rows = []
    selected_resolved = False
    resolved = replaced = accessories = 0
    for (kiot, code), variants in sorted(entries.items()):
        if not any(
            matches(candidate, kiot, sku, family_key(label), words(label))
            for sku, label, _ in variants
        ):
            continue
        before = set()
        after = set()
        protected = conflict = accessory = changed = overwrites = False
        for sku, label, category in sorted(variants):
            item = RuleLine(kiot=kiot, code=sku, name=label, category=category)
            temporary = any(engine.temporary.search(words(v)) for v in (label, sku))
            old = current.classify(item, temporary)
            new = future.classify(item, temporary)
            changed |= old.group != new.group
            overwrites |= old.group != "PENDING" and old.group != new.group
            before.add(old.group)
            after.add(new.group)
            if matches(candidate, kiot, sku, old.family, words(label)):
                conflict |= new.conflict
                protected |= (
                    new.learned_id != marker if proposal.group else old.learned_id != proposal.old
                )
                accessory |= bool(re.search(r"\b(phu kien|linh kien)\b", words(label)))
        replaced += int(overwrites)
        if (kiot, code) in pending and "PENDING" not in after:
            selected_resolved |= (kiot, code) == proposal.selected
            resolved += 1
        accessories += int(accessory)
        rows.append(
            Example(
                branch=engine.kiots[kiot].branch,
                kiot=kiot,
                code=code,
                name=sorted(variants)[0][1],
                before=sorted(before),
                after=sorted(after),
                changed=changed,
                protected=protected and not changed,
                conflict=conflict,
            )
        )
    if not rows and proposal.old is None:
        raise invalid("Không có mã nào khớp với quy tắc.")
    if proposal.selected and not selected_resolved and not any(r.conflict for r in rows):
        raise invalid("Mã đang chọn vẫn chưa có nhóm. Kiểm tra lại thứ tự ưu tiên và phạm vi.")
    rows.sort(key=lambda r: (not r.conflict, not r.changed, r.kiot, r.code))
    payload = [
        run,
        engine.config.version,
        signature,
        proposal.model_dump(),
        [r.model_dump() for r in current.learned],
        sorted(tuple(key) for key in pending),
        [r.model_dump() for r in rows],
    ]
    token = sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return Impact(
        scope=proposal,
        token=token,
        locations={r.kiot: r.branch for r in rows},
        matched=len(rows),
        changed=sum(r.changed for r in rows),
        resolved=resolved,
        replaced=replaced,
        protected=sum(r.protected for r in rows),
        conflicts=sum(r.conflict for r in rows),
        accessories=accessories,
        examples=rows[:12],
    )

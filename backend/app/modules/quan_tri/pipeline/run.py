"""§8.1, §14. Mỗi ngày một giao dịch, khóa PostgreSQL khi phát hành."""

import json
from datetime import date
from hashlib import sha256

from sqlalchemy import insert, select, text
from sqlalchemy.orm import Session

from app.platform.models import Kiot

from ..classification.repository import load_engine
from ..rules.prices import product_key
from ..sources.base import SourceBundle
from . import tables as t
from .build_v1 import BUNDLES, CatalogCache, project
from .publish import Draft, Result, publish, published
from .source_gate import validate
from .store import save_sources, save_v1


def stage(
    db: Session,
    day: date,
    bundles: list[SourceBundle],
    cache: CatalogCache | None = None,
    *,
    reuse: bool = False,
) -> Draft:
    # Tuần tự hóa cập nhật danh mục dùng chung giữa các lần phát hành.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('quan_tri.publish'))"))
    engine = load_engine(db, day)
    configured = {k.code: k.source_type for k in db.scalars(select(Kiot).where(Kiot.is_active))}
    partners = {
        (r.kiot_code, r.partner_type, r.partner_code): r.counterpart_branch
        for r in db.execute(
            select(t.partners).where(
                t.partners.c.confirmed_at.is_not(None), t.partners.c.confirmed_by.is_not(None)
            )
        )
    }
    stopped = {product_key(r.kiot_code, r.product_code) for r in db.execute(select(t.discontinued))}
    # TODO(verify): §25.6. Nhập nội bộ mặc định không tính vào Thu mua.
    internal = (
        db.scalar(
            select(t.settings.c.value).where(t.settings.c.key == "internal_purchase_in_thu_mua")
        )
        is True
    )
    rules = json.dumps(
        [
            engine.year,
            engine.config.model_dump(),
            {k: v.model_dump() for k, v in engine.kiots.items()},
            [r.model_dump() for r in engine.groups.learned],
            sorted(stopped),
        ],
        sort_keys=True,
    ).encode()
    ordered = sorted(bundles, key=lambda b: b.kiot_code)
    digest = sha256(rules)
    digest.update(json.dumps([internal, sorted(partners.items())]).encode())
    digest.update(BUNDLES.dump_json(ordered))
    summary = {
        "fingerprint": digest.hexdigest(),
        "sources": {b.kiot_code: b.source_type for b in ordered},
        "learned_rules": [r.id for r in engine.groups.learned],
    }
    error = validate(day, ordered, configured)
    replay_id = None
    if reuse and not error:
        prior = db.execute(select(t.run).where(published(day))).one_or_none()
        if prior and prior.source_summary == summary:
            replay_id = prior.id
    run_id = (
        replay_id
        or db.execute(
            insert(t.run)
            .values(
                data_date=day,
                status="DRAFT",
                source_summary=summary,
                rule_version=engine.config.version,
            )
            .returning(t.run.c.id)
        ).scalar_one()
    )
    draft = Draft(
        run_id,
        day,
        ordered,
        cache or CatalogCache(),
        internal,
        summary,
        error=error,
        recheck=replay_id is not None,
    )
    if error:
        return draft
    if not draft.recheck:
        save_sources(db, run_id, ordered)
    try:
        draft.cache.prepare(engine, ordered, rules, stopped)
        draft.output = project(engine, ordered, draft.cache, partners, stopped)
    except ValueError as exc:
        if not str(exc).startswith("C013:"):
            raise
        draft.error = "C013"
        return draft
    if not draft.recheck:
        save_v1(db, run_id, draft.output)
    return draft


def process(
    db: Session, day: date, bundles: list[SourceBundle], cache: CatalogCache | None = None
) -> Result:
    draft = stage(db, day, bundles, cache, reuse=True)
    return publish(db, draft)

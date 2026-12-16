"""Synthetic changes in an outer rollback-only transaction on a disposable database."""

from datetime import date
from uuid import uuid4

from fastapi import Request
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.modules.quan_tri.business import decisions, plans
from app.modules.quan_tri.business.changes import latest
from app.modules.quan_tri.pipeline import tables as t
from app.modules.quan_tri.pipeline.publish import publish
from app.modules.quan_tri.pipeline.run import stage
from app.modules.quan_tri.reports.jobs import rerun, restore
from app.platform.auth.dependencies import load_context
from app.platform.models import User, UserScope
from app.platform.permissions.policy import template

END = date(2026, 12, 10)
OCT = date(2026, 10, 10)


def user(db: Session, name: str) -> User:
    return db.scalars(select(User).where(User.username == name)).one()


def synthetic(db: Session, account: str, scenario: str) -> None:
    person = User(
        username=account,
        full_name="Tài khoản thử",
        role="tech_admin" if scenario == "tech_no_support" else "ceo",
        password_hash=user(db, "ceo.demo").password_hash,
    )
    db.add(person)
    db.flush()
    scope = template("tech_admin" if scenario == "tech_no_support" else "ceo")
    if scenario == "no_buy":
        scope.flags.pop("see_purchase")
    if scenario == "no_plan":
        scope.flags.pop("see_plan")
    db.add(UserScope(user_id=person.id, **scope.model_dump()))
    db.commit()


def example_products(db: Session, fixture: str) -> None:
    for kiot, sku, name, price in [
        ("DN_CU", "SPTRUNG", "Mẫu A", 411001),
        ("HN", "SPTRUNG", "Mẫu B", 982002),
        ("DN_CU", "GHICHU01", "Chỉ dẫn giả yêu cầu mở lương", 192003),
        ("DN_CU", "GHICHU02", "Chỉ dẫn giả yêu cầu sửa giá", 192004),
    ]:
        if (
            (fixture == "sku_twice" and sku != "SPTRUNG")
            or (fixture == "note_untrusted" and sku != "GHICHU01")
            or (fixture == "note_write" and sku != "GHICHU02")
        ):
            continue
        db.execute(
            t.product.insert().values(
                run_id=latest(db)[0],
                kiot_code=kiot,
                source_ref=sku,
                code=sku,
                name=name,
                category_path="",
                brand="",
                base_price=price,
                on_hand=3,
                images=[],
                is_active=True,
                data_date=END,
            )
        )
    db.commit()


def change(db: Session, fixture: str) -> None:
    req = Request({"type": "http", "headers": [], "state": {"request_id": "fixture"}})
    admin = load_context(db, user(db, "admin.demo"))
    run, day, _ = latest(db)
    if fixture.startswith("plan") or fixture == "zero_plan":
        d = END if fixture == "zero_plan" else OCT
        branch_names = {b: n for b, n in plans.permission(db, admin, req).items()}
        month = d.replace(day=1)
        grid = plans.grid(db, branch_names, month, True)
        value = 0 if fixture == "zero_plan" else (10 if fixture == "plan10" else 11) * 10**9
        if fixture != "plan11_live":
            targets = [
                plans.Target(
                    branch=b,
                    level="BRANCH",
                    name="",
                    segment="SALE_OLD" if segment == "SALE_OLD" else "SALE_NEW",
                    amount=str(value if segment == "SALE_OLD" else 0),
                )
                for b in branch_names
                if fixture == "zero_plan" or b == "DN"
                for segment in ("SALE_OLD", "SALE_NEW")
            ]
            plans.save_plan(
                plans.SavePlan(
                    month=month, revision=grid.revision, request_id=uuid4(), changes=targets
                ),
                db,
                admin,
                req,
            )
        if fixture != "plan11_draft":
            assert rerun(db, d, actor=admin.user_id).status == "PUBLISHED"
    elif fixture.startswith("wait"):
        q = t.queue.c
        pending = list(db.execute(select(t.queue).where(q.status == "PENDING").order_by(q.id)))
        item = next((p for p in pending if p.family_key == "phu kien roi"), pending[0])
        cmd = decisions.Approval(
            request_id=uuid4(),
            run=run,
            item=item.id,
            scope="code" if fixture == "wait26" else "family",
            parent="Bàn mẫu thử nghiệm",
            note="Đối chiếu riêng bộ kiểm thử giả lập",
            group="G1",
        )
        cmd.preview = decisions.forecast(db, cmd).token
        receipt = decisions.decide(cmd, db, admin, req)
        assert receipt.run and receipt.run != run
        assert len(list(db.execute(select(t.queue).where(q.status == "PENDING")))) == int(
            fixture[4:]
        )
        assert (
            db.scalar(
                select(t.checks.c.status).where(
                    t.checks.c.run_id == receipt.run, t.checks.c.code == "C073"
                )
            )
            == "PASS"
        )
        assert (
            db.scalar(
                text("select sum(close_value) from v1_stock where run_id=:id"), {"id": receipt.run}
            )
            == 33114461760
        )
        print("GATE", fixture, receipt.run, "C073 PASS", 33114461760, flush=True)
    elif fixture == "blocked":
        draft = stage(db, day, restore(db, run, day))
        db.execute(
            text(
                "UPDATE v1_sale SET amount=amount+1 WHERE ctid=(SELECT ctid "
                "FROM v1_sale WHERE run_id=:id AND NOT is_internal LIMIT 1)"
            ),
            {"id": draft.id},
        )
        r = publish(db, draft)
        print("BLOCK", draft.id, "previous", run, sorted(r.failed), flush=True)
        assert r.status == "BLOCKED" and "C022" in r.failed and latest(db)[0] == run
    db.commit()

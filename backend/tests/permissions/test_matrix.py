"""M1. Bổ sung từng API và công cụ AI cùng mốc đưa vào sử dụng."""

import secrets
from typing import Literal

import pytest
from conftest import Platform
from sqlalchemy import literal, select

from app.demo.accounts import ACCOUNTS
from app.platform.auth.dependencies import load_context
from app.platform.models import User, UserScope
from app.platform.permissions.policy import AuthContext, Scope, mask_row, scope_filter, template


@pytest.mark.parametrize("name", [*ACCOUNTS, "tech.demo"])
def test_routes(platform_db: Platform, name: str) -> None:
    p = platform_db
    if name == "tech.demo":
        user = p.db.scalars(select(User).where(User.role == "staff")).one()
        user.role = "tech_admin"
        user.username = name
        p.db.merge(UserScope(user_id=user.id, **template("tech_admin").model_dump()))
        p.db.commit()
    assert p.login(name) == 200
    me = p.client.get("/api/auth/me")
    assert me.status_code == 200
    assert "password" not in me.text and "totp" not in me.text
    privileged = name == "admin.demo"
    assert p.client.get("/api/admin/users").status_code == (200 if privileged else 403)
    assert p.client.get("/api/admin/audit").status_code == (
        200 if privileged or name == "tech.demo" else 403
    )
    create = p.client.post(
        "/api/admin/users",
        headers=p.csrf(),
        json={
            "username": "new.demo",
            "role": "staff",
            "full_name": "Mẫu",
            "scope": {},
            "password": secrets.token_hex(20),
        },
    )
    assert create.status_code == (201 if privileged else 403)
    for path, body in [("scope", {}), ("status", {"status": "locked"})]:
        res = p.client.put(f"/api/admin/users/9999999/{path}", headers=p.csrf(), json=body)
        assert res.status_code == (404 if privileged else 403)
    assert p.client.post("/api/auth/logout", headers=p.csrf()).status_code == 204
    assert p.client.get("/api/admin/users").status_code == 401


def test_visibility(platform_db: Platform) -> None:
    p = platform_db

    def visible(ctx: AuthContext, branch: str, kiot: str, name: str) -> tuple[bool, ...]:
        resources: tuple[Literal["inventory", "purchase", "sale"], ...] = (
            "inventory",
            "purchase",
            "sale",
        )
        return tuple(
            bool(
                p.db.scalar(
                    select(
                        scope_filter(
                            ctx,
                            resource,
                            branch=literal(branch),
                            kiot=literal(kiot),
                            buyer=literal(name),
                            seller=literal(name),
                        )
                    )
                )
            )
            for resource in resources
        )

    contexts = {u.role: load_context(p.db, u) for u in p.db.scalars(select(User))}
    assert visible(contexts["ceo"], "HN", "HN", "An") == (True, True, True)
    assert visible(contexts["staff"], "DN", "DN_CU", "An") == (False, False, False)
    assert visible(contexts["branch_manager"], "HN", "HN", "An") == (False, False, False)
    assert visible(contexts["branch_manager"], "DN", "DN_MOI", "An") == (True, True, True)
    sales = contexts["sales"]
    buyer = contexts["buyer"]
    assert visible(sales, "DN", "DN_MOI", "An") == (True, False, True)
    assert visible(sales, "DN", "DN_CU", "Khác") == (True, False, False)
    assert visible(buyer, "DN", "DN_CU", "Hoàng") == (True, True, False)
    assert visible(buyer, "DN", "DN_CU", "Khác") == (False, False, False)
    buyer.scope.branch_codes = None
    sales.scope.branch_codes = None
    assert visible(buyer, "HN", "HN", "Hoàng") == (False, False, False)
    assert visible(sales, "HN", "HN", "An") == (True, False, False)
    assert not p.db.scalar(
        select(
            scope_filter(
                sales,
                "inventory",
                branch=literal("DN"),
                kiot=literal("DN_CU"),
                requested_kiots=["HN"],
            )
        )
    )
    assert mask_row(
        sales, {"name": "Mẫu", "cost": 999, "unknown": 1}, {"name": (), "cost": ("see_cost",)}
    ) == {"name": "Mẫu"}
    sales.scope = Scope(modules=["admin"], flags={"manage_users": True})
    assert visible(sales, "DN", "DN_CU", "An") == (False, False, False)


def test_scope_changes_are_atomic(platform_db: Platform) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200
    users = p.client.get("/api/admin/users").json()["users"]
    account = next(u for u in users if u["role"] == "staff")
    path = f"/api/admin/users/{account['id']}/scope"
    scope = template("sales", ["DN"]).model_dump()
    scope["sellers"] = {"DN_CU": ["An"]}
    assert p.client.put(path, headers=p.csrf(), json=scope).status_code == 409
    row = p.db.get(UserScope, account["id"])
    assert row and row.modules == ["mo_chuoi"]
    p.db.commit()
    scope["sellers"] = {"DN_CU": ["Bình"]}
    assert p.client.put(path, headers=p.csrf(), json=scope).status_code == 204
    user = p.db.get(User, account["id"])
    assert user
    ctx = load_context(p.db, user)
    assert ctx.sellers == [("DN_CU", "Bình")] and ctx.scope.modules == ["quan_tri"]

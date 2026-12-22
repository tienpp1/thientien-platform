"""Read-only business checks in the disposable restored backend, never the cutover DB."""

import json
import sys

from app.main import app
from fastapi.testclient import TestClient

roles = {
    "ceo.demo": "ceo",
    "admin.demo": "admin",
    "qlcn.danang.demo": "branch_manager",
    "thumua.hoang.demo": "buyer",
    "sales.demo": "sales",
    "nhanvien.demo": "staff",
}


def require(valid):
    if not valid:
        raise SystemExit(1)


def post(client, endpoint, data=None):
    token = client.get("/api/auth/csrf").json()["token"]
    client.post(
        "/api/auth/" + endpoint, headers={"x-csrf-token": token}, json=data
    ).raise_for_status()


credentials = json.load(sys.stdin)
for name, role in roles.items():
    with TestClient(app, base_url="https://testserver") as client:
        post(client, "login", {"username": name, "password": credentials[name]})
        user = client.get("/api/auth/me").json()
        require(user["role"] == role and user["username"] == name)
        if role in {"admin", "ceo", "branch_manager"}:
            result = client.get("/api/reports/ceo").json()
            require(result["demo"] and result["run_id"] > 0)
            if role == "branch_manager":
                require(list(result["branches"]) == ["DN"])
        elif role == "staff":
            require(client.get("/api/documents").status_code == 200)
            require(client.get("/api/reports/ceo").status_code == 403)
        else:
            items = client.get("/api/products").json()["rows"]
            require(items and all(row["branch"] == "DN" for row in items))
            if role == "sales":
                require(
                    all(
                        row.get(k) is None
                        for row in items
                        for k in ("cost", "margin", "value")
                    )
                )
        post(client, "logout")

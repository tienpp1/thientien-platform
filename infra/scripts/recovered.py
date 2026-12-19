"""Local-only functional checks run inside a newly restored, isolated backend."""

import hashlib
import json
import sys

from app.main import app
from fastapi.testclient import TestClient


def session(name):
    client = TestClient(app, base_url="https://testserver")
    csrf = client.get("/api/auth/csrf").json()["token"]
    resp = client.post(
        "/api/auth/login",
        json={"username": name, "password": credentials[name]},
        headers={"x-csrf-token": csrf},
    )
    resp.raise_for_status()
    return client


with TestClient(app, base_url="https://testserver"):
    credentials = json.load(sys.stdin)
    reader = session("nhanvien.demo")
    ceo = session("ceo.demo")
    manager = session("qlcn.danang.demo")
    docs = reader.get("/api/documents?size=50").json()["items"]
    item = next(d for d in docs if d["title"] == "Trưng bày bàn ghế")
    path = f"/api/documents/{item['document_id']}/{item['version_id']}/file"
    resp = reader.get(path)
    resp.raise_for_status()
    assert hashlib.sha256(resp.content).hexdigest() == item["sha256"]
    assert ceo.get(path).status_code == 404
    assert manager.get(path).status_code == 404
    assert reader.get("/api/reports/ceo").status_code == 403
    report = ceo.get("/api/reports/ceo")
    report.raise_for_status()
    assert report.json()["run_id"] > 0
    print(
        "Phục hồi xác minh phiên, quyền, nội dung và báo cáo", report.json()["run_id"]
    )

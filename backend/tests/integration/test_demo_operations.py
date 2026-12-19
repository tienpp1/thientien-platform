"""M8. Kỳ vọng độc lập với lịch máy và API vận hành."""

from datetime import date
from uuid import uuid4

import pytest
from conftest import Platform
from sqlalchemy import text

from app.modules.quan_tri.pipeline.run import process
from app.modules.quan_tri.sources.demo import SIZES, DemoSource

PATH = "/api/operations"
DAY = date(2026, 12, 10)


@pytest.mark.parametrize("name", ["nhanvien", "sales", "ceo", "thumua.hoang", "qlcn.danang"])
def test_denied(platform_db: Platform, name: str) -> None:
    p = platform_db
    assert p.login(name + ".demo") == 200
    assert p.client.get(PATH).status_code == 403
    assert (
        p.client.post(
            PATH + "/simulate", headers=p.csrf(), json={"request_id": str(uuid4()), "day": str(DAY)}
        ).status_code
        == 403
    )
    assert p.client.get(PATH + "/count").status_code == 403


def test_simulation(platform_db: Platform, monkeypatch: pytest.MonkeyPatch) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200
    small = DemoSource(sizes={k: 80 for k in SIZES})
    assert process(p.db, DAY, small.day(DAY)).status == "PUBLISHED"
    p.db.commit()
    assert p.client.get(PATH).json()["worker_at"] is None
    cmd = {"request_id": str(uuid4()), "day": str(DAY)}

    def send() -> dict[str, object]:
        response = p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd)
        assert response.status_code == 200
        return dict(response.json())

    monkeypatch.setattr("app.platform.jobs.operations.DemoSource", lambda: small)
    p.config.app_mode = "production"
    assert p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd).status_code == 403
    p.config.app_mode = "demo"
    p.config.demo_simulation = True
    p.config.llm_allow_external = False
    p.config.llm_provider = "mock"
    assert p.client.get(PATH).json()["next_day"] == "2026-12-11"
    assert p.client.post(PATH + "/simulate", json=cmd).status_code == 403
    first = send()
    assert first["status"] == "PUBLISHED"
    assert send() == first
    cmd["request_id"] = str(uuid4())
    assert p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd).status_code == 409
    assert p.db.scalar(text("select count(*) from report_run")) == 2
    assert p.db.scalar(text("select count(*) from plan_month")) == 0
    assert p.client.get(PATH + "/count?branch=DN").status_code == 200
    assert p.client.get(PATH + "/count?branch=DN").json()["day"] == "2026-12-11"


def test_demo_calendar() -> None:
    from app.platform.jobs.operations import next_day

    assert next_day(date(2026, 11, 30)) == date(2026, 12, 1)
    assert next_day(date(2026, 12, 31)) is None
    assert next_day(None) is None


def test_failure_then_publish(platform_db: Platform, monkeypatch: pytest.MonkeyPatch) -> None:
    p = platform_db
    assert p.login("admin.demo") == 200
    p.config.demo_simulation = True
    p.config.llm_provider = "mock"
    p.config.llm_allow_external = False
    small = DemoSource(sizes={k: 80 for k in SIZES})
    assert process(p.db, DAY, small.day(DAY)).status == "PUBLISHED"
    p.db.commit()

    class Incomplete:
        def day(self, day: date) -> object:
            return list(small.day(day))[1:]

    monkeypatch.setattr("app.platform.jobs.operations.DemoSource", Incomplete)
    cmd = {"request_id": str(uuid4()), "day": str(DAY)}
    failed = p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd)
    assert failed.status_code == 200
    assert failed.json()["status"] == "BLOCKED"
    assert p.client.get(PATH).json()["day"] == str(DAY)
    monkeypatch.setattr("app.platform.jobs.operations.DemoSource", lambda: small)
    assert p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd).json() == failed.json()
    cmd["request_id"] = str(uuid4())
    assert (
        p.client.post(PATH + "/simulate", headers=p.csrf(), json=cmd).json()["status"]
        == "PUBLISHED"
    )
    assert p.client.get(PATH).json()["day"] == "2026-12-11"
    assert p.db.scalar(text("select count(*) from report_run where status='PUBLISHED'")) == 2


def test_count_restricted(platform_db: Platform) -> None:
    p = platform_db
    small = DemoSource(sizes={k: 80 for k in SIZES})
    process(p.db, DAY, small.day(DAY))
    p.db.execute(
        text(
            "UPDATE user_scope SET modules=array_append(modules,'kiem_dem') WHERE "
            "user_id=(SELECT id FROM app_user WHERE username='sales.demo')"
        )
    )
    p.db.commit()
    assert p.login("sales.demo") == 200
    response = p.client.get(PATH + "/count?branch=DN")
    assert response.status_code == 200
    assert "total" not in response.json()
    items = response.json()["rows"]
    assert items and all(
        item["kiot"] in {"DN_CU", "DN_MOI"} and "cost" not in item for item in items
    )
    assert p.client.get(PATH + "/count?branch=HN").status_code == 403
    p.db.execute(
        text(
            "UPDATE user_scope SET branch_codes=NULL, kiot_codes=ARRAY['DN_CU'] WHERE "
            "user_id=(SELECT id FROM app_user WHERE username='sales.demo')"
        )
    )
    p.db.commit()
    assert p.client.get(PATH + "/count?branch=HN").status_code == 403
    assert p.client.get(PATH + "/count?branch=DN").status_code == 200


def test_heartbeat_boundary() -> None:
    from datetime import UTC, datetime, timedelta

    from app.platform.jobs.operations import fresh

    now = datetime.now(UTC)
    assert not fresh(None, now)
    assert fresh(now - timedelta(seconds=99), now)
    assert not fresh(now - timedelta(seconds=100), now)
    assert not fresh(now + timedelta(seconds=10), now)


def test_demo_restart_has_no_daily_schedule(
    platform_db: Platform, monkeypatch: pytest.MonkeyPatch
) -> None:
    from unittest.mock import Mock

    from app import worker

    p = platform_db
    scheduler = Mock()
    factory = Mock(BlockingScheduler=Mock(return_value=scheduler))
    monkeypatch.setattr(worker, "import_module", lambda _: factory)
    monkeypatch.setattr(worker, "create_db_engine", lambda _: p.db.get_bind())
    for _ in range(2):
        scheduler.reset_mock()
        worker.run_worker(p.config)
        scheduler.add_job.assert_called_once()
        assert scheduler.add_job.call_args.args[1] == "interval"
        assert scheduler.add_job.call_args.kwargs["seconds"] == 30
    assert p.db.scalar(text("select count(*) from report_run")) == 0

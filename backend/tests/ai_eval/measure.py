"""Latency at the application boundary. The second provider uses HTTP MockTransport."""

import json
from math import ceil
from time import monotonic
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.quan_tri.ai.storage import messages

from .runner import disposable, scenario


def main() -> None:
    config, engine = disposable()
    with engine.connect() as conn, conn.begin() as tx:
        for mode in ("mock", "synthetic"):
            with (
                Session(conn, join_transaction_mode="create_savepoint") as db,
                scenario(config, db, {"fixture": mode, "account": "ceo.demo"}) as (client, wire),
            ):
                headers = {"X-CSRF-Token": client.get("/api/auth/csrf").json()["token"]}
                durations: list[int] = []
                incoming = outgoing = failures = 0
                questions = [
                    "Tồn theo chi nhánh",
                    "Tổng quan doanh thu",
                    "Bán hàng lũy kế",
                    "Thu mua thuần",
                    "Kế hoạch bán",
                    "Tìm ghế còn tồn",
                ]
                for q in questions * 5:
                    req = uuid4()
                    body = {
                        "conversation": str(uuid4()),
                        "turn": 1,
                        "request_id": str(req),
                        "question": q,
                    }
                    start = monotonic()
                    response = client.post("/api/quan-tri/ai/ask", headers=headers, json=body)
                    durations.append(round((monotonic() - start) * 1000))
                    expected = "mock" if mode == "mock" else "openai"
                    if (
                        response.status_code != 200
                        or response.json()["outcome"] != "answer"
                        or response.json()["provider"] != expected
                    ):
                        failures += 1
                    else:
                        row = db.execute(select(messages).where(messages.c.request_id == req)).one()
                        assert row.detail["cache"] == "bypass"
                        incoming += row.tokens_in
                        outgoing += row.tokens_out
                summary = {
                    str(p): sorted(durations)[ceil(p * len(durations) / 100) - 1]
                    for p in (50, 90, 95, 100)
                }
                print(
                    json.dumps(
                        dict(
                            mode=mode,
                            calls=len(wire.payloads),
                            errors=failures,
                            ms=durations,
                            percentiles=summary,
                            tokens=[incoming, outgoing],
                        )
                    ),
                    flush=True,
                )
                assert failures == 0
        tx.rollback()
    engine.dispose()


if __name__ == "__main__":
    main()

"""HTTP boundary double for the official SDK. Offline and secret-free."""

import json
from typing import Any

import httpx

from app.modules.quan_tri.ai.contracts import Tool
from app.modules.quan_tri.ai.providers.client import DESCRIPTIONS


class Responses:
    def __init__(self, mode: str) -> None:
        self.mode = mode
        self.payloads: list[dict[str, Any]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        p = json.loads(request.content)
        assert request.url.path == "/v1/responses" and p["store"] is False
        self.payloads.append(p)
        if self.mode == "timeout":
            raise httpx.ReadTimeout("synthetic")
        if self.mode == "offline":
            raise httpx.ConnectError("offline", request=request)
        if self.mode == "model":
            return httpx.Response(403, json={"error": {"message": "synthetic"}})
        if self.mode == "quota":
            return httpx.Response(
                429, json={"error": {"code": "insufficient_quota", "message": "synthetic"}}
            )
        if self.mode in ("rate429", "key", "server"):
            return httpx.Response(
                {"rate429": 429, "key": 401, "server": 503}[self.mode],
                json={"error": {"message": "synthetic"}},
            )
        output: list[dict[str, Any]] = []
        if "tools" in p:
            choices = {x["name"] for x in p["tools"]}
            for tool in p["tools"]:
                args = tool["parameters"]
                assert tool["strict"] and not args["additionalProperties"]
                assert args["required"] == ["ref"] and set(args["properties"]) == {"ref"}
            task = json.loads(p["input"][0]["content"])
            signals = task.get("signals")
            for n, topic in enumerate(task.get("intent", [None])):
                if signals:
                    # Interpret only the two synthetic inputs. Never consult the parser.
                    assert choices == {"get_sales", "get_purchases"}
                    assert signals[0] == "giá trị tiền"
                    name = {
                        "bán ra": "get_sales",
                        "gom về": "get_purchases",
                    }[signals[1]]
                    name = {
                        "invert": "get_purchases" if name == "get_sales" else "get_sales",
                        "wrong_tool": "get_inventory",
                        "forbidden": "suggest_product_group",
                    }.get(self.mode, name)
                    ref = task["actions"][0] if self.mode != "wrong_ref" else "expired"
                else:
                    name = next(t.value for t in Tool if DESCRIPTIONS[t] == topic)
                    assert name in choices
                    ref = f"Q{n}"
                output.append(
                    dict(
                        type="function_call",
                        name="other" if self.mode == "unknown_tool" else name,
                        call_id="action" + str(n),
                        status="completed",
                        arguments=json.dumps(
                            {"ref": ref} | ({"role": "admin"} if self.mode == "extra" else {})
                        ),
                    )
                )
            if self.mode == "duplicate_ref":
                output[0]["arguments"] = '{"ref":"expired",' + output[0]["arguments"][1:]
            if self.mode == "duplicate":
                output.append(output[0])
        else:
            calls = (
                [x for x in p["input"] if x["type"] == "function_call"]
                if "type" in p["input"][0]
                else [x for x in p["input"][1:] if x["type"] == "function_call"]
            )
            results = [x for x in p["input"][1:] if x["type"] == "function_call_output"]
            assert [c["call_id"] for c in calls] == [x["call_id"] for x in results]
            refs = [ref for x in results for ref in json.loads(x["output"])["references"]]
            output = [
                dict(
                    type="message",
                    role="assistant",
                    status="completed",
                    id="m",
                    content=[
                        dict(
                            type="output_text",
                            text=json.dumps(
                                {"references": ["HN", "DN"] if self.mode == "swap" else refs}
                                | ({"amount": "123"} if self.mode == "number" else {})
                            ),
                            annotations=[],
                        )
                    ],
                )
            ]
        return httpx.Response(
            200,
            json=dict(
                id="resp",
                created_at=0,
                object="response",
                model="synthetic",
                output=[] if self.mode == "refusal" else output,
                status="incomplete" if self.mode == "incomplete" else "completed",
                usage=dict(input_tokens=30, output_tokens=10, total_tokens=40),
            ),
        )

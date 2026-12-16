"""Operator diagnostics. Network access only with explicit paid smoke opt-in."""

import argparse
from datetime import date
from time import monotonic
from uuid import uuid4

from app.core.config import Settings

from .contracts import Answer, Evidence, Intent, Tool, fact
from .providers.client import FAILURES, RESERVE, OpenAIProvider, configuration, cost


def main() -> None:
    cli = argparse.ArgumentParser(description="Kiểm tra cấu hình trợ lý Thiên Tiến")
    cli.add_argument("--smoke", action="store_true", help="Gọi API thật, có thể phát sinh phí")
    cli.add_argument("--confirm-cost", action="store_true", help="Chấp nhận chi phí thử nghiệm")
    args = cli.parse_args()
    c = Settings()
    state = configuration(c)
    print("Chế độ", state, "· Đã cấu hình model" if c.llm_model.strip() else "· Chưa có model")
    price = cost(c, RESERVE, RESERVE)
    print("Đơn giá", c.llm_price_date if price is not None else "chưa xác định")
    if not args.smoke:
        return
    if not args.confirm_cost or state != "openai":
        cli.error("Chỉ dùng khi đã cho phép OpenAI và đồng ý trả phí với --confirm-cost.")
    if c.llm_daily_tokens < RESERVE or (
        c.llm_daily_usd is not None and (price is None or c.llm_daily_usd < price)
    ):
        cli.error("Hạn mức không đủ cho một lượt kiểm tra.")
    print("Đang thử có phí ngoài hội thoại bằng dữ liệu tổng hợp.")
    tool = Tool.STOCK
    provider = OpenAIProvider(c, monotonic() + 29)
    sample = Evidence(
        tool=tool,
        title="Kiểm tra",
        source="Dữ liệu giả",
        scope_applied="Mẫu",
        period="Mẫu",
        run_id=0,
        data_date=date(2000, 1, 1),
        data=[fact("inventory", "Tồn", 1)],
    )
    result = Answer(trace_id=uuid4(), outcome="answer", message="Mẫu", evidence=[sample])
    try:
        ok = provider.select(Intent(tools=[tool]), {tool}) == [tool] and provider.verify(result)
    except FAILURES:
        ok = False
    if not ok:
        raise SystemExit("Chưa xác minh được provider. Kiểm tra model, quyền và hạn mức.")
    print(
        ("OpenAI · Đã xác minh lời gọi công cụ và tham chiếu. Token vào/ra"),
        provider.usage.incoming,
        provider.usage.outgoing,
    )


if __name__ == "__main__":
    main()

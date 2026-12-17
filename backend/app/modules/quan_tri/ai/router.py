"""§12/13/19. Short transactions, server-side conversation state, no transcript logging."""

from datetime import UTC, date, datetime, timedelta
from decimal import DecimalException
from hashlib import sha256
from time import monotonic
from uuid import UUID, uuid4

from fastapi import APIRouter, Request
from sqlalchemy import delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import insert as upsert
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.errors import ApiError
from app.core.security.credentials import digest
from app.core.security.csrf import SESSION
from app.platform.audit.log import audit
from app.platform.auth.dependencies import DB, Current, current_user
from app.platform.permissions.policy import AuthContext

from ..pipeline import tables as t
from ..reports.repository import ZONE
from .answer import build
from .contracts import Answer, Feedback, Intent, Question, Stop, Tool
from .knowledge import VERSION as KNOWLEDGE
from .language import parse
from .policy import available, check_candidates
from .providers.client import (
    FAILURES,
    RESERVE,
    VERSION,
    LLMProvider,
    MockProvider,
    OpenAIProvider,
    configuration,
    cost,
)
from .storage import chat, messages
from .tools import locations, releases

router = APIRouter(prefix="/api/quan-tri/ai", tags=["assistant"])


def today() -> date:
    return datetime.now(ZONE).date()


def stale() -> ApiError:
    return ApiError(409, "CHAT_STALE", "Phiên, báo cáo hoặc hội thoại đã đổi. Hãy bắt đầu lại.")


def binding(request: Request, ctx: AuthContext) -> str:
    return sha256(
        repr(
            (
                digest(request.cookies[SESSION]),
                ctx.model_dump(),
                sorted(ctx.buyers),
                sorted(ctx.sellers),
            )
        ).encode()
    ).hexdigest()


def version(db: Session) -> tuple[int | None, ...]:
    return tuple(
        db.execute(
            select(
                *(
                    select(func.max(c)).scalar_subquery()
                    for c in (t.run.c.id, t.operation.c.id, t.run.c.published_at, t.history.c.id)
                )
            )
        ).one()
    )


def recheck(db: Session, request: Request, ctx: AuthContext) -> None:
    db.expire_all()
    if ctx != current_user(db, request):
        raise ApiError(403, "SCOPE_CHANGED", "Quyền đã thay đổi. Vui lòng mở lại trợ lý.")


def reserve(
    db: Session, ctx: AuthContext, ask: Question, trace: UUID, day: date, c: Settings, remote: bool
) -> bool:
    # Serialize quota decisions, including simultaneous requests on other workers.
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('assistant.daily'))"))
    m = messages.c
    if db.scalar(select(m.trace).where(m.user_id == ctx.user_id, m.request_id == ask.request_id)):
        raise ApiError(409, "DUPLICATE", "Yêu cầu này đã được tiếp nhận. Không gửi lại.")
    if (
        db.scalar(
            select(func.count()).select_from(messages).where(m.day == day, m.user_id == ctx.user_id)
        )
        or 0
    ) >= c.llm_daily_questions:
        raise Stop(
            "limited",
            "Đã hết hạn mức câu hỏi hôm nay. Bạn vẫn có thể xem các trang được cấp quyền.",
        )
    if remote:
        tokens, spend = db.execute(
            select(func.sum(m.reserved + m.tokens_in + m.tokens_out), func.sum(m.cost)).where(
                m.day == day
            )
        ).one()
        estimate = cost(c, RESERVE, RESERVE)
        remote = (tokens or 0) + RESERVE <= c.llm_daily_tokens and (
            c.llm_daily_usd is None
            or (estimate is not None and (spend or 0) + estimate <= c.llm_daily_usd)
        )
    db.execute(
        insert(messages).values(
            trace=trace,
            user_id=ctx.user_id,
            conversation=ask.conversation,
            request_id=ask.request_id,
            day=day,
            reserved=RESERVE if remote else 0,
            cost=cost(c, RESERVE, RESERVE) if remote else None,
            tokens_in=0,
            tokens_out=0,
            detail={"state": "pending"},
        )
    )
    db.commit()
    return remote


def previous(db: Session, ask: Question, bind: str, ctx: AuthContext) -> Intent | None:
    row = db.execute(select(chat).where(chat.c.id == ask.conversation)).first()
    if row is None:
        if ask.turn != 1:
            raise stale()
        return None
    if (
        row.user_id != ctx.user_id
        or row.binding != bind
        or ask.turn != row.turn + 1
        or row.expires_at <= datetime.now(UTC)
    ):
        raise stale()
    return Intent.model_validate(row.state) if row.state else None


def deadline_sql(db: Session, end: float) -> None:
    left = int((end - monotonic()) * 1000)
    if left <= 0:
        raise ApiError(503, "AI_TIMEOUT", "Chưa thể hoàn tất trong thời hạn. Hãy thu hẹp câu hỏi.")
    db.execute(text("SELECT set_config('statement_timeout',:v,true)"), {"v": str(min(left, 7000))})


def has_sources(db: Session, ctx: AuthContext, i: Intent) -> bool:
    """Resolve scope and availability locally before considering an external call."""
    targets = [(i.branch, i.day)]
    if i.compare_day or i.compare_branch:
        targets.append((i.compare_branch or i.branch, i.compare_day or i.day))
    for branch, day in targets:
        source = (
            releases(db, ctx, i.model_copy(update={"branch": branch})).get(day) if day else None
        )
        if not source or (Tool.STOCK in i.tools and not source.captured):
            return False
    return True


def clarify_movement(trace: UUID) -> Answer:
    return Answer(
        trace_id=trace,
        outcome="clarify",
        message="Bạn muốn xem doanh thu hoàn thành hay thu mua thuần? Hãy nêu lại kỳ và phạm vi.",
    )


@router.post("/ask")
def ask(body: Question, request: Request, db: DB, ctx: Current) -> Answer:
    try:
        return respond(body, request, db, ctx)
    except DBAPIError as exc:
        if getattr(exc.orig, "sqlstate", None) != "57014":
            raise
        db.rollback()
        raise ApiError(
            503, "AI_TIMEOUT", "Tra cứu quá thời gian. Hãy thu hẹp ngày, Kiot hoặc mã hàng."
        ) from None


def respond(body: Question, request: Request, db: Session, ctx: AuthContext) -> Answer:
    started = monotonic()
    end = started + 29
    deadline_sql(db, end)
    trace = uuid4()
    config: Settings = request.app.state.config
    allowed = available(ctx)
    if not allowed:
        audit(db, request, ctx.user_id, "ai.ask", result="denied")
        db.commit()
        raise ApiError(403, "FORBIDDEN", "Tài khoản của bạn không có quyền dùng trợ lý quản trị.")
    bind = binding(request, ctx)
    old = previous(db, body, bind, ctx)
    intent = None
    answer = None
    reason = ""
    mode = configuration(config)
    try:
        names, kiots = locations(db)
        last = db.scalar(select(func.max(t.run.c.data_date)).where(t.run.c.status == "PUBLISHED"))
        if not last:
            raise Stop("missing", "Chưa có dữ liệu được phát hành.")
        intent = parse(body, ctx, old, last, today(), names, kiots)
        check_candidates(ctx, intent, kiots)
    except Stop as stop:
        answer = Answer(
            trace_id=trace, outcome=stop.outcome, message=stop.message, reference=stop.reference
        )
        intent = None
    except (ValueError, DecimalException, OverflowError):
        answer = Answer(
            trace_id=trace,
            outcome="clarify",
            message="Hãy kiểm tra ngày, khoảng giá hoặc phạm vi. Nhập ngày dạng DD/MM/YYYY.",
        )
        intent = None
    wants = bool(
        intent
        and mode == "openai"
        and (
            config.llm_provider == "openai"
            or intent.uncertain
            or intent.explain
            or len(intent.tools) > 1
        )
    )
    stamp = None
    if intent and (wants or intent.movement):
        stamp = version(db)
        if not has_sources(db, ctx, intent):
            wants = False
            if intent.movement:
                answer = Answer(
                    trace_id=trace,
                    outcome="missing",
                    message="Chưa có bản phát hành hợp lệ cho ngày và phạm vi yêu cầu.",
                )
                intent = None
    try:
        remote = reserve(db, ctx, body, trace, today(), config, wants)
    except Stop as stop:
        audit(db, request, ctx.user_id, "ai.ask", result="limited")
        return Answer(
            trace_id=trace, outcome=stop.outcome, message=stop.message, next_turn=body.turn
        )
    if wants and not remote:
        reason = "budget"
    provider: LLMProvider = (
        OpenAIProvider(config, end, getattr(request.app.state, "ai_transport", None))
        if remote
        else MockProvider()
    )
    if intent is not None:
        try:
            intent.tools = provider.select(intent, allowed)
            if intent.tools in ([Tool.BUY], [Tool.SALE]):
                intent.buying = intent.tools == [Tool.BUY]
        except FAILURES:
            reason = "provider"
        if intent.movement and not intent.tools:
            answer = clarify_movement(trace)
            intent = None
    if intent is not None:
        deadline_sql(db, end)
        recheck(db, request, ctx)
        current = version(db)
        if stamp is not None and stamp != current:
            raise stale()
        stamp = current
        try:
            answer = build(db, request, ctx, intent, trace)
        except Stop as stop:
            answer = Answer(
                trace_id=trace, outcome=stop.outcome, message=stop.message, reference=stop.reference
            )
        db.commit()
        if remote and not reason and answer.evidence:
            try:
                if not provider.verify(answer):
                    reason = "references"
                else:
                    answer.provider = "openai"
            except FAILURES:
                reason = "response"
        deadline_sql(db, end)
        if version(db) != stamp:
            raise stale()
        if intent.movement and reason:
            answer = clarify_movement(trace)
            intent = None
    assert answer is not None
    deadline_sql(db, end)
    recheck(db, request, ctx)
    if answer.outcome == "clarify" and not answer.suggestions and intent is None:
        answer.suggestions = ["Tìm ghế còn tồn"]
        if Tool.SALE in allowed:
            answer.suggestions.append("Doanh thu lũy kế")
        if Tool.STOCK in allowed:
            answer.suggestions.append("Tồn kho")
    if reason:
        answer.notice = "Đang dùng chế độ cơ bản. " + (
            "Đã chạm hạn mức mô hình."
            if reason == "budget"
            else "Không xác minh được phản hồi của mô hình."
        )
        if answer.outcome == "answer":
            answer.outcome = "fallback"
    elif mode in {"missing_model", "missing_key", "internal_only"} and ctx.allows(
        "admin", "manage_connections"
    ):
        answer.notice = {
            "missing_model": "Thiếu cấu hình LLM_MODEL.",
            "missing_key": "Chưa cấp khóa API cho máy chủ.",
            "internal_only": "Chính sách giữ dữ liệu nội bộ đang bật.",
        }[mode]
    # Persist normalized filters only, never the original query, supplier/user text or answers.
    state = (
        intent.model_dump(mode="json", exclude={"names"})
        if intent and intent.tools != [Tool.GROUP] and answer.outcome != "deny"
        else {}
    )
    if answer.reference and "W001" in answer.reference:
        state = {"focus": "PRODUCT_GROUP_PENDING"}
    elif (
        answer.outcome == "deny"
        and old
        and old.tools in ([Tool.SALE], [Tool.BUY], [Tool.STOCK], [Tool.PLAN])
    ):
        # Keep only the last approved scope. A subsequent request must
        # still match the session binding and pass check_candidates again.
        state = old.model_dump(mode="json", exclude={"names"})
    elif answer.outcome == "deny" and old and old.tools == [Tool.SEARCH] and old.sku:
        # Keep only the previously authorized item for navigation, never the denied request.
        state = old.model_dump(mode="json", include={"day", "branch", "kiot", "sku", "tools"})
    values = dict(state=state, expires_at=datetime.now(UTC) + timedelta(minutes=20), turn=body.turn)
    stmt = upsert(chat).values(id=body.conversation, user_id=ctx.user_id, binding=bind, **values)
    if body.turn == 1:
        stmt = stmt.on_conflict_do_nothing()
    else:
        stmt = stmt.on_conflict_do_update(
            index_elements=[chat.c.id],
            set_=values,
            where=(chat.c.binding == bind) & (chat.c.turn == body.turn - 1),
        )
    if db.scalar(stmt.returning(chat.c.id)) is None:
        raise stale()
    u = provider.usage
    answer.next_turn = body.turn + 1
    # No response usage (e.g. timeout) cannot safely release the budget for another request.
    held = RESERVE if u.unknown else 0
    recorded = cost(config, u.incoming + held, u.outgoing + held) if u.calls else None
    info = {
        "provider": answer.provider,
        "model": config.llm_model if u.calls else None,
        "prompt": VERSION,
        "knowledge": KNOWLEDGE,
        "price_date": str(config.llm_price_date or ""),
        "requests": u.calls,
        "usage_unconfirmed": u.unknown,
        "intent": [t.value for t in intent.tools] if intent else [],
        "validation": "local" if not remote else reason or "checked",
        "fallback": reason,
        "cache": "knowledge" if answer.reference else "bypass",
        "tools": [x.tool.value for x in answer.evidence],
        "versions": [x.run_id for x in answer.evidence],
        "result": answer.outcome,
        "latency_ms": round((monotonic() - started) * 1000),
    }
    db.execute(
        update(messages)
        .where(messages.c.trace == trace)
        .values(
            reserved=held, cost=recorded, tokens_in=u.incoming, tokens_out=u.outgoing, detail=info
        )
    )
    db.execute(delete(chat).where(chat.c.expires_at < datetime.now(UTC)))
    db.execute(
        delete(messages).where(
            messages.c.day < today() - timedelta(days=max(1, config.llm_trace_days))
        )
    )
    audit(db, request, ctx.user_id, "ai.ask", result=answer.outcome, object_type="assistant")
    return answer


@router.post("/feedback")
def feedback(body: Feedback, request: Request, db: DB, ctx: Current) -> bool:
    if not available(ctx):
        raise ApiError(403, "FORBIDDEN", "Không có quyền phản hồi.")
    query = (
        update(messages)
        .where(messages.c.trace == body.trace_id, messages.c.user_id == ctx.user_id)
        .values(feedback=body.reason)
    )
    if db.scalar(query.returning(messages.c.trace)) is None:
        raise ApiError(404, "NO_TRACE", "Không tìm thấy lượt hỏi.")
    audit(db, request, ctx.user_id, "ai.feedback", object_type="assistant")
    return True

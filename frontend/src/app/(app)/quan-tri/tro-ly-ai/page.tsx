"use client";

import { useEffect, useRef, useState } from "react";
import { Icon } from "@/components/icon";
import { useUser } from "@/components/session";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { reportsAllowed } from "@/lib/report";

type Question = Schema["Question"];
type Answer = Schema["Answer"];
type Exchange = { question: string; answer: Answer };

function context(): Pick<Question, "page" | "day" | "branch"> {
  const params = new URLSearchParams(
    typeof window === "undefined" ? "" : location.search,
  );
  const page = params.get("page");
  if (page !== "plans" && page !== "report" && page !== "products")
    return { branch: "" };
  return { page, day: params.get("day"), branch: params.get("branch") || "" };
}

import { destination } from "@/lib/destinations";
function Source({ url, text }: { url?: string | null; text: string }) {
  const viewer = useUser();
  return url &&
    destination(viewer, url) &&
    ((viewer.role === "ceo" && /^\/tong-quan(\/thang)?(\?|$)/.test(url)) ||
      /^\/quan-tri\/(bao-cao-ceo|ke-hoach|hang-hoa|chat-luong|phan-loai)(\?|$)/.test(
        url,
      )) ? (
    <a
      className="font-semibold text-teal-800 underline-offset-4 hover:underline"
      href={url}
      target="_blank"
      rel="noopener noreferrer"
    >
      {text} ↗
    </a>
  ) : (
    <>{text}</>
  );
}

function Result({ item }: { item: Schema["Evidence"] }) {
  const rows = item.rows ?? [];
  const columns = [
    ...new Set(rows.flatMap((row) => row.data.map((f) => f.label))),
  ];
  return (
    <section className="mt-4 min-w-0 rounded-xl border border-slate-200 bg-white">
      <header className="flex flex-wrap items-center justify-between gap-1 rounded-t-xl bg-slate-50 px-4 py-3 text-sm">
        <h3 className="font-semibold">
          {item.title} · {item.scope_applied}
        </h3>
        <span className="text-slate-600">{item.period}</span>
      </header>
      {!!item.data?.length && (
        <dl className="grid gap-x-5 gap-y-3 p-4 tabular-nums sm:grid-cols-2 xl:grid-cols-3">
          {item.data.map((f) => (
            <div key={f.key}>
              <dt className="text-sm text-slate-600">{f.label}</dt>
              <dd
                className={
                  "font-semibold " +
                  (f.formatted.startsWith("-") ? "text-red-800" : "")
                }
              >
                {f.formatted}
              </dd>
            </div>
          ))}
        </dl>
      )}
      {rows.length === 1 && item.tool === "search_products" ? (
        <div className="mx-4 mb-4 border-t border-slate-100 pt-3 text-sm">
          <Source url={rows[0].href} text={rows[0].label} />
          <dl className="mt-3 space-y-1">
            {rows[0].data.map((f) => (
              <div
                key={f.key}
                className="flex flex-wrap justify-between gap-x-2"
              >
                <dt className="text-slate-600">{f.label}</dt>
                <dd className="font-semibold tabular-nums">{f.formatted}</dd>
              </div>
            ))}
          </dl>
        </div>
      ) : (
        rows.length > 0 && (
          <>
            <p className="px-4 pt-2 pb-1 text-xs text-slate-600">
              <span className="hidden sm:inline">
                Cuộn trong bảng để xem thêm cột và dòng
              </span>
              <span className="sm:hidden">Cuộn xuống để xem thêm kết quả</span>
            </p>
            <div
              className="max-h-96 overflow-auto overscroll-x-contain"
              tabIndex={0}
              role="region"
              aria-label={item.title}
            >
              <table className="grid-table tabular-nums max-sm:block">
                <thead className="sticky top-0 bg-slate-50 max-sm:sr-only">
                  <tr>
                    <th scope="col">Chi tiết</th>
                    {columns.map((c) => (
                      <th
                        key={c}
                        scope="col"
                        className="whitespace-nowrap text-right"
                      >
                        {c}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="max-sm:block">
                  {rows.map((r, j) => (
                    <tr
                      key={j}
                      className="max-sm:block max-sm:border-b max-sm:border-slate-200 max-sm:pb-2"
                    >
                      <td className="wrap-anywhere sm:min-w-48 sm:max-w-80 max-sm:block max-sm:border-none max-sm:pb-2">
                        <Source url={r.href} text={r.label} />
                      </td>
                      {columns.map((c) => (
                        <td
                          className="text-right sm:whitespace-nowrap max-sm:flex max-sm:flex-wrap max-sm:justify-between max-sm:gap-x-1 max-sm:border-none max-sm:py-1"
                          key={c}
                        >
                          <span
                            aria-hidden="true"
                            className="text-left text-slate-600 sm:hidden"
                          >
                            {c}
                          </span>
                          <span className="ml-auto">
                            {r.data.find((f) => f.label === c)?.formatted ??
                              "—"}
                          </span>
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )
      )}
      {!!item.warnings?.length && (
        <ul className="space-y-1 bg-amber-50 px-4 py-3 text-sm text-amber-950">
          {item.warnings.map((s, j) => (
            <li key={j}>{s}</li>
          ))}
        </ul>
      )}
      <footer className="flex flex-wrap justify-between gap-2 border-t border-slate-200 p-3 text-sm text-slate-600">
        <span>
          {item.source} · Ngày dữ liệu {formatDate(item.data_date)} · Bản #
          {item.run_id}
        </span>
        {item.href && <Source url={item.href} text="Mở nguồn" />}
      </footer>
    </section>
  );
}
function Rate({ trace }: { trace: string }) {
  const [state, set] = useState("");
  async function send(reason: Schema["Feedback"]["reason"]) {
    set("Đang gửi…");
    try {
      const { data, error } = await api.POST("/api/quan-tri/ai/feedback", {
        body: { trace_id: trace, reason },
      });
      set(data ? "Đã ghi nhận" : message(error));
    } catch {
      set("Chưa gửi được phản hồi.");
    }
  }
  return (
    <div className="mt-3 flex flex-wrap items-center gap-2 text-sm text-slate-600">
      <select
        className="max-w-full cursor-pointer rounded border border-slate-300 p-2"
        aria-label="Đánh giá câu trả lời"
        defaultValue=""
        disabled={state === "Đang gửi…"}
        onChange={(e) => {
          void send(e.target.value as Schema["Feedback"]["reason"]);
          e.target.value = "";
        }}
      >
        <option value="" disabled>
          Gửi phản hồi
        </option>
        <option value="helpful">Hữu ích</option>
        <option value="intent">Hiểu sai câu hỏi</option>
        <option value="numbers">Cần kiểm tra số liệu</option>
        <option value="scope">Sai phạm vi</option>
        <option value="unclear">Chưa rõ cách giải thích</option>
      </select>
      <span role="status">{state}</span>
      <details>
        <summary className="cursor-pointer">Mã tra cứu</summary>
        {trace}
      </details>
    </div>
  );
}

export default function Assistant() {
  const user = useUser();
  const [origin] = useState(context);
  const [turns, show] = useState<Exchange[]>([]);
  const [text, edit] = useState("");
  const [pending, wait] = useState("");
  const [error, fail] = useState("");
  const [restart, reset] = useState(false);
  const current = useRef<AbortController | null>(null);
  const input = useRef<HTMLTextAreaElement>(null);
  const conversation = useRef("");
  const retry = useRef<Question | null>(null);
  const last = turns.at(-1)?.answer;
  useEffect(
    () => () => {
      current.current?.abort();
      current.current = null;
    },
    [],
  );
  useEffect(() => {
    if (last)
      document
        .getElementById(last.trace_id)
        ?.scrollIntoView({ block: "start" });
  }, [last]);
  if (!user.scope.modules?.includes("quan_tri"))
    return (
      <p role="alert">Tài khoản chưa được cấp quyền dùng trợ lý quản trị.</p>
    );
  const ideas = ["Tìm bàn còn tồn", "Tìm ghế giá từ 1 đến 3 triệu"];
  if (reportsAllowed(user))
    ideas.unshift(
      "Tóm tắt báo cáo CEO",
      "Tồn kho theo chi nhánh",
      "Doanh thu lũy kế",
      "Ngày dữ liệu gần nhất",
    );
  if (user.scope.flags?.see_plan && reportsAllowed(user))
    ideas.unshift("Tiến độ kế hoạch bán");
  if (user.scope.flags?.manage_rules) ideas.push("Gợi ý nhóm cho máy giặt");
  if (user.scope.flags?.see_purchase) ideas.push("Thu mua thuần");
  if (user.scope.seller_scope === "SELF") ideas.push("Doanh số của tôi");
  const options = last?.suggestions?.length ? last.suggestions : ideas;
  function cancel() {
    current.current?.abort();
    current.current = null;
    wait("");
    edit(pending);
    reset(true);
    fail(
      "Đã dừng hiển thị câu trả lời. Hãy tạo hội thoại mới trước khi gửi tiếp để tránh nhầm ngữ cảnh.",
    );
  }
  function fresh() {
    current.current?.abort();
    current.current = null;
    conversation.current = "";
    retry.current = null;
    show([]);
    wait("");
    fail("");
    edit("");
    reset(false);
    input.current?.focus();
  }
  async function ask(value: string) {
    const question = value.trim();
    if (!question || current.current || restart) return;
    const controller = new AbortController();
    current.current = controller;
    const deadline = window.setTimeout(() => {
      if (current.current !== controller) return;
      current.current = null;
      controller.abort();
      wait("");
      edit(question);
      reset(true);
      fail(
        "Đã chờ 30 giây. Hãy bắt đầu hội thoại mới và thu hẹp phạm vi tra cứu.",
      );
    }, 30_000);
    wait(question);
    fail("");
    edit("");
    try {
      conversation.current ||= crypto.randomUUID();
      const body =
        retry.current?.question === question
          ? retry.current
          : {
              ...origin,
              question,
              conversation: conversation.current,
              turn: last?.next_turn ?? 1,
              request_id: crypto.randomUUID(),
            };
      retry.current = body;
      const { data, error, response } = await api.POST("/api/quan-tri/ai/ask", {
        body,
        signal: controller.signal,
      });
      if (controller.signal.aborted) return;
      if (!data) {
        if (response.status === 409) reset(true);
        fail(message(error));
        edit(question);
        return;
      }
      retry.current = null;
      show((old) => [...old, { question, answer: data }]);
    } catch {
      if (!controller.signal.aborted) {
        edit(question);
        fail("Chưa nhận được kết quả. Kiểm tra kết nối rồi thử lại.");
      }
    } finally {
      window.clearTimeout(deadline);
      if (current.current === controller) {
        current.current = null;
        wait("");
        input.current?.focus({ preventScroll: true });
      }
    }
  }
  return (
    <article className="mx-auto max-w-4xl min-w-0 space-y-5 wrap-anywhere pb-6">
      <header className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="flex items-center gap-2 text-xl font-bold">
            <Icon name="chat" size={24} />
            Trợ lý AI
          </h1>
          <p className="mt-1 text-sm text-slate-600">
            Tra cứu theo quyền của bạn · Chỉ đọc
          </p>
        </div>
        <button className="secondary" onClick={fresh}>
          + Hội thoại mới
        </button>
      </header>
      {origin.page && origin.day && (
        <p className="text-sm text-slate-700">
          Từ{" "}
          {origin.page === "plans"
            ? "Kế hoạch tháng"
            : origin.page === "report"
              ? "Báo cáo CEO"
              : "Hàng hóa"}{" "}
          ·{" "}
          {origin.page === "plans"
            ? formatDate(origin.day).slice(3)
            : formatDate(origin.day)}{" "}
          {origin.branch}
        </p>
      )}
      {!turns.length && !pending && (
        <div className="rounded-2xl border border-teal-100 bg-teal-50 px-5 py-5">
          <h2 className="text-lg font-semibold text-teal-950">
            Bạn muốn kiểm tra điều gì?
          </h2>
          <p className="mt-1 text-sm text-teal-900">
            Nêu ngày, chi nhánh hoặc mã hàng. Khi chưa chọn ngày, trợ lý dùng
            bản phát hành gần nhất. Bạn có thể hỏi tiếp để thu hẹp kết quả.
          </p>
        </div>
      )}
      {turns.map(({ question, answer: a }) => (
        <section
          className="scroll-mt-20 space-y-3"
          id={a.trace_id}
          key={a.trace_id}
        >
          <p className="ml-auto w-fit max-w-[92%] rounded-2xl rounded-br-sm bg-teal-800 px-4 py-3 whitespace-pre-wrap text-white">
            {question}
          </p>
          <div className="rounded-2xl rounded-tl-sm border border-slate-200 bg-white p-3 shadow-xs sm:p-5">
            <span className="mb-2 block text-xs font-semibold text-teal-800">
              {a.provider === "openai"
                ? "Đang dùng OpenAI"
                : "Chế độ cơ bản · Mô phỏng"}
            </span>
            <h2 className="text-lg font-semibold text-balance">{a.message}</h2>
            {a.notice && <p className="mt-2 text-amber-900">{a.notice}</p>}
            {a.reference && (
              <p className="mt-2 text-sm text-slate-600">{a.reference}</p>
            )}
            {a.evidence?.map((e, j) => (
              <Result item={e} key={j} />
            ))}
            <Rate trace={a.trace_id} />
          </div>
        </section>
      ))}
      <div className="sr-only" role="status">
        {pending ? "Đang tra cứu" : last?.message}
      </div>
      {pending ? (
        <p className="flex flex-wrap items-center justify-between gap-2 font-medium text-teal-800">
          Đang tra cứu…
          <button className="secondary" onClick={cancel}>
            Hủy
          </button>
        </p>
      ) : (
        !restart && (
          <div className="flex flex-wrap gap-2">
            {options.map((q) => (
              <button
                key={q}
                className="secondary text-left"
                onClick={() => ask(q)}
              >
                {q}
              </button>
            ))}
          </div>
        )
      )}
      {error && (
        <p role="alert" className="rounded-lg bg-amber-50 p-3 text-amber-950">
          {error}{" "}
          {restart ? (
            <button className="secondary" onClick={fresh}>
              Bắt đầu lại
            </button>
          ) : (
            <button className="secondary" onClick={() => ask(text)}>
              Thử lại
            </button>
          )}
        </p>
      )}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void ask(text);
        }}
        className="rounded-xl border border-slate-300 bg-white p-3 shadow-md"
      >
        <textarea
          className="mb-2 block w-full resize-y rounded-lg p-2 text-base focus:outline-2 focus:outline-teal-700"
          ref={input}
          aria-label="Câu hỏi"
          placeholder="Hỏi về dữ liệu Thiên Tiến…"
          rows={2}
          maxLength={600}
          readOnly={!!pending || restart}
          value={text}
          onChange={(e) => edit(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              void ask(text);
            }
          }}
        />
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs text-slate-600">
            Shift + Enter để xuống dòng · Không nhập thông tin riêng tư
          </span>
          <button
            className="button"
            disabled={!text.trim() || !!pending || restart}
          >
            Gửi câu hỏi
          </button>
        </div>
      </form>
    </article>
  );
}

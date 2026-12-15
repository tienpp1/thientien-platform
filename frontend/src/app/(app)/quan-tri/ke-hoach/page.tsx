"use client";
import { flushSync } from "react-dom";
import { useEffect, useState, useRef, type ChangeEvent } from "react";
import { api, message, type Schema } from "@/lib/api";
import { cellKey, labels, measures, parseMoney, type Row } from "@/lib/plan";
import {
  Title,
  Modal,
  Loading,
  useRead,
  id,
  dateLabel,
  number,
  timeLabel,
  download,
} from "../shared";
import { useUser } from "@/components/session";

const money = (n: bigint | null) =>
  n === null ? "—" : number(n.toString()) + " ₫";
const toAmount = (r: Row) => [
  cellKey(r),
  r.amount === null ? "" : number(r.amount),
];
function Amount({
  label,
  value,
  set,
  editable,
}: {
  label: string;
  value: string;
  set: (v: string) => void;
  editable: boolean;
}) {
  const valid = parseMoney(value) !== null;
  if (!editable) return <strong className="block">{value || "—"}</strong>;
  return (
    <label>
      {label}
      <input
        className="money"
        inputMode="numeric"
        autoComplete="off"
        placeholder="Chưa nhập"
        value={value}
        aria-invalid={!valid}
        aria-label={label}
        onChange={(e) => {
          const el = e.currentTarget;
          const input = e.nativeEvent as InputEvent;
          const raw = el.value;
          if (
            valid &&
            value.includes(".") &&
            (input.inputType?.startsWith("delete") ||
              (input.inputType === "insertText" &&
                /^[0-9]$/.test(input.data || "")))
          ) {
            const offset = raw
              .slice(0, el.selectionStart ?? raw.length)
              .replaceAll(".", "").length;
            flushSync(() => set(raw.replaceAll(".", "")));
            el.setSelectionRange(offset, offset);
          } else set(raw);
        }}
        onBlur={(e) => {
          const n = parseMoney(e.target.value);
          if (n !== null) set(n ? number(n) : "");
        }}
      />
      {!valid && (
        <small role="alert" className="negative">
          Nhập số nguyên đồng không âm, tối đa 18 chữ số.
        </small>
      )}
    </label>
  );
}
function History({
  month,
  branches,
  close,
}: {
  month: string;
  branches: Record<string, string>;
  close: () => void;
}) {
  const [offset, step] = useState(0);
  const result = useRead(String(offset), (signal) =>
    api.GET("/api/plans/history", {
      signal,
      params: { query: { month, offset } },
    }),
  );
  return (
    <Modal title={"Lịch sử · " + dateLabel(month).slice(3)} close={close}>
      {result.value ? (
        <>
          {!result.value.length && <p>Chưa có thay đổi trong kỳ.</p>}
          {result.value.map((r, i) => (
            <div key={i} className="line">
              <strong>
                {branches[r.branch]} · {r.name || "Chi nhánh"} ·{" "}
                {labels[r.segment]}
              </strong>
              <div>
                {number(r.before)} → <b>{number(r.amount)} đ</b>
              </div>
              <small>
                {r.actor} · {timeLabel(r.at)} · Lần lưu #{r.change}
              </small>
            </div>
          ))}
          <div className="controls">
            <button
              className="secondary"
              onClick={() => step(offset - 100)}
              disabled={!offset}
            >
              Mới hơn
            </button>
            <button
              className="secondary"
              onClick={() => step(offset + 100)}
              disabled={result.value.length < 100}
            >
              Cũ hơn
            </button>
          </div>
        </>
      ) : (
        <Loading {...result} />
      )}
    </Modal>
  );
}

export default function Plans() {
  const [month, choose] = useState("");
  const [notice, tell] = useState("");
  const result = useRead(month, (signal) =>
    api.GET("/api/plans", {
      signal,
      params: { query: { month: month || undefined } },
    }),
  );
  if (!result.value) return <Loading {...result} />;
  return (
    <Editor
      key={result.value.revision}
      grid={result.value}
      notice={notice}
      change={(m) => {
        choose(m);
        tell("");
      }}
      refresh={(msg) => {
        tell(msg);
        result.refresh();
      }}
    />
  );
}

function Editor({
  grid,
  change,
  refresh,
  notice,
}: {
  grid: Schema["Grid"];
  change: (m: string) => void;
  refresh: (s: string) => void;
  notice: string;
}) {
  const { branches, rows, revision, month, editable } = grid;
  const user = useUser();
  const [branch, select] = useState(Object.keys(branches)[0]);
  const [role, tab] = useState<"BUYER" | "SELLER">("SELLER");
  const [data, update] = useState<Record<string, string>>(() =>
    Object.fromEntries(
      rows.map((r) => [cellKey(r), r.amount === null ? "" : number(r.amount)]),
    ),
  );
  const [modal, show] = useState("");
  const [error, fail] = useState("");
  const [info, tell] = useState(notice);
  const [busy, wait] = useState(false);
  const file = useRef<HTMLInputElement>(null);
  const key = useRef("");
  const saved = useRef(false);
  const changed = rows.filter(
    (r) => parseMoney(data[cellKey(r)]) !== (r.amount ?? ""),
  );
  const dirty = changed.length > 0;
  const invalid = changed.filter((r) => parseMoney(data[cellKey(r)]) === null);
  const current = measures(rows, branch, role, data);
  // Giữ dòng đang nhập đến khi người dùng tắt bộ lọc hoặc lưu.
  const [missing, filter] = useState<Set<string>>();
  const shown = missing
    ? current.people.filter((r) => missing.has(cellKey(r)))
    : current.people;
  const locked = useRef(false);
  useEffect(() => {
    if (!dirty) return;
    const unload = (e: BeforeUnloadEvent) => {
      if (!saved.current) e.preventDefault();
    };
    const click = (e: MouseEvent) => {
      if (
        e.target instanceof Element &&
        e.target.closest("a[href]") &&
        !confirm("Rời trang và bỏ các thay đổi chưa lưu?")
      ) {
        e.preventDefault();
        e.stopPropagation();
      }
    };
    window.addEventListener("beforeunload", unload);
    document.addEventListener("click", click, true);
    return () => {
      window.removeEventListener("beforeunload", unload);
      document.removeEventListener("click", click, true);
    };
  }, [dirty]);
  function discard() {
    return !dirty || confirm("Bỏ các thay đổi chưa lưu trong kỳ này?");
  }
  function edit(values: Record<string, string>) {
    if (locked.current) return;
    key.current = "";
    update(values);
    tell("");
    fail("");
  }
  async function save() {
    if (locked.current) return;
    locked.current = true;
    wait(true);
    fail("");
    try {
      key.current ||= id();
      const r = await api.POST("/api/plans", {
        body: {
          month,
          revision,
          request_id: key.current,
          changes: changed.map((r) => ({
            level: r.level,
            segment: r.segment,
            name: r.name,
            branch: r.branch,
            amount: parseMoney(data[cellKey(r)]) || null,
          })),
        },
      });
      if (!r.data) throw r.error;
      saved.current = true;
      refresh(
        "Đã lưu kế hoạch #" +
          r.data.change +
          ". Kế hoạch có hiệu lực cho lần phát hành tiếp theo. Bản đã phát hành giữ nguyên.",
      );
    } catch (e) {
      fail(message(e));
      show("");
      locked.current = false;
      wait(false);
    }
  }
  async function preview(event: ChangeEvent<HTMLInputElement>) {
    const f = event.target.files?.[0];
    event.target.value = "";
    if (!f) return;
    if (f.size > 2_000_000) {
      fail("Chọn mẫu .xlsx tối đa 2 MB.");
      return;
    }
    if (!discard()) return;
    wait(true);
    fail("");
    try {
      const content = await new Promise<string>((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(String(reader.result).split(",")[1]);
        reader.onerror = reject;
        reader.readAsDataURL(f);
      });
      const r = await api.POST("/api/plans/preview", {
        body: { content, month, revision },
      });
      if (!r.data) throw r.error;
      edit(
        Object.fromEntries(
          rows.map((row, i) => [
            cellKey(row),
            r.data[i].amount == null ? "" : number(r.data[i].amount),
          ]),
        ),
      );
      tell("Đã đọc mẫu. Kiểm tra thay đổi trước khi lưu.");
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  const field = (r: Row, label: string) => (
    <Amount
      label={label}
      value={data[cellKey(r)]}
      set={(v) => edit({ ...data, [cellKey(r)]: v })}
      editable={editable}
    />
  );
  const segments = ["SALE_OLD", "SALE_NEW", "BUY_OLD", "BUY_NEW"] as const;
  const totals = segments.map((s) => {
    const values = rows
      .filter((r) => r.segment === s)
      .map((r) => parseMoney(data[cellKey(r)]));
    return values.every(Boolean)
      ? values.reduce((n, v) => n + BigInt(v!), 0n)
      : null;
  });
  const prev = rows.some((r) => r.previous != null);
  return (
    <>
      <Title
        title="Kế hoạch tháng"
        intro="Đơn vị đồng · Để trống khi chưa giao kế hoạch. Số 0 là chỉ tiêu đã nhập."
      >
        <label>
          Tháng kế hoạch
          <input
            type="month"
            value={month.slice(0, 7)}
            disabled={busy}
            onChange={(e) => {
              if (/^\d{4}-\d{2}$/.test(e.target.value) && discard())
                change(e.target.value + "-01");
            }}
          />
        </label>
        {editable && (
          <button className="secondary" onClick={() => show("history")}>
            Lịch sử
          </button>
        )}
      </Title>
      {info && (
        <p className="notice" role="status">
          {info}
        </p>
      )}
      {error && (
        <p className="notice danger" role="alert">
          {error}{" "}
          <button
            className="secondary"
            onClick={() => {
              if (discard()) refresh("");
            }}
          >
            Tải lại
          </button>
        </p>
      )}
      <fieldset disabled={busy} className="min-w-0">
        {editable && (
          <div className="controls">
            <button
              className="secondary"
              disabled={!prev}
              onClick={() => show("copy")}
            >
              Sao chép tháng trước
            </button>
            {user.scope.flags?.export_data && (
              <button
                className="secondary"
                onClick={async () => {
                  try {
                    await download(
                      await api.GET("/api/plans/template", {
                        params: { query: { month } },
                        parseAs: "blob",
                      }),
                      "ke-hoach-" + month.slice(0, 7),
                    );
                  } catch (e) {
                    fail(message(e));
                  }
                }}
              >
                Tải mẫu Excel
              </button>
            )}
            <input
              type="file"
              hidden
              ref={file}
              accept=".xlsx"
              aria-label="Tệp kế hoạch"
              onChange={preview}
            />
            <button className="secondary" onClick={() => file.current?.click()}>
              Nhập Excel
            </button>
          </div>
        )}
        <section className="panel">
          <div className="between">
            <h2>Kế hoạch chi nhánh</h2>
            <span className="badge">
              {Object.keys(branches).length} chi nhánh
            </span>
          </div>
          <div className="fields plan-branches">
            {Object.entries(branches).map(([code, name]) => (
              <button
                key={code}
                type="button"
                aria-pressed={branch === code}
                onClick={() => {
                  select(code);
                  filter(undefined);
                }}
              >
                <strong>{name}</strong>
                <small>
                  {
                    rows.filter(
                      (r) =>
                        r.level === "BRANCH" &&
                        r.branch === code &&
                        data[cellKey(r)],
                    ).length
                  }{" "}
                  / 4 chỉ tiêu đã nhập
                </small>
              </button>
            ))}
          </div>
          <div className="fields mt-4">
            {segments.map((s) => {
              const r = rows.find(
                (row) => row.segment === s && row.branch === branch,
              )!;
              return (
                <div key={s}>
                  {!editable && <small>{labels[s]}</small>}
                  {field(r, labels[s])}
                </div>
              );
            })}
          </div>
          <div className="totals">
            {["Bán hàng", "Thu mua"].map((label, i) => (
              <div key={label}>
                <small>
                  {label} ·{" "}
                  {user.scope.branch_codes == null
                    ? "Toàn công ty"
                    : "Trong phạm vi"}
                </small>
                <strong>
                  {money(
                    totals[i * 2] === null || totals[i * 2 + 1] === null
                      ? null
                      : totals[i * 2]! + totals[i * 2 + 1]!,
                  )}
                </strong>
              </div>
            ))}
          </div>
          <small>
            Tổng chỉ hiển thị khi đã đủ cả hàng cũ và hàng mới cho từng chi
            nhánh.
          </small>
        </section>
        <section className="panel">
          <h2>Phân bổ nhân viên · {branches[branch]}</h2>
          <div className="tabs">
            {(["SELLER", "BUYER"] as const).map((r) => (
              <button
                key={r}
                aria-pressed={role === r}
                onClick={() => {
                  tab(r);
                  filter(undefined);
                }}
              >
                {r === "SELLER" ? "Bán hàng" : "Thu mua cũ"}
              </button>
            ))}
          </div>
          <p>
            {role === "SELLER"
              ? "Đối chiếu với tổng kế hoạch bán hàng cũ và mới."
              : "Chỉ đối chiếu với kế hoạch thu mua hàng cũ."}{" "}
            KPI dùng kế hoạch chi nhánh.
          </p>
          <div className="totals">
            <div>
              <small>Chi nhánh</small>
              <strong>{money(current.target)}</strong>
            </div>
            <div>
              <small>Đã phân bổ</small>
              <strong>{money(current.assigned)}</strong>
            </div>
            <div>
              <small>Chưa được giao</small>
              <strong>
                {current.missing.length} / {current.people.length}
              </strong>
            </div>
          </div>
          <div
            role="status"
            className={"notice " + (current.delta ? "warn" : "")}
          >
            {current.delta == null
              ? "Chưa đủ kế hoạch để đối chiếu."
              : current.delta === 0n
                ? "Phân bổ khớp kế hoạch chi nhánh."
                : (current.delta > 0n ? "Phân bổ vượt " : "Còn thiếu ") +
                  money(current.delta > 0n ? current.delta : -current.delta) +
                  (editable ? ". Có thể lưu chênh lệch." : ".")}
          </div>
          <button
            className="text-action"
            onClick={() =>
              filter(
                missing ? undefined : new Set(current.missing.map(cellKey)),
              )
            }
          >
            {missing ? "Xem tất cả nhân viên" : "Chỉ xem người chưa được giao"}
          </button>
          <div className="plan-people">
            {shown.map((r) => (
              <div key={cellKey(r)} className="line">
                {!editable && <span>{r.name}</span>}
                {field(r, r.name)}
              </div>
            ))}
          </div>
          {!shown.length && (
            <p className="empty">Không có nhân viên phù hợp.</p>
          )}
        </section>
      </fieldset>
      {editable && (
        <div className="save-bar" data-dirty={dirty}>
          <span role="status">
            {busy
              ? "Đang xử lý…"
              : invalid.length
                ? "Kiểm tra " +
                  invalid[0].branch +
                  " · " +
                  (invalid[0].name || labels[invalid[0].segment])
                : dirty
                  ? changed.length + " thay đổi chưa lưu"
                  : "Chưa có thay đổi"}
          </span>
          <div className="controls">
            <button
              className="secondary"
              disabled={busy || !dirty}
              onClick={() => {
                if (discard()) edit(Object.fromEntries(rows.map(toAmount)));
              }}
            >
              Hoàn tác
            </button>
            <button
              className="button"
              disabled={busy || !dirty || !!invalid.length}
              onClick={() => show("save")}
            >
              Lưu kế hoạch
            </button>
          </div>
        </div>
      )}
      {modal === "history" && (
        <History month={month} branches={branches} close={() => show("")} />
      )}
      {modal === "copy" && (
        <Modal title="Sao chép tháng trước" close={() => show("")}>
          <p>
            Thay các ô có kế hoạch ở tháng trước, giữ các ô còn lại. Bạn vẫn cần
            kiểm tra và lưu.
          </p>
          <button
            className="button"
            onClick={() => {
              edit({
                ...data,
                ...Object.fromEntries(
                  rows
                    .filter((r) => r.previous !== null)
                    .map((r) => [cellKey(r), number(r.previous)]),
                ),
              });
              show("");
            }}
          >
            Sao chép vào lưới
          </button>
        </Modal>
      )}
      {modal === "save" && (
        <Modal
          title={"Xác nhận lưu tháng " + dateLabel(month).slice(3)}
          close={() => show("")}
          busy={busy}
        >
          <p>
            Kiểm tra tất cả chi nhánh có thay đổi. Ô trống sẽ gỡ chỉ tiêu khỏi
            kỳ.
          </p>
          {Object.entries(branches).flatMap(([code, name]) =>
            (["SELLER", "BUYER"] as const).map((type) => {
              if (
                !changed.some(
                  (r) =>
                    r.branch === code &&
                    (r.level === type || r.level === "BRANCH"),
                )
              )
                return null;
              const { delta } = measures(rows, code, type, data);
              if (delta === 0n) return null;
              return (
                <p key={code + type} className="notice warn">
                  {name} · {type === "SELLER" ? "Bán hàng" : "Thu mua cũ"} ·{" "}
                  {delta == null
                    ? "Chưa đủ kế hoạch để đối chiếu"
                    : delta > 0n
                      ? "Vượt " + money(delta)
                      : "Thiếu " + money(-delta)}
                </p>
              );
            }),
          )}
          {changed.map((r) => (
            <div className="line" key={cellKey(r)}>
              <strong>
                {branches[r.branch]} · {r.name || labels[r.segment]}
              </strong>
              <p>
                {number(r.amount)} → {number(parseMoney(data[cellKey(r)]))} đ
              </p>
            </div>
          ))}
          <button className="button" onClick={save} disabled={busy}>
            {busy ? "Đang lưu…" : "Xác nhận lưu"}
          </button>
        </Modal>
      )}
    </>
  );
}

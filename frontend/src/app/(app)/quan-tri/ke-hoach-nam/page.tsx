"use client";
import { ExecutiveScroll } from "@/components/executive-scroll";
import { useEffect, useState, useRef } from "react";
import { api, message, type Schema } from "@/lib/api";
import { ratio } from "@/lib/annual";
import { parseMoney } from "@/lib/plan";
import { formatDate, formatNumber as amount } from "@/lib/format";
import { Loading, id, timeLabel, useRead } from "../shared";
import "../../tong-quan/summary.css";

type Plan = Schema["Plan"];
type Edit = Schema["Edit"];
const codes = ["DN", "HN", "QN", "HCM"] as const;
const labels = ["Bán cũ", "Bán mới", "Mua cũ", "Mua mới"];
const months = Array.from({ length: 12 }, (_, i) => i + 1);
const fields = {
  sale: "Tổng bán",
  buy: "Tổng mua",
  sale_old: "Bán cũ",
  sale_new: "Bán mới",
  buy_old: "Mua cũ",
  buy_new: "Mua mới",
  margin: "LNG",
  sale_avg: "Bán TB/tháng",
  buy_avg: "Mua TB/tháng",
  cell: "Từng ô",
};
function total(p: Plan, b: string, m = 0) {
  const row = [0, 0, 0, 0];
  p.cells.forEach((v, i) => {
    if ((!b || codes[Math.floor(i / 12)] === b) && (!m || m === (i % 12) + 1))
      v.forEach((n, k) => (row[k] += n));
  });
  const s = row[0] + row[1],
    buy = row[2] + row[3];
  return { row, s, buy, lng: s - buy };
}
function parse(raw: string, pct: boolean) {
  const clean = raw.trim().replace(/^-/, "");
  if (pct && !/^\d+([.,]\d{1,2})?$/.test(clean))
    throw Error("Nhập tỷ lệ với tối đa hai số thập phân.");
  const [w, f = ""] = clean.split(/[.,]/);
  const v = pct ? w + f.padEnd(2, "0") : parseMoney(clean);
  if (!v || v.length > 13)
    throw Error("Nhập tiền nguyên đồng, tối đa 13 chữ số.");
  return Number(v) * (raw.trim().startsWith("-") ? -1 : 1);
}
export default function Annual() {
  const [year, set] = useState(
    () =>
      Number(
        typeof window !== "undefined" &&
          new URLSearchParams(location.search).get("year"),
      ) ||
      Number(
        new Date().toLocaleDateString("en", {
          year: "numeric",
          timeZone: "Asia/Ho_Chi_Minh",
        }),
      ),
  );
  const read = useRead(String(year), (signal) =>
    api.GET("/api/executive/years", { params: { query: { year } }, signal }),
  );
  const [notice, tell] = useState("");
  if (!read.value) return <Loading {...read} />;
  return (
    <Editor
      key={year}
      book={read.value}
      notice={notice}
      choose={(y) => {
        set(y);
        tell("");
      }}
      saved={(msg) => {
        tell(msg);
        read.refresh();
      }}
    />
  );
}
function Editor({
  book,
  notice,
  choose,
  saved,
}: {
  book: Schema["Book"];
  notice: string;
  choose: (n: number) => void;
  saved: (msg: string) => void;
}) {
  const { year, branches, open_months: open, versions } = book;
  const latest = versions.filter(
    (v, i) =>
      !v.archived && versions.findIndex((w) => v.number === w.number) === i,
  );
  const [version, pick] = useState(latest[0]);
  const [plan, update] = useState(version?.plan ?? book.blank);
  const [name, rename] = useState(version?.name ?? "");
  const available = (v?: Schema["AnnualVersion"]) =>
    v ? open.filter((m) => v.covered.includes(m)) : open;
  const [selected, select] = useState(available(version));
  const [switches, record] = useState<Schema["Switch"][]>([]);
  const [bar, tab] = useState("");
  const [metric, show] = useState("");
  const [compare, against] = useState(0);
  const [edits, batch] = useState<Edit[]>([]);
  const [draft, edit] = useState<Edit>({
    field: "sale",
    basis: true,
    column: 0,
    value: 0,
    percent: false,
  });
  const [raw, input] = useState("");
  const [error, fail] = useState(""),
    [busy, wait] = useState(false);
  const lock = useRef(false);
  const dirty =
    plan !== (version?.plan ?? book.blank) ||
    name !== (version?.name ?? "") ||
    edits.length > 0 ||
    !!raw;
  const writable = book.editable && open.length > 0;
  const covered = months.filter(
    (m) =>
      version?.covered.includes(m) ||
      (writable && selected.includes(m) && (!version || dirty)),
  );
  const active = latest.includes(version);
  const viewing = versions.find((v) => v.id === compare);
  const actual = useRead("actual" + year, (signal) =>
    api.GET("/api/executive/overview", { params: { query: { year } }, signal }),
  );
  const all = total(plan, "");
  const basis = plan.basis!;
  const invalid = [basis.branches, ...basis.season]
    .map((line, i) => ({
      label: i ? branches[codes[i - 1]] : "Bốn chi nhánh",
      gap: line.reduce((a, b) => a + b, 0) - 10000,
    }))
    .filter((x) => x.gap !== 0);
  function discard() {
    return !dirty || confirm("Bỏ điều chỉnh chưa lưu?");
  }
  useEffect(() => {
    if (!dirty) return;
    function stop(e: BeforeUnloadEvent) {
      e.preventDefault();
    }
    function navigate(e: MouseEvent) {
      if (
        e.target instanceof Element &&
        e.target.closest("a[href]") &&
        !confirm("Bỏ điều chỉnh chưa lưu?")
      ) {
        e.preventDefault();
        e.stopPropagation();
      }
    }
    window.addEventListener("beforeunload", stop);
    document.addEventListener("click", navigate, true);
    return () => {
      window.removeEventListener("beforeunload", stop);
      document.removeEventListener("click", navigate, true);
    };
  }, [dirty]);
  function load(n: number) {
    if (!discard()) return;
    const v = versions.find((x) => x.id === n);
    pick(v!);
    update(v?.plan ?? book.blank);
    rename(v?.name ?? "");
    record([]);
    batch([]);
    input("");
    fail("");
    select(available(v));
  }
  function changeRate(
    group: "branches" | "old" | "margin" | "season",
    i: number,
    value: string,
    m = 0,
  ) {
    try {
      const v = parse(value, true);
      if (v < 0 || v > 10000) throw Error("Cơ cấu cần nằm trong 0–100%.");
      const b = structuredClone(basis);
      if (group === "season") b.season[i][m] = v;
      else b[group][i] = v;
      update({ ...plan, basis: b });
      fail("");
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function perform(fn: () => Promise<void>) {
    if (lock.current) return;
    lock.current = true;
    fail("");
    wait(true);
    try {
      await fn();
    } catch (e) {
      fail(e instanceof Error ? e.message : message(e));
    } finally {
      lock.current = false;
      wait(false);
    }
  }
  function submit(changes: Edit[]) {
    void perform(async () => {
      const r = await api.POST("/api/executive/preview", {
        body: { year, months: selected, original: plan, edits: changes },
      });
      if (!r.data) throw r.error;
      update(r.data);
      batch([]);
      input("");
    });
  }
  function save(duplicate: boolean, archive = false) {
    if (
      !confirm(
        archive
          ? "Lưu trữ bản này?"
          : duplicate
            ? "Lưu thành phiên bản mới?"
            : "Lưu lần sửa mới, giữ nguyên số liệu các lần trước?",
      )
    )
      return;
    void perform(async () => {
      const r = await api.POST("/api/executive/years", {
        body: {
          request_id: id(),
          year,
          name,
          parent: version?.id ?? null,
          duplicate,
          archive,
          months: selected,
          plan,
          switches,
        },
      });
      if (!r.data) throw r.error;
      saved((archive ? "Đã lưu trữ" : "Đã lưu") + " · Giao dịch #" + r.data);
    });
  }
  function output(pdf: boolean) {
    void perform(async () => {
      const r = await api.POST("/api/executive/export", {
        body: {
          year,
          pdf,
          edition: version?.id ?? null,
          draft: dirty || !version ? plan : null,
          months: selected,
        },
        parseAs: "blob",
      });
      if (!r.data) throw r.error;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(r.data);
      a.download =
        "Ke-hoach-" +
        year +
        "-" +
        (dirty || !version ? "nhap" : version.id) +
        (pdf ? ".pdf" : ".xlsx");
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    });
  }
  function stage(apply: boolean) {
    try {
      const next = [...edits, { ...draft, value: parse(raw, draft.percent) }];
      if (apply) submit(next);
      else {
        batch(next);
        input("");
      }
    } catch (e) {
      fail((e as Error).message);
    }
  }
  const compareOptions = versions.map((v) => (
    <option value={v.id} key={v.id}>
      V{v.number}.{v.revision} · {v.name}
      {v.archived ? " (lưu trữ)" : ""}
    </option>
  ));
  const canSave =
    !!name.trim() &&
    !invalid.length &&
    selected.length > 0 &&
    !edits.length &&
    !raw;
  return (
    <section className="executive">
      <div className="ex-header">
        <div>
          <p className="ex-eyebrow">KẾ HOẠCH · ĐỒNG</p>
          <h1>Kế hoạch năm</h1>
        </div>
        <div className="ex-actions">
          <button
            aria-label="Năm trước"
            disabled={busy || year <= 1900}
            onClick={() => discard() && choose(year - 1)}
          >
            ←
          </button>
          <b>{year}</b>
          <button
            aria-label="Năm sau"
            disabled={busy}
            onClick={() => discard() && choose(year + 1)}
          >
            →
          </button>
          <select
            aria-label="Phiên bản"
            disabled={busy}
            value={version?.id ?? 0}
            onChange={(e) => load(+e.target.value)}
          >
            <option value={0}>
              {book.editable ? "Tạo bản mới" : "Chưa chọn bản"}
            </option>
            {compareOptions}
          </select>
        </div>
      </div>
      {notice && <p role="status">{notice}</p>}
      <p>
        Ngày nghiệp vụ {formatDate(book.today)} ·{" "}
        {writable ? "Chỉ sửa tháng đã chọn, từ tháng hiện tại." : "Chỉ xem"} ·
        Lưu trên hệ thống, chưa kết nối Google.
      </p>
      {covered.length < 12 && (
        <p className="ex-warn">
          Chỉ có kế hoạch cho {covered.length}/12 tháng. Kỳ chưa có nguồn để
          trống. Tổng chỉ gồm các tháng đã lập.
        </p>
      )}
      {!version && !writable ? (
        <p className="ex-box">
          Chưa có phiên bản năm được chọn. Dữ liệu tháng cũ vẫn xem được trong
          báo cáo.
        </p>
      ) : (
        <>
          <div className="ex-metrics">
            {[
              ["Bán năm", all.s],
              ["Mua năm", all.buy],
              ["LNG · " + ratio(all.lng, all.s), all.lng],
            ].map(([label, value]) => (
              <div className="ex-box" key={label}>
                <h3>{label}</h3>
                <strong>{amount(+value)} đ</strong>
                <p>
                  Bình quân tháng{" "}
                  {amount(
                    Math.sign(+value) * Math.floor((Math.abs(+value) + 6) / 12),
                  )}{" "}
                  đ
                </p>
              </div>
            ))}
          </div>
          <div className="ex-box">
            <div className="ex-actions">
              <label>
                Đối chiếu
                <select
                  value={compare}
                  onChange={(e) => against(+e.target.value)}
                >
                  <option value={0}>Không so sánh</option>
                  {compareOptions}
                </select>
              </label>
              <label>
                Phạm vi
                <select value={bar} onChange={(e) => tab(e.target.value)}>
                  <option value="">Toàn công ty</option>
                  {codes.map((b) => (
                    <option value={b} key={b}>
                      {branches[b]}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                Chỉ tiêu
                <select value={metric} onChange={(e) => show(e.target.value)}>
                  <option value="">Bán và mua</option>
                  {labels.map((v, i) => (
                    <option key={v} value={i + 1}>
                      {v}
                    </option>
                  ))}
                </select>
              </label>
              {book.export && (
                <>
                  <button
                    disabled={
                      busy ||
                      !!edits.length ||
                      !!raw ||
                      ((dirty || !version) &&
                        (!selected.length || invalid.length > 0))
                    }
                    onClick={() => output(true)}
                  >
                    Xuất PDF
                  </button>
                  <button
                    disabled={
                      busy ||
                      !!edits.length ||
                      !!raw ||
                      ((dirty || !version) &&
                        (!selected.length || invalid.length > 0))
                    }
                    onClick={() => output(false)}
                  >
                    Xuất Excel
                  </button>
                </>
              )}
            </div>
            <ExecutiveScroll>
              <table>
                <thead>
                  <tr>
                    <th>Chi nhánh</th>
                    <th>Bán</th>
                    <th>% bán</th>
                    <th>Mua</th>
                    <th>LNG</th>
                    <th>% LNG</th>
                    <th>Cũ / Bán</th>
                    <th>Cũ / Mua</th>
                    {viewing && (
                      <>
                        <th>Δ bán</th>
                        <th>Δ mua</th>
                      </>
                    )}
                  </tr>
                </thead>
                <tbody>
                  {[...codes, ""].map((b) => {
                    const v = total(plan, b),
                      old = viewing && total(viewing.plan, b);
                    return (
                      <tr key={b}>
                        <td>{branches[b] ?? "Tổng cộng"}</td>
                        <td>{amount(v.s)}</td>
                        <td>{ratio(v.s, all.s)}</td>
                        <td>{amount(v.buy)}</td>
                        <td>{amount(v.lng)}</td>
                        <td>{ratio(v.lng, v.s)}</td>
                        <td>{ratio(v.row[0], v.s)}</td>
                        <td>{ratio(v.row[2], v.buy)}</td>
                        {old && (
                          <>
                            <td>{amount(v.s - old.s)}</td>
                            <td>{amount(v.buy - old.buy)}</td>
                          </>
                        )}
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </ExecutiveScroll>
          </div>
          <fieldset className="ex-box" disabled={!writable || busy}>
            <div className="ex-header">
              <h2>
                {version
                  ? "V" + version.number + "." + version.revision
                  : "Bản nháp"}{" "}
                · {dirty ? "Chưa lưu" : "Cơ cấu"}
              </h2>
              <select
                aria-label="Cách phân bổ"
                value={plan.mode}
                onChange={(e) => {
                  if (
                    (raw || edits.length) &&
                    !confirm("Đổi cách phân bổ và bỏ các dòng chưa áp dụng?")
                  )
                    return;
                  batch([]);
                  record([
                    ...switches,
                    {
                      before: plan,
                      at: new Date().toISOString(),
                      months: selected,
                    },
                  ]);
                  update({ ...plan, mode: e.target.value as Plan["mode"] });
                  edit({ ...draft, basis: e.target.value === "basis" });
                  input("");
                }}
              >
                <option value="basis">Tổng đến chi tiết</option>
                <option value="direct">Chi tiết lên tổng</option>
              </select>
            </div>
            <div className="ex-actions">
              {months.map((m) => (
                <label key={m}>
                  T{m}
                  <input
                    type="checkbox"
                    disabled={!open.includes(m)}
                    checked={selected.includes(m)}
                    onChange={(e) =>
                      select(
                        e.target.checked
                          ? [...selected, m]
                          : selected.filter((n) => n !== m),
                      )
                    }
                  />
                </label>
              ))}
            </div>
            <details>
              <summary>Cơ cấu chi nhánh và mùa vụ (%)</summary>
              <ExecutiveScroll>
                <table>
                  <thead>
                    <tr>
                      {[
                        "Chi nhánh",
                        "Tỷ trọng",
                        "Cũ",
                        "Biên LNG",
                        ...months.map((m) => "T" + m),
                      ].map((x) => (
                        <th key={x}>{x}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {codes.map((b, i) => (
                      <tr key={b}>
                        <td>{branches[b]}</td>
                        {(["branches", "old", "margin"] as const).map((k) => (
                          <td key={k}>
                            <input
                              aria-label={b + " " + k}
                              style={{ width: 80 }}
                              key={basis[k][i]}
                              defaultValue={basis[k][i] / 100}
                              onBlur={(e) => changeRate(k, i, e.target.value)}
                            />
                          </td>
                        ))}
                        {basis.season[i].map((v, j) => (
                          <td key={j}>
                            <input
                              key={v}
                              style={{ width: 80 }}
                              aria-label={b + " T" + (j + 1)}
                              defaultValue={v / 100}
                              onBlur={(e) =>
                                changeRate("season", i, e.target.value, j)
                              }
                            />
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </ExecutiveScroll>
            </details>
            {invalid.map((x) => (
              <p role="alert" key={x.label}>
                {x.label} lệch {x.gap / 100}%
              </p>
            ))}
            {writable && (
              <>
                <form
                  className="ex-actions"
                  onSubmit={(e) => {
                    e.preventDefault();
                    if (raw) stage(true);
                    else submit(edits);
                  }}
                >
                  <select
                    aria-label="Phạm vi điều chỉnh"
                    value={draft.branch ?? ""}
                    onChange={(e) =>
                      edit({
                        ...draft,
                        branch: (e.target.value as Edit["branch"]) || null,
                      })
                    }
                  >
                    <option value="">Công ty</option>
                    {codes.map((b) => (
                      <option value={b} key={b}>
                        {branches[b]}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Tháng điều chỉnh"
                    value={draft.month ?? 0}
                    onChange={(e) =>
                      edit({ ...draft, month: +e.target.value || null })
                    }
                  >
                    <option value={0}>Cả năm</option>
                    {months.map((m) => (
                      <option
                        key={m}
                        value={m}
                        disabled={!selected.includes(m)}
                      >
                        Tháng {m}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Nội dung điều chỉnh"
                    value={draft.field}
                    onChange={(e) =>
                      edit({
                        ...draft,
                        field: e.target.value as Edit["field"],
                        percent: false,
                      })
                    }
                  >
                    {Object.entries(fields).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </select>
                  {draft.field === "cell" && (
                    <select
                      aria-label="Loại ô"
                      value={draft.column}
                      onChange={(e) =>
                        edit({ ...draft, column: +e.target.value })
                      }
                    >
                      {labels.map((v, i) => (
                        <option key={v} value={i}>
                          {v}
                        </option>
                      ))}
                    </select>
                  )}
                  {[
                    "margin",
                    "sale_old",
                    "sale_new",
                    "buy_new",
                    "buy_old",
                  ].includes(draft.field) && (
                    <label>
                      %
                      <input
                        type="checkbox"
                        checked={draft.percent}
                        onChange={(e) =>
                          edit({ ...draft, percent: e.target.checked })
                        }
                      />
                    </label>
                  )}
                  <input
                    aria-label="Giá trị điều chỉnh"
                    inputMode="decimal"
                    readOnly={
                      plan.mode === "direct" &&
                      !draft.branch &&
                      draft.field === "sale"
                    }
                    value={
                      plan.mode === "direct" &&
                      !draft.branch &&
                      draft.field === "sale"
                        ? amount(all.s)
                        : raw
                    }
                    onChange={(e) => input(e.target.value)}
                    placeholder={draft.percent ? "Tỷ lệ %" : "Số tiền (đ)"}
                  />
                  {!draft.percent &&
                    [-1, 1].map((d) => (
                      <button
                        key={d}
                        type="button"
                        onClick={() => {
                          try {
                            input(
                              amount(
                                (raw ? parse(raw, false) : 0) + d * 50000000,
                              ),
                            );
                          } catch {
                            fail("Kiểm tra số tiền.");
                          }
                        }}
                      >
                        {d < 0 ? "−" : "+"}50 tr
                      </button>
                    ))}
                  {plan.mode === "basis" && (
                    <label>
                      Theo cơ cấu
                      <input
                        type="checkbox"
                        checked={draft.basis}
                        onChange={(e) =>
                          edit({ ...draft, basis: e.target.checked })
                        }
                      />
                    </label>
                  )}
                  <button
                    type="button"
                    disabled={!raw}
                    onClick={() => stage(false)}
                  >
                    Thêm điều chỉnh
                  </button>
                  <button
                    className="ex-primary"
                    disabled={!!invalid.length || (!raw && !edits.length)}
                  >
                    {raw ? "Áp dụng" : "Áp dụng danh sách"}
                  </button>
                </form>
                {edits.map((v, i) => (
                  <p key={i}>
                    {i + 1}. {v.branch || "Công ty"} ·{" "}
                    {v.month ? "T" + v.month : "Năm"} · {fields[v.field]} ·{" "}
                    {v.percent ? v.value / 100 + "%" : amount(v.value)}{" "}
                    <button
                      onClick={() => batch(edits.filter((_, n) => i !== n))}
                    >
                      Bỏ
                    </button>
                  </p>
                ))}
                <div className="ex-actions">
                  <input
                    placeholder="Tên phiên bản"
                    value={name}
                    maxLength={90}
                    onChange={(e) => rename(e.target.value)}
                  />
                  <button
                    className="ex-primary"
                    disabled={!canSave}
                    onClick={() => save(true)}
                  >
                    {version ? "Lưu thành bản mới" : "Lưu bản mới"}
                  </button>
                  {active && (
                    <>
                      <button
                        disabled={!dirty || !canSave}
                        onClick={() => save(false)}
                      >
                        Cập nhật bản này
                      </button>
                      <button
                        disabled={dirty}
                        onClick={() => save(false, true)}
                      >
                        Lưu trữ
                      </button>
                    </>
                  )}
                  <button onClick={() => load(version?.id ?? 0)}>
                    Hoàn tác
                  </button>
                </div>
              </>
            )}
          </fieldset>
          {error && (
            <p className="ex-warn" role="alert">
              {error}
            </p>
          )}
          <div className="ex-box">
            <h2>12 tháng · {branches[bar] ?? "Toàn công ty"}</h2>
            <p>Cuộn ngang để đối chiếu chi tiết và thực tế đã phát hành.</p>
            <ExecutiveScroll>
              <table>
                <thead>
                  <tr>
                    <th>Tháng</th>
                    {labels.map(
                      (l, i) =>
                        (!metric || +metric === i + 1) && <th key={l}>{l}</th>,
                    )}
                    <th>Bán</th>
                    <th>Mua</th>
                    <th>LNG</th>
                    <th>% LNG</th>
                    <th>Đã bán</th>
                    <th>Đã mua</th>
                  </tr>
                </thead>
                <tbody>
                  {months.map((m) => {
                    const v = total(plan, bar, m),
                      included = covered.includes(m),
                      r = actual.value?.rows.find(
                        (x) =>
                          x.branch === bar && Number(x.day.slice(5, 7)) === m,
                      );
                    return (
                      <tr key={m}>
                        <td>
                          T{m} {open.includes(m) ? "" : "· Khóa"}
                        </td>
                        {v.row.map(
                          (x, i) =>
                            (!metric || +metric === i + 1) && (
                              <td key={i}>{included ? amount(x) : "—"}</td>
                            ),
                        )}
                        <td>{included ? amount(v.s) : "—"}</td>
                        <td>{included ? amount(v.buy) : "—"}</td>
                        <td>{included ? amount(v.lng) : "—"}</td>
                        <td>{included ? ratio(v.lng, v.s) : "—"}</td>
                        <td>
                          {r
                            ? amount(BigInt(r.progress.completed.actual))
                            : "—"}
                        </td>
                        <td>
                          {r ? amount(BigInt(r.progress.purchase.actual)) : "—"}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </ExecutiveScroll>
          </div>
        </>
      )}
      <details className="ex-box">
        <summary>Lịch sử lưu · {versions.length} lượt</summary>
        {versions.map((v) => (
          <p key={v.id}>
            V{v.number}.{v.revision} · {v.name} · {timeLabel(v.created)} ·{" "}
            {v.author} · #{v.id} · {v.covered.length}/12 tháng · {v.switches}{" "}
            lần chuyển chế độ
          </p>
        ))}
      </details>
    </section>
  );
}

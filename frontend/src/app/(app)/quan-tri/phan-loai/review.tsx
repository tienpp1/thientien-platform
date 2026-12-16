"use client";
import { useState, useRef } from "react";
import { api, message, type Schema } from "@/lib/api";
import {
  Title,
  Modal,
  Loading,
  Pager,
  useRead,
  timeLabel,
  dateLabel,
  id,
} from "../shared";

type Change = Schema["Approval" | "Revision" | "Confirmation" | "Prefix"];
type ReviewData = Schema["Review"];
type Group = Schema["Group"];
const scopes = {
  code: "Chỉ mã này tại Kiot",
  family: "Cả họ sản phẩm",
  keyword: "Cụm từ trong tên hàng",
};

export default function Review({ settings = false }: { settings?: boolean }) {
  const [page, go] = useState(1);
  const [q, find] = useState("");
  const [branch, select] = useState("");
  const [reason, why] = useState("");
  const [history, show] = useState(false);
  const [offset, step] = useState(0);
  const [notice, tell] = useState("");
  const [selected, open] = useState<Schema["Pending"] | Schema["Learned"]>();
  const [command, ask] = useState<Change>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const lock = useRef(false);
  const result = useRead(JSON.stringify([page, q, branch, reason]), (signal) =>
    api.GET("/api/classification", {
      signal,
      params: { query: { page, q, branch, reason } },
    }),
  );
  const options = useRead(
    String(offset),
    (signal) =>
      api.GET("/api/classification/settings", {
        signal,
        params: { query: { offset } },
      }),
    settings,
  );
  const rule =
    command && ("item" in command || "rule" in command) ? command : undefined;
  const preview = useRead(
    JSON.stringify(rule) ?? "",
    (signal) =>
      api.POST("/api/classification/preview", { signal, body: rule! }),
    !!rule,
  );
  const impact = preview.value;
  const [uncertain, unknown] = useState(false);
  const [draft, remember] = useState<typeof rule>();
  const data = result.value;
  const opts = options.value;
  function refresh() {
    tell("");
    unknown(false);
    remember(undefined);
    fail("");
    ask(undefined);
    open(undefined);
    go(1);
    step(0);
    result.refresh();
    options.refresh();
  }
  async function submit() {
    if (!command || lock.current || (rule && !impact)) return;
    lock.current = true;
    wait(true);
    fail("");
    try {
      const body = rule ? { ...rule, preview: impact!.token } : command;
      const prior = uncertain
        ? await api.POST("/api/classification/receipt", { body })
        : undefined;
      if (prior && !prior.response.ok) throw prior.error;
      const r = prior?.data
        ? prior
        : await api.POST("/api/classification", { body });
      unknown(false);
      // Lỗi cổng trung gian có thể xảy ra sau khi máy chủ đã ghi.
      if (r.response.status >= 500 || (r.response.ok && !r.data))
        throw new Error();
      if (!r.data) throw r.error;
      refresh();
      tell("Đã lưu quyết định và phát hành bản #" + r.data.run + ".");
    } catch (e) {
      if (e instanceof Error) {
        unknown(true);
        fail(
          message(e) +
            " Chưa rõ kết quả. Thử lại để tra biên nhận. Chỉ gửi lại cùng yêu cầu nếu chưa ghi nhận.",
        );
      } else fail(message(e));
    } finally {
      lock.current = false;
      wait(false);
    }
  }
  if (!data) return <Loading {...result} />;
  return (
    <>
      <Title
        title={settings ? "Cài đặt nghiệp vụ" : "Phân loại sản phẩm"}
        intro={
          "Ngày dữ liệu " +
          dateLabel(data.day) +
          " · Bản #" +
          data.run +
          " · Quy tắc phiên bản " +
          data.version
        }
      >
        <button className="secondary" onClick={refresh}>
          Làm mới
        </button>
      </Title>
      {notice && (
        <p role="status" className="notice">
          {notice} Còn {data.total} mã chờ phân loại.
        </p>
      )}
      <div className="tabs">
        <button aria-pressed={!history} onClick={() => show(false)}>
          {settings ? "Cấu hình" : "Chờ phân loại · " + data.total}
        </button>
        <button aria-pressed={history} onClick={() => show(true)}>
          {settings ? "Lịch sử thay đổi" : "Quy tắc và lịch sử"}
        </button>
      </div>
      {settings ? (
        !opts ? (
          <Loading {...options} />
        ) : history ? (
          <section className="panel">
            <h2>Lịch sử thay đổi</h2>
            {!opts.history.length && (
              <p className="empty">Chưa ghi nhận thay đổi.</p>
            )}
            {opts.history.map((h) => (
              <div key={h.run} className="line">
                <b>{h.summary}</b>
                {h.affected != null && (
                  <p>
                    {h.affected} mã đổi nhóm
                    {h.parent && " · Sản phẩm mẹ " + h.parent}
                  </p>
                )}
                {h.reason && <p>Căn cứ · {h.reason}</p>}
                <small>
                  {h.actor} · {timeLabel(h.at)} · Bản #{h.run}
                </small>
              </div>
            ))}
            <div className="controls">
              <button
                disabled={!offset}
                className="secondary"
                onClick={() => step(offset - 50)}
              >
                Mới hơn
              </button>
              <button
                className="secondary"
                disabled={opts.history.length !== 50}
                onClick={() => step(offset + 50)}
              >
                Cũ hơn
              </button>
            </div>
          </section>
        ) : (
          <Configuration data={data} opts={opts} ask={ask} />
        )
      ) : history ? (
        <section className="panel">
          <h2>Quy tắc đã xác nhận</h2>
          <p>Sửa nhóm tạo quy tắc mới và giữ lại quyết định cũ.</p>
          {!data.rules.length && (
            <div className="empty">Chưa có quy tắc đã học.</div>
          )}
          {data.rules.map((r) => (
            <div key={r.id} className="line between">
              <div>
                <strong>
                  #{r.id} · {r.pattern} · {r.kiot_code || "Toàn công ty"}
                </strong>
                <p>
                  {scopes[r.scope as keyof typeof scopes]} ·{" "}
                  {data.groups[r.group_code]}
                </p>
                <small>
                  {r.actor} · {timeLabel(r.created_at)}{" "}
                  {r.note && " · " + r.note}
                </small>
              </div>
              {r.active ? (
                <button className="secondary" onClick={() => open(r)}>
                  Sửa hoặc vô hiệu hóa
                </button>
              ) : (
                <span className="badge">Đã ngừng áp dụng</span>
              )}
            </div>
          ))}
        </section>
      ) : (
        <>
          <form
            key={JSON.stringify([q, branch, reason])}
            className="panel fields"
            onSubmit={(e) => {
              e.preventDefault();
              const f = new FormData(e.currentTarget);
              find(String(f.get("q")));
              select(String(f.get("branch")));
              why(String(f.get("reason")));
              go(1);
            }}
          >
            <label>
              Mã, tên hoặc họ sản phẩm
              <input
                name="q"
                type="search"
                placeholder="Tìm không dấu"
                defaultValue={q}
              />
            </label>
            <label>
              Chi nhánh
              <select name="branch" defaultValue={branch}>
                <option value="">Tất cả</option>
                {Object.entries(data.branches).map(([code, name]) => (
                  <option key={code} value={code}>
                    {name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              Lý do
              <select name="reason" defaultValue={reason}>
                <option value="">Tất cả</option>
                <option value="W001">Chưa đủ căn cứ</option>
                <option value="C073">Xung đột ngữ nghĩa</option>
              </select>
            </label>
            <button className="button">Tìm kiếm</button>
            {(q || branch || reason) && (
              <button
                type="button"
                className="secondary"
                onClick={() => {
                  find("");
                  select("");
                  why("");
                  go(1);
                }}
              >
                Xóa bộ lọc · Xem {data.total} mã chờ
              </button>
            )}
          </form>
          <div className={"notice " + (data.total ? "warn" : "")}>
            {data.total
              ? "Bảng tồn theo nhóm đang bị chặn. Các báo cáo hợp lệ khác vẫn xem được."
              : "Không còn sản phẩm chờ phân loại. Xem kết quả kiểm tra trên Báo cáo CEO."}
          </div>
          <section className="panel">
            <div className="between">
              <h2>{data.matches} mã phù hợp</h2>
              <Pager page={page} go={go} size={15} total={data.matches} />
            </div>
            {!data.pending.length && (
              <p className="empty">
                {data.total
                  ? "Không có mã khớp bộ lọc. Toàn công ty vẫn còn " +
                    data.total +
                    " mã chờ."
                  : "Đã xử lý hết danh sách."}
              </p>
            )}
            {data.pending.map((p, i) => (
              <div key={p.id}>
                {data.pending[i - 1]?.family !== p.family && (
                  <h3 className="family">
                    Họ · {p.name} · {p.size} mã chờ toàn công ty
                  </h3>
                )}
                <div className="line between">
                  <div>
                    <strong>{p.name}</strong>
                    <small>
                      {p.code} · {data.branches[p.branch]} · {p.kiot} ·{" "}
                      {p.source === "demo" ? "Dữ liệu giả lập" : p.source}
                    </small>
                    <small className={p.reason === "C073" ? "negative" : ""}>
                      {p.reason === "C073"
                        ? "C073 · Tên hàng xung đột với nhóm đã chọn"
                        : "W001 · Chưa đủ căn cứ phân nhóm"}
                    </small>
                  </div>
                  <button className="secondary" onClick={() => open(p)}>
                    Xem và phân loại
                  </button>
                </div>
              </div>
            ))}
          </section>
        </>
      )}
      {selected && !command && (
        <Decision
          entry={selected}
          draft={draft}
          data={data}
          ask={ask}
          close={() => {
            open(undefined);
            remember(undefined);
          }}
        />
      )}
      {command && (
        <Modal
          title="Xác nhận thay đổi"
          close={() => {
            remember(rule);
            unknown(false);
            ask(undefined);
            fail("");
          }}
          busy={busy}
        >
          <strong>
            {"item" in command
              ? scopes[command.scope] +
                " · " +
                (command.keyword ||
                  ("family" === command.scope &&
                  selected &&
                  "family" in selected
                    ? selected.family
                    : selected && "code" in selected
                      ? selected.code
                      : "")) +
                " → " +
                data.groups[command.group]
              : "rule" in command
                ? "Quy tắc #" +
                  command.rule +
                  " → " +
                  (command.group ? data.groups[command.group] : "Vô hiệu hóa")
                : "prefix" in command
                  ? command.branch +
                    " · " +
                    command.prefix +
                    " → " +
                    (command.name || "Gỡ bỏ")
                  : command.kiot +
                    " · " +
                    command.code +
                    " → " +
                    (command.branch || "Hủy xác nhận")}
          </strong>
          {rule &&
            (!impact ? (
              <Loading {...preview} />
            ) : (
              <ImpactSummary data={data} impact={impact} />
            ))}
          <p className="notice warn">
            Hệ thống sẽ tính lại ngày {dateLabel(data.day)}, kiểm tra đối soát
            và phát hành phiên bản mới nếu đủ điều kiện. Quy tắc có hiệu lực cho
            các lần xử lý sau.
          </p>
          {error && (
            <p className="notice danger" role="alert">
              {error}
            </p>
          )}
          {busy ? (
            <p role="status">
              Đang đối soát và kiểm tra phát hành… Chờ biên nhận, chưa xác nhận
              lưu.
            </p>
          ) : (
            <div className="controls">
              {(!error || uncertain) && (!rule || impact) && (
                <button
                  className="button"
                  onClick={submit}
                  disabled={
                    !!(
                      rule?.group &&
                      impact &&
                      (impact.conflicts ||
                        (impact.accessories &&
                          ((rule.parent?.trim().length ?? 0) < 3 ||
                            !rule.note?.trim())))
                    )
                  }
                >
                  {error ? "Thử lại" : "Xác nhận và xử lý"}
                </button>
              )}
              {error && (
                <button className="secondary" onClick={refresh}>
                  Tải lại danh sách
                </button>
              )}
            </div>
          )}
        </Modal>
      )}
    </>
  );
}

function ImpactSummary({
  impact: i,
  data,
}: {
  impact: Schema["Impact"];
  data: ReviewData;
}) {
  const groups = (ids: string[]) =>
    ids.map((id) => data.groups[id] || "Chờ phân loại").join(", ");
  return (
    <section className="impact">
      <h3>
        {i.scope.origin} · {i.scope.pattern}
      </h3>
      <small>
        {Object.entries(i.locations)
          .map(([k, b]) => k + " (" + data.branches[b] + ")")
          .join(" · ") || "Không có mã khớp"}
      </small>
      <p>
        <strong>
          {i.matched} mã khớp · {i.changed} đổi nhóm
        </strong>{" "}
        · Giải quyết {i.resolved} mã chờ · {i.protected} giữ theo ưu tiên
      </p>
      {i.matched > 1 && (
        <p className="notice warn">
          Tác động ngoài mã đang xem. Có {i.replaced} mã đã có nhóm sẽ đổi. Chỉ
          duyệt rộng nếu có căn cứ cho toàn bộ phạm vi.
        </p>
      )}
      {i.conflicts > 0 && (
        <p className="notice danger">
          C073 · {i.conflicts} mã xung đột. Đóng để chỉnh lại quy tắc.
        </p>
      )}
      {!!i.scope.group && i.accessories > 0 && (
        <p>
          {i.accessories} mã phụ kiện cần xác định sản phẩm mẹ và ghi căn cứ cho
          toàn bộ phạm vi. Đóng để bổ sung nếu còn thiếu.
        </p>
      )}
      <details>
        <summary>Xem {i.examples.length} mã minh họa</summary>
        {i.examples.map((r) => (
          <div className="line" key={JSON.stringify([r.kiot, r.code])}>
            <b>
              {r.kiot} · {r.code} · {r.name}
            </b>
            <small>
              {groups(r.before)} → {groups(r.after)}{" "}
              {r.protected && " · Giữ theo ưu tiên"}{" "}
              {r.conflict && " · Xung đột"}
            </small>
          </div>
        ))}
      </details>
    </section>
  );
}

function Decision({
  draft,
  entry,
  data,
  ask,
  close,
}: {
  draft?: Schema["Approval" | "Revision"];
  entry: Schema["Pending"] | Schema["Learned"];
  data: ReviewData;
  ask: (cmd: Change) => void;
  close: () => void;
}) {
  const [scope, set] = useState<keyof typeof scopes>(
    draft && "scope" in draft ? draft.scope : "code",
  );
  const [group, pick] = useState<Group | "">(draft?.group || "");
  const [keyword, type] = useState(
    draft && "keyword" in draft ? (draft.keyword ?? "") : "",
  );
  const [note, write] = useState(draft?.note ?? "");
  const [parent, identify] = useState(draft?.parent ?? "");
  const required =
    scope !== "code" || group === "G4" || "pattern" in entry || !!parent.trim();
  const base = () => ({
    run: data.run,
    note,
    parent,
    preview: "",
    request_id: id(),
  });
  return (
    <Modal
      title={"code" in entry ? "Sản phẩm chờ phân loại" : "Điều chỉnh quy tắc"}
      close={close}
    >
      {"code" in entry ? (
        <>
          <h2>{entry.name}</h2>
          <p>
            {entry.code} · {entry.kiot} · {data.branches[entry.branch]}
          </p>
          <p className="notice warn">
            {entry.reason === "C073"
              ? "Tên hàng xung đột với nhóm. Kiểm tra lại quy tắc đã học."
              : "Chưa đủ căn cứ. Xác định sản phẩm mẹ trước khi duyệt phụ kiện."}
          </p>
          <label>
            Phạm vi áp dụng
            <select
              value={scope}
              onChange={(e) => set(e.target.value as typeof scope)}
            >
              {Object.entries(scopes).map(([k, v]) => (
                <option key={k} value={k}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          {scope === "family" && (
            <p>
              Họ “{entry.name}” còn {entry.size} mã chờ trên toàn công ty.
            </p>
          )}
          {scope === "keyword" && (
            <label>
              Cụm từ cần khớp
              <input
                value={keyword}
                onChange={(e) => type(e.target.value)}
                placeholder="Nhập cụm từ có trong tên hàng"
              />
            </label>
          )}
          {scope !== "code" && (
            <p className="notice warn">
              Áp dụng tại tất cả Kiot, kể cả mã đã có nhóm nếu không có quy tắc
              ưu tiên cao hơn.
            </p>
          )}
        </>
      ) : (
        <strong>
          #{entry.id} · {entry.pattern} · {data.groups[entry.group_code]}
        </strong>
      )}
      <label>
        Nhóm sản phẩm
        <select value={group} onChange={(e) => pick(e.target.value as Group)}>
          <option value="">Chọn nhóm</option>
          {Object.entries(data.groups).map(([k, v]) => (
            <option key={k} value={k}>
              {v}
            </option>
          ))}
        </select>
      </label>
      {group && (
        <small className="group-choice">Đã chọn · {data.groups[group]}</small>
      )}
      <label>
        Sản phẩm mẹ (bắt buộc với phụ kiện)
        <input
          value={parent}
          maxLength={120}
          onChange={(e) => identify(e.target.value)}
          placeholder="Mã hoặc tên đã đối chiếu"
        />
      </label>
      <label>
        Căn cứ xác nhận {required ? "(bắt buộc)" : "(nếu có)"}
        <textarea
          value={note}
          maxLength={250}
          onChange={(e) => write(e.target.value)}
        />
      </label>
      {group === "G4" && (
        <small>
          Chỉ chọn khi có căn cứ theo quy định về Nhóm khác. Không dùng cho hàng
          chưa rõ.
        </small>
      )}
      <div className="controls">
        <button
          className="button"
          disabled={
            !group ||
            (required && !note.trim()) ||
            (scope === "keyword" && !keyword.trim())
          }
          onClick={() => {
            if (group)
              ask(
                "code" in entry
                  ? {
                      ...base(),
                      group,
                      scope,
                      keyword: scope === "keyword" ? keyword : "",
                      item: entry.id,
                    }
                  : { ...base(), group, rule: entry.id },
              );
          }}
        >
          Tiếp tục
        </button>
        {"pattern" in entry && (
          <button
            className="secondary"
            disabled={!note.trim()}
            onClick={() => ask({ ...base(), rule: entry.id, group: null })}
          >
            Vô hiệu hóa
          </button>
        )}
      </div>
    </Modal>
  );
}

function Configuration({
  data,
  opts,
  ask,
}: {
  data: ReviewData;
  opts: Schema["Options"];
  ask: (cmd: Change) => void;
}) {
  const [branch, select] = useState(Object.keys(opts.prefixes)[0]);
  const [prefix, set] = useState("");
  const [name, edit] = useState("");
  const base = () => ({ run: data.run, note: "", request_id: id() });
  return (
    <>
      <section className="panel">
        <h2>Tiền tố người thu mua</h2>
        <p>Ưu tiên tiền tố dài nhất. Chọn một dòng để sửa hoặc gỡ.</p>
        <div className="fields mt-3">
          <label>
            Chi nhánh
            <select
              value={branch}
              onChange={(e) => {
                select(e.target.value);
                set("");
                edit("");
              }}
            >
              {Object.keys(opts.prefixes).map((b) => (
                <option key={b} value={b}>
                  {data.branches[b] || b}
                </option>
              ))}
            </select>
          </label>
          <label>
            Tiền tố
            <input
              value={prefix}
              maxLength={10}
              onChange={(e) => set(e.target.value.toUpperCase())}
            />
          </label>
          <label>
            Người thu mua
            <input
              value={name}
              maxLength={100}
              onChange={(e) => edit(e.target.value)}
            />
          </label>
          <button
            className="button"
            disabled={!prefix || !name.trim()}
            onClick={() => ask({ ...base(), prefix, name, branch })}
          >
            Lưu tiền tố
          </button>
          {opts.prefixes[branch]?.[prefix] && (
            <button
              className="secondary"
              onClick={() => ask({ ...base(), prefix, name: "", branch })}
            >
              Gỡ tiền tố
            </button>
          )}
        </div>
        <div className="criteria">
          {Object.entries(opts.prefixes[branch] || {}).map(([k, v]) => (
            <button
              key={k}
              className="secondary"
              aria-pressed={prefix === k}
              onClick={() => {
                set(k);
                edit(v);
              }}
            >
              {k} · {v}
            </button>
          ))}
        </div>
      </section>
      <section className="panel">
        <h2>Đối tác nội bộ</h2>
        <p>
          Đối tác gợi ý chỉ có hiệu lực khi xác nhận. Nhập nội bộ tách riêng
          khỏi thu mua theo cấu hình hiện tại.
        </p>
        {!opts.partners.length && (
          <p className="empty">Chưa có đối tác phù hợp.</p>
        )}
        {opts.partners.map((p) => (
          <form
            key={JSON.stringify(p)}
            className="line between"
            onSubmit={(e) => {
              e.preventDefault();
              ask({
                ...base(),
                kind: p.kind,
                kiot: p.kiot,
                code: p.code,
                branch: String(new FormData(e.currentTarget).get("branch")),
              });
            }}
          >
            <div>
              <strong>{p.name}</strong>
              <small>
                {p.kind === "CUSTOMER" ? "Khách hàng" : "Nhà cung cấp"} ·{" "}
                {p.kiot} · {p.code}
              </small>
              <span className="badge">
                {p.confirmed ? "Đã xác nhận" : "Chưa xác nhận"}
              </span>
            </div>
            <label>
              Chi nhánh đối ứng
              <select name="branch" defaultValue={p.branch} required>
                <option value="">Chọn chi nhánh</option>
                {Object.entries(data.branches)
                  .filter(([k]) => k !== data.kiots[p.kiot])
                  .map(([k, v]) => (
                    <option key={k} value={k}>
                      {v}
                    </option>
                  ))}
              </select>
            </label>
            <div className="controls">
              <button className="secondary">
                {p.confirmed ? "Cập nhật" : "Xác nhận"}
              </button>
              {p.confirmed && (
                <button
                  type="button"
                  className="secondary"
                  onClick={() =>
                    ask({
                      ...base(),
                      kiot: p.kiot,
                      kind: p.kind,
                      code: p.code,
                      branch: null,
                    })
                  }
                >
                  Hủy xác nhận
                </button>
              )}
            </div>
          </form>
        ))}
      </section>
    </>
  );
}

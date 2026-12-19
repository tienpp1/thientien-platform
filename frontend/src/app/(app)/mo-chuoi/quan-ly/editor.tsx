import { useState } from "react";
import { api, roles, type Schema } from "@/lib/api";
import {
  date,
  deadline,
  failure,
  FileInfo,
  FolderOptions,
  path,
  time,
  value,
  type Directory,
  type Rule,
  type Version,
} from "../shared";
type Props = { dir: Directory; saved: (msg: string, v: Version) => void };
function audience(rule: Rule, dir: Directory) {
  if (rule.company) return "Toàn công ty có quyền Mở chuỗi";
  return [
    rule.branch ? dir.branches[rule.branch] : "",
    rule.role ? "Vai trò " + roles[rule.role] : "",
    rule.user_id
      ? "Đích danh " + (dir.users[rule.user_id] ?? "Không còn trong phạm vi")
      : "",
  ]
    .filter(Boolean)
    .join(" và ");
}
function Rules({
  dir,
  branches,
  targets,
  update,
}: {
  dir: Directory;
  branches: string[] | null;
  targets: Rule[];
  update: (a: Rule[]) => void;
}) {
  function change(i: number, r: Rule) {
    update(targets.map((item, j) => (i === j ? r : item)));
  }
  return (
    <fieldset>
      <legend>Điều kiện nhận</legend>
      <p>
        Mỗi dòng là một nhóm. Người nhận phải khớp tất cả lựa chọn trên cùng
        dòng. Người thuộc nhiều nhóm chỉ tính một lần.
      </p>
      {targets.map((t, i) => (
        <div key={i} className="doc-actions rule">
          {t.company ? (
            <strong>Toàn công ty có quyền Mở chuỗi</strong>
          ) : (
            <>
              <select
                aria-label={"Chi nhánh nhận " + (i + 1)}
                value={t.branch ?? ""}
                onChange={(e) =>
                  change(i, { ...t, branch: e.target.value || null })
                }
              >
                <option value="">Chọn chi nhánh</option>
                {Object.entries(dir.branches)
                  .filter(([k]) => !branches || branches.includes(k))
                  .map(([k, n]) => (
                    <option key={k} value={k}>
                      {n}
                    </option>
                  ))}
              </select>
              <select
                aria-label={"Vai trò nhận " + (i + 1)}
                value={t.role ?? ""}
                onChange={(e) =>
                  change(i, {
                    ...t,
                    role: (e.target.value || null) as Rule["role"],
                  })
                }
              >
                <option value="">Chọn vai trò</option>
                {Object.entries(roles).map(([k, n]) => (
                  <option key={k} value={k}>
                    {n}
                  </option>
                ))}
              </select>
              <select
                aria-label={"Đích danh " + (i + 1)}
                value={t.user_id ?? ""}
                onChange={(e) =>
                  change(i, { ...t, user_id: Number(e.target.value) || null })
                }
              >
                <option value="">Chọn cá nhân</option>
                {t.user_id && !dir.users[t.user_id] && (
                  <option value={t.user_id}>Không còn trong phạm vi</option>
                )}
                {Object.entries(dir.users).map(([k, n]) => (
                  <option key={k} value={k}>
                    {n} (#{k})
                  </option>
                ))}
              </select>
            </>
          )}
          <button
            type="button"
            className="doc-back danger"
            onClick={() => update(targets.filter((_, j) => j !== i))}
          >
            Bỏ dòng {i + 1}
          </button>
        </div>
      ))}
      <div className="doc-actions">
        <button
          type="button"
          className="secondary"
          onClick={() => update([...targets, { company: false }])}
        >
          + Thêm điều kiện
        </button>
        {dir.global_access && !branches && !targets.some((t) => t.company) && (
          <button
            type="button"
            className="secondary"
            onClick={() => update([...targets, { company: true }])}
          >
            + Giao toàn công ty
          </button>
        )}
      </div>
    </fieldset>
  );
}
const valid = (rows: Rule[]) =>
  rows.every((t) => t.company || t.user_id || t.role || t.branch);
export function Editor({
  dir,
  v,
  uid,
  saved,
}: Props & { v?: Version; uid: number }) {
  const [rules, update] = useState(v?.targets ?? []);
  const [branches, bound] = useState<string[] | null>(
    v ? v.branches : dir.global_access ? null : [],
  );
  const [error, fail] = useState(""),
    [busy, block] = useState(false);
  const [key] = useState(() => crypto.randomUUID());
  const [current, remember] = useState(v);
  const today = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Asia/Ho_Chi_Minh",
  }).format(new Date());
  const [required, requireRead] = useState(v?.must_read ?? true);
  const add = v?.status === "current";
  const [effective, setEffective] = useState(
    add ? today : (v?.effective_date ?? today),
  );
  const [filename, setFilename] = useState("");
  async function save(e: React.FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const data = new FormData(e.currentTarget),
      get = (key: string) => String(data.get(key) ?? "").trim();
    const file = data.get("file");
    if (branches?.length === 0) return fail("Chọn ít nhất một chi nhánh.");
    if (!valid(rules))
      return fail("Hãy chọn người nhận hoặc bỏ dòng còn trống.");
    if (file instanceof File && file.size > 25000000)
      return fail("Tệp vượt 25.000.000 byte.");
    fail("");
    block(true);
    let draft: Version | undefined;
    try {
      draft = await value(
        api.POST("/api/documents/manage/draft", {
          body: {
            request_key: key,
            document_id: current?.document_id ?? null,
            revision: current?.revision ?? 0,
            title: get("title"),
            category_id: +get("category"),
            owner_user_id: +get("owner"),
            description: get("description"),
            effective_date: get("effective"),
            tags: [
              ...new Set(
                get("tags")
                  .split(",")
                  .map((t) => t.trim())
                  .filter(Boolean),
              ),
            ],
            change_note: get("changes"),
            branches,
            must_read: required,
            read_deadline_days: required ? +get("days") : null,
            targets: rules,
          },
        }),
      );
      remember(draft);
      if (file instanceof File && file.name) {
        const updated = await value(
          api.PUT("/api/documents/manage/{did}/{vid}/file", {
            params: {
              path: path(draft),
              query: { revision: draft.revision },
              header: { "X-File-Name": encodeURIComponent(file.name) },
            },
            headers: { "Content-Type": "application/octet-stream" },
            body: "",
            bodySerializer: () => file,
          }),
        );
        saved("Đã lưu bản nháp và tệp.", updated);
      } else saved("Đã lưu bản nháp.", draft);
    } catch (e) {
      fail(
        (draft ? "Đã lưu thông tin bản nháp. Chưa lưu được tệp. " : "") +
          failure(e),
      );
    } finally {
      block(false);
    }
  }
  return (
    <form onSubmit={save}>
      <h2>{add ? "Thêm phiên bản" : v ? "Sửa bản nháp" : "Tạo tài liệu"}</h2>
      <fieldset disabled={busy}>
        <label>
          Tên tài liệu
          <input
            name="title"
            required
            maxLength={180}
            defaultValue={v?.title}
          />
        </label>
        <div className="doc-fields">
          <label>
            Danh mục
            <select
              name="category"
              required
              defaultValue={v?.category_id ?? ""}
            >
              <option value="">Chọn danh mục</option>
              <FolderOptions folders={dir.folders} />
            </select>
          </label>
          <label>
            Người phụ trách
            <select
              name="owner"
              required
              defaultValue={v?.owner_user_id ?? uid}
            >
              {Object.entries(dir.users).map(([id, n]) => (
                <option key={id} value={id}>
                  {n} (#{id})
                </option>
              ))}
            </select>
          </label>
        </div>
        <label>
          Mô tả
          <textarea
            name="description"
            maxLength={3000}
            defaultValue={v?.description}
          />
        </label>
        <label>
          Thẻ, cách nhau bằng dấu phẩy
          <input name="tags" defaultValue={v?.tags.join(", ")} />
        </label>
        <label>
          Nội dung thay đổi
          <input
            name="changes"
            required
            maxLength={1000}
            defaultValue={add ? "" : (v?.change_note ?? "Phát hành lần đầu")}
          />
        </label>
        <div className="doc-fields">
          <label>
            Ngày hiệu lực
            <span className="doc-day">
              <input
                required
                name="effective"
                type="date"
                value={effective}
                onChange={(event) => setEffective(event.target.value)}
              />
              <span aria-hidden="true">
                {effective ? date(effective) : "Chọn ngày"}
              </span>
            </span>
          </label>
          <label>
            Yêu cầu đọc
            <select
              value={Number(required)}
              onChange={(e) => requireRead(e.target.value === "1")}
            >
              <option value={1}>Bắt buộc</option>
              <option value={0}>Tham khảo</option>
            </select>
          </label>
          {required && (
            <label>
              Số ngày đọc, tính cả ngày giao
              <input
                min={1}
                max={3650}
                name="days"
                type="number"
                required
                defaultValue={v?.read_deadline_days ?? 2}
              />
            </label>
          )}
        </div>
        <label>
          Tệp đính kèm · Tối đa 25 MB · Chỉ dùng tệp mẫu
          <span className="doc-upload">
            <input
              name="file"
              type="file"
              accept=".pdf,.png,.jpg,.docx,.xlsx,.pptx"
              onChange={(event) =>
                setFilename(event.target.files?.[0]?.name ?? "")
              }
            />
            <b>Chọn tệp</b>
            <span aria-live="polite">{filename || "Chưa chọn tệp"}</span>
          </span>
        </label>
        <small>
          PDF, DOCX, XLSX, PPTX, PNG, JPG. Tìm toàn văn với PDF có chữ và DOCX.
          Tệp mới sẽ thay tệp trong bản nháp.
        </small>
        {current?.status === "draft" && current.filename && (
          <FileInfo v={current} manage />
        )}
        <fieldset disabled={!!current}>
          <legend>Phạm vi tài liệu · Cố định sau khi tạo</legend>
          {dir.global_access && (
            <label>
              <input
                type="checkbox"
                checked={branches === null}
                onChange={(e) => {
                  bound(e.target.checked ? null : []);
                  update([]);
                }}
              />{" "}
              Không giới hạn chi nhánh
            </label>
          )}
          {branches && (
            <div className="doc-actions">
              {Object.entries(dir.branches).map(([k, n]) => (
                <label key={k}>
                  <input
                    type="checkbox"
                    checked={branches.includes(k)}
                    onChange={(e) =>
                      bound(
                        e.target.checked
                          ? [...branches, k]
                          : branches.filter((x) => x !== k),
                      )
                    }
                  />{" "}
                  {n}
                </label>
              ))}
            </div>
          )}
        </fieldset>
        <Rules dir={dir} branches={branches} targets={rules} update={update} />
        {error && <p role="alert">{error}</p>}
        <button className="button" disabled={busy}>
          {busy ? "Đang kiểm tra và lưu…" : "Lưu bản nháp"}
        </button>
      </fieldset>
    </form>
  );
}
export function Publish({ v, dir, saved }: Props & { v: Version }) {
  const change = v.status !== "draft";
  const [targets, set] = useState(v.targets),
    [preview, show] = useState<Schema["Preview"]>(),
    [busy, block] = useState(false),
    [error, fail] = useState("");
  async function submit(commit = false) {
    if (!valid(targets)) return fail("Bỏ dòng trống hoặc chọn đối tượng.");
    if (
      commit &&
      !preview?.people.length &&
      !window.confirm("Thu hồi toàn bộ quyền đọc bản này ngay?")
    )
      return;
    const body = {
      revision: v.revision,
      targets: change ? targets : null,
      fingerprint: preview?.fingerprint ?? "",
    };
    const params = { path: path(v) };
    block(true);
    fail("");
    try {
      if (commit) {
        const updated = await value(
          api.POST("/api/documents/manage/{did}/{vid}/publish", {
            params,
            body,
          }),
        );
        saved(
          change
            ? "Đã cập nhật người nhận."
            : "Đã phát hành bản " + v.version_no + ".",
          updated,
        );
      } else
        show(
          await value(
            api.POST("/api/documents/manage/{did}/{vid}/preview", {
              params,
              body,
            }),
          ),
        );
    } catch (e) {
      show(undefined);
      fail(failure(e));
    } finally {
      block(false);
    }
  }
  return (
    <fieldset disabled={busy}>
      <h2>{change ? "Điều chỉnh người nhận" : "Xem trước phát hành"}</h2>
      <p>
        {v.title} · Bản {v.version_no}
      </p>
      {change && (
        <Rules
          dir={dir}
          branches={v.branches}
          targets={targets}
          update={(r) => {
            set(r);
            show(undefined);
          }}
        />
      )}
      <p>
        Phạm vi tài liệu ·{" "}
        {v.branches?.map((b) => dir.branches[b]).join(", ") ?? "Mọi chi nhánh"}
      </p>
      <p>
        {targets.map((t) => audience(t, dir)).join(" hoặc ") ||
          "Không có người nhận"}
      </p>
      <button className="secondary" onClick={() => submit()}>
        Kiểm tra người nhận
      </button>
      {error && <p role="alert">{error}</p>}
      {preview && (
        <>
          <h3>{preview.people.length} người nhận</h3>
          <p>
            {change
              ? "Hạn áp dụng cho người mới nhận. Người đang được giao giữ hạn cũ."
              : "Dự kiến áp dụng từ " + time(preview.starts_at)}{" "}
            {preview.due_at
              ? "Hạn hết " + deadline(preview.due_at) + "."
              : "Tài liệu tham khảo."}
          </p>
          {v.must_read && !change && (
            <p>{preview.reread} người đã xác nhận bản trước cần đọc lại.</p>
          )}
          {preview.people.map((p) => (
            <div className="doc-item" key={p.id}>
              {p.name} (#{p.id})<span>{dir.branches[p.branch]}</span>
            </div>
          ))}
          <button className="button" onClick={() => submit(true)}>
            {change
              ? preview.people.length
                ? "Xác nhận thay đổi"
                : "Thu hồi toàn bộ"
              : "Xác nhận phát hành"}
          </button>
        </>
      )}
    </fieldset>
  );
}

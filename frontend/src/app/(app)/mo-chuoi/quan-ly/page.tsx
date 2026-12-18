"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import { useUser } from "@/components/session";
import {
  date,
  failure,
  FileInfo,
  FolderOptions,
  state,
  value,
  Waiting,
  type Directory,
  type Version,
} from "../shared";
import { Editor, Publish } from "./editor";
import { Progress } from "./progress";
type Mode = "view" | "edit" | "publish" | "report" | "folders";
export default function Management() {
  const [directory, fill] = useState<Directory>(),
    [all, list] = useState<Version[]>(),
    [error, fail] = useState(""),
    [info, say] = useState("");
  const [reload, refresh] = useState(0),
    [selection, choose] = useState<number>(),
    [mode, open] = useState<Mode>("view");
  const [query, search] = useState(""),
    [busy, block] = useState(false);
  const user = useUser();
  useEffect(() => {
    let live = true;
    async function load() {
      try {
        const dir = await value(api.GET("/api/documents/manage/directory"));
        const editions = await value(api.GET("/api/documents/manage"));
        if (live) {
          fill(dir);
          list(editions);
          fail("");
        }
      } catch (e) {
        if (live) {
          fail(failure(e));
          list(undefined);
        }
      }
    }
    void load();
    return () => {
      live = false;
    };
  }, [reload]);
  if (!all || !directory)
    return <Waiting error={error} retry={() => refresh((n) => n + 1)} />;
  const latest = all.filter(
    (v, i) => !i || v.document_id !== all[i - 1].document_id,
  );
  const selected =
    all.find((v) => v.version_id === selection) ??
    (selection === undefined ? latest[0] : undefined);
  const history = all.filter((v) => v.document_id === selected?.document_id);
  const change = (m: Mode, id = selected?.version_id) => {
    if (
      mode === "edit" &&
      !window.confirm("Rời trình soạn thảo? Thay đổi chưa lưu sẽ mất.")
    )
      return;
    say("");
    fail("");
    choose(id);
    open(m);
    if (innerWidth < 900)
      requestAnimationFrame(() =>
        document.getElementById("workspace")?.scrollIntoView(),
      );
  };
  function saved(msg: string, updated?: Version) {
    say(msg);
    fail("");
    open("view");
    choose(updated?.version_id);
    list(undefined);
    refresh((n) => n + 1);
  }
  async function archive(v: Version) {
    if (
      !window.confirm(
        "Lưu trữ toàn bộ tài liệu và dừng yêu cầu đọc của mọi phiên bản?",
      )
    )
      return;
    block(true);
    try {
      const r = await api.POST("/api/documents/manage/{did}/archive", {
        params: {
          path: { did: v.document_id },
          query: { revision: v.revision },
        },
      });
      if (!r.response.ok)
        throw new Error("Tài liệu đã thay đổi. Vui lòng tải lại.");
      saved("Đã lưu trữ tài liệu.", v);
    } catch (e) {
      fail(failure(e));
    } finally {
      block(false);
    }
  }
  return (
    <>
      <header className="doc-head">
        <div>
          <h1>Quản lý tài liệu</h1>
          <p>
            {latest.length} tài liệu · Quản lý phiên bản và theo dõi xác nhận
          </p>
        </div>
        <div className="doc-actions">
          {directory.global_access && (
            <button className="secondary" onClick={() => change("folders")}>
              Sửa danh mục
            </button>
          )}
          <button className="button" onClick={() => change("edit", 0)}>
            + Tạo tài liệu
          </button>
        </div>
      </header>
      <div className="doc-columns admin">
        <nav className="doc-box" aria-label="Hồ sơ tài liệu">
          <input
            aria-label="Lọc hồ sơ"
            type="search"
            placeholder="Lọc theo tên tài liệu"
            value={query}
            onChange={(e) => search(e.target.value)}
          />
          {latest
            .filter((v) =>
              v.title.toLowerCase().includes(query.trim().toLowerCase()),
            )
            .map((v) => (
              <button
                key={v.document_id}
                aria-pressed={selected?.document_id === v.document_id}
                onClick={() => change("view", v.version_id)}
              >
                {v.title}
                <small>
                  Bản {v.version_no} · {state[v.status]}
                </small>
              </button>
            ))}
        </nav>
        <section
          id="workspace"
          className="doc-box"
          key={mode + "-" + selection}
        >
          {error && <p role="alert">{error}</p>}
          {info && (
            <p role="status" className="doc-good">
              {info}
            </p>
          )}
          {mode !== "view" && (
            <button
              className="doc-back"
              onClick={() =>
                change("view", selected?.version_id || latest[0]?.version_id)
              }
            >
              ← Quay lại hồ sơ
            </button>
          )}
          {mode === "folders" ? (
            <Folders dir={directory} done={() => saved("Đã lưu danh mục.")} />
          ) : mode === "edit" ? (
            <Editor
              dir={directory}
              uid={user.user_id}
              v={selected}
              saved={saved}
            />
          ) : !selected ? (
            <p>Tạo tài liệu để bắt đầu.</p>
          ) : mode === "report" ? (
            <Progress dir={directory} v={selected} />
          ) : mode === "publish" ? (
            <Publish v={selected} dir={directory} saved={saved} />
          ) : (
            <>
              <div className="doc-actions">
                <span className="stamp">{state[selected.status]}</span>
                <b>Bản {selected.version_no}</b> · {selected.category}
              </div>
              <h2>{selected.title}</h2>
              <p>{selected.description}</p>
              <dl>
                <dt>Phạm vi</dt>
                <dd>
                  {selected.branches
                    ?.map((b) => directory.branches[b])
                    .join(", ") ?? "Không giới hạn chi nhánh"}
                </dd>
                <dt>Phụ trách</dt>
                <dd>{selected.owner}</dd>
                <dt>Hiệu lực</dt>
                <dd>{date(selected.effective_date)}</dd>
                <dt>Yêu cầu</dt>
                <dd>
                  {selected.must_read
                    ? "Bắt buộc · " + selected.read_deadline_days + " ngày"
                    : "Tham khảo"}
                </dd>
                <dt>Thay đổi</dt>
                <dd>{selected.change_note}</dd>
              </dl>
              <FileInfo key={selected.version_id} v={selected} manage />
              <div className="doc-actions">
                {selected.status === "draft" && (
                  <button className="button" onClick={() => change("edit")}>
                    Sửa bản nháp
                  </button>
                )}
                {["draft", "current", "scheduled"].includes(
                  selected.status,
                ) && (
                  <button className="button" onClick={() => change("publish")}>
                    {selected.status === "draft"
                      ? "Xem trước phát hành"
                      : "Điều chỉnh người nhận"}
                  </button>
                )}
                {selected.status === "current" && selected === history[0] && (
                  <button className="secondary" onClick={() => change("edit")}>
                    Thêm phiên bản
                  </button>
                )}
                {selected.published_at && (
                  <button
                    className="secondary"
                    onClick={() => change("report")}
                  >
                    Theo dõi xác nhận
                  </button>
                )}
              </div>
              <h3>Lịch sử phiên bản</h3>
              {history.map((v) => (
                <button
                  key={v.version_id}
                  className="doc-item"
                  aria-pressed={v === selected}
                  onClick={() => change("view", v.version_id)}
                >
                  <b>
                    Bản {v.version_no} · {state[v.status]}
                  </b>
                  <span>
                    {v.change_note} · {date(v.effective_date)}
                  </span>
                </button>
              ))}
              {selected.status !== "archived" && (
                <button
                  disabled={busy}
                  className="doc-back danger"
                  onClick={() => archive(selected)}
                >
                  Lưu trữ tài liệu
                </button>
              )}
            </>
          )}
        </section>
      </div>
    </>
  );
}
function Folders({ dir, done }: { dir: Directory; done: () => void }) {
  const [id, select] = useState(0),
    [error, fail] = useState(""),
    [saving, save] = useState(false);
  const item = dir.folders.find((c) => c.id === id);
  return (
    <>
      <h2>Cây danh mục</h2>
      <label>
        Danh mục cần sửa
        <select value={id} onChange={(e) => select(+e.target.value)}>
          <option value={0}>Tạo mới</option>
          <FolderOptions folders={dir.folders} />
        </select>
      </label>
      <form
        className="doc-fields"
        key={id}
        onSubmit={async (e) => {
          e.preventDefault();
          const data = new FormData(e.currentTarget);
          save(true);
          try {
            await value(
              api.POST("/api/documents/manage/categories", {
                body: {
                  id: id || null,
                  revision: item?.revision ?? 0,
                  name: String(data.get("label")),
                  sort_order: Number(data.get("order")),
                  parent_id: Number(data.get("parent")) || null,
                },
              }),
            );
            done();
          } catch (e) {
            fail(failure(e));
          } finally {
            save(false);
          }
        }}
      >
        <label>
          Tên danh mục
          <input
            name="label"
            maxLength={100}
            required
            defaultValue={item?.name}
          />
        </label>
        <label>
          Mục cha
          <select name="parent" defaultValue={item?.parent_id ?? 0}>
            <option value="0">Cấp gốc</option>
            <FolderOptions folders={dir.folders} />
          </select>
        </label>
        <label>
          Thứ tự
          <input
            name="order"
            type="number"
            required
            min={0}
            max={9999}
            defaultValue={item?.sort_order ?? 10}
          />
        </label>
        {error && <p role="alert">{error}</p>}
        <button disabled={saving} className="button">
          Lưu danh mục
        </button>
      </form>
    </>
  );
}

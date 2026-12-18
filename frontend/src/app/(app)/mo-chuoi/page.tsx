"use client";
import Link from "next/link";
import { useUser } from "@/components/session";
import { useEffect, useState } from "react";
import { Icon } from "@/components/icon";
import { api, type Schema } from "@/lib/api";
import { type Book, date, failure, Flag, tree, value, Waiting } from "./shared";
const empty = {
  category: 0,
  tag: "",
  kind: "all",
  status: "all",
  page: 1,
  q: "",
} as const;
type Filters = {
  category: number;
  tag: string;
  q: string;
  page: number;
  kind: "all" | "required" | "optional";
  status: "all" | "read" | "unread" | "overdue";
};
function Item({ v }: { v: Book }) {
  return (
    <Link className="doc-item" href={"/mo-chuoi/" + v.document_id}>
      <div className="doc-title">
        <span
          className={
            "doc-symbol " + (v.mime === "application/pdf" ? "pdf" : "")
          }
        >
          <Icon name="file" size={23} />
          {v.filename.split(".").pop()?.toUpperCase()}
        </span>
        <div>
          <strong>{v.title}</strong>
          <small>
            {v.category} · Bản {v.version_no} · {date(v.effective_date)}
          </small>
        </div>
      </div>
      <div className="doc-actions">
        {v.must_read && !v.read_at && v.version_no > 1 && (
          <b className="doc-new">Đọc lại</b>
        )}
        <Flag book={v} />
      </div>
    </Link>
  );
}
export default function Library() {
  const user = useUser();
  const [f, set] = useState<Filters>(empty),
    [query, type] = useState("");
  const [response, show] = useState<{
    filter: Filters;
    library?: Schema["Library"];
    error?: string;
  }>();
  const data = response?.filter === f ? response.library : undefined;
  function select(p: Partial<Filters>) {
    set({ ...f, page: 1, ...p });
  }
  useEffect(() => {
    let active = true,
      sequence = 0;
    async function load() {
      const ticket = ++sequence;
      try {
        const library = await value(
          api.GET("/api/documents", {
            params: {
              query: { ...f, category: f.category || undefined, size: 10 },
            },
            headers: { "X-Session-Check": "passive" },
          }),
        );
        if (active && ticket === sequence) show({ filter: f, library });
      } catch (e) {
        if (active && ticket === sequence)
          show({ filter: f, error: failure(e) });
      }
    }
    void load();
    function refresh() {
      if (!document.hidden) void load();
    }
    document.addEventListener("visibilitychange", refresh);
    const timer = setInterval(refresh, 30000);
    return () => {
      active = false;
      document.removeEventListener("visibilitychange", refresh);
      clearInterval(timer);
    };
  }, [f]);
  const options = data ?? response?.library;
  return (
    <>
      <header className="doc-head">
        <div>
          <h1>Mở chuỗi</h1>
          <p>
            Hướng dẫn, quy định và biểu mẫu được giao cho bạn ·{" "}
            <span>{user.username}</span>
          </p>
        </div>
        <a className="secondary doc-jump" href="#thu-vien">
          Đến thư viện ↓
        </a>
      </header>
      {options && (
        <section className="doc-box">
          <h2>
            <Icon name="check" /> Cần tôi đọc{" "}
            <span className="doc-count">{options.required}</span>
          </h2>
          {options.todo.map((v) => (
            <Item key={v.version_id} v={v} />
          ))}
          {!options.required && (
            <p>
              {options.assigned
                ? "Bạn đã xác nhận hết tài liệu bắt buộc."
                : "Bạn chưa được giao tài liệu nào."}
            </p>
          )}
          {options.required > options.todo.length && (
            <button
              onClick={() => {
                type("");
                set({ ...empty, status: "unread" });
                location.hash = "thu-vien";
              }}
              className="secondary"
            >
              Xem tất cả {options.required} tài liệu cần đọc
            </button>
          )}
        </section>
      )}
      <section id="thu-vien" className="doc-columns">
        <nav className="doc-box" aria-label="Danh mục tài liệu">
          <h2>Danh mục</h2>
          <button
            aria-pressed={!f.category}
            onClick={() => select({ category: 0 })}
          >
            Tất cả tài liệu
          </button>
          {tree(options?.folders ?? []).map((c) => (
            <button
              key={c.id}
              style={{ paddingLeft: 12 + Math.min(c.level, 4) * 14 }}
              aria-pressed={f.category === c.id}
              onClick={() => select({ category: c.id })}
            >
              {c.level ? "↳ " : ""}
              {c.label}
            </button>
          ))}
        </nav>
        <div className="doc-box">
          <h2>
            Thư viện {data && <span className="doc-count">{data.total}</span>}
          </h2>
          <form
            className="doc-actions"
            role="search"
            onSubmit={(e) => {
              e.preventDefault();
              select({ q: query });
            }}
          >
            <input
              type="search"
              value={query}
              maxLength={200}
              onChange={(e) => type(e.target.value)}
              aria-label="Tìm tài liệu"
              placeholder="Tìm theo tên, mô tả, thẻ hoặc nội dung PDF, DOCX"
            />
            <button className="button">Tìm kiếm</button>
          </form>
          <div className="doc-actions">
            <select
              aria-label="Thẻ"
              value={f.tag}
              onChange={(e) => select({ tag: e.target.value })}
            >
              <option value="">Mọi thẻ</option>
              {options?.tags.map((t) => (
                <option key={t}>{t}</option>
              ))}
            </select>
            <select
              aria-label="Yêu cầu đọc"
              value={f.kind}
              onChange={(e) =>
                select({ kind: e.target.value as Filters["kind"] })
              }
            >
              <option value="all">Mọi loại</option>
              <option value="required">Bắt buộc</option>
              <option value="optional">Tham khảo</option>
            </select>
            <select
              aria-label="Trạng thái đọc"
              value={f.status}
              onChange={(e) =>
                select({ status: e.target.value as Filters["status"] })
              }
            >
              <option value="all">Mọi trạng thái</option>
              <option value="read">Đã xác nhận</option>
              <option value="unread">Chưa xác nhận</option>
              <option value="overdue">Quá hạn</option>
            </select>
            <button
              className="secondary"
              onClick={() => {
                type("");
                select(empty);
              }}
            >
              Xóa lọc
            </button>
          </div>
          {!data ? (
            <Waiting
              error={response?.filter === f ? (response.error ?? "") : ""}
              retry={() => select({})}
            />
          ) : (
            <>
              {data.items.map((v) => (
                <Item key={v.version_id} v={v} />
              ))}
              {!data.items.length && (
                <p role="status">
                  {data.assigned
                    ? "Không có tài liệu phù hợp với bộ lọc."
                    : "Chưa có tài liệu để hiển thị."}
                </p>
              )}
              {(f.page > 1 || data.total > 10) && (
                <div className="doc-actions">
                  <button
                    className="secondary"
                    disabled={f.page === 1}
                    onClick={() => select({ page: f.page - 1 })}
                  >
                    Trước
                  </button>
                  Trang {f.page} / {Math.ceil(data.total / 10)}
                  <button
                    disabled={f.page * 10 >= data.total}
                    className="secondary"
                    onClick={() => select({ page: f.page + 1 })}
                  >
                    Sau
                  </button>
                </div>
              )}
            </>
          )}
        </div>
      </section>
    </>
  );
}

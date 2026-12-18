"use client";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import {
  date,
  deadline,
  FileInfo,
  Flag,
  failure,
  path,
  time,
  value,
  Waiting,
  type Book,
} from "../shared";
export default function Detail() {
  const { id } = useParams<{ id: string }>();
  return <Reader key={id} did={Number(id)} />;
}
function Reader({ did }: { did: number }) {
  const [v, set] = useState<Book>(),
    [error, fail] = useState(""),
    [pending, save] = useState(false),
    [retry, refresh] = useState(0);
  const reload = () => refresh((n) => n + 1);
  useEffect(() => {
    let live = true;
    async function load() {
      try {
        const book = await value(
          api.GET("/api/documents/{did}", {
            params: { path: { did } },
            headers: { "X-Session-Check": "passive" },
          }),
        );
        if (live) {
          set(book);
          fail("");
        }
      } catch (e) {
        if (live) {
          set(undefined);
          fail(failure(e));
        }
      }
    }
    void load();
    const visible = () => {
      if (!document.hidden) refresh((n) => n + 1);
    };
    document.addEventListener("visibilitychange", visible);
    const timer = setInterval(visible, 20000);
    return () => {
      live = false;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [did, retry]);
  async function confirm(book: Book) {
    save(true);
    try {
      await value(
        api.POST("/api/documents/{did}/{vid}/confirm", {
          params: { path: path(book) },
        }),
      );
      reload();
    } catch (e) {
      set(undefined);
      fail(failure(e) + " Hãy tải lại để xem bản đang áp dụng.");
    } finally {
      save(false);
    }
  }
  return (
    <>
      <Link className="doc-back" href="/mo-chuoi">
        ← Mở chuỗi
      </Link>
      {!v ? (
        <Waiting error={error} retry={reload} />
      ) : (
        <article className="doc-box">
          <div className="doc-actions">
            <b>{v.category}</b>
            <span>Bản {v.version_no}</span>
            <Flag book={v} />
          </div>
          <h1>{v.title}</h1>
          <p>{v.description}</p>
          <div className="doc-actions">
            {v.tags.map((t, i) => (
              <span key={i} className="stamp">
                {t}
              </span>
            ))}
          </div>
          <dl>
            <dt>Phụ trách</dt>
            <dd>{v.owner}</dd>
            <dt>Hiệu lực</dt>
            <dd>{date(v.effective_date)}</dd>
            <dt>Thay đổi</dt>
            <dd>{v.change_note}</dd>
            {v.must_read && (
              <>
                <dt>Hạn xác nhận</dt>
                <dd>Hết ngày {deadline(v.due_at)}</dd>
              </>
            )}
          </dl>
          <FileInfo key={v.version_id} v={v} onOpen={reload} />
          {v.read_at ? (
            <p className="doc-good" role="status">
              Đã xác nhận lúc {time(v.read_at)}
              {v.late ? " · Trễ hạn" : ""}
            </p>
          ) : (
            <>
              <p>
                {v.must_read
                  ? (v.version_no > 1 ? "Bản mới cần đọc lại. " : "") +
                    (v.opened
                      ? "Chỉ xác nhận khi bạn đã đọc nội dung."
                      : "Hãy mở hoặc tải tệp trước khi xác nhận.")
                  : "Tài liệu tham khảo, không bắt buộc xác nhận."}
              </p>
              <button
                className="button"
                disabled={!v.opened || pending}
                onClick={() => confirm(v)}
              >
                {pending ? "Đang ghi…" : "Tôi đã đọc và hiểu"}
              </button>
            </>
          )}
        </article>
      )}
    </>
  );
}

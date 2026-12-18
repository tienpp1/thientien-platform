"use client";
import { useEffect, useRef, useState } from "react";
import { api, message, type Schema } from "@/lib/api";
import { Icon } from "@/components/icon";
export type Book = Schema["Edition"];
export type Version = Schema["Managed"];
export type Directory = Schema["DirectoryInfo"];
export type Rule = Schema["DocumentTarget"];
export function path(v: Book) {
  return { did: v.document_id, vid: v.version_id };
}
export const state = {
  draft: "Nháp",
  current: "Đang áp dụng",
  scheduled: "Chờ hiệu lực",
  past: "Bản cũ",
  archived: "Đã lưu trữ",
};
export const indexing = {
  empty: "Chưa có tệp",
  body: "Tìm được cả nội dung",
  metadata: "Tìm theo thông tin tài liệu",
  no_text: "Không có lớp chữ để tìm",
};
const zone = { timeZone: "Asia/Ho_Chi_Minh" };
export const date = (s: string) =>
  new Date(s).toLocaleDateString("vi-VN", {
    ...zone,
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  });
export function time(s: string) {
  return (
    date(s) +
    " · " +
    new Date(s).toLocaleTimeString("vi-VN", {
      ...zone,
      hour: "2-digit",
      minute: "2-digit",
    })
  );
}
export const deadline = (s: string | null) =>
  s ? date(new Date(Date.parse(s) - 1).toISOString()) : "—";
export function tree(folders: Directory["folders"]) {
  const rows: { id: number; label: string; level: number }[] = [];
  function walk(parent: number | null, level: number) {
    for (const c of folders)
      if ((c.parent_id ?? null) === parent) {
        rows.push({ id: c.id, label: c.name, level });
        walk(c.id, level + 1);
      }
  }
  walk(null, 0);
  return rows;
}
export function FolderOptions({ folders }: { folders: Directory["folders"] }) {
  return tree(folders).map((c) => (
    <option key={c.id} value={c.id}>
      {"– ".repeat(c.level)}
      {c.label}
    </option>
  ));
}
export function Flag({ book: b }: { book: Book }) {
  return (
    <span
      className={
        "stamp " +
        (b.read_at ? "done" : b.overdue ? "late" : b.must_read ? "soon" : "")
      }
    >
      {b.read_at
        ? "Đã xác nhận"
        : !b.must_read
          ? "Tham khảo"
          : (b.overdue ? "Quá hạn · " : "Hạn ") + deadline(b.due_at)}
    </span>
  );
}
export function FileInfo({
  v,
  manage = false,
  onOpen,
}: {
  v: Book;
  manage?: boolean;
  onOpen?: () => void;
}) {
  const [error, setError] = useState(""),
    [busy, setBusy] = useState(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    const c = new AbortController();
    request.current = c;
    return () => c.abort();
  }, []);
  if (!v.filename) return <p>Chưa có tệp. Đính kèm trước khi phát hành.</p>;
  const viewable = /^(application\/pdf|image\/)/.test(v.mime);
  const href =
    "/api/documents/" +
    v.document_id +
    "/" +
    v.version_id +
    "/file?inline=true&manage=" +
    manage;
  async function download() {
    const controller = request.current;
    if (!controller || controller.signal.aborted) return;
    setBusy(true);
    setError("");
    try {
      const { data, response } = await api.GET(
        "/api/documents/{did}/{vid}/file",
        {
          params: { path: path(v), query: { manage } },
          parseAs: "blob",
          signal: controller.signal,
        },
      );
      if (controller.signal.aborted) return;
      if (!response.ok || !data) throw new Error();
      const url = URL.createObjectURL(data);
      const a = document.createElement("a");
      a.href = url;
      a.download = v.filename;
      a.click();
      const revoke = () => URL.revokeObjectURL(url);
      controller.signal.addEventListener("abort", revoke, { once: true });
      window.setTimeout(() => {
        revoke();
        controller.signal.removeEventListener("abort", revoke);
      }, 1000);
      onOpen?.();
    } catch {
      setError(
        "Không thể tải tệp. Hãy mở lại tài liệu hoặc liên hệ quản trị viên để kiểm tra quyền và tệp lưu.",
      );
    } finally {
      setBusy(false);
    }
  }
  return (
    <div className="doc-file">
      <div className="doc-title">
        <Icon name="file" size={24} />
        <div>
          <strong>{v.filename}</strong>
          <small>
            {v.size.toLocaleString("vi-VN")} byte · {indexing[v.indexing]}
          </small>
        </div>
      </div>
      <div className="doc-actions">
        {viewable && (
          <a
            className="secondary"
            href={href}
            target="_blank"
            rel="noopener noreferrer"
            onClick={() => {
              const controller = request.current;
              if (!controller) return;
              window.addEventListener(
                "focus",
                () => {
                  if (!controller.signal.aborted) onOpen?.();
                },
                { once: true, signal: controller.signal },
              );
            }}
          >
            Mở tệp
          </a>
        )}
        <button
          type="button"
          disabled={busy}
          className="secondary"
          onClick={download}
        >
          {busy ? "Đang tải…" : "Tải tệp"}
        </button>
      </div>
      {error && <p role="alert">{error}</p>}
    </div>
  );
}
type Result<T> = { data?: T; error?: unknown };
export async function value<T>(call: Promise<Result<T>>) {
  const { data, error } = await call;
  if (error || data === undefined) throw new Error(message(error));
  return data;
}
export function failure(e: unknown) {
  return e instanceof Error && !(e instanceof TypeError)
    ? e.message
    : message(e);
}
export function Waiting({
  error,
  retry,
}: {
  error: string;
  retry: () => void;
}) {
  return error ? (
    <div className="doc-box">
      <p role="alert">{error}</p>
      <button className="secondary" onClick={retry}>
        Thử lại
      </button>
    </div>
  ) : (
    <p role="status" className="doc-box">
      Đang tải tài liệu…
    </p>
  );
}

"use client";
import {
  useEffect,
  useLayoutEffect,
  useRef,
  useState,
  useEffectEvent,
  type ReactNode,
} from "react";
import { message } from "@/lib/api";

export const number = (value?: string | number | null) =>
  value == null || value === "" ? "—" : BigInt(value).toLocaleString("vi-VN");
export const dateLabel = (date?: string | null) =>
  date ? date.slice(0, 10).split("-").reverse().join("/") : "—";
export const timeLabel = (value: string) =>
  new Date(value).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" });
export const id = () => crypto.randomUUID();

type Result<T> = { data?: T; error?: unknown; response: Response };
export function useRead<T>(
  key: string,
  load: (signal: AbortSignal) => Promise<Result<T>>,
  enabled = true,
) {
  const [tick, setTick] = useState(0);
  const [state, set] = useState<{ key: string; value?: T; error?: string }>();
  const stamp = key + "#" + tick;
  const fetchData = useEffectEvent(load);
  useEffect(() => {
    if (!enabled) return;
    const abort = new AbortController();
    fetchData(abort.signal)
      .then(({ data, error }) => {
        if (!abort.signal.aborted)
          set({
            key: stamp,
            value: data,
            error: data === undefined ? message(error) : undefined,
          });
      })
      .catch((e) => {
        if (!abort.signal.aborted) set({ key: stamp, error: message(e) });
      });
    return () => abort.abort();
  }, [stamp, enabled]);
  const current = state?.key === stamp ? state : undefined;
  return {
    value: current?.value,
    error: current?.error,
    refresh: () => setTick((v) => v + 1),
  };
}
export function Loading({
  error,
  refresh,
}: {
  error?: string;
  refresh: () => void;
}) {
  return error ? (
    <div role="alert" className="notice danger">
      {error}{" "}
      <button className="secondary" onClick={refresh}>
        Thử lại
      </button>
    </div>
  ) : (
    <p className="notice" role="status">
      Đang tải dữ liệu…
    </p>
  );
}
export function Title({
  title,
  intro,
  children,
}: {
  title: string;
  intro: string;
  children?: ReactNode;
}) {
  return (
    <header className="biz-title">
      <div>
        <h1>{title}</h1>
        <p>{intro}</p>
      </div>
      <div className="controls">{children}</div>
    </header>
  );
}
export function Modal({
  title,
  children,
  close,
  busy = false,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
  busy?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  // Đóng trước khi React tháo dialog khỏi DOM để trả focus về nút mở.
  useLayoutEffect(() => {
    const node = ref.current!;
    const opener = document.activeElement;
    node.showModal();
    return () => {
      node.close();
      if (opener instanceof HTMLElement && opener.isConnected)
        opener.focus({ preventScroll: true });
    };
  }, []);
  return (
    <dialog
      ref={ref}
      aria-label={title}
      onCancel={(e) => {
        e.preventDefault();
        if (!busy) close();
      }}
    >
      <header className="between">
        <h2>{title}</h2>
        <button className="secondary" onClick={close} disabled={busy}>
          Đóng
        </button>
      </header>
      <div className="dialog-body">{children}</div>
    </dialog>
  );
}
export function Pager({
  page,
  total,
  size,
  go,
}: {
  page: number;
  total: number;
  size: number;
  go: (p: number) => void;
}) {
  return (
    <div className="controls">
      <button
        className="secondary"
        disabled={page <= 1}
        onClick={() => go(page - 1)}
      >
        Trước
      </button>
      <span>
        Trang {page} / {Math.max(1, Math.ceil(total / size))}
      </span>
      <button
        className="secondary"
        disabled={page * size >= total}
        onClick={() => go(page + 1)}
      >
        Sau
      </button>
    </div>
  );
}
export async function download(result: Result<Blob>, name: string) {
  if (!result.data) throw result.error;
  const url = URL.createObjectURL(result.data);
  const a = document.createElement("a");
  a.href = url;
  a.download = name + ".xlsx";
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
export function Scroll({
  label,
  children,
}: {
  label: string;
  children: ReactNode;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const [hint, set] = useState("");
  function update() {
    const el = ref.current;
    if (!el) return;
    const left = el.scrollLeft > 1;
    const right = el.scrollWidth - el.clientWidth - el.scrollLeft > 1;
    set(
      left && right
        ? "← Cuộn bảng sang hai bên →"
        : right
          ? "Cuộn bảng sang phải →"
          : left
            ? "← Cuộn bảng sang trái"
            : "",
    );
    const sticky = el.querySelector("th");
    if (!sticky) return;
    const edge = sticky.getBoundingClientRect().right;
    const end = el.getBoundingClientRect().right;
    const heads = el.querySelectorAll("thead th");
    for (let i = 1; i < heads.length; i++) {
      const box = heads[i].getBoundingClientRect();
      const hide =
        box.width <= end - edge && (box.left < edge - 1 || box.right > end + 1);
      heads[i].classList.toggle("clipped", hide);
      el.querySelectorAll("tbody tr > :nth-child(" + (i + 1) + ")").forEach(
        (cell) => cell.classList.toggle("clipped", hide),
      );
    }
  }
  useEffect(() => {
    const ob = new ResizeObserver(update);
    ob.observe(ref.current!);
    ob.observe(ref.current!.firstElementChild!);
    return () => ob.disconnect();
  }, []);
  return (
    <>
      {hint && <small className="hint">{hint}</small>}
      <div
        tabIndex={0}
        aria-label={label}
        role="region"
        ref={ref}
        className="biz-scroll"
        onScroll={update}
      >
        {children}
      </div>
    </>
  );
}

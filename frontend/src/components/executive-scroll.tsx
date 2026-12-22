"use client";

import { type ReactNode, useEffect, useRef, useState } from "react";

export function ExecutiveScroll({ children }: { children: ReactNode }) {
  const ref = useRef<HTMLDivElement>(null);
  const [hint, setHint] = useState("");
  useEffect(() => {
    const el = ref.current!;
    function edges() {
      const left = el.scrollLeft > 1;
      const right = el.scrollLeft + el.clientWidth < el.scrollWidth - 1;
      setHint(
        left
          ? right
            ? "← Cuộn ngang để xem thêm cột →"
            : "← Xem lại cột bên trái"
          : right
            ? "Cuộn ngang để xem thêm cột →"
            : "",
      );
    }
    const watcher = new ResizeObserver(edges);
    watcher.observe(el);
    if (el.firstElementChild) watcher.observe(el.firstElementChild);
    el.addEventListener("scroll", edges, { passive: true });
    return () => {
      watcher.disconnect();
      el.removeEventListener("scroll", edges);
    };
  }, []);
  return (
    <div className="min-w-0">
      {hint && <p className="text-sm text-slate-600 mb-1">{hint}</p>}
      <div
        ref={ref}
        className="ex-scroll"
        tabIndex={hint ? 0 : undefined}
        role="region"
        aria-label="Bảng số liệu"
      >
        {children}
      </div>
    </div>
  );
}

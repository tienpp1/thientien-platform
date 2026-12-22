"use client";
import { useState } from "react";
import Link from "next/link";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { id, Loading, useRead, timeLabel } from "../../quan-tri/shared";
import "../../tong-quan/summary.css";

export default function Roadmap() {
  const read = useRead("tasks", (signal) =>
    api.GET("/api/roadmap", { signal }),
  );
  const [branch, choose] = useState(""),
    [status, filter] = useState(""),
    [busy, wait] = useState(false),
    [error, fail] = useState("");
  if (!read.value) return <Loading {...read} />;
  const progress = (task: Schema["RoadTask"]) => task.history[0]?.percent ?? 0;
  const state = (task: Schema["RoadTask"]) =>
    progress(task) === 100
      ? "Hoàn tất"
      : progress(task)
        ? "Đang làm"
        : "Chưa bắt đầu";
  const all = read.value.filter((t) => !branch || t.branch === branch);
  const shown = all.filter((t) => !status || state(t) === status);
  async function save(t: Schema["RoadTask"], percent: number) {
    if (busy) return;
    wait(true);
    fail("");
    try {
      const res = await api.POST("/api/roadmap", {
        body: {
          request_id: id(),
          key: t.key,
          revision: t.history[0]?.revision ?? 0,
          percent,
        },
      });
      if (res.error) throw res.error;
      read.refresh();
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="executive">
      <div className="ex-header">
        <h1>Lộ trình mở chuỗi</h1>
        <div className="ex-actions">
          <select
            aria-label="Chi nhánh"
            value={branch}
            onChange={(e) => choose(e.target.value)}
          >
            <option value="">Mọi chi nhánh</option>
            {Array.from(new Set(read.value.map((t) => t.branch))).map((b) => (
              <option key={b}>{b}</option>
            ))}
          </select>
          <select
            aria-label="Trạng thái"
            value={status}
            onChange={(e) => filter(e.target.value)}
          >
            <option value="">Mọi trạng thái</option>
            {["Chưa bắt đầu", "Đang làm", "Hoàn tất"].map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
      </div>
      <p className="ex-warn">
        Ví dụ giả lập chờ xác nhận · Đọc tài liệu không tự hoàn thành công việc.
      </p>
      <div className="ex-box">
        <h2>
          Tiến độ chung ·{" "}
          {all.length
            ? Math.round(
                all.reduce((n, t) => n + progress(t), 0) / all.length,
              ) + "%"
            : "—"}
        </h2>
        <p>
          {all.filter((t) => progress(t) === 100).length}/{all.length} đầu việc
          hoàn tất
        </p>
      </div>
      {error && <Loading error={error} refresh={read.refresh} />}
      {!shown.length && <p>Không có đầu việc phù hợp.</p>}
      {Array.from(new Set(shown.map((t) => t.stage))).map((s) => (
        <div className="ex-box" key={s}>
          <h2>{s}</h2>
          {shown
            .filter((t) => t.stage === s)
            .map((t) => (
              <details className="border-t py-2" key={t.key}>
                <summary>
                  {t.branch} · {t.label} · {state(t)} ({progress(t)}%)
                </summary>
                <p>
                  {t.owner} · Hạn {formatDate(t.due)}
                </p>
                {t.document && (
                  <Link href={"/mo-chuoi/" + t.document}>
                    Mở tài liệu liên quan
                  </Link>
                )}
                {t.editable && (
                  <form
                    className="ex-actions my-3"
                    onSubmit={(e) => {
                      e.preventDefault();
                      void save(
                        t,
                        Number(new FormData(e.currentTarget).get("percent")),
                      );
                    }}
                  >
                    <label>
                      Tiến độ (%)
                      <input
                        required
                        type="number"
                        min={0}
                        max={100}
                        name="percent"
                        defaultValue={progress(t)}
                      />
                    </label>
                    <button disabled={busy} className="ex-primary">
                      Cập nhật tiến độ
                    </button>
                  </form>
                )}
                <h3>Lịch sử</h3>
                {!t.history.length && <p>Chưa có cập nhật.</p>}
                {t.history.map((h) => (
                  <p key={h.revision}>
                    {timeLabel(h.at)} · {h.actor} · {h.percent}%
                  </p>
                ))}
              </details>
            ))}
        </div>
      ))}
    </section>
  );
}

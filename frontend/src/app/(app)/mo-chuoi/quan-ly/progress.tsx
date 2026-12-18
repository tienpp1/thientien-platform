import { useState, useEffect } from "react";
import { api, type Schema } from "@/lib/api";
import {
  type Directory,
  type Version,
  deadline,
  path,
  time,
  value,
  Waiting,
  failure,
} from "../shared";
const metrics = {
  all: "Phải đọc",
  read: "Đã xác nhận",
  unread: "Chưa xác nhận",
  overdue: "Trong đó quá hạn",
  late: "Xác nhận trễ",
  withdrawn: "Không còn được giao",
};
type Selection = { branch: string; show: keyof typeof metrics };
export function Progress({ dir, v }: { dir: Directory; v: Version }) {
  const [filter, set] = useState<Selection>({ branch: "", show: "all" });
  const [result, show] = useState<{
    report?: Schema["ReadingReport"];
    filter: Selection;
    error?: string;
  }>();
  useEffect(() => {
    let live = true;
    value(
      api.GET("/api/documents/manage/{did}/{vid}/progress", {
        params: {
          path: path(v),
          query: { ...filter, branch: filter.branch || undefined },
        },
      }),
    )
      .then((report) => {
        if (live) show({ report, filter });
      })
      .catch((e) => {
        if (live) show({ filter, error: failure(e) });
      });
    return () => {
      live = false;
    };
  }, [v, filter]);
  const r = result?.filter === filter ? result.report : undefined;
  return (
    <>
      <h2>Theo dõi xác nhận</h2>
      <p>
        {v.title} · Bản {v.version_no}
      </p>
      <label>
        Chi nhánh
        <select
          value={filter.branch}
          onChange={(e) => set({ ...filter, branch: e.target.value })}
        >
          <option value="">Tất cả trong phạm vi</option>
          {Object.entries(dir.branches).map(([k, name]) => (
            <option key={k} value={k}>
              {name}
            </option>
          ))}
        </select>
      </label>
      {!r ? (
        <Waiting
          retry={() => set({ ...filter })}
          error={result?.filter === filter ? (result.error ?? "") : ""}
        />
      ) : (
        <>
          {!r.total && <p>Không có người phải đọc.</p>}
          <div className="doc-metrics">
            {(Object.keys(metrics) as (keyof typeof metrics)[]).map((k) => (
              <button
                key={k}
                aria-pressed={filter.show === k}
                onClick={() => set({ ...filter, show: k })}
              >
                <b>{r[k === "all" ? "total" : k]}</b>
                {metrics[k]}
              </button>
            ))}
          </div>
          <h3>
            {metrics[filter.show]} · {r.people.length}
          </h3>
          {r.people.map((p) => (
            <div key={p.id} className="doc-item">
              <div>
                <strong>{p.name}</strong>
                <small>
                  {dir.branches[p.branch]} · Giao {time(p.assigned_at)}
                </small>
              </div>
              <div>
                {p.read_at
                  ? "Đã xác nhận " +
                    time(p.read_at) +
                    (p.late ? " · Trễ hạn" : "")
                  : p.withdrawn
                    ? "Đã thu hồi"
                    : p.overdue
                      ? "Quá hạn"
                      : p.opened_at
                        ? "Đã mở, chưa xác nhận"
                        : "Chưa mở"}
                <small>Hạn {deadline(p.due_at)}</small>
              </div>
            </div>
          ))}
          {!r.people.length && <p>Không có người trong nhóm này.</p>}
        </>
      )}
    </>
  );
}

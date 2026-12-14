"use client";
import { useState, useEffect } from "react";
import { flushSync } from "react-dom";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Icon } from "@/components/icon";
import { Charts } from "./charts";
import { Section } from "./tables";

const buttons = { print: "In", pdf: "Xuất PDF", xlsx: "Xuất Excel" };
const links = {
  detail: "I. Mua bán",
  purchase: "II. Thu mua",
  sales: "III. Sales",
  year: "IV. Tồn kho",
  buyer: "Theo người",
  group: "Theo nhóm",
};
const icons = { print: "print", pdf: "file", xlsx: "sheet" } as const;
type Query = { day?: string; branch?: string };

export default function Dashboard() {
  const [query, setQuery] = useState<Query>({});
  const [data, set] = useState<Schema["Report"]>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const [printing, print] = useState(false);
  const [notice, say] = useState("");
  useEffect(() => {
    const controller = new AbortController();
    api
      .GET("/api/reports/ceo", { params: { query }, signal: controller.signal })
      .then(({ data, error }) => {
        if (!controller.signal.aborted) {
          set(data);
          fail(data ? "" : message(error));
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) fail(message(e));
      });
    return () => controller.abort();
  }, [query]);
  function reload(q: Query) {
    set(undefined);
    fail("");
    say("");
    setQuery({ ...q });
  }
  async function output(kind: keyof typeof buttons) {
    if (!data) return;
    wait(true);
    say("");
    try {
      const {
        response,
        data: blob,
        error,
      } = await api.GET("/api/reports/ceo/{kind}", {
        params: {
          path: { kind },
          query: { ...query, day: data.data_date, run_id: data.run_id },
        },
        parseAs: "blob",
      });
      if (!response.ok || !blob) {
        say(message(error));
        return;
      }
      if (kind === "print") {
        const latest: Schema["Report"] = JSON.parse(await blob.text());
        flushSync(() => {
          set(latest);
          print(true);
        });
        window.addEventListener("afterprint", () => print(false), {
          once: true,
        });
        window.print();
      } else {
        const a = document.createElement("a");
        a.href = URL.createObjectURL(blob);
        a.download =
          "Thien-Tien-" + data.data_date + "-" + data.run_id + "." + kind;
        a.click();
        setTimeout(() => URL.revokeObjectURL(a.href), 30000);
        say("Đã tạo tệp " + (kind === "xlsx" ? "Excel" : "PDF") + ".");
      }
    } catch (e) {
      say(message(e));
    } finally {
      wait(false);
    }
  }
  async function run(action: Schema["Command"]["action"]) {
    if (
      !data ||
      !confirm(
        "Kiểm tra lại nguồn toàn công ty và thay bản đã phát hành khi đạt tất cả kiểm tra bắt buộc?",
      )
    )
      return;
    wait(true);
    say("");
    try {
      const { data: job, error } = await api.POST("/api/reports/ceo", {
        body: { run_id: data.run_id, day: data.data_date, action },
      });
      if (!job) {
        say(message(error));
        return;
      }
      reload(query);
      say(
        job.status === "PUBLISHED"
          ? "Đã phát hành bản #" + job.run_id
          : "Không phát hành vì " + job.failed.join(", "),
      );
    } catch (e) {
      say(message(e));
    } finally {
      wait(false);
    }
  }
  if (!data)
    return error ? (
      <div role="alert" className="notice">
        {error}{" "}
        <button className="secondary" onClick={() => reload({})}>
          Thử lại
        </button>
      </div>
    ) : (
      <div className="skeleton" role="status">
        Đang tải báo cáo…
        <div />
        <div />
        <div />
      </div>
    );
  const date = data.data_date;
  return (
    <article
      className={printing ? "printing" : ""}
      data-run={data.run_id}
      aria-busy={busy}
    >
      <div className="title-line">
        <div>
          <h1>
            Báo cáo tháng {date.slice(0, 7)}{" "}
            <span>· Lũy kế đến {formatDate(date)}</span>
          </h1>
          <p>
            Ngày báo cáo {formatDate(data.report_date)} · Từ 01/
            {formatDate(date).slice(3)} đến {formatDate(date)} · {data.scope}
          </p>
        </div>
        <div className="filters">
          <label>
            Ngày dữ liệu
            <select
              disabled={busy}
              value={date}
              onChange={(e) => reload({ ...query, day: e.target.value })}
            >
              {data.dates.map((d) => (
                <option key={d} value={d}>
                  {formatDate(d)}
                </option>
              ))}
            </select>
          </label>
          <label>
            Chi nhánh
            <select
              disabled={busy || Object.keys(data.branches).length === 1}
              value={query.branch || ""}
              onChange={(e) =>
                reload({ day: date, branch: e.target.value || undefined })
              }
            >
              {Object.keys(data.branches).length > 1 && (
                <option value="">Tất cả chi nhánh</option>
              )}
              {Object.entries(data.branches).map(([code, name]) => (
                <option key={code} value={code}>
                  {name}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>
      <div className="actions">
        <span className="published">
          <Icon name="check" size={15} />
          Đã phát hành #{data.run_id}
        </span>
        <span>Đồng bộ {data.synced_at}</span>
        <details>
          <summary>Nguồn và cảnh báo ({data.warnings.length})</summary>
          <p>{data.sources.join(" · ")}</p>
          {data.warnings.map((w) => (
            <p key={w}>{w}</p>
          ))}
        </details>
        {data.can_export && (
          <div className="outputs">
            {(Object.keys(buttons) as (keyof typeof buttons)[]).map((k) => (
              <button
                key={k}
                disabled={busy}
                onClick={() => output(k)}
                className={k === "xlsx" ? "button" : "secondary"}
              >
                <Icon name={icons[k]} size={16} />
                {buttons[k]}
              </button>
            ))}
          </div>
        )}
      </div>
      {data.blocked.map((b) => (
        <div className="notice blocked" role="alert" key={b}>
          BLOCK · {b}. Không phát hành lần xử lý lỗi. Đang xem bản hợp lệ #
          {data.run_id}.
        </div>
      ))}
      {data.warnings.length > 0 && (
        <div className="notice">
          <Icon name="info" size={16} />
          <span>{data.warnings.join(" ")}</span>
        </div>
      )}
      {busy && <p role="status">Đang xử lý…</p>}
      {notice && <p role="status">{notice}</p>}
      <Charts data={data} />
      <div className="jump">
        {Object.entries(links).map(([id, label]) => (
          <a key={id} href={"#" + id}>
            {label}
          </a>
        ))}
      </div>
      {data.tables.map((t) => (
        <Section table={t} key={t.key} printing={printing} />
      ))}
      {data.can_publish && !query.branch && (
        <div className="admin-actions">
          <strong>Phát hành toàn công ty</strong>
          <button
            className="secondary"
            onClick={() => run("rerun")}
            disabled={busy}
          >
            Chạy lại
          </button>
          {data.warnings.some((w) => w.startsWith("W")) &&
            !data.blocked.length && (
              <button
                className="button"
                onClick={() => run("accept")}
                disabled={busy}
              >
                Phát hành có cảnh báo
              </button>
            )}
        </div>
      )}
    </article>
  );
}

"use client";
import { useState, useEffect } from "react";
import { flushSync } from "react-dom";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Icon } from "@/components/icon";
import { Navigation } from "./navigation";
import { Alerts } from "./alerts";
import { Charts } from "./charts";
import { Section } from "./tables";
import Closing from "./closing";

const buttons = { print: "In", pdf: "Xuất PDF", xlsx: "Xuất Excel" };
const icons = { print: "print", pdf: "file", xlsx: "sheet" } as const;
type Query = { day?: string; branch?: string; run_id?: number };

export default function Dashboard() {
  const [query, setQuery] = useState<Query>(() => {
    if (typeof window === "undefined") return {};
    const params = new URLSearchParams(window.location.search);
    return {
      day: params.get("day") || undefined,
      run_id: Number(params.get("run_id")) || undefined,
      branch: params.get("branch") || undefined,
    };
  });
  const [data, set] = useState<Schema["Report"]>();
  const [filters, keep] =
    useState<Pick<Schema["Report"], "dates" | "branches" | "sample_day">>();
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
          if (data)
            keep({
              sample_day: data.sample_day,
              dates: data.dates,
              branches: data.branches,
            });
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
    setQuery({ day: q.day, branch: q.branch });
  }
  async function output(kind: keyof typeof buttons) {
    if (!data) return;
    wait(true);
    say("");
    try {
      const { response, data: blob } = await api.GET(
        "/api/reports/ceo/{kind}",
        {
          params: {
            path: { kind },
            query: { ...query, day: data.data_date, run_id: data.run_id },
          },
          parseAs: "blob",
        },
      );
      if (!response.ok || !blob) {
        say(
          "Không thể xuất báo cáo. Hãy kiểm tra quyền và tải lại bản đã phát hành.",
        );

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
      const {
        data: job,
        error,
        response,
      } = await api.POST("/api/reports/ceo", {
        body: { run_id: data.run_id, day: data.data_date, action },
      });
      if (!job) {
        if (response.status >= 500 || response.ok) throw new Error();
        if (response.status === 409)
          reload({ day: data.data_date, branch: query.branch });
        say(message(error));
        return;
      }
      reload({ day: data.data_date, branch: query.branch });
      say(
        job.status === "PUBLISHED"
          ? "Đã phát hành bản #" + job.run_id
          : "Không phát hành vì " + job.failed.join(", "),
      );
    } catch {
      reload({ day: data.data_date, branch: query.branch });
      say(
        "Chưa nhận được kết quả. Đang kiểm tra lại báo cáo ngày " +
          formatDate(data.data_date) +
          " từ bản #" +
          data.run_id +
          ". Đối chiếu phiên bản và cảnh báo trước khi chạy lại.",
      );
    } finally {
      wait(false);
    }
  }
  const feedback = error ? (
    <div role="alert" className="notice">
      {error}{" "}
      <button className="secondary" onClick={() => reload(query)}>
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
  const date = data?.data_date ?? query.day ?? filters?.dates[0] ?? "";
  const controls = filters && (
    <div className="filters">
      <label>
        Ngày dữ liệu
        <select
          disabled={busy}
          value={date}
          onChange={(e) => reload({ ...query, day: e.target.value })}
        >
          {filters.dates.map((d) => (
            <option key={d} value={d}>
              {formatDate(d)}
            </option>
          ))}
        </select>
      </label>
      <label>
        Chi nhánh
        <select
          disabled={busy || Object.keys(filters.branches).length === 1}
          value={query.branch || ""}
          onChange={(e) =>
            reload({ day: date, branch: e.target.value || undefined })
          }
        >
          {Object.keys(filters.branches).length > 1 && (
            <option value="">Tất cả chi nhánh</option>
          )}
          {Object.entries(filters.branches).map(([code, name]) => (
            <option key={code} value={code}>
              {name}
            </option>
          ))}
        </select>
      </label>
      {filters.sample_day && date !== filters.sample_day && (
        <button
          className="secondary"
          disabled={busy}
          onClick={() =>
            reload({ day: filters.sample_day!, branch: query.branch })
          }
        >
          Về ngày mẫu
        </button>
      )}
    </div>
  );
  if (!data)
    return (
      <>
        <div className="title-line">
          <h1>Báo cáo CEO</h1>
          {controls}
        </div>
        {feedback}
      </>
    );
  const actions = (
    <>
      {(Object.keys(buttons) as (keyof typeof buttons)[]).map((k) => (
        <button
          key={k}
          disabled={busy}
          onClick={(event) => {
            event.currentTarget.closest("details")?.removeAttribute("open");
            void output(k);
          }}
          className={k === "xlsx" ? "button" : "secondary"}
        >
          <Icon name={icons[k]} size={16} />
          {buttons[k]}
        </button>
      ))}
    </>
  );
  return (
    <article
      className={printing ? "printing" : ""}
      data-run={data.run_id}
      aria-busy={busy}
    >
      <div className="title-line">
        <div>
          <h1>
            Báo cáo tháng {formatDate(date).slice(3)}{" "}
            <span>· Lũy kế đến {formatDate(date)}</span>
          </h1>
          <p>
            Ngày báo cáo {formatDate(data.report_date)} · Từ 01/
            {formatDate(date).slice(3)} đến {formatDate(date)} · {data.scope}
          </p>
        </div>
        {controls}
      </div>
      <div className="actions">
        <span className="published">
          <Icon name="check" size={15} />
          Đã phát hành #{data.run_id}
        </span>
        <a
          className="font-medium text-teal-800 hover:underline print:hidden"
          href={
            "/quan-tri/tro-ly-ai?" +
            new URLSearchParams({
              page: "report",
              day: date,
              branch: query.branch || "",
            })
          }
        >
          Hỏi trợ lý
        </a>
        <details className="sources">
          <summary>
            Nguồn <span>· Đồng bộ {data.synced_at}</span>
          </summary>
          <p>
            {data.sources.join(" · ")} · {data.plan_source} · Đồng bộ{" "}
            {data.synced_at}
          </p>
        </details>
        {data.can_export && (
          <>
            <div className="outputs">{actions}</div>
            <details className="mobile-menu">
              <summary>Xuất báo cáo</summary>
              <div>{actions}</div>
            </details>
          </>
        )}
      </div>
      <Alerts data={data} printing={printing} />
      {busy && <p role="status">Đang xử lý…</p>}
      {notice && <p role="status">{notice}</p>}
      <Charts data={data} />
      <Navigation />
      {data.tables.map((t) => (
        <Section report={data} table={t} key={t.key} printing={printing} />
      ))}
      {!printing && (
        <Closing
          key={data.run_id + (query.branch ?? "")}
          report={data}
          branch={query.branch}
        />
      )}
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

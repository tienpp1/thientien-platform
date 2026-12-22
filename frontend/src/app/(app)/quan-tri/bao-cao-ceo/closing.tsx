"use client";
import { ExecutiveScroll } from "@/components/executive-scroll";
import { useState } from "react";
import { api, message, type Schema, can } from "@/lib/api";
import { useUser } from "@/components/session";
import { valueText } from "@/lib/report";
import { useRead, Loading, id } from "../shared";
import "../../tong-quan/summary.css";

type Props = { report: Schema["Report"]; branch?: string };
type Part = "inventory" | "sale" | "purchase";
const profiles = {
  CEO: "CEO · Toàn công ty",
  DN: "Đà Nẵng · Mua mới",
  HN_LONG: "Hà Nội · Long",
  HN_NGHIA: "Hà Nội · Nghĩa",
  QN_TUYEN: "Quy Nhơn · Tuyền",
};

export default function Closing(props: Props) {
  const [opened, toggle] = useState(false);
  return (
    <details
      className="executive ex-box my-3 print:hidden"
      onToggle={(event) => toggle(event.currentTarget.open)}
    >
      <summary>
        Đối soát V3 · Giá bán tồn kho, dòng nguồn và PDF theo hồ sơ
      </summary>
      {opened && <Body {...props} />}
    </details>
  );
}
function Body({ report, branch }: Props) {
  const user = useUser(),
    run = report.run_id;
  const read = useRead(String(run), (signal) =>
    api.GET("/api/executive/closing", {
      params: { query: { run, branch } },
      signal,
    }),
  );
  const [notice, tell] = useState(""),
    [busy, wait] = useState(false);
  const info = read.value;
  if (!info) return <Loading {...read} />;
  async function verify() {
    if (
      !info ||
      busy ||
      !confirm("Xác nhận các số đã đối chiếu trên bản #" + run + "?")
    )
      return;
    wait(true);
    tell("");
    try {
      const r = await api.POST("/api/executive/closing", {
        body: { request_id: id(), run, digest: info.digest },
      });
      if (!r.data) throw r.error;
      read.refresh();
    } catch (e) {
      tell(message(e));
    } finally {
      wait(false);
    }
  }
  async function pdf(profile: keyof typeof profiles) {
    wait(true);
    tell("");
    try {
      const r = await api.GET("/api/executive/profile", {
        params: { query: { run, profile } },
        parseAs: "blob",
      });
      if (!r.data) throw r.error;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(r.data);
      const names = {
        CEO: "CEO",
        DN: "Đà Nẵng",
        HN_LONG: "Hà Nội",
        HN_NGHIA: "Hà Nội",
        QN_TUYEN: "Quy Nhơn",
      };
      const recipient = {
        CEO: "",
        DN: "",
        HN_LONG: " - Long",
        HN_NGHIA: " - Nghĩa",
        QN_TUYEN: " - Tuyền",
      };
      const day = report.data_date.split("-").reverse().join("-");
      const hour = report.synced_at.slice(0, 5).replace(":", "h");
      a.download =
        "Báo cáo " +
        names[profile] +
        " " +
        day +
        " " +
        hour +
        recipient[profile] +
        ".pdf";
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1500);
    } catch (e) {
      tell(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <div className="grid gap-4">
      <p>
        Bản #{run} · {info.source} ·{" "}
        {info.verified
          ? "Xác nhận V3 #" + info.verified
          : "Chưa xác nhận đầy đủ V3"}
      </p>
      {info.barriers.map((b) => (
        <p key={b} className="ex-warn">
          {b}
        </p>
      ))}
      {report.can_publish &&
        !branch &&
        !info.verified &&
        can(user, "manage_plans", "quan_tri") &&
        can(user, "see_margin", "quan_tri") && (
          <button disabled={busy || !!info.barriers.length} onClick={verify}>
            Xác nhận đủ V3
          </button>
        )}
      {report.can_export && user.scope.kiot_codes == null && (
        <>
          <h3>Tải PDF theo hồ sơ · Chỉ thu hẹp phạm vi được xem</h3>
          <div className="ex-actions">
            {(Object.keys(profiles) as (keyof typeof profiles)[])
              .filter((p) => {
                if (
                  !can(user, "see_margin", "quan_tri") &&
                  p !== "HN_NGHIA" &&
                  p !== "QN_TUYEN"
                )
                  return false;
                if (p === "CEO")
                  return !branch && user.scope.branch_codes == null;
                const key = p.split("_")[0];
                return (!branch || branch === key) && key in report.branches;
              })
              .map((p) => (
                <button disabled={busy} key={p} onClick={() => pdf(p)}>
                  {profiles[p]}
                </button>
              ))}
          </div>
        </>
      )}
      <p role="status">{busy ? "Đang xử lý…" : notice}</p>
      <p>
        Doanh thu bán tồn gồm cả đơn chờ và hàng trả có năm nhập dạng số từ 1900
        đến 2025, loại điều chuyển nội bộ. Chỉ tiêu này khác tồn trên 180 ngày.
      </p>
      <p>
        Căn cứ tính giá bán tồn ·{" "}
        {Object.entries(info.bases)
          .map(([s, n]) => s + " (" + n + ")")
          .join(" · ") || "Không có dòng tồn"}
      </p>
      {info.tables.map((t) => (
        <details key={t.key}>
          <summary>
            {t.title} ·{" "}
            {valueText(t.rows[0].values[t.key === "forecast" ? 2 : 1])}
          </summary>
          <p>{t.note}</p>
          <ExecutiveScroll>
            <table>
              <thead>
                <tr>
                  <th>{t.heading}</th>
                  {t.columns.map((c) => (
                    <th key={c.title}>{c.title}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {t.rows.map((row, i) => (
                  <tr key={i} className={row.level <= 1 ? "font-bold" : ""}>
                    <th style={{ paddingLeft: 10 + row.level * 12 }}>
                      {row.label}
                    </th>
                    {row.values.map((v, k) => (
                      <td key={k}>
                        {t.columns[k].title === "Mã thiếu giá"
                          ? v
                          : valueText(v)}
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </ExecutiveScroll>
        </details>
      ))}
      <Lines branch={branch} report={report} />
    </div>
  );
}
function Lines({ report, branch }: Props) {
  const [section, select] = useState<Part>("inventory"),
    [code, filter] = useState(""),
    [page, show] = useState(1);
  const query = { run: report.run_id, branch, page, code, section };
  const read = useRead(JSON.stringify(query), (signal) =>
    api.GET("/api/executive/traces", { params: { query }, signal }),
  );
  return (
    <>
      <h3>Dòng nguồn đã phát hành</h3>
      <form
        className="ex-actions"
        onSubmit={(e) => {
          e.preventDefault();
          filter(String(new FormData(e.currentTarget).get("sku")).trim());
          show(1);
        }}
      >
        <select
          aria-label="Phân hệ"
          value={section}
          onChange={(e) => {
            select(e.target.value as Part);
            show(1);
          }}
        >
          <option value="inventory">Tồn</option>
          <option value="sale">Bán</option>
          <option value="purchase">Mua</option>
        </select>
        <input
          name="sku"
          aria-label="Mã hàng chính xác"
          placeholder="Mã hàng chính xác"
        />
        <button>Tra dòng gốc</button>
      </form>
      {read.value ? (
        <>
          {!read.value.length ? (
            <p>Không có dòng phù hợp.</p>
          ) : (
            <ExecutiveScroll>
              <table>
                <thead>
                  <tr>
                    {[
                      "Kiot / Mã",
                      "Chứng từ",
                      "Dòng nguồn",
                      "Quy tắc",
                      "SL",
                      "Giá trị gốc",
                      "Giá trị tồn bán",
                      "Căn cứ",
                    ].map((v) => (
                      <th key={v}>{v}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {read.value.map((a) => (
                    <tr key={a.kiot + a.ref}>
                      <th>
                        {a.kiot} / {a.code}
                      </th>
                      <td>{a.document}</td>
                      <td>{a.ref}</td>
                      <td>{a.rule}</td>
                      <td>{a.qty}</td>
                      <td>{valueText(a.amount)}</td>
                      <td>{valueText(a.selling)}</td>
                      <td>{a.basis}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </ExecutiveScroll>
          )}
          <div className="ex-actions">
            <button disabled={page === 1} onClick={() => show(page - 1)}>
              Trước
            </button>
            Trang {page}
            <button
              disabled={read.value.length !== 25}
              onClick={() => show(page + 1)}
            >
              Sau
            </button>
          </div>
        </>
      ) : (
        <Loading {...read} />
      )}
    </>
  );
}

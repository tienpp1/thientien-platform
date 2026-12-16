import { type CSSProperties, memo, useRef, useState, useEffect } from "react";
import type { Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { valueText } from "@/lib/report";
import { Card } from "@/components/ui/card";
type Table = Schema["Table"];
const Grid = memo(function Grid({
  table: t,
  from = 0,
  to = t.columns.length,
}: {
  table: Table;
  from?: number;
  to?: number;
}) {
  return (
    <table
      aria-label={t.title}
      style={{ "--columns": to - from } as CSSProperties}
    >
      <thead>
        <tr>
          <th scope="col">{t.heading}</th>
          {t.columns.slice(from, to).map((c, i) => (
            <th key={i} scope="col">
              {c.title}
            </th>
          ))}
        </tr>
      </thead>
      <tbody>
        {t.rows.map((r, i) => (
          <tr key={i} data-level={r.level}>
            <th scope="row">{r.caption ?? r.label}</th>
            {r.values.slice(from, to).map((v, j) => (
              <td
                key={j}
                data-negative={v?.startsWith("-") || undefined}
                data-tone={r.tones[j + from]}
              >
                {valueText(v, t.columns[j + from].unit)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
});
function GroupStatus({ report }: { report: Schema["Report"] }) {
  const causes = report.issues.filter((i) => ["W001", "C073"].includes(i.code));
  const stock = report.tables.find((t) => t.key === "year");
  const today = stock?.rows[0]?.values[0];
  const missing = report.issues.find((i) => i.code === "§8.3 IV");
  const available =
    stock?.rows.filter(
      (row) =>
        row.level === 0 ||
        (row.level === 1 &&
          Object.values(report.branches).includes(row.label)) ||
        (row.level === 2 && report.progress.length === 1),
    ) ?? [];
  return (
    <div className="group-status">
      <div className="group-reasons">
        <h3>
          {causes.length
            ? "Chưa thể hiển thị tồn kho theo nhóm sản phẩm"
            : missing
              ? missing.summary
              : "Không có dữ liệu phù hợp"}
        </h3>
        {causes.map((i) => (
          <p key={i.code}>
            <b>{i.code}</b> · {i.summary}.
          </p>
        ))}
        {causes.length > 0 && (
          <p>
            {causes[0].impact} {causes[0].action}
          </p>
        )}
        {missing && (
          <p>
            Ngày {formatDate(report.data_date)} thiếu bản chụp tồn.{" "}
            {missing.action}
          </p>
        )}
        {report.blocked.length > 0 && (
          <p>Bản mới chưa phát hành. Đang xem bản hợp lệ #{report.run_id}.</p>
        )}
      </div>
      {today != null && causes.length > 0 && (
        <div className="alternative">
          <h3>Tổng tồn kho ngày {formatDate(report.data_date)}</h3>
          <dl>
            {available.map((r) => (
              <div key={r.label} data-level={r.level}>
                <dt>{r.label}</dt>
                <dd>{valueText(r.values[0])}</dd>
              </div>
            ))}
          </dl>
        </div>
      )}
    </div>
  );
}

export const Section = memo(function Section({
  table: t,
  report,
  printing,
}: {
  table: Table;
  printing: boolean;
  report: Schema["Report"];
}) {
  const sheet = useRef<HTMLDivElement>(null);
  const [edge, setEdge] = useState(0);
  const context = useRef<HTMLSpanElement>(null);
  useEffect(() => {
    const el = sheet.current;
    if (!el) return;
    let branches: { start: number; name: string }[] = [];
    let frame = 0;
    let resized = true;
    function update() {
      frame = 0;
      if (!el) return;
      // Đọc kích thước sau khi tất cả bảng đã đặt xong chiều rộng.
      if (resized) {
        resized = false;
        const top = el.querySelector("thead")!.getBoundingClientRect().height;
        branches = Array.from(
          el.querySelectorAll<HTMLTableRowElement>('tr[data-level="1"]'),
        )
          .filter((row) =>
            Object.values(report.branches).includes(
              row.cells[0].textContent!.split(" · ")[0],
            ),
          )
          .map((row) => ({
            start: row.offsetTop - top,
            name: row.cells[0].textContent!,
          }))
          .reverse();
      }
      const left = el.scrollLeft > 1;
      const right = el.scrollWidth - el.clientWidth - el.scrollLeft > 1;
      setEdge((left ? 1 : 0) + (right ? 2 : 0));
      const name = branches.find((b) => el.scrollTop > b.start)?.name ?? "";
      const position = name ? "Dòng đầu · " + name : "";
      if (context.current && context.current.textContent !== position)
        context.current.textContent = position;
    }
    function schedule() {
      if (!frame) frame = requestAnimationFrame(update);
    }
    const observer = new ResizeObserver(([entry]) => {
      const width = Math.round(entry.contentRect.width);
      el.toggleAttribute("data-fit", width <= 1050);
      const label =
        width < 560 ? 116 : width < 720 ? 140 : width <= 1050 ? 160 : 200;
      const minimum = width < 391 ? 117 : width <= 980 ? 136 : 150;
      el.style.setProperty("--id-width", label + "px");
      el.style.setProperty(
        "--slots",
        String(Math.max(1, Math.floor((width - label) / minimum))),
      );
      el.style.scrollPaddingInlineStart = label + "px";
      resized = true;
      schedule();
    });
    observer.observe(el);
    el.addEventListener("scroll", schedule, { passive: true });
    return () => {
      observer.disconnect();
      el.removeEventListener("scroll", schedule);
      cancelAnimationFrame(frame);
    };
  }, [t, report]);
  const wide = t.columns[0].unit === "day";
  const splits = printing && wide ? Math.ceil(t.columns.length / 6) : 1;
  return (
    <Card
      id={t.key}
      tabIndex={-1}
      aria-label={t.title}
      className={"section " + (wide ? "stock" : "")}
    >
      <div className="section-title">
        <h2>
          {t.title}
          <span className="branch-context" ref={context} />
        </h2>
        <div className="table-controls">
          {[1, 2].map(
            (dir) =>
              (edge & dir) !== 0 && (
                <button
                  key={dir}
                  aria-label={
                    dir === 1 ? "Xem cột bên trái" : "Xem cột bên phải"
                  }
                  onClick={() => {
                    const el = sheet.current!;
                    const step = el
                      .querySelectorAll("thead th")[1]
                      .getBoundingClientRect().width;
                    el.scrollBy({
                      left: dir === 1 ? -step : step,
                      behavior: "instant",
                    });
                  }}
                >
                  {dir === 1 ? "← Trái" : "Phải →"}
                </button>
              ),
          )}
        </div>
      </div>
      {["detail", "sales"].includes(t.key) && (
        <p className="explain">
          DT là doanh thu · KH là kế hoạch tháng · Dấu — là không có số liệu
          hoặc không áp dụng.
        </p>
      )}
      {t.key === "group" && !t.rows.length ? (
        <GroupStatus report={report} />
      ) : (
        t.note && <p className="explain">{t.note}</p>
      )}
      {t.key === "purchase" && t.columns.some((c) => c.title === "LNG") && (
        <p className="explain">
          NCC là nhà cung cấp. LNG là tỷ suất lợi nhuận gộp dự kiến = (Tiền bán
          dự kiến − Tiền mua) / Tiền bán dự kiến. Hàng cũ theo người thu mua,
          hàng mới theo nhà cung cấp.
        </p>
      )}
      {wide && t.rows.length > 0 && (
        <p className="explain">
          Các dòng thụt vào đã nằm trong tổng phía trên.
        </p>
      )}
      {t.rows.length > 0 ? (
        <div
          className="sheet"
          ref={sheet}
          tabIndex={0}
          role="region"
          aria-label={"Bảng " + t.title}
        >
          {Array.from({ length: splits }, (_, i) => (
            <Grid
              key={i}
              table={t}
              from={i * 6}
              to={splits === 1 ? t.columns.length : (i + 1) * 6}
            />
          ))}
        </div>
      ) : (
        !t.note &&
        t.key !== "group" && (
          <p className="explain">Không phát sinh trong kỳ.</p>
        )
      )}
    </Card>
  );
});

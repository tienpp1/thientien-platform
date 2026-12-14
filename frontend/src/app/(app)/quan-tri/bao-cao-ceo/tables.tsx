import { type CSSProperties, memo, useRef, useState, useEffect } from "react";
import type { Schema } from "@/lib/api";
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
              <td key={j} data-tone={r.tones[j + from]}>
                {valueText(v, t.columns[j + from].unit)}
              </td>
            ))}
          </tr>
        ))}
      </tbody>
    </table>
  );
});
export const Section = memo(function Section({
  table: t,
  printing,
}: {
  table: Table;
  printing: boolean;
}) {
  const sheet = useRef<HTMLDivElement>(null);
  const [more, setMore] = useState(false);
  useEffect(() => {
    const el = sheet.current;
    if (!el) return;
    const update = () => {
      setMore(el.scrollWidth - el.clientWidth - el.scrollLeft > 1);
    };
    const observer = new ResizeObserver(() => {
      const width = el.clientWidth;
      el.toggleAttribute("data-fit", width <= 980);
      const label =
        width < 560 ? 116 : width < 720 ? 140 : width <= 980 ? 160 : 200;
      const minimum = width < 391 ? 117 : width <= 980 ? 136 : 150;
      el.style.setProperty("--id-width", label + "px");
      el.style.setProperty(
        "--slots",
        String(Math.max(1, Math.floor((width - label) / minimum))),
      );
      el.style.scrollPaddingInlineStart = label + "px";
      update();
    });
    observer.observe(el);
    el.addEventListener("scroll", update, { passive: true });
    return () => {
      observer.disconnect();
      el.removeEventListener("scroll", update);
    };
  }, [t]);
  const wide = t.columns[0].unit === "day";
  const splits = printing && wide ? Math.ceil(t.columns.length / 6) : 1;
  return (
    <Card id={t.key} className={"section " + (wide ? "stock" : "")}>
      <div className="section-title">
        <h2>{t.title}</h2>
        {more && (
          <button
            onClick={() =>
              sheet.current?.scrollBy({
                left: sheet.current.clientWidth / 2,
                behavior: "smooth",
              })
            }
          >
            Còn cột bên phải →
          </button>
        )}
      </div>
      {["detail", "sales"].includes(t.key) && (
        <p className="explain">DT là doanh thu · KH là kế hoạch tháng.</p>
      )}
      {t.note && <p className="explain">{t.note}</p>}
      {t.key === "purchase" && t.columns.some((c) => c.title === "LNG") && (
        <p className="explain">
          NCC là nhà cung cấp. LNG là tỷ suất lợi nhuận gộp dự kiến = (Tiền bán
          dự kiến − Tiền mua) / Tiền bán dự kiến. Hàng cũ theo người thu mua,
          hàng mới theo nhà cung cấp.
        </p>
      )}
      {t.rows.length > 0 ? (
        <div className="sheet" ref={sheet} tabIndex={0}>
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
        !t.note && <p className="explain">Không phát sinh trong kỳ.</p>
      )}
    </Card>
  );
});

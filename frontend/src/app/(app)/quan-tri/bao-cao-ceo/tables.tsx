import type { Schema } from "@/lib/api";
import { valueText } from "@/lib/report";
import { Card } from "@/components/ui/card";
type Table = Schema["Table"];
function Grid({
  table: t,
  from = 0,
  to = t.columns.length,
}: {
  table: Table;
  from?: number;
  to?: number;
}) {
  return (
    <table aria-label={t.title}>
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
            <th scope="row">{r.label}</th>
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
}
export function Section({
  table: t,
  printing,
}: {
  table: Table;
  printing: boolean;
}) {
  const wide = t.columns[0].unit === "day";
  const splits = printing && wide ? Math.ceil(t.columns.length / 6) : 1;
  return (
    <Card id={t.key} className={"section " + (wide ? "stock" : "")}>
      <h2>{t.title}</h2>
      {t.note && <p className="explain">{t.note}</p>}
      {t.key === "purchase" && t.columns.some((c) => c.title === "LNG") && (
        <p className="explain">
          LNG = (Tiền bán dự kiến − Tiền mua) / Tiền bán dự kiến. Hàng cũ theo
          người thu mua, hàng mới theo nhà cung cấp.
        </p>
      )}
      {t.rows.length > 0 ? (
        <div className="sheet" tabIndex={0}>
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
}

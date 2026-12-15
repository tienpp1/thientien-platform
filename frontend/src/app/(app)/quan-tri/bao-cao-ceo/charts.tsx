import type { Schema } from "@/lib/api";
import { valueText as fmt, rounded, paceLabel } from "@/lib/report";
import { Icon, type IconName } from "@/components/icon";
import { formatDate } from "@/lib/format";
import { Card } from "@/components/ui/card";
type Metric = Schema["Metric"];
function Kpi({
  metric: m,
  icon,
  title,
  help,
  missing,
}: {
  metric: Metric;
  icon: IconName;
  title: string;
  help: string;
  missing: string;
}) {
  const delta = m.pace === null ? null : m.variance;
  const direction = paceLabel(m, missing);
  return (
    <Card className="kpi">
      <div className="kpi-title">
        <span>
          <Icon name={icon} size={19} />
        </span>
        {title}
        <button type="button" className="hint" aria-label={help}>
          <Icon name="info" size={15} />
          <span role="tooltip">{help}</span>
        </button>
      </div>
      <strong data-amount={m.actual}>{fmt(m.actual)}</strong>
      <dl>
        {(["month", "pace"] as const).map((key) => {
          const isMonth = key === "month",
            tone = isMonth ? m.month_tone : m.pace_tone;
          return (
            <div key={key}>
              <dt
                title={
                  isMonth
                    ? "Kết quả / kế hoạch tháng"
                    : "Kết quả / (kế hoạch tháng × tỷ lệ thời gian)"
                }
              >
                {isMonth ? "Kế hoạch tháng" : "Cần đạt đến ngày dữ liệu"}
              </dt>
              <dd>{fmt(isMonth ? m.plan : m.target)}</dd>
              <dd
                data-tone={tone}
                title={isMonth ? "Tỷ lệ hoàn thành cả tháng" : direction}
              >
                {fmt(m[key], "ratio")}
              </dd>
            </div>
          );
        })}
      </dl>
      <div className="delta" data-tone={m.pace_tone}>
        <span>{direction}</span>
        <b>
          {delta === null
            ? "—"
            : (delta.startsWith("-") ? "Còn thiếu " : "") +
              fmt(delta.replace("-", ""))}
        </b>
      </div>
    </Card>
  );
}
function Chart({
  data,
  mode,
  missing,
}: {
  data: Schema["Report"];
  mode: "sale" | "buy";
  missing: string;
}) {
  const sale = mode === "sale";
  const series = sale
    ? (["completed", "forecast"] as const)
    : (["purchase"] as const);
  const rows = data.progress;
  const valid = rows.filter((r) => r[series[0]].month !== null).length;
  const allPlanned = valid === rows.length;
  // Tọa độ theo phần triệu, giữ nguyên tỷ lệ gốc cho nhãn và ngưỡng màu.
  const scale = (n: string | null) => rounded(n ?? "0", 6);
  const points = rows.flatMap((row) => series.map((k) => scale(row[k].month)));
  const zero = BigInt(0);
  const max = points.reduce((a, b) => (a > b ? a : b), scale("1"));
  const min = points.reduce((a, b) => (a < b ? a : b), zero);
  const length = (n: bigint) =>
    String((n * BigInt(1000000)) / (max - min)) + "e-4%";
  const position = (n: bigint) => length(n - min);
  return (
    <Card className="pace">
      <header>
        <h3>Tiến độ {sale ? "bán hàng" : "thu mua"}</h3>
        <div className="legend">
          <span className={series[0]}>Hoàn thành</span>
          {sale && <span className="forecast">Dự kiến</span>}
          {allPlanned && (
            <span className="target">Cần đạt {fmt(data.elapsed, "ratio")}</span>
          )}
        </div>
      </header>
      {rows.map((row) => (
        <div className="bar-row" key={row.label}>
          <strong>
            {row.label}
            {row[series[0]].pace_tone === "red" && (
              <span className="slow">{sale ? "Bán chậm" : "Thu mua chậm"}</span>
            )}
          </strong>
          <div>
            {row[series[0]].month === null ? (
              <div className="plan-missing">
                <span>{paceLabel(row[series[0]], missing)}</span>
                <div>
                  {series.map((k) => (
                    <div key={k}>
                      {k === "forecast"
                        ? "Dự kiến"
                        : sale
                          ? "Hoàn thành"
                          : "Thu mua"}{" "}
                      <b>{fmt(row[k].actual)}</b>
                    </div>
                  ))}
                </div>
              </div>
            ) : (
              series.map((key) => {
                const m = row[key];
                const fraction = scale(m.month);
                const label = fmt(m.month, "ratio");
                const state = paceLabel(m, missing);
                const text = [
                  row.label,
                  key === "forecast"
                    ? "Dự kiến"
                    : sale
                      ? "Hoàn thành"
                      : "Thu mua",
                  fmt(m.actual),
                  state,
                  ...(m.month === null
                    ? []
                    : [
                        "Kế hoạch tháng " + fmt(m.plan) + " (" + label + ")",
                        "Cần đạt đến ngày dữ liệu " +
                          fmt(m.target) +
                          " (" +
                          fmt(m.pace, "ratio") +
                          ")",
                      ]),
                ].join(" · ");
                return (
                  <button
                    type="button"
                    key={key}
                    className="bar"
                    aria-label={text}
                  >
                    <span className="track">
                      {m.month !== null && (
                        <>
                          <i
                            className={key}
                            style={{
                              left: position(fraction < zero ? fraction : zero),
                              width: length(
                                fraction < zero ? -fraction : fraction,
                              ),
                            }}
                          />
                          <b style={{ left: position(scale(data.elapsed)) }} />
                          <b
                            className="goal"
                            style={{ left: position(scale("1")) }}
                          />
                        </>
                      )}
                    </span>
                    <span>{m.month === null ? state : label}</span>
                    <span className="reading" role="tooltip">
                      {text}
                    </span>
                  </button>
                );
              })
            )}
          </div>
        </div>
      ))}
      <small>
        {valid > 0
          ? "Vạch nâu là tiến độ ngày, vạch mảnh là 100% kế hoạch tháng."
          : "Đã qua " + fmt(data.elapsed, "ratio") + " thời gian tháng."}
      </small>
    </Card>
  );
}
export function Charts({ data }: { data: Schema["Report"] }) {
  const total = data.progress[0];
  const missing =
    data.issues.some((i) => i.code === "§10") ||
    data.tables[0].rows.some((r) => r.values[0] !== null)
      ? "Chưa có kế hoạch"
      : "Không hiển thị kế hoạch";
  return (
    <>
      <div className="kpis">
        <Kpi
          missing={missing}
          metric={total.completed}
          icon="wallet"
          title="Doanh thu hoàn thành"
          help="Doanh thu đã trừ hàng trả lại và loại điều chuyển nội bộ."
        />
        <Kpi
          missing={missing}
          metric={total.forecast}
          icon="chart"
          title="Doanh thu dự kiến"
          help="Doanh thu hoàn thành cộng toàn bộ đơn chưa hoàn thành, loại điều chuyển nội bộ."
        />
        <Kpi
          missing={missing}
          metric={total.purchase}
          icon="bag"
          title="Thu mua"
          help="Giá trị thuần theo nhà cung cấp. Xem cảnh báo trả hàng và mục Nhập nội bộ tại phần II."
        />
      </div>
      {data.progress.some(
        (p) => p.completed.pace !== null || p.purchase.pace !== null,
      ) && (
        <p className="pace-help">
          Đến {formatDate(data.data_date)}, đã qua {fmt(data.elapsed, "ratio")}{" "}
          thời gian tháng. Vượt phần kế hoạch tương ứng là vượt tiến độ, kể cả
          khi chưa đạt 100% kế hoạch tháng.
        </p>
      )}
      <div className="trends">
        <Chart missing={missing} data={data} mode="sale" />
        <Chart missing={missing} data={data} mode="buy" />
      </div>
    </>
  );
}

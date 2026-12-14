import type { Schema } from "@/lib/api";
import { valueText as fmt, rounded } from "@/lib/report";
import { Icon, type IconName } from "@/components/icon";
import { Card } from "@/components/ui/card";
type Metric = Schema["Metric"];
const status = {
  green: "Đạt",
  amber: "Gần đạt",
  red: "Chưa đạt",
  neutral: "Chưa có tỷ lệ",
};
function Kpi({
  metric: m,
  icon,
  title,
  help,
}: {
  metric: Metric;
  icon: IconName;
  title: string;
  help: string;
}) {
  const delta = m.variance;
  const direction =
    delta === null
      ? "Chưa có kế hoạch"
      : delta.startsWith("-")
        ? "Còn thiếu"
        : rounded(delta, 8) === BigInt(0)
          ? "Đúng tiến độ"
          : "Vượt tiến độ";
  return (
    <Card className="kpi">
      <div className="kpi-title">
        <span>
          <Icon name={icon} size={19} />
        </span>
        {title}
        <span tabIndex={0} className="hint" aria-label={help}>
          <Icon name="info" size={15} />
          <span role="tooltip">{help}</span>
        </span>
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
              <dd data-tone={tone} title={status[tone]}>
                {fmt(m[key], "ratio")}
              </dd>
            </div>
          );
        })}
      </dl>
      <div className="delta" data-tone={m.pace_tone}>
        <span>{direction}</span>
        <b>{delta === null ? "—" : fmt(delta.replace("-", ""))}</b>
      </div>
    </Card>
  );
}
function Chart({
  data,
  mode,
}: {
  data: Schema["Report"];
  mode: "sale" | "buy";
}) {
  const sale = mode === "sale";
  const series = sale
    ? (["completed", "forecast"] as const)
    : (["purchase"] as const);
  const rows = data.progress;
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
        <h3>Tiến độ {sale ? "bán" : "mua"}</h3>
        <div className="legend">
          <span className={series[0]}>Hoàn thành</span>
          {sale && <span className="forecast">Dự kiến</span>}
          <span className="target">Cần đạt {fmt(data.elapsed, "ratio")}</span>
        </div>
      </header>
      {rows.map((row) => (
        <div className="bar-row" key={row.label}>
          <strong>{row.label}</strong>
          <div>
            {series.map((key) => {
              const m = row[key];
              const fraction = scale(m.month);
              const label = fmt(m.month, "ratio");
              const text =
                row.label +
                " · " +
                (key === "forecast" ? "Dự kiến" : "Hoàn thành") +
                " · " +
                fmt(m.actual) +
                " / " +
                fmt(m.plan) +
                " · " +
                label +
                " · Cần đạt " +
                fmt(m.target);
              return (
                <div
                  key={key}
                  className="bar"
                  aria-label={text}
                  tabIndex={0}
                  role="img"
                >
                  <div className="track">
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
                  </div>
                  <span>{label}</span>
                  <span className="reading" role="tooltip">
                    {text}
                  </span>
                </div>
              );
            })}
          </div>
        </div>
      ))}
      <small>
        Vạch cuối kế hoạch ở 100% · {fmt(data.elapsed, "ratio")} thời gian đã
        qua
      </small>
    </Card>
  );
}
export function Charts({ data }: { data: Schema["Report"] }) {
  const total = data.progress[0];
  return (
    <>
      <div className="kpis">
        <Kpi
          metric={total.completed}
          icon="wallet"
          title="Doanh thu hoàn thành"
          help="Doanh thu đã hoàn thành gồm trả hàng âm, loại điều chuyển nội bộ."
        />
        <Kpi
          metric={total.forecast}
          icon="chart"
          title="Doanh thu dự kiến"
          help="Doanh thu hoàn thành cộng toàn bộ đơn chưa hoàn thành, loại điều chuyển nội bộ."
        />
        <Kpi
          metric={total.purchase}
          icon="bag"
          title="Thu mua"
          help="Giá trị thuần theo nhà cung cấp sau trả hàng. Xem nhập nội bộ tại khối II."
        />
      </div>
      <div className="trends">
        <Chart data={data} mode="sale" />
        <Chart data={data} mode="buy" />
      </div>
    </>
  );
}

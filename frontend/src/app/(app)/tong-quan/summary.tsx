"use client";
import { ExecutiveScroll } from "@/components/executive-scroll";
import { Suspense } from "react";
import Link from "next/link";
import { useRouter, useSearchParams, usePathname } from "next/navigation";
import { useUser } from "@/components/session";
import { api, type Schema } from "@/lib/api";
import { valueText as money } from "@/lib/report";
import { annualComparison, ratio } from "@/lib/annual";
import { formatDate } from "@/lib/format";
import { Loading, useRead } from "../quan-tri/shared";
import "./summary.css";

export default function Summary({ monthly = false }: { monthly?: boolean }) {
  return (
    <Suspense fallback={<p>Đang mở tổng quan…</p>}>
      <Panel monthly={monthly} />
    </Suspense>
  );
}

function Panel({ monthly }: { monthly: boolean }) {
  const params = useSearchParams(),
    router = useRouter(),
    path = usePathname(),
    user = useUser();
  const year = Number(params.get("year")) || undefined;
  const res = useRead(String(year), (signal) =>
    api.GET("/api/executive/overview", { params: { query: { year } }, signal }),
  );
  const { value: data } = res;
  const book = useRead(
    String(data?.year),
    (signal) =>
      api.GET("/api/executive/years", {
        params: { query: { year: data!.year } },
        signal,
      }),
    !!data &&
      user.scope.branch_codes == null &&
      user.scope.kiot_codes == null &&
      !!user.scope.flags?.see_margin &&
      !!user.scope.flags?.see_plan &&
      !monthly,
  );
  if (!data) return <Loading {...res} />;
  const codes = Object.keys(data.branches);
  const branch = params.get("branch") || (codes.length === 1 ? codes[0] : "");
  const rows = data.rows.filter((r) => r.branch === branch);
  const month =
    Number(params.get("month")) || Number(rows.at(-1)?.day.slice(5, 7));
  const current = monthly
    ? rows.find((r) => Number(r.day.slice(5, 7)) === month)
    : rows.at(-1);
  const ytd = data.totals.find((t) => t.branch === branch);
  const next = (key: string, value: string) => {
    const q = new URLSearchParams(params);
    q.set(key, value);
    if (key === "year") {
      q.delete("month");
      q.delete("edition");
    }
    router.push(path + "?" + q, { scroll: false });
  };
  const history = book.value?.versions ?? [];
  const versions = history.filter(
    (v) => !history.find((item) => item.number === v.number)?.archived,
  );
  const edition = versions.find((v) => v.id === Number(params.get("edition")));
  const plan = (col: number) =>
    edition
      ? edition.plan.cells.reduce(
          (n, c, i) =>
            n +
            (!branch || ["DN", "HN", "QN", "HCM"][Math.floor(i / 12)] === branch
              ? c[col] + c[col + 1]
              : 0),
          0,
        )
      : null;
  const selling = plan(0),
    buying = plan(2);
  const prefix = "?year=" + data.year + "&branch=" + branch;
  const monthUrl = (m: number) => "/tong-quan/thang" + prefix + "&month=" + m;
  const report = (r: Schema["Close"]) =>
    "/quan-tri/bao-cao-ceo?day=" +
    r.day +
    "&branch=" +
    r.branch +
    "&run_id=" +
    r.run;
  const max = Math.max(
    1,
    ...rows.flatMap((r) => [
      Number(r.progress.completed.actual),
      Number(r.progress.purchase.actual),
    ]),
  );
  const sums = current && (monthly ? current.progress : ytd);
  const title = monthly ? "Tổng quan tháng" : "Tổng quan năm";
  return (
    <section className="executive" data-overview="">
      <div className="ex-header">
        <div>
          <p className="ex-eyebrow">
            ĐIỀU HÀNH · {data.branches[branch] ?? "Toàn công ty"}
          </p>
          <h1>{title}</h1>
        </div>
        <div className="ex-actions">
          <select
            aria-label="Năm báo cáo"
            value={data.year}
            onChange={(e) => next("year", e.target.value)}
          >
            {data.years.map((y) => (
              <option key={y}>{y}</option>
            ))}
          </select>
          {monthly && (
            <select
              aria-label="Tháng báo cáo"
              value={month}
              onChange={(e) => next("month", e.target.value)}
            >
              {Array.from({ length: 12 }, (_, i) => (
                <option value={i + 1} key={i}>
                  Tháng {i + 1}
                </option>
              ))}
            </select>
          )}
          <select
            aria-label="Chi nhánh tổng quan"
            value={branch}
            onChange={(e) => next("branch", e.target.value)}
          >
            {codes.length > 1 && <option value="">Toàn công ty</option>}
            {codes.map((b) => (
              <option key={b} value={b}>
                {data.branches[b]}
              </option>
            ))}
          </select>
        </div>
      </div>
      <p className="text-sm text-slate-500">
        <span>{user.username}</span> · Nguồn báo cáo CEO đã phát hành{" "}
        {current && (
          <>
            · Đã phát hành ngày dữ liệu {formatDate(current.day)} · #
            {current.run}
          </>
        )}
      </p>
      {data.blocked.length > 0 && (
        <p className="ex-warn">
          Có lần xử lý bị chặn · {data.blocked.join(", ")}. Đang dùng bản hợp
          lệ.
        </p>
      )}
      {!current || !sums ? (
        <p className="ex-box">Chưa có báo cáo cho kỳ và phạm vi này.</p>
      ) : (
        <>
          {!monthly && (
            <p className="ex-warn">
              Đã có {rows.length}/12 tháng ·{" "}
              {rows
                .map(
                  (r) =>
                    "T" +
                    Number(r.day.slice(5, 7)) +
                    (r.full ? "" : " đến " + formatDate(r.day)),
                )
                .join(", ")}
              . Tháng thiếu để trống. Tồn và đơn chờ chỉ lấy tại lần chốt cuối.
            </p>
          )}
          <div className="ex-metrics">
            {(
              [
                ["Doanh thu hoàn thành", sums.completed, selling],
                ["Thu mua thuần", sums.purchase, buying],
              ] as const
            ).map(([label, m, annual]) => (
              <div className="ex-box" key={label}>
                <h3>{label}</h3>
                <strong>{money(m.actual)}</strong>
                {monthly ? (
                  <p>
                    Kế hoạch tháng{" "}
                    {money(
                      label === "Thu mua thuần"
                        ? current.progress.purchase.plan
                        : current.progress.completed.plan,
                    )}
                  </p>
                ) : (
                  annual !== null &&
                  edition && (
                    <p>
                      {edition.covered.length === 12
                        ? "So bản năm · " +
                          money(String(annual)) +
                          " · " +
                          annualComparison(m.actual, annual, edition.covered)
                        : "Chưa so cả năm · Mới lập " +
                          edition.covered.length +
                          "/12 tháng"}
                    </p>
                  )
                )}
                <p>Cần đạt đến kỳ · {money(m.target)}</p>
                {m.pace ? (
                  <b
                    className={
                      Number(m.pace) < 0.85
                        ? "text-red-800"
                        : Number(m.pace) < 1
                          ? "text-amber-800"
                          : "text-teal-700"
                    }
                  >
                    {Number(m.variance) < 0
                      ? "Thiếu"
                      : Number(m.pace) === 1
                        ? "Đúng tiến độ"
                        : "Vượt"}{" "}
                    {money(m.variance?.replace("-", "") ?? null)} ·{" "}
                    {money(m.pace, "ratio")}
                  </b>
                ) : (
                  <p>Chưa đủ kế hoạch để tính tiến độ</p>
                )}
              </div>
            ))}
            <div className="ex-box">
              <h3>Tồn vốn cuối kỳ</h3>
              <strong>{money(current.stock)}</strong>
              <p>
                {current.stock === null
                  ? "Thiếu bản chụp tồn"
                  : "Ngày " + formatDate(current.day)}
              </p>
              <p>Đơn chờ · {money(current.pending)}</p>
              {monthly && (
                <b>Dự kiến {money(current.progress.forecast.actual)}</b>
              )}
            </div>
          </div>
          {monthly ? (
            <div className="ex-box">
              <h2>Tiến độ tháng {month}</h2>
              <p>
                Riêng ngày {formatDate(current.day)} bán hoàn thành{" "}
                {money(current.daily)}. Các thẻ trên lũy kế từ đầu tháng.
              </p>
              {(
                [
                  ["Hoàn thành", current.progress.completed],
                  ["Dự kiến", current.progress.forecast],
                  ["Thu mua", current.progress.purchase],
                ] as const
              ).map(([name, m]) => (
                <div key={name} className="ex-scale">
                  <span>{name}</span>
                  <div>
                    {m.month !== null && (
                      <i
                        style={{
                          width:
                            Math.max(0, Math.min(100, Number(m.month) * 100)) +
                            "%",
                        }}
                      />
                    )}
                  </div>
                  <b>
                    {money(m.month, "ratio")} tháng · {money(m.pace, "ratio")}{" "}
                    tiến độ
                  </b>
                </div>
              ))}
              <p>
                {current.source} · Thanh màu thể hiện tỷ lệ hoàn thành kế hoạch
                cả tháng. Tiến độ tính đến {formatDate(current.day)}.
              </p>
              <div className="ex-actions">
                <Link className="ex-primary" href={report(current)}>
                  Mở báo cáo ngày {formatDate(current.day)}
                </Link>
                <Link
                  href={
                    "/quan-tri/tro-ly-ai?page=report&day=" +
                    current.day +
                    "&branch=" +
                    branch
                  }
                >
                  Hỏi trợ lý
                </Link>
              </div>
            </div>
          ) : (
            <>
              <div className="ex-box">
                <div className="ex-header">
                  <h2>Xu hướng 12 tháng</h2>
                  <span className="text-sm">
                    <b className="text-blue-700">● Bán</b>　
                    <b className="text-teal-700">● Mua</b> · Chọn tháng để xem
                  </span>
                </div>
                <div className="ex-trend">
                  {Array.from({ length: 12 }, (_, i) => {
                    const r = rows.find(
                      (v) => Number(v.day.slice(5, 7)) === i + 1,
                    );
                    return (
                      <Link
                        key={i}
                        href={monthUrl(i + 1)}
                        title={
                          r
                            ? money(r.progress.completed.actual) +
                              " / " +
                              money(r.progress.purchase.actual)
                            : "Chưa có dữ liệu"
                        }
                      >
                        <div>
                          {r
                            ? [r.progress.completed, r.progress.purchase].map(
                                (m, j) => (
                                  <i
                                    key={j}
                                    style={{
                                      height:
                                        Math.max(
                                          0,
                                          (Number(m.actual) / max) * 100,
                                        ) + "%",
                                    }}
                                  />
                                ),
                              )
                            : "—"}
                        </div>
                        T{i + 1}
                      </Link>
                    );
                  })}
                </div>
                <details>
                  <summary>Đối chiếu từng kỳ và nguồn kế hoạch</summary>
                  {rows.map((r) => (
                    <p key={r.run}>
                      <Link href={monthUrl(Number(r.day.slice(5, 7)))}>
                        {formatDate(r.day)}
                      </Link>{" "}
                      · #{r.run} · {r.source} · Bán{" "}
                      {money(r.progress.completed.actual)} · Mua{" "}
                      {money(r.progress.purchase.actual)} · Chờ{" "}
                      {money(r.pending)}
                    </p>
                  ))}
                </details>
              </div>
              <div className="ex-box">
                <div className="ex-actions">
                  <h2>So sánh với kế hoạch năm</h2>
                  <select
                    aria-label="Bản năm so sánh"
                    value={edition?.id ?? ""}
                    onChange={(e) => next("edition", e.target.value)}
                  >
                    <option value="">
                      {versions.length ? "Chọn bản năm" : "Chưa có bản năm"}
                    </option>
                    {versions.map((v) => (
                      <option key={v.id} value={v.id}>
                        {v.name} · V{v.number}.{v.revision} · {v.covered.length}
                        /12 tháng
                      </option>
                    ))}
                  </select>
                </div>
                {book.error && <Loading {...book} />}
                {selling !== null && buying !== null ? (
                  <p>
                    {edition && edition.covered.length < 12 && (
                      <strong>
                        Chỉ gồm tháng {edition.covered.join(", ")} ·{" "}
                      </strong>
                    )}{" "}
                    Bán {money(String(selling))} · Mua {money(String(buying))} ·
                    LNG kế hoạch {money(String(selling - buying))} ·{" "}
                    {ratio(selling - buying, selling)}
                  </p>
                ) : (
                  <p>
                    Kế hoạch đến kỳ dựa trên từng bản chốt. Chọn bản năm để đối
                    chiếu thêm.
                  </p>
                )}
              </div>
            </>
          )}
          <div className="ex-box">
            <h2>
              {monthly
                ? "Chi nhánh cần chú ý"
                : "So sánh chi nhánh · lũy kế có dữ liệu"}
            </h2>
            <ExecutiveScroll>
              <table>
                <thead>
                  <tr>
                    <th>Chi nhánh</th>
                    <th>Bán hoàn thành</th>
                    <th>So tiến độ</th>
                    <th>Thu mua</th>
                    <th>So tiến độ</th>
                    <th>Tồn vốn</th>
                  </tr>
                </thead>
                <tbody>
                  {data.rows
                    .filter((r) => r.day === current.day && r.branch)
                    .sort(
                      (a, b) =>
                        Number(a.progress.completed.pace ?? 100) -
                        Number(b.progress.completed.pace ?? 100),
                    )
                    .map((r) => {
                      const entry = monthly
                        ? r.progress
                        : data.totals.find((t) => t.branch === r.branch)!;
                      return (
                        <tr key={r.branch}>
                          <td>
                            <Link
                              href={
                                monthly
                                  ? report(r)
                                  : "/tong-quan?year=" +
                                    data.year +
                                    "&branch=" +
                                    r.branch
                              }
                            >
                              {r.progress.label}
                            </Link>
                          </td>
                          {[entry.completed, entry.purchase].map((m, i) => (
                            <Cells key={i} m={m} />
                          ))}
                          <td>{money(r.stock)}</td>
                        </tr>
                      );
                    })}
                </tbody>
              </table>
            </ExecutiveScroll>
          </div>
        </>
      )}
    </section>
  );
}
function Cells({ m }: { m: Schema["YearMetric"] }) {
  return (
    <>
      <td>{money(m.actual)}</td>
      <td className={m.pace && Number(m.pace) < 1 ? "text-amber-800" : ""}>
        {money(m.pace, "ratio")}{" "}
        {m.pace && Number(m.pace) < 1
          ? "· Thiếu " + money(m.variance?.replace("-", "") ?? null)
          : ""}
      </td>
    </>
  );
}

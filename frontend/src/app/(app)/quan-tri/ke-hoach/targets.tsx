"use client";
import { ExecutiveScroll } from "@/components/executive-scroll";
import { useState } from "react";
import { api, message, type Schema } from "@/lib/api";
import { useUser } from "@/components/session";
import { labels, parseMoney } from "@/lib/plan";
import { id, number, Loading, timeLabel, useRead } from "../shared";
import "../../tong-quan/summary.css";

export default function Targets(props: {
  grid: Schema["Grid"];
  dirty: boolean;
  branch: string;
  values: Record<string, string>;
}) {
  const user = useUser();
  const [opened, toggle] = useState(false);
  if (
    user.scope.branch_codes != null ||
    user.scope.kiot_codes != null ||
    !user.scope.flags?.see_margin
  )
    return null;
  return (
    <details
      className="executive ex-box my-3"
      onToggle={(event) => toggle(event.currentTarget.open)}
    >
      <summary>Đối chiếu nguồn báo cáo · Bản năm và KPI cá nhân</summary>
      {opened && (
        <Sources key={props.grid.month + props.grid.revision} {...props} />
      )}
    </details>
  );
}
function Sources({
  grid,
  dirty,
  branch,
  values,
}: {
  grid: Schema["Grid"];
  dirty: boolean;
  branch: string;
  values: Record<string, string>;
}) {
  const { month, revision, editable } = grid;
  const read = useRead(month, (signal) =>
    api.GET("/api/executive/targets", { params: { query: { month } }, signal }),
  );
  const book = useRead(month, (signal) =>
    api.GET("/api/executive/years", {
      params: { query: { year: Number(month.slice(0, 4)) } },
      signal,
    }),
  );
  const [edition, pick] = useState(0),
    [raw, paste] = useState(""),
    [notice, tell] = useState("");
  const [preview, show] = useState<Schema["TargetReview"]>();
  const [busy, wait] = useState(false);
  if (!book.value) return <Loading {...book} />;
  if (read.value === undefined) return <Loading {...read} />;
  const last = read.value;
  const versions = book.value.versions
    .filter((v) => v.covered.includes(Number(month.slice(5, 7))))
    .filter((v, _, list) => !list.find((x) => x.number === v.number)?.archived);
  const version = versions.find((v) => v.id === edition);
  const original =
    version?.plan.cells[
      ["DN", "HN", "QN", "HCM"].indexOf(branch) * 12 +
        Number(month.slice(5, 7)) -
        1
    ];
  async function confirmSet(confirming: boolean) {
    if (busy || dirty || !version) return;
    if (
      confirming &&
      !confirm(
        "Xác nhận bản năm cho bốn chi nhánh và bộ KPI cá nhân đã xem? Chỉ áp dụng cho lần phát hành mới.",
      )
    )
      return;
    wait(true);
    tell("");
    try {
      const r = await api.POST("/api/executive/targets", {
        body: {
          request_id: id(),
          month,
          edition,
          revision,
          previous: last?.id ?? null,
          raw,
          confirm: confirming,
        },
      });
      if (!r.data) throw r.error;
      if (confirming) {
        show(undefined);
        tell(
          "Đã xác nhận nguồn #" +
            r.data.id +
            ". Chạy lại để phát hành bản mới.",
        );
        read.refresh();
      } else show(r.data);
    } catch (e) {
      tell(message(e));
    } finally {
      wait(false);
    }
  }
  const rows = grid.rows.filter((r) => preview || r.branch === branch);
  return (
    <div className="grid gap-3">
      <p>
        {last
          ? last.source +
            " · KPI #" +
            last.id +
            " · " +
            timeLabel(last.confirmed_at ?? "")
          : "Chưa liên kết · Nguồn báo cáo là lưới kế hoạch tháng M5."}{" "}
        {last?.changed &&
          "Lưới đã đổi. Cần xác nhận lại trước khi ghi ra ngoài."}
      </p>
      <p>
        Bản năm cung cấp chỉ tiêu chi nhánh. Lưới tháng giữ riêng các số đã
        chỉnh. KPI cá nhân dùng lưới đã lưu và các dòng thay thế bên dưới. Thu
        mua đối chiếu hàng cũ.
      </p>
      <label>
        Phiên bản năm
        <select
          value={edition}
          disabled={busy}
          onChange={(e) => {
            pick(+e.target.value);
            show(undefined);
          }}
        >
          <option value={0}>Chọn để đối chiếu</option>
          {versions.map((v) => (
            <option value={v.id} key={v.id}>
              {v.name} · V{v.number}.{v.revision}
            </option>
          ))}
        </select>
      </label>
      {editable && (
        <>
          <label>
            Nhập KPI từ Excel · Dán các cột ngăn cách bằng Tab hoặc dấu chấm
            phẩy
            <textarea
              rows={3}
              value={raw}
              disabled={busy}
              onChange={(e) => {
                paste(e.target.value);
                show(undefined);
              }}
              placeholder={"Tháng;Chi nhánh;Mã nhân viên;Họ tên;Nhóm;KPI"}
            />
          </label>
          <p>
            Nhóm Sales hoặc Thu mua cũ · Tháng {month.slice(0, 7)}. Ma trận thay
            Tháng và KPI bằng cột YYYY-MM. Chỉ dùng mã đã liên kết tài khoản. Để
            mã trống nếu tên duy nhất, đã xác minh. Dòng không gửi giữ số ở
            lưới.
          </p>
          {dirty && <p>Lưu hoặc hoàn tác phần đang sửa trước khi đối chiếu.</p>}
          <div className="ex-actions">
            <button
              onClick={() => confirmSet(false)}
              disabled={busy || !version || dirty}
            >
              Xem trước cả bốn chi nhánh
            </button>
          </div>
        </>
      )}
      <p role="status">{notice}</p>
      {(preview ?? last)?.warnings.map((w) => (
        <p key={w} className="text-amber-800">
          {w}
        </p>
      ))}
      <ExecutiveScroll>
        <table>
          <thead>
            <tr>
              <th>Chỉ tiêu</th>
              <th>Đang nhập</th>
              <th>Lưới đã lưu</th>
              <th>Lưới lúc chốt</th>
              <th>Nguồn đã chốt</th>
              <th>Nguồn chọn</th>
              <th>Chênh so đã chốt</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const find = (list?: Schema["Target"][]) =>
                list?.find(
                  (x) =>
                    x.branch === r.branch &&
                    x.name === r.name &&
                    x.segment === r.segment &&
                    x.level === r.level,
                )?.amount;
              const old = find(last?.rows);
              const next = preview
                ? find(preview.rows)
                : r.level === "BRANCH"
                  ? original?.[
                      ["SALE_OLD", "SALE_NEW", "BUY_OLD", "BUY_NEW"].indexOf(
                        r.segment,
                      )
                    ]
                  : r.amount;
              const k = JSON.stringify([r.branch, r.level, r.segment, r.name]);
              return (
                <tr key={k}>
                  <td>
                    {r.branch} · {r.name} {labels[r.segment]}
                  </td>
                  <td>{number(parseMoney(values[k] ?? ""))}</td>
                  <td>{number(r.amount)}</td>
                  <td>{number(find(last?.manual))}</td>
                  <td>{number(old)}</td>
                  <td>{number(next)}</td>
                  <td>
                    {old != null && next != null
                      ? number(String(BigInt(next) - BigInt(old)))
                      : "—"}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </ExecutiveScroll>
      {editable && preview && (
        <button
          className="ex-primary"
          disabled={busy || dirty}
          onClick={() => confirmSet(true)}
        >
          Xác nhận bản tháng và bộ KPI
        </button>
      )}
    </div>
  );
}

import type { Schema } from "@/lib/api";
import { valueText } from "@/lib/report";
import { formatDate } from "@/lib/format";
import { Icon } from "@/components/icon";

const reasons: Record<string, string> = {
  C001: "Số dòng hoặc giá trị khác nguồn",
  C002: "Tổng thu mua theo loại hàng",
  C003: "Thu mua hàng cũ theo người và năm",
  C004: "Chi tiết dòng mua",
  C005: "Mua hàng mới theo nhà cung cấp",
  C006: "Phân bổ mua theo người hoặc nhà cung cấp",
  C007: "Tồn theo chi nhánh và loại hàng",
  C008: "Tồn theo năm và người thu mua",
  C009: "Chi tiết dòng tồn",
  C010: "Doanh thu theo trạng thái và loại hàng",
  C011: "Doanh thu theo người bán và trạng thái",
  C012: "Chi tiết phân bổ bán hàng",
  C013: "Loại hàng không nhất quán",
  C014: "Người thu mua hoặc năm nhập không nhất quán",
  C015: "Báo cáo và dữ liệu chi tiết không khớp",
  C016: "Đối chiếu chéo nhiều chiều",
  C017: "Tổng và các nhóm con không khớp",
  C019: "Năm nhập trong tương lai",
  C022: "Chưa đủ điều kiện phát hành",
  W003: "Thiếu nguồn dữ liệu",
};

export function Alerts({
  data,
  printing,
}: {
  data: Schema["Report"];
  printing: boolean;
}) {
  const { issues, allocations } = data;
  return (
    <>
      {data.blocked.map((b) => {
        const [day, codes] = b.split(" · ");
        return (
          <div className="notice blocked" role="alert" key={b}>
            <strong>Báo cáo mới chưa thể phát hành</strong>
            <p>
              Dữ liệu ngày {day} chưa vượt qua kiểm tra đối chiếu. Bạn đang xem
              bản hợp lệ {data.dates[0] === data.data_date ? "gần nhất " : ""}#
              {data.run_id} ngày {formatDate(data.data_date)}.
            </p>
            <details open={printing || undefined}>
              <summary>Xem nguyên nhân</summary>
              <p>BLOCK · {codes}</p>
              <ul>
                {codes.split(", ").map((c) => (
                  <li key={c}>
                    {c} · {reasons[c] ?? "Cần đối chiếu nguồn"}
                  </li>
                ))}
              </ul>
              <p>
                {data.can_publish
                  ? "Kiểm tra dữ liệu nguồn và chạy lại sau khi xử lý."
                  : "Liên hệ quản trị viên để kiểm tra nguồn."}
              </p>
            </details>
          </div>
        );
      })}
      {issues.length > 0 && (
        <details className="notice issues" open={printing || undefined}>
          <summary>
            <strong>
              <Icon name="info" size={16} /> Có {issues.length} vấn đề cần kiểm
              tra
            </strong>
            <span className="toggle">
              <span>Xem chi tiết</span>
              <span>Thu gọn</span>
            </span>
            <span className="summaries">
              {issues.map((i) => (
                <span key={i.summary}>{i.summary}.</span>
              ))}
            </span>
          </summary>
          {issues.map((i) => (
            <div key={i.summary} className="issue">
              <strong>
                {i.code === "§10" &&
                allocations.some((a) => a.difference !== "0")
                  ? "Chênh lệch phân bổ kế hoạch · "
                  : i.code.startsWith("§")
                    ? ""
                    : i.code + " · "}
                {i.summary}
              </strong>
              <p>
                {data.scope} · {i.impact} {i.action}
              </p>
              {i.code === "§10" &&
                allocations
                  .filter((a) => a.difference !== "0")
                  .map((a) => (
                    <div key={a.branch + a.segment} className="allocation">
                      <b>
                        {a.branch} ·{" "}
                        {a.segment === "SALE" ? "Bán hàng" : "Thu mua hàng cũ"}
                      </b>
                      <span>
                        Chi nhánh <b>{valueText(a.target)}</b>
                      </span>
                      <span>
                        Nhân viên <b>{valueText(a.assigned)}</b>
                      </span>
                      <span>
                        Chênh{" "}
                        <b>
                          {a.difference.startsWith("-") ? "" : "+"}
                          {valueText(a.difference)}
                        </b>
                      </span>
                    </div>
                  ))}
            </div>
          ))}
        </details>
      )}
    </>
  );
}

"use client";
import { useEffect, useState } from "react";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Card } from "@/components/ui/card";

const actions: Record<string, string> = {
  login: "Đăng nhập",
  logout: "Đăng xuất",
  "login.blocked": "Khóa tạm thời",
  "login.limited": "Giới hạn đăng nhập",
  "user.create": "Tạo tài khoản",
  "user.scope": "Đổi quyền",
  "user.locked": "Khóa tài khoản",
  "user.active": "Mở khóa tài khoản",
  "totp.enroll": "Bật xác thực hai bước",
};
const time = new Intl.DateTimeFormat("vi-VN", {
  timeZone: "Asia/Ho_Chi_Minh",
  timeStyle: "medium",
});

export default function Audit() {
  const [events, setEvents] = useState<Schema["Event"][]>([]);
  const [error, setError] = useState("");
  const [more, setMore] = useState(false);
  const [busy, setBusy] = useState(false);
  function load(before?: number) {
    return api
      .GET("/api/admin/audit", { params: { query: { before } } })
      .then(({ data, error }) => {
        if (!data) {
          setError(message(error));
          return;
        }
        setEvents((old) => (before ? [...old, ...data] : data));
        setMore(data.length === 50);
        setError("");
      })
      .catch((e) => setError(message(e)))
      .finally(() => setBusy(false));
  }
  useEffect(() => {
    void load();
  }, []);
  return (
    <>
      <h1 className="text-2xl font-bold">Nhật ký</h1>
      {error && <p role="alert">{error}</p>}
      <Card className="mt-6 overflow-auto">
        <table className="grid-table whitespace-nowrap">
          <thead>
            <tr>
              <th>Thời điểm</th>
              <th>Người dùng</th>
              <th>Thao tác</th>
              <th>Đối tượng</th>
              <th>Kết quả</th>
              <th>Mã yêu cầu</th>
            </tr>
          </thead>
          <tbody>
            {events.map((e) => (
              <tr key={e.id}>
                <td>
                  {formatDate(e.at)} {time.format(new Date(e.at))}
                </td>
                <td>{e.user_id ?? "—"}</td>
                <td>{actions[e.action] ?? e.action}</td>
                <td>{e.object_id ?? "—"}</td>
                <td>{e.result === "ok" ? "Thành công" : "Từ chối"}</td>
                <td className="font-mono text-xs">
                  {e.detail.request_id ?? "—"}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>
      {more && (
        <button
          className="secondary mt-4"
          disabled={busy}
          onClick={() => {
            setBusy(true);
            void load(events.at(-1)?.id);
          }}
        >
          Xem thêm
        </button>
      )}
    </>
  );
}

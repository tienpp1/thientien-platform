"use client";
import Link from "next/link";
import { useState, useEffect } from "react";
import { api, message, type Schema } from "@/lib/api";
import { formatDate } from "@/lib/format";
import { Icon } from "@/components/icon";

const time = (v?: string | null) =>
  v
    ? new Date(v).toLocaleString("vi-VN", { timeZone: "Asia/Ho_Chi_Minh" })
    : "Chưa chạy";
function Badge({ ok, label }: { ok: boolean; label: string }) {
  return (
    <span
      className={
        "inline-flex items-center gap-1 rounded-full px-3 py-1 text-xs font-semibold " +
        (ok ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900")
      }
    >
      <Icon name={ok ? "check" : "info"} size={15} />
      {label}
    </span>
  );
}
export default function Operations() {
  const [data, set] = useState<Schema["Overview"]>();
  const [error, fail] = useState("");
  const [busy, setBusy] = useState(false);
  const [confirm, ask] = useState(false);
  const [notice, say] = useState("");
  const [request, setRequest] = useState<Schema["Simulation"]>();
  const [revision, reload] = useState(0);
  useEffect(() => {
    const ctrl = new AbortController();
    api
      .GET("/api/operations", { signal: ctrl.signal })
      .then(({ data, error }) => {
        if (!ctrl.signal.aborted) {
          set(data);
          fail(data ? "" : message(error));
        }
      })
      .catch((e) => {
        if (!ctrl.signal.aborted) fail(message(e));
      });
    return () => ctrl.abort();
  }, [revision]);
  function refresh() {
    ask(false);
    set(undefined);
    fail("");
    reload((x) => x + 1);
  }
  async function advance() {
    if (!request || busy) return;
    setBusy(true);
    fail("");
    say("");
    try {
      const { data: result, error } = await api.POST(
        "/api/operations/simulate",
        { body: request },
      );
      if (!result) {
        fail(message(error));
        return;
      }
      say(
        result.status === "PUBLISHED"
          ? "Đã phát hành ngày " + formatDate(result.day)
          : "Đã chặn bản mới. Bản hợp lệ trước vẫn xem được. Kiểm tra các mã đối chiếu bên dưới.",
      );
      setRequest(undefined);
      refresh();
    } catch {
      fail(
        "Chưa nhận được kết quả. Thử lại cùng yêu cầu hoặc làm mới để kiểm tra bản đã phát hành.",
      );
    } finally {
      setBusy(false);
    }
  }
  const panel = "rounded-xl border border-slate-200 bg-white p-5 shadow-xs";
  const last = data?.last;
  const monitor = data?.monitor;
  const recent =
    !!monitor &&
    !!data &&
    Date.parse(data.checked_at) - Date.parse(monitor.at) < 180000;
  return (
    <section className="grid min-w-0 gap-5 text-sm text-slate-700">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">
            Trạng thái hệ thống
          </h1>
          <p className="mt-1">
            Kiểm tra lúc {data ? time(data.checked_at) : "…"} · Giờ Việt Nam
          </p>
        </div>
        <button
          className="secondary flex items-center gap-2"
          onClick={refresh}
          disabled={busy}
        >
          <Icon name="reload" size={16} />
          Làm mới
        </button>
      </div>
      {error && (
        <p role="alert" className="rounded-lg bg-red-50 p-3 text-red-900">
          {error}
        </p>
      )}
      {notice && (
        <p role="status" className="rounded-lg bg-blue-50 p-3 text-blue-900">
          {notice}
        </p>
      )}
      {!data && !error && <p role="status">Đang kiểm tra dịch vụ…</p>}
      {data && (
        <>
          <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
            <div className={panel}>
              <h2 className="mb-2 font-semibold">Ứng dụng và cơ sở dữ liệu</h2>
              <Badge ok label="Đã kết nối" />
              <p className="mt-2 break-all">Phiên bản {data.release}</p>
            </div>
            <div className={panel}>
              <h2 className="mb-2 font-semibold">Tiến trình nền</h2>
              <Badge
                ok={data.worker_ok}
                label={
                  data.worker_ok ? "Đang hoạt động" : "Chưa có tín hiệu mới"
                }
              />
              <p className="mt-2">
                {data.worker_ok
                  ? time(data.worker_at)
                  : "Kiểm tra dịch vụ worker rồi làm mới."}
              </p>
            </div>
            <div className={panel}>
              <h2 className="mb-2 font-semibold">Ngày dữ liệu đã phát hành</h2>
              <strong className="text-2xl text-teal-800">
                {formatDate(data.day)}
              </strong>
              <p>Đồng bộ KiotViet không áp dụng trong demo.</p>
            </div>
          </div>
          <div className="grid items-start gap-4 xl:grid-cols-2">
            <section className={panel}>
              <h2 className="mb-3 text-lg font-bold text-slate-900">
                Nguồn dữ liệu
              </h2>
              {data.sources.length
                ? data.sources.map((s) => (
                    <div
                      key={s.code}
                      className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 py-3"
                    >
                      <span>
                        {s.name}{" "}
                        <small className="text-slate-500">· {s.code}</small>
                      </span>
                      <Badge
                        ok={s.confirmed}
                        label={
                          !s.active
                            ? "Đã tắt"
                            : s.confirmed
                              ? "Đã nhận dữ liệu mẫu"
                              : "Chưa xác minh"
                        }
                      />
                    </div>
                  ))
                : "Chưa cấu hình"}
            </section>
            <section className={panel}>
              <h2 className="mb-2 text-lg font-bold text-slate-900">
                Đối chiếu lần gần nhất
              </h2>
              {last ? (
                <>
                  <Badge
                    ok={last.status === "PUBLISHED"}
                    label={
                      last.status === "PUBLISHED"
                        ? "Đã phát hành"
                        : last.status === "BLOCKED"
                          ? "Bị chặn · Kiểm tra nguồn"
                          : "Chưa phát hành"
                    }
                  />{" "}
                  <b>
                    #{last.run} · {formatDate(last.day)}
                  </b>
                  <p className="mt-2">{time(data.last_at)}</p>
                  <details className="my-4">
                    <summary className="cursor-pointer font-semibold text-blue-800">
                      Xem kết quả từng phép kiểm tra
                    </summary>
                    <div className="mt-2 grid grid-cols-2 gap-2">
                      {Object.entries(data.checks)
                        .sort()
                        .map(([code, state]) => (
                          <div key={code}>
                            {code} ·{" "}
                            {state === "PASS"
                              ? "Đạt"
                              : state === "NOT_RUN"
                                ? "Chưa chạy"
                                : state === "WARN"
                                  ? "Cảnh báo"
                                  : state}
                          </div>
                        ))}
                    </div>
                  </details>
                </>
              ) : (
                "Chưa chạy"
              )}
              {data.can_simulate && (
                <div className="grid gap-3 border-t border-slate-200 pt-4">
                  {data.day && data.next_day ? (
                    confirm ? (
                      <>
                        <p>
                          Chuyển từ <b>{formatDate(data.day)}</b> sang{" "}
                          <b>{formatDate(data.next_day)}</b>. Hệ thống tạo dữ
                          liệu mẫu cho cả công ty và chỉ phát hành nếu đối chiếu
                          đạt. Hạn đọc tài liệu giữ nguyên.
                        </p>
                        <div className="flex flex-wrap gap-2">
                          <button
                            className="button"
                            disabled={busy}
                            onClick={advance}
                          >
                            {busy
                              ? "Đang tạo và đối chiếu…"
                              : "Xác nhận mô phỏng"}
                          </button>
                          <button
                            className="secondary"
                            disabled={busy}
                            onClick={() => ask(false)}
                          >
                            Hủy
                          </button>
                        </div>
                      </>
                    ) : (
                      <button
                        className="button"
                        onClick={() => {
                          setRequest({
                            request_id: crypto.randomUUID(),
                            day: data.day!,
                          });
                          ask(true);
                        }}
                      >
                        Mô phỏng ngày tiếp theo
                      </button>
                    )
                  ) : (
                    <p>
                      {data.day
                        ? "Đã hết lịch dữ liệu mẫu."
                        : "Cần nạp dữ liệu mẫu trước."}
                    </p>
                  )}
                  <Link
                    className="font-semibold text-blue-800"
                    href="/quan-tri/bao-cao-ceo"
                  >
                    Xem báo cáo đã phát hành →
                  </Link>
                </div>
              )}
            </section>
          </div>
          <section className={panel}>
            <h2 className="mb-2 text-lg font-bold text-slate-900">
              Giám sát và cảnh báo
            </h2>
            <Badge
              ok={recent && !monitor?.alerts.length}
              label={
                !monitor
                  ? "Chưa chạy"
                  : !recent
                    ? "Mất tín hiệu · Kiểm tra lịch giám sát"
                    : monitor.alerts.length
                      ? "Cần kiểm tra"
                      : "Không có cảnh báo mới"
              }
            />
            <p className="mt-2">Kiểm tra gần nhất · {time(monitor?.at)}</p>
            <p>
              Telegram ·{" "}
              {monitor?.configured
                ? "Đã cấu hình"
                : monitor
                  ? "Chưa cấu hình"
                  : "Chưa kiểm tra"}
            </p>
            <p>
              Lịch tự động ·{" "}
              {recent && monitor?.scheduled ? "Có tín hiệu" : "Chưa xác minh"}
            </p>
            {monitor?.alerts.map((code) => (
              <p key={code} className="mt-2 font-semibold text-amber-900">
                {code} ·{" "}
                {code === "DISK"
                  ? "Kiểm tra dung lượng máy chủ"
                  : code === "WORKER"
                    ? "Kiểm tra tiến trình nền"
                    : code === "BLOCK"
                      ? "Xem từng phép đối chiếu ở trên"
                      : "Báo người vận hành kiểm tra nhật ký dịch vụ"}
              </p>
            ))}
          </section>
          <section className={panel}>
            <h2 className="text-lg font-bold text-slate-900">
              Sao lưu và phục hồi
            </h2>
            <p className="my-2">
              Lịch dự kiến 01:30 hằng ngày · Thử khôi phục hằng tuần
            </p>
            {["local", "offsite"].map((target) => {
              const b = data.backups.find((v) => v.target === target);
              const good =
                !!b?.success &&
                !b.failure &&
                !b.restore_failure &&
                Date.parse(data.checked_at) - Date.parse(b.success) <=
                  26 * 3600000;
              return (
                <div
                  key={target}
                  className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 py-3"
                >
                  <div>
                    <b>
                      {target === "local"
                        ? "Trên máy chủ"
                        : "Kho ngoài máy chủ"}
                    </b>
                    {b && (
                      <p className="text-xs">
                        Bản gần nhất · {time(b.success)} · Phục hồi thử ·{" "}
                        {time(b.restored)}
                      </p>
                    )}
                  </div>
                  <Badge
                    ok={good}
                    label={
                      !b
                        ? "Chưa cấu hình"
                        : b.failure || b.restore_failure
                          ? "Có lỗi · Kiểm tra kho"
                          : !b.success
                            ? "Chưa chạy"
                            : good
                              ? "Đã sao lưu"
                              : "Quá 26 giờ · Kiểm tra lịch"
                    }
                  />
                </div>
              );
            })}
          </section>
        </>
      )}
    </section>
  );
}

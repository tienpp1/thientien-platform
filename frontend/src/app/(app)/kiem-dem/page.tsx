"use client";
import { useState, useEffect } from "react";
import { api, message, type Schema } from "@/lib/api";
import { formatNumber, formatDate } from "@/lib/format";
import { useUser } from "@/components/session";
import { Icon } from "@/components/icon";

const signed = (n: bigint) => (n > 0 ? "+" : "") + formatNumber(n);
export default function CountPreview() {
  const [options, show] = useState<Schema["CatalogOptions"]>();
  const [sheet, set] = useState<Schema["CatalogPage"]>();
  const [error, fail] = useState("");
  const [busy, wait] = useState(false);
  const [counts, change] = useState<Record<string, string>>({});
  const [filter, lock] = useState<Record<string, string>>({});
  const [page, turn] = useState(1);
  const cost = useUser().scope.flags?.see_cost;
  useEffect(() => {
    api
      .GET("/api/products/options", { params: { query: {} } })
      .then(({ data, error }) => (data ? show(data) : fail(message(error))))
      .catch((e) => fail(message(e)));
  }, []);
  async function load(f: Record<string, string>, p = 1) {
    wait(true);
    fail("");
    try {
      const { data, error } = await api.GET("/api/operations/count", {
        params: { query: { ...f, page: p, run: sheet?.run } },
      });
      if (!data) {
        fail(message(error));
        return;
      }
      set(data);
      turn(p);
      lock(f);
    } catch (e) {
      fail(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <section className="grid gap-5 text-sm">
      <div>
        <div className="mb-2 flex items-center gap-2 font-semibold text-teal-800">
          <Icon name="sheet" size={18} />
          Xem trước
        </div>
        <h1 className="text-2xl font-bold">Kiểm đếm tồn kho</h1>
        <p className="mt-2 text-slate-600">
          Phiếu thử dùng tồn sổ tại lần phát hành đã chọn. Số đếm chỉ lưu trong
          trang này, không điều chỉnh tồn hoặc gửi sang KiotViet.
        </p>
      </div>
      {error && (
        <p role="alert" className="text-red-800">
          {error}
        </p>
      )}
      {!options && !error && <p role="status">Đang tải phạm vi…</p>}
      {!sheet && options && (
        <form
          className="grid gap-4 rounded-xl border border-slate-200 bg-white p-5 sm:grid-cols-2"
          onSubmit={(e) => {
            e.preventDefault();
            void load(
              Object.fromEntries(
                Array.from(new FormData(e.currentTarget), ([k, v]) => [
                  k,
                  String(v),
                ]).filter(([, v]) => v),
              ),
            );
          }}
        >
          <label>
            Chi nhánh
            <select className="field" name="branch">
              <option value="">Tất cả trong quyền</option>
              {Object.entries(options.branches).map(([id, n]) => (
                <option value={id} key={id}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label>
            Người thu mua
            <select name="buyer" className="field">
              <option value="">Tất cả</option>
              {options.buyers.map((n) => (
                <option key={n}>{n}</option>
              ))}
            </select>
          </label>
          <label>
            Nhóm sản phẩm
            <select className="field" name="group">
              <option value="">Tất cả</option>
              {Object.entries(options.groups).map(([id, n]) => (
                <option value={id} key={id}>
                  {n}
                </option>
              ))}
            </select>
          </label>
          <label>
            Nhãn năm
            <input
              className="field"
              name="year"
              placeholder="Ví dụ 2025 hoặc Hàng mới"
            />
          </label>
          <label>
            Mã hoặc tên hàng
            <input
              className="field"
              name="q"
              maxLength={180}
              placeholder="Nhập để thu hẹp phiếu"
            />
          </label>
          <button className="button self-end" disabled={busy}>
            {busy ? "Đang chốt tồn sổ…" : "Tạo phiếu thử"}
          </button>
        </form>
      )}
      {sheet && (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl bg-slate-900 p-4 text-white">
            <div>
              <b>
                Tồn sổ {formatDate(sheet.day)} · Bản #{sheet.run}
              </b>
              <p>
                {options?.branches[filter.branch] || "Phạm vi được phép"} ·{" "}
                {formatNumber(sheet.count)} mã còn tồn · Đã đếm{" "}
                {Object.values(counts).filter(Boolean).length}
              </p>
            </div>
            <button
              className="rounded-lg border px-3 py-2"
              disabled={busy}
              onClick={() => {
                if (
                  !Object.values(counts).some(Boolean) ||
                  confirm("Bỏ số đếm thử và chọn lại phạm vi?")
                ) {
                  set(undefined);
                  change({});
                  fail("");
                }
              }}
            >
              Chọn lại phạm vi
            </button>
          </div>
          {!sheet.rows.length && (
            <p>Không có hàng trong phạm vi này. Hãy chọn lại điều kiện.</p>
          )}
          <div className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white px-4">
            {sheet.rows.map((row) => {
              const id = JSON.stringify([row.kiot, row.code]);
              const raw = counts[id] || "";
              const delta = raw ? BigInt(raw) - BigInt(row.quantity) : null;
              return (
                <div
                  key={id}
                  className="grid grid-cols-2 items-center gap-3 py-4 md:grid-cols-[2fr_1fr_1fr_1.2fr]"
                >
                  <div className="col-span-2 break-words md:col-span-1">
                    <strong>{row.name}</strong>
                    <p className="text-slate-600">
                      {row.kiot} · {row.code}
                    </p>
                  </div>
                  <div>
                    Tồn sổ
                    <p className="font-semibold">
                      {formatNumber(BigInt(row.quantity))} đơn vị
                    </p>
                  </div>
                  <label>
                    Số đếm
                    <input
                      className="field text-right"
                      inputMode="numeric"
                      aria-label={"Số đếm " + row.kiot + " " + row.code}
                      placeholder="Chưa đếm"
                      value={raw}
                      onChange={(e) => {
                        if (/^\d{0,9}$/.test(e.target.value))
                          change({ ...counts, [id]: e.target.value });
                      }}
                    />
                  </label>
                  <div className="col-span-2 text-right tabular-nums md:col-span-1">
                    {delta === null ? (
                      "Chưa đối chiếu"
                    ) : (
                      <>
                        <b
                          className={
                            delta === BigInt(0)
                              ? "text-teal-800"
                              : "text-amber-800"
                          }
                        >
                          {delta === BigInt(0)
                            ? "Khớp"
                            : delta > 0
                              ? "Thừa "
                              : "Thiếu "}
                          {delta !== BigInt(0) && signed(delta) + " đơn vị"}
                        </b>
                        {cost && (
                          <p>
                            {row.cost && BigInt(row.cost) > BigInt(0)
                              ? signed(delta * BigInt(row.cost)) + " đ"
                              : "Chưa có giá vốn"}
                          </p>
                        )}
                      </>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
          {sheet.count > 15 && (
            <div className="flex items-center justify-between">
              <button
                className="secondary"
                disabled={busy || page === 1}
                onClick={() => load(filter, page - 1)}
              >
                Trước
              </button>
              Trang {page} / {Math.ceil(sheet.count / 15)}
              <button
                className="secondary"
                disabled={busy || page * 15 >= sheet.count}
                onClick={() => load(filter, page + 1)}
              >
                Sau
              </button>
            </div>
          )}
        </>
      )}
    </section>
  );
}

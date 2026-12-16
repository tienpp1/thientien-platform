"use client";
import { useMemo, useState, Suspense, type FormEvent } from "react";
import { usePathname, useSearchParams } from "next/navigation";
import { isoDay } from "@/lib/plan";
import Image from "next/image";
import {
  useReactTable,
  getCoreRowModel,
  flexRender,
  type ColumnDef,
} from "@tanstack/react-table";
import { api, message, type Schema } from "@/lib/api";
import type { paths } from "@/lib/schema";
import { useUser } from "@/components/session";
import {
  dateLabel,
  number,
  Scroll,
  Title,
  Pager,
  Modal,
  useRead,
  Loading,
  download,
} from "../shared";

type Product = Schema["ProductView"];
type Options = Schema["CatalogOptions"];
type Filters = NonNullable<
  paths["/api/products"]["get"]["parameters"]["query"]
>;
const kind = (p: Product) =>
  p.kind === "NEW" ? "Hàng mới" : p.kind === "OLD" ? "Hàng cũ" : "—";
const year = (p: Product) =>
  p.year === "Không còn KD" ? "Không còn kinh doanh" : p.year;
const age = (p: Product) =>
  p.age != null
    ? p.age + " ngày" + (p.estimated ? " (ước tính)" : "")
    : year(p);
const alerts = (p: Product, o: Options) =>
  p.warnings.map((w) => o.warnings[w] || w).join(" · ") || "—";
const labels = (list: string[]) => Object.fromEntries(list.map((l) => [l, l]));
const image = (p: Product, size: number) => (
  <Thumbnail key={p.image} item={p} size={size} />
);
function Thumbnail({ item: p, size }: { item: Product; size: number }) {
  const [broken, fail] = useState(false);
  return broken ? (
    <small>Không tải được ảnh</small>
  ) : p.image?.startsWith("/demo/") ? (
    <span>
      <Image
        unoptimized
        src={p.image}
        width={size}
        height={size}
        alt={p.name}
        className="thumb"
        onError={() => fail(true)}
      />
      {size > 44 && <small>Ảnh minh họa</small>}
    </span>
  ) : (
    <small>Chưa có ảnh</small>
  );
}
const both = { true: "Có", false: "Không" };
function ProductDialog({
  item,
  close,
  opts,
  day,
  run,
}: {
  item: Product;
  close: () => void;
  opts: Options;
  day: string;
  run: number;
}) {
  const result = useRead(item.kiot + item.code, (signal) =>
    api.GET("/api/products/detail", {
      signal,
      params: { query: { day, run, kiot: item.kiot, code: item.code } },
    }),
  );
  const data = result.value;
  return (
    <Modal title="Chi tiết hàng hóa" close={close}>
      {!data ? (
        <Loading {...result} />
      ) : (
        <>
          <div className="controls">
            {image(item, 130)}
            <div>
              <h2>{item.name}</h2>
              <p>
                <b className="sku">{item.code}</b> · {item.kiot} ·{" "}
                {dateLabel(day)}
              </p>
            </div>
          </div>
          <p>
            {[
              ...new Set(
                [kind(item), opts.groups[item.group], item.category].filter(
                  Boolean,
                ),
              ),
            ].join(" · ")}
          </p>
          <div className="totals">
            <div>
              <small>Tồn kho</small>
              <strong>{number(item.quantity)}</strong>
            </div>
            <div>
              <small>Giá bán</small>
              <strong>{number(item.price)} đ</strong>
            </div>
            {item.cost !== undefined && (
              <div>
                <small>Giá vốn</small>
                <strong>
                  {item.cost == null ? "—" : number(item.cost) + " đ"}
                </strong>
              </div>
            )}
          </div>
          {item.value != null && (
            <p className="notice">
              Giá trị tồn · <strong>{number(item.value)} đ</strong> theo xuất
              nhập tồn. Giá vốn lấy riêng từ danh mục.
              {item.margin != null
                ? " Biên dự kiến " + item.margin.replace(".", ",") + "%."
                : (item.cost == null || item.cost === "0") &&
                  " Thiếu giá vốn hoặc giá vốn bằng 0. Không suy ngược từ giá trị tồn."}
            </p>
          )}
          <p>
            Người thu mua · {item.buyer || "Không tách"}
            <br />
            Ngày nhập · {dateLabel(item.imported)}
            <br />
            Tuổi tồn · {age(item)}
            {item.estimated && " theo ngày tạo mã"}
            <br />
            {year(item) !== kind(item) && item.age != null && (
              <>Năm nhập · {year(item)}</>
            )}
          </p>
          <p>Quy tắc đã áp dụng · {item.rules.join(", ") || "—"}</p>
          {!!item.warnings.length && (
            <p className="notice warn">{alerts(item, opts)}</p>
          )}
          {[data.movements, data.history].map((lines, index) => (
            <section key={index}>
              <h2>{index ? "Lịch sử tồn theo ngày" : "Mua bán trong tháng"}</h2>
              {!!index && (
                <small>
                  Chỉ liệt kê ngày có bản chụp và dòng tồn được ghi nhận.
                </small>
              )}
              {!lines.length ? (
                <p>Không có dữ liệu trong phạm vi được xem.</p>
              ) : (
                lines.map((l, i) => (
                  <div key={i} className="line between">
                    <div>
                      {dateLabel(l.day)} · {l.label} <small>{l.document}</small>
                    </div>
                    <div>
                      Số lượng {number(l.quantity)}{" "}
                      {l.amount !== null && <b> · {number(l.amount)} đ</b>}
                    </div>
                  </div>
                ))
              )}
            </section>
          ))}
        </>
      )}
    </Modal>
  );
}
function Table({
  data,
  opts,
  choose,
}: {
  data: Schema["CatalogPage"];
  opts: Options;
  choose: (p: Product) => void;
}) {
  const flags = useUser().scope.flags;
  // flexRender dùng hàm cell như component. Định nghĩa lại mỗi lần mở
  // hộp thoại sẽ tháo cả nút đang giữ focus và dựng lại mọi ô.
  const columns = useMemo(() => {
    const definitions: ColumnDef<Product>[] = [];
    function add(
      title: string,
      render: (p: Product) => React.ReactNode,
      numeric = false,
      wide = false,
    ) {
      definitions.push({
        header: title,
        cell: (c) => (
          <div className={numeric ? "numeric" : wide ? "wide-name" : ""}>
            {render(c.row.original)}
          </div>
        ),
      });
    }
    add("Mã hàng", (p) => (
      <>
        <button className="text-action sku" onClick={() => choose(p)}>
          {p.code}
        </button>
        <small>{p.kiot}</small>
      </>
    ));
    add(
      "Tên hàng",
      (p) => (
        <div className="controls">
          {image(p, 44)}
          <span>{p.name}</span>
        </div>
      ),
      false,
      true,
    );
    add("Chi nhánh", (p) => opts.branches[p.branch]);
    add("Loại", kind);
    add("Người thu mua", (p) => p.buyer || "—");
    add("Tồn", (p) => number(p.quantity), true);
    add("Giá bán (đ)", (p) => number(p.price), true);
    if (flags?.see_cost) {
      add("Giá vốn (đ)", (p) => number(p.cost), true);
      add(
        "Giá trị tồn (đ)",
        (p) => (
          <span className={BigInt(p.value ?? 0) < 0n ? "negative" : ""}>
            {number(p.value)}
          </span>
        ),
        true,
      );
      if (flags.see_margin)
        add(
          "Biên dự kiến",
          (p) => (p.margin != null ? p.margin.replace(".", ",") + "%" : "—"),
          true,
        );
    }
    add("Ngày nhập", (p) => dateLabel(p.imported));
    add("Năm nhập", year);
    add("Tuổi tồn", age);
    add("Nhóm sản phẩm", (p) => opts.groups[p.group], false, true);
    add("Nhóm KiotViet", (p) => p.category, false, true);
    add("Nhập", (p) => number(p.incoming), true);
    add("Xuất", (p) => number(p.outgoing), true);
    add("Có ảnh", (p) => (p.image ? "Có" : "Không"));
    add("Cảnh báo", (p) => alerts(p, opts), false, true);
    return definitions;
  }, [choose, opts, flags]);
  const table = useReactTable({
    data: data.rows,
    columns,
    manualPagination: true,
    rowCount: data.count,
    getCoreRowModel: getCoreRowModel(),
  });
  return (
    <Scroll label="Bảng hàng hóa">
      <table>
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((h) => (
                <th key={h.id} scope="col">
                  {flexRender(h.column.columnDef.header, h.getContext())}
                </th>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {table.getRowModel().rows.map((row) => (
            <tr key={row.id}>
              {row.getVisibleCells().map((c) => (
                <td key={c.id}>
                  {flexRender(c.column.columnDef.cell, c.getContext())}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </Scroll>
  );
}
export default function Catalog({ quality = false }: { quality?: boolean }) {
  return (
    <Suspense fallback={<p role="status">Đang tải…</p>}>
      <Browser quality={quality} />
    </Suspense>
  );
}
function Browser({ quality }: { quality: boolean }) {
  const params = new URLSearchParams(useSearchParams().toString());
  const [auto, setAuto] = useState(params.get("open") === "1");
  params.delete("open");
  const path = usePathname();
  const flags = useUser().scope.flags;
  const key = params.toString();
  const page = Number(params.get("page")) || 1;
  const day = params.get("day") || undefined;
  const query: Filters = {
    ...Object.fromEntries(params),
    page,
    quality,
    buyer: params.getAll("buyer"),
  };
  const [filters, expand] = useState(false);
  const count = [...params.keys()].filter((k) => k !== "page").length;
  const [clicked, choose] = useState<Product>();
  const [notice, tell] = useState("");
  const [busy, wait] = useState(false);
  const opts = useRead(day ?? "", (signal) =>
    api.GET("/api/products/options", { signal, params: { query: { day } } }),
  );
  const result = useRead(key, (signal) =>
    api.GET("/api/products", { signal, params: { query } }),
  );
  const data = result.value;
  const selected =
    clicked ??
    (auto
      ? data?.rows.find(
          (x) => x.kiot === params.get("kiot") && x.code === params.get("q"),
        )
      : undefined);
  const o = opts.value;
  function go(next: URLSearchParams) {
    tell("");
    setAuto(false);
    choose(undefined);
    window.history.pushState(null, "", path + (next.size ? "?" + next : ""));
    if (next.toString() === key) result.refresh();
  }
  function apply(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const next = new URLSearchParams();
    new FormData(e.currentTarget).forEach((v, k) => {
      if (v) next.append(k, String(v));
    });
    for (const k of ["day", "start", "end"]) {
      if (!next.has(k)) continue;
      const date = isoDay(next.get(k)!);
      if (!date) {
        expand(true);
        tell("Ngày không hợp lệ. Nhập theo DD/MM/YYYY.");
        return;
      }
      next.set(k, date);
    }
    expand(false);
    go(next);
  }
  function select(name: string, title: string, values: Record<string, string>) {
    return (
      <label>
        {title}
        <select name={name} defaultValue={params.get(name) || ""}>
          <option value="">Tất cả</option>
          {Object.entries(values).map(([v, t]) => (
            <option value={v} key={v}>
              {t}
            </option>
          ))}
        </select>
      </label>
    );
  }
  function input(name: string, title: string, type = "text", placeholder = "") {
    return (
      <label>
        {title}
        <input
          name={name}
          type={type === "date" || type === "number" ? "text" : type}
          inputMode={type === "number" ? "numeric" : undefined}
          pattern={type === "number" ? "[0-9]{1,18}" : undefined}
          placeholder={type === "date" ? "DD/MM/YYYY" : placeholder}
          defaultValue={
            type === "date" && params.get(name)
              ? dateLabel(params.get(name)!)
              : params.get(name) || ""
          }
        />
      </label>
    );
  }
  async function exportFile() {
    if (!data) return;
    wait(true);
    tell("");
    try {
      await download(
        await api.GET("/api/products/export", {
          params: { query: { ...query, run: data.run, day: data.day } },
          parseAs: "blob",
        }),
        "hang-hoa-" + data.day,
      );
    } catch (e) {
      tell(message(e));
    } finally {
      wait(false);
    }
  }
  return (
    <>
      <Title
        title={quality ? "Chất lượng dữ liệu" : "Hàng hóa"}
        intro={
          quality
            ? "Một mã có thể có nhiều cảnh báo. Chọn cảnh báo để xem từng mã."
            : "Mỗi mã được theo dõi riêng theo Kiot. Chọn mã để xem lịch sử."
        }
      >
        {data && (
          <a
            className="secondary"
            href={
              "/quan-tri/tro-ly-ai?" +
              new URLSearchParams({
                page: "products",
                day: data.day,
                branch: params.get("branch") || "",
              })
            }
          >
            Hỏi trợ lý
          </a>
        )}
        {flags?.export_data && (
          <button
            className="button"
            onClick={exportFile}
            disabled={!data || busy}
          >
            {busy ? "Đang xuất…" : "Xuất Excel"}
          </button>
        )}
      </Title>
      {notice && (
        <p role="alert" className="notice danger">
          {notice}
        </p>
      )}
      {!o ? (
        <>
          <Loading {...opts} />
          {opts.error && (
            <button
              className="secondary"
              onClick={() => go(new URLSearchParams())}
            >
              Xóa bộ lọc
            </button>
          )}
        </>
      ) : (
        <>
          <form className="panel" key={key} onSubmit={apply}>
            <div className="search-fields">
              {input("q", "Mã hoặc tên hàng", "search", "Tìm không dấu")}
              <button
                type="button"
                className="secondary search-toggle"
                aria-expanded={filters}
                aria-controls="advanced"
                onClick={() => expand(!filters)}
              >
                Bộ lọc · {count} {filters ? "▴" : "▾"}
              </button>
            </div>
            <div id="advanced" data-open={filters}>
              <div className="fields">
                {input("day", "Ngày dữ liệu", "date")}
                {select("branch", "Chi nhánh", o.branches)}
                {select("kiot", "Kiot", labels(Object.keys(o.kiots)))}
                {select("group", "Nhóm sản phẩm", o.groups)}
              </div>
              <details
                open={Array.from(params.keys()).some(
                  (k) =>
                    !["q", "day", "branch", "kiot", "group", "page"].includes(
                      k,
                    ),
                )}
              >
                <summary>Bộ lọc chi tiết</summary>
                <div className="fields">
                  {select("kind", "Loại hàng", {
                    OLD: "Hàng cũ",
                    NEW: "Hàng mới",
                  })}
                  {input("category", "Nhóm KiotViet")}
                  {input("start", "Nhập từ ngày", "date")}
                  {input("end", "Nhập đến ngày", "date")}
                  {input("year", "Nhãn năm", "text", "VD 2026")}
                  {select("age", "Tuổi tồn (ngày)", labels(o.ages))}
                  {input("min_price", "Giá bán từ (đ)", "number")}
                  {input("max_price", "Giá bán đến (đ)", "number")}
                  {flags?.see_cost && (
                    <>
                      {input("min_cost", "Giá vốn từ (đ)", "number")}
                      {input("max_cost", "Giá vốn đến (đ)", "number")}
                    </>
                  )}
                  {select("stocked", "Trạng thái tồn", {
                    true: "Còn tồn (kể cả âm)",
                    false: "Hết tồn",
                  })}
                  <label className="pick">
                    <input
                      type="checkbox"
                      name="negative"
                      value="true"
                      defaultChecked={
                        query.negative === true ||
                        params.get("negative") === "true"
                      }
                    />
                    Chỉ tồn âm
                  </label>
                  {select("photo", "Có ảnh", both)}
                  {select("inactive", "Không còn kinh doanh", both)}
                  {select("warning", "Cảnh báo", o.warnings)}
                </div>
                <details>
                  <summary>Người thu mua · chọn nhiều</summary>
                  <div className="fields">
                    {o.buyers.map((b) => (
                      <label key={b} className="pick">
                        <input
                          type="checkbox"
                          name="buyer"
                          value={b}
                          defaultChecked={params.getAll("buyer").includes(b)}
                        />
                        {b}
                      </label>
                    ))}
                  </div>
                </details>
              </details>
            </div>
            <div className="controls mt-2">
              <button className="button">Áp dụng</button>
              <button
                className="secondary"
                type="button"
                onClick={() => go(new URLSearchParams())}
              >
                Xóa bộ lọc
              </button>
            </div>
          </form>
          {!data ? (
            <Loading {...result} />
          ) : (
            <section className="panel">
              <div className="between">
                <h2>
                  {number(data.count)} mã · {dateLabel(data.day)}
                </h2>
                <small>Bản phát hành #{data.run}</small>
              </div>
              {!data.captured && (
                <p className="notice warn">
                  Thiếu bản chụp cuối ngày. Số liệu bên dưới theo nguồn xuất
                  nhập tồn của kỳ.
                </p>
              )}
              {quality && (
                <>
                  <p>
                    Đối chiếu với danh mục và nguồn Kiot. Chuyển mã chưa rõ nhóm
                    cho quản trị viên.
                  </p>
                  <div className="criteria">
                    {Object.entries(data.counts).map(([code, n]) => (
                      <button
                        className="secondary"
                        key={code}
                        aria-pressed={query.warning === code}
                        onClick={() => {
                          const next = new URLSearchParams(key);
                          next.delete("page");
                          if (query.warning === code) next.delete("warning");
                          else next.set("warning", code);
                          go(next);
                        }}
                      >
                        {o.warnings[code] || code} · {number(n)}
                      </button>
                    ))}
                  </div>
                </>
              )}
              {data.rows.length ? (
                <Table key={key} data={data} opts={o} choose={choose} />
              ) : (
                <p className="empty">Không có hàng hóa phù hợp.</p>
              )}
              <div className="between">
                <strong>
                  Tổng theo bộ lọc · {number(data.count)} mã · Tồn{" "}
                  {number(data.units)}
                  {data.total != null && " · " + number(data.total) + " đ"}
                </strong>
                <Pager
                  total={data.count}
                  page={page}
                  size={Number(query.size || 15)}
                  go={(n) => {
                    const next = new URLSearchParams(key);
                    next.set("page", String(n));
                    go(next);
                  }}
                />
              </div>
              {selected && (
                <ProductDialog
                  item={selected}
                  day={data.day}
                  run={data.run}
                  opts={o}
                  close={() => {
                    setAuto(false);
                    choose(undefined);
                  }}
                />
              )}
            </section>
          )}
        </>
      )}
    </>
  );
}

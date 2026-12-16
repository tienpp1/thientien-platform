import type { Schema } from "./api";
export type Row = Schema["Budget"];
export const cellKey = (r: Row) =>
  JSON.stringify([r.branch, r.level, r.segment, r.name]);
export const labels = {
  SALE_OLD: "Bán hàng cũ",
  SALE_NEW: "Bán hàng mới",
  BUY_OLD: "Thu mua cũ",
  BUY_NEW: "Thu mua mới",
  SALE: "Bán hàng",
  BUY: "Thu mua cũ",
};
export function parseMoney(input: string) {
  const v = input.trim();
  if (!v) return "";
  if (!/^(?:[0-9]+|[0-9]{1,3}(?:\.[0-9]{3})+)$/.test(v)) return null;
  const digits = v.replaceAll(".", "");
  return digits.length > 18 ? null : BigInt(digits).toString();
}
export function measures(
  rows: Row[],
  branch: string,
  role: "SELLER" | "BUYER",
  data: Record<string, string>,
) {
  const people = rows.filter((r) => r.branch === branch && r.level === role);
  const components = rows.filter(
    (r) =>
      r.branch === branch &&
      r.level === "BRANCH" &&
      (role === "BUYER"
        ? r.segment === "BUY_OLD"
        : r.segment.startsWith("SALE_")),
  );
  const read = (r: Row) => parseMoney(data[cellKey(r)] ?? "");
  const sum = (items: Row[]) =>
    items.reduce((n, r) => n + BigInt(read(r) || 0), 0n);
  const complete =
    components.length === (role === "BUYER" ? 1 : 2) && components.every(read);
  const target = complete ? sum(components) : null;
  const assigned =
    !people.some((r) => read(r) === null) && people.some(read)
      ? sum(people)
      : null;
  const eligible = people.filter((r) => !r.restriction);
  const missing = eligible.filter((r) => !read(r));
  return {
    people,
    eligible,
    missing,
    target,
    assigned,
    delta: target == null || assigned == null ? null : assigned - target,
  };
}

export function copyPreview(rows: Row[], input: Record<string, string>) {
  const source = rows.filter((r) => r.previous != null);
  const skipped = source.filter((r) => r.restriction);
  const edits = source.filter(
    (r) => !r.restriction && parseMoney(input[cellKey(r)] ?? "") !== r.previous,
  );
  const overwritten = edits.filter((r) => !!input[cellKey(r)]);
  return { edits, skipped, overwritten };
}

export function isoDay(raw: string) {
  if (!raw) return "";
  if (!/^\d{2}\/\d{2}\/\d{4}$/.test(raw)) return null;
  const [d, m, y] = raw.split("/");
  const iso = [y, m, d].join("-");
  const day = new Date(iso + "T00:00:00Z");
  return y !== "0000" &&
    !Number.isNaN(day.getTime()) &&
    day.toISOString().startsWith(iso)
    ? iso
    : null;
}

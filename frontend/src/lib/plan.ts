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
  const assigned = people.some(read) ? sum(people) : null;
  const missing = people.filter((r) => !read(r));
  return {
    people,
    missing,
    target,
    assigned,
    delta: target == null || assigned == null ? null : assigned - target,
  };
}

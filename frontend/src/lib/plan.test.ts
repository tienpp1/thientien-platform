import { describe, it, expect } from "vitest";
import {
  isoDay,
  copyPreview,
  cellKey,
  measures,
  parseMoney,
  type Row,
} from "./plan";
describe("Tiền đồng", () => {
  it.each([
    ["", ""],
    ["0", "0"],
    ["001", "1"],
    ["12.000.000", "12000000"],
    ["999.999.999.999.999.999", "999999999999999999"],
    ["1234.567", null],
    ["1e9", null],
    ["1,25", null],
    ["-1", null],
    ["1.23", null],
    ["1000000000000000000", null],
  ])("%s", (text, expected) =>
    expect(parseMoney(text as string)).toEqual(expected),
  );
});
const rows: Row[] = (
  ["BUY_OLD", "BUY_NEW", "BUY", "SALE_OLD", "SALE_NEW", "SALE"] as const
).map((segment) => ({
  segment,
  level: segment === "BUY" ? "BUYER" : segment === "SALE" ? "SELLER" : "BRANCH",
  name: segment.includes("_") ? "" : "An",
  branch: "DN",
  amount: null,
  previous: null,
}));
it("Thu mua nhân viên chỉ đối chiếu hàng cũ, từng đồng", () => {
  const data = Object.fromEntries(
    rows.map((r, i) => [
      cellKey(r),
      ["999999999999999999", "500", "999999999999999998", "10", "20", "30"][i],
    ]),
  );
  expect(measures(rows, "DN", "BUYER", data).delta).toBe(-1n);
  expect(measures(rows, "DN", "SELLER", data).delta).toBe(0n);
  data[cellKey(rows[0])] = "0";
  expect(measures(rows, "DN", "BUYER", data).delta).toBe(999999999999999998n);
  data[cellKey(rows[2])] = "";
  expect(measures(rows, "DN", "BUYER", data).missing).toEqual([rows[2]]);
  expect(measures(rows, "DN", "BUYER", data).delta).toBeNull();
  data[cellKey(rows[4])] = "";
  expect(measures(rows, "DN", "SELLER", data).target).toBeNull();
});

it("Sao chép giữ số 0, bỏ ô trống và lịch sử chưa xác minh", () => {
  const a = { ...rows[0], previous: "0" },
    b = { ...rows[2], previous: "42", restriction: "Chuyển chi nhánh" };
  const source = [a, rows[1], b];
  expect(copyPreview(source, { [cellKey(a)]: "123" })).toEqual({
    edits: [a],
    skipped: [b],
    overwritten: [a],
  });
  expect(copyPreview(source, { [cellKey(a)]: "0" }).edits).toEqual([]);
  const stats = measures(source, "DN", "BUYER", {
    [cellKey(a)]: "41",
    [cellKey(b)]: "42",
  });
  expect(stats.eligible).toHaveLength(0);
  expect(stats.delta).toBe(1n);
  expect(
    measures(rows, "DN", "BUYER", { [cellKey(rows[2])]: "-1" }).assigned,
  ).toBeNull();
});
it.each([
  "01/02/2026",
  "02/01/2026",
  "10/12/2026",
  "12/10/2026",
  "13/11/2026",
  "31/12/2026",
  "01/01/2027",
  "29/02/2028",
])("Ngày Việt Nam %s", (v) =>
  expect(isoDay(v)).toBe(v.split("/").reverse().join("-")),
);
it("Từ chối ngày không có thật", () => expect(isoDay("29/02/2026")).toBeNull());

import { describe, expect, it } from "vitest";

import { formatDate, formatNumber, formatPercent } from "./format";

describe("formatNumber", () => {
  it("groups whole đồng, including negative values and BIGINT", () => {
    expect(formatNumber(1_234_567)).toBe("1.234.567");
    expect(formatNumber(-1_234_567)).toBe("-1.234.567");
    expect(formatNumber(9_223_372_036_854_775_807n)).toBe(
      "9.223.372.036.854.775.807",
    );
    expect(formatNumber(0)).toBe("0");
  });

  it("displays an em dash for missing or nonfinite values", () => {
    expect(formatNumber(null)).toBe("—");
    expect(formatNumber(Number.NaN)).toBe("—");
    expect(formatNumber(Infinity)).toBe("—");
  });
});

describe("formatPercent", () => {
  it("formats ratios with up to two decimal places", () => {
    expect(formatPercent(0.244)).toBe("24,4%");
    expect(formatPercent(1.075)).toBe("107,5%");
    expect(formatPercent(0.32258)).toBe("32,26%");
    expect(formatPercent(0)).toBe("0%");
  });

  it("displays an em dash for missing or nonfinite ratios", () => {
    expect(formatPercent(undefined)).toBe("—");
    expect(formatPercent(Number.NaN)).toBe("—");
    expect(formatPercent(Infinity)).toBe("—");
  });
});

describe("formatDate", () => {
  it("preserves calendar dates and displays instants in Vietnam time", () => {
    expect(formatDate("2026-12-09")).toBe("09/12/2026");
    expect(formatDate("2024-02-29")).toBe("29/02/2024");
    expect(formatDate("2026-12-08T18:00:00Z")).toBe("09/12/2026");
    expect(formatDate(new Date("2026-12-08T23:59:59Z"))).toBe("09/12/2026");
  });

  it("handles missing, invalid and timezone-ambiguous values", () => {
    expect(formatDate(null)).toBe("—");
    expect(formatDate("2026-02-29")).toBe("—");
    expect(formatDate("2026-12-08T23:59:59")).toBe("—");
    expect(formatDate(new Date(Number.NaN))).toBe("—");
  });
});

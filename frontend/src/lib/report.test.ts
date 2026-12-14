import { expect, it } from "vitest";
import { valueText } from "./report";

it("không làm mất một đồng khi giá trị vượt độ chính xác của Number", () => {
  expect(valueText("9007199254740993")).toBe("9.007.199.254.740.993 đ");
  expect(valueText("-100.5")).toBe("-101 đ");
  expect(valueText("5634193548.387096774193548387")).toBe("5.634.193.548 đ");
});
it("phân biệt mẫu trống, số 0 và ngày không chụp", () => {
  expect(valueText(null, "day")).toBe("");
  expect(valueText(null, "ratio")).toBe("—");
  expect(valueText("0", "day")).toBe("0 đ");
  expect(valueText("0", "ratio")).toBe("0%");
});
it("tỷ lệ âm, rất nhỏ, vượt 100% và biên làm tròn", () => {
  expect(valueText("-0.244", "ratio")).toBe("-24,4%");
  expect(valueText("1.075", "ratio")).toBe("107,5%");
  expect(valueText("1E-8", "ratio")).toBe("0%");
  expect(valueText("0.99995", "ratio")).toBe("100%");
});

import { paceLabel } from "./report";
import type { Schema } from "./api";
it.each([
  ["0", "-10000", "red", "Chậm tiến độ"],
  ["0.8499", "-1501", "red", "Chậm tiến độ"],
  ["0.85", "-1500", "amber", "Đang bám sát tiến độ"],
  ["0.8501", "-1499", "amber", "Đang bám sát tiến độ"],
  ["0.9999", "-1", "amber", "Đang bám sát tiến độ"],
  ["1", "0", "green", "Đúng tiến độ"],
  ["1.0001", "1", "green", "Vượt tiến độ"],
  ["2", "10000", "green", "Vượt tiến độ"],
  [null, "99", "neutral", "Kế hoạch bằng 0"],
  [null, null, "neutral", "Chưa có kế hoạch"],
] as const)(
  "diễn giải tiến độ %s với chênh lệch %s",
  (pace, variance, pace_tone, label) => {
    const metric: Schema["Metric"] = {
      pace,
      variance,
      pace_tone,
      month: pace,
      month_tone: pace_tone,
      plan: variance === null ? null : pace === null ? "0" : "10000",
      actual: "99",
      target: null,
    };
    expect(paceLabel(metric)).toBe(label);
  },
);

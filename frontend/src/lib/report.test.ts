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

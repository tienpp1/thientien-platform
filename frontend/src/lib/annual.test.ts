import { expect, it } from "vitest";
import { annualComparison, ratio } from "./annual";

it("không chia thực hiện lũy kế cả ba tháng cho kế hoạch chỉ có tháng 12", () => {
  expect(annualComparison("76133909960", 39400000001, [12])).toBeNull();
  expect(
    annualComparison("76133909960", 39400000001, Array(12).fill(12)),
  ).toBeNull();
  const full = Array.from({ length: 12 }, (_, i) => i + 1);
  expect(annualComparison("0", 0, full)).toBe("—");
  expect(annualComparison("1", 20000, full)).toBe("0,01%");
  expect(annualComparison("100000000000001", 400000000000000, full)).toBe(
    "25%",
  );
  expect(annualComparison("9007199254740993", 400000000000000, full)).toBe(
    "2.251,8%",
  );
  expect(ratio(-1, 32)).toBe("−3,13%");
});

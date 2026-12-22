import { rounded } from "./report";

// Tử và mẫu nguyên đồng. Chỉ làm tròn một lần ở phần trăm thứ hai.
export function ratio(n: number | bigint, d: number) {
  if (!d) return "—";
  const numerator = BigInt(n);
  const scale = BigInt(100);
  const amount = numerator < 0 ? -numerator : numerator;
  const denominator = BigInt(d);
  const b = (amount * scale * scale + denominator / BigInt(2)) / denominator;
  const fraction = (b % scale).toString().padStart(2, "0").replace(/0+$/, "");
  return (
    (numerator < 0 && b ? "−" : "") +
    (b / scale).toLocaleString("vi-VN") +
    (fraction ? "," + fraction : "") +
    "%"
  );
}

export function annualComparison(
  actual: string,
  plan: number,
  covered: number[],
) {
  for (let month = 1; month <= 12; month++) {
    if (!covered.includes(month)) return null;
  }
  return ratio(rounded(actual, 0), plan);
}

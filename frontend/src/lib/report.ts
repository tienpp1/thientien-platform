import type { Schema } from "./api";
import { formatNumber } from "./format";

export function reportsAllowed(user: Schema["AuthContext"]) {
  const s = user.scope;
  return Boolean(
    s.modules?.includes("quan_tri") &&
    s.flags?.see_purchase &&
    s.flags?.see_cost &&
    s.seller_scope === "ALL" &&
    s.buyer_scope === "ALL" &&
    s.branch_codes?.length !== 0 &&
    s.kiot_codes?.length !== 0,
  );
}

// Decimal từ API. Dịch dấu phẩy bằng số nguyên, rồi làm tròn nửa lên.
export function rounded(text: string, places: number) {
  if (places === 0 && /^-?[0-9]+$/.test(text)) return BigInt(text);
  const [mantissa, exp] = text.toLowerCase().split("e");
  const [integer, fraction = ""] = mantissa.replace("-", "").split(".");
  const digits = BigInt(integer + fraction);
  const shift = places + Number(exp ?? 0) - fraction.length;
  const divisor = BigInt(10) ** BigInt(Math.abs(shift));
  const value =
    shift >= 0 ? digits * divisor : (digits + divisor / BigInt(2)) / divisor;
  return mantissa.startsWith("-") ? -value : value;
}
export function valueText(
  text: string | null,
  unit: Schema["Column"]["unit"] = "vnd",
) {
  if (text === null) return unit === "day" ? "" : "—";
  if (unit !== "ratio") return formatNumber(rounded(text, 0)) + " đ";
  const n = rounded(text, 4);
  const digits = (n < 0 ? -n : n).toString().padStart(3, "0");
  const tail = digits.slice(-2).replace(/0+$/, "");
  return (
    (n < 0 ? "-" : "") + digits.slice(0, -2) + (tail ? "," + tail : "") + "%"
  );
}

// Tôn trọng màu do máy chủ xác định trước khi làm tròn tỷ lệ.
export function paceLabel(m: Schema["Metric"], missing = "Chưa có kế hoạch") {
  if (m.plan === null) return missing;
  if (m.pace === null || m.variance === null) return "Kế hoạch bằng 0";
  if (m.variance.startsWith("-"))
    return m.pace_tone === "red" ? "Chậm tiến độ" : "Đang bám sát tiến độ";
  return rounded(m.variance, 8) === BigInt(0) ? "Đúng tiến độ" : "Vượt tiến độ";
}

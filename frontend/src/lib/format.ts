const EMPTY_VALUE = "—";
const integer = new Intl.NumberFormat("vi-VN", { maximumFractionDigits: 0 });
const percent = new Intl.NumberFormat("vi-VN", {
  style: "percent",
  maximumFractionDigits: 2,
});
const vietnamDate = new Intl.DateTimeFormat("en-GB", {
  timeZone: "Asia/Ho_Chi_Minh",
  day: "2-digit",
  month: "2-digit",
  year: "numeric",
});

// Use bigint for VND amounts outside the safe integer range.
export function formatNumber(
  value: number | bigint | null | undefined,
): string {
  if (typeof value === "bigint") return integer.format(value);
  return value == null || !Number.isFinite(value)
    ? EMPTY_VALUE
    : integer.format(value);
}

// A ratio of 0.244 displays as 24,4%.
export function formatPercent(ratio: number | null | undefined): string {
  return ratio == null || !Number.isFinite(ratio)
    ? EMPTY_VALUE
    : percent.format(ratio);
}

export function formatDate(value: Date | string | null | undefined): string {
  if (value == null) return EMPTY_VALUE;
  if (typeof value === "string") {
    const dateOnly = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
    if (dateOnly) {
      const [, year, month, day] = dateOnly;
      const date = new Date(`${value}T00:00:00Z`);
      return Number.isNaN(date.getTime()) ||
        date.toISOString().slice(0, 10) !== value
        ? EMPTY_VALUE
        : `${day}/${month}/${year}`;
    }
    // A timestamp must include an explicit offset to be independent of the host timezone.
    if (!/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}.*(?:Z|[+-]\d{2}:\d{2})$/.test(value)) {
      return EMPTY_VALUE;
    }
  }

  const date = typeof value === "string" ? new Date(value) : value;
  return Number.isNaN(date.getTime()) ? EMPTY_VALUE : vietnamDate.format(date);
}

import type { Schema } from "./api";

export const groups = [
  ["Tổng quan", "/tong-quan", "/tong-quan/thang"],
  ["Trợ lý AI", "/quan-tri/tro-ly-ai"],
  ["Kế hoạch", "/quan-tri/ke-hoach", "/quan-tri/ke-hoach-nam"],
  ["Báo cáo CEO", "/quan-tri/bao-cao-ceo"],
  ["Mở chuỗi", "/mo-chuoi/lo-trinh", "/mo-chuoi"],
] as const;

export function destination(user: Schema["AuthContext"], path: string) {
  if (user.role !== "ceo") return true;
  return groups.some(([, ...links]) =>
    links.some((v) => v === path.split("?")[0]),
  );
}

export function landing(user: Schema["AuthContext"]) {
  const modules = user.scope.modules ?? [];
  const fallback =
    modules.length === 1 && modules[0] === "mo_chuoi"
      ? "/mo-chuoi"
      : "/tong-quan";
  try {
    const path = sessionStorage.getItem("tt-entry");
    sessionStorage.removeItem("tt-entry");
    if (path && /^\/(tong-quan|quan-tri|mo-chuoi)([/?]|$)/.test(path)) {
      const url = new URL(path, location.origin);
      if (url.origin === location.origin) return url.pathname + url.search;
    }
  } catch {}
  return fallback;
}

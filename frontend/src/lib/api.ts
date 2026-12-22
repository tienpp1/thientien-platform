import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schema = components["schemas"];
export const api = createClient<paths>({ cache: "no-store" });

// Một lần cho mỗi tài liệu, kể cả khi nhiều yêu cầu cùng nhận 401.
// Đăng nhập thành công luôn tải tài liệu mới.
let ended = false;
let authenticated = false;
export const logoutKey = "tt-signed-out";
export function endSession() {
  if (ended) return;
  ended = true;
  window.dispatchEvent(new Event("session-expired"));
  window.location.replace("/dang-nhap");
}

export function signedOut() {
  if (ended) return true;
  try {
    return localStorage.getItem(logoutKey) !== null;
  } catch {
    return false;
  }
}

api.use({
  async onRequest({ request }) {
    if (ended) throw new DOMException("Phiên đã kết thúc.", "AbortError");
    if (request.method === "GET") return;
    const { data } = await api.GET("/api/auth/csrf");
    if (ended) throw new DOMException("Phiên đã kết thúc.", "AbortError");
    if (!data) throw new Error("Không lấy được mã xác thực.");
    request.headers.set("X-CSRF-Token", data.token);
  },
  onResponse({ response, schemaPath }) {
    if (ended) throw new DOMException("Phiên đã kết thúc.", "AbortError");
    if (response.ok && schemaPath === "/api/auth/me") authenticated = true;
    if (response.ok && schemaPath === "/api/auth/login") {
      try {
        localStorage.removeItem(logoutKey);
      } catch {
        // Khi không có lưu trữ, vẫn kiểm tra phiên với máy chủ.
      }
    }
    if (
      response.status === 403 &&
      schemaPath !== "/api/auth/me" &&
      typeof window !== "undefined"
    )
      window.dispatchEvent(new Event("scope-denied"));
    if (
      response.status === 401 &&
      schemaPath !== "/api/auth/login" &&
      typeof window !== "undefined"
    ) {
      if (
        !authenticated &&
        schemaPath === "/api/auth/me" &&
        !signedOut() &&
        !ended
      ) {
        try {
          sessionStorage.setItem(
            "tt-entry",
            location.pathname + location.search,
          );
        } catch {}
      }
      endSession();
    }
  },
});

export function message(error: unknown) {
  if (error && typeof error === "object" && "message_vi" in error)
    return String(error.message_vi);
  return "Không thể kết nối. Vui lòng thử lại.";
}

export const roles: Record<Schema["Role"], string> = {
  admin: "Quản trị viên",
  ceo: "Giám đốc",
  branch_manager: "Quản lý chi nhánh",
  sales: "Nhân viên bán hàng",
  buyer: "Nhân viên thu mua",
  staff: "Nhân viên",
  tech_admin: "Quản trị kỹ thuật",
};
export const modules: Record<Schema["Module"], string> = {
  quan_tri: "Quản trị",
  mo_chuoi: "Mở chuỗi",
  kiem_dem: "Kiểm đếm",
  admin: "Cài đặt",
};
export const flags: Record<Schema["Flag"], string> = {
  see_cost: "Giá vốn",
  see_margin: "Biên lợi nhuận",
  see_plan: "Kế hoạch",
  see_purchase: "Thu mua",
  export_data: "Xuất dữ liệu",
  manage_users: "Quản lý người dùng",
  manage_rules: "Quản lý quy tắc",
  manage_plans: "Sửa kế hoạch",
  publish_report: "Phát hành báo cáo",
  manage_documents: "Quản lý tài liệu",
  manage_connections: "Quản lý kết nối",
  view_audit: "Xem nhật ký",
  view_status: "Xem trạng thái hệ thống",
};

export function can(
  user: Schema["AuthContext"],
  flag: Schema["Flag"],
  module: Schema["Module"] = "admin",
) {
  return (
    user.scope.modules?.includes(module) && user.scope.flags?.[flag] === true
  );
}

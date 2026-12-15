import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

export type Schema = components["schemas"];
export const api = createClient<paths>({ cache: "no-store" });

api.use({
  async onRequest({ request }) {
    if (request.method === "GET") return;
    const { data } = await api.GET("/api/auth/csrf");
    if (!data) throw new Error("Không lấy được mã xác thực.");
    request.headers.set("X-CSRF-Token", data.token);
  },
  onResponse({ response, schemaPath }) {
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
      window.dispatchEvent(new Event("session-expired"));
      window.location.replace("/dang-nhap");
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

export function can(user: Schema["AuthContext"], flag: Schema["Flag"]) {
  return (
    user.scope.modules?.includes("admin") && user.scope.flags?.[flag] === true
  );
}

"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useRef,
  type ReactNode,
} from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { api, can, message, type Schema } from "@/lib/api";
import { Icon } from "./icon";
import { reportsAllowed } from "@/lib/report";
import { roles } from "@/lib/api";
import { Brand } from "@/components/brand";

const Session = createContext<Schema["AuthContext"] | null>(null);
export function useUser() {
  const user = useContext(Session);
  if (!user) throw new Error("Thiếu phiên đăng nhập.");
  return user;
}

const pages = [
  { url: "/tong-quan", title: "Tổng quan", icon: "home" },
  { url: "/quan-tri/bao-cao-ceo", title: "Báo cáo CEO", icon: "report" },
  {
    url: "/cai-dat/nguoi-dung",
    title: "Người dùng và quyền",
    flag: "manage_users",
    icon: "users",
  },
  {
    url: "/cai-dat/nhat-ky",
    title: "Nhật ký",
    flag: "view_audit",
    icon: "history",
  },
  {
    url: "/quan-tri/hang-hoa",
    title: "Hàng hóa",
    icon: "bag",
    business: "inventory",
  },
  {
    url: "/quan-tri/chat-luong",
    title: "Chất lượng dữ liệu",
    icon: "info",
    business: "inventory",
  },
  {
    url: "/quan-tri/ke-hoach",
    title: "Kế hoạch tháng",
    icon: "calendar",
    business: "plans",
  },
  {
    url: "/quan-tri/phan-loai",
    title: "Phân loại",
    icon: "sheet",
    business: "rules",
  },
  {
    url: "/quan-tri/cau-hinh",
    title: "Cài đặt nghiệp vụ",
    icon: "check",
    business: "rules",
  },
] as const;

function businessAllowed(user: Schema["AuthContext"], page: string) {
  const s = user.scope;
  if (!s.modules?.includes("quan_tri")) return false;
  if (page === "inventory") return true;
  if (
    s.buyer_scope !== "ALL" ||
    s.seller_scope !== "ALL" ||
    s.kiot_codes != null ||
    s.branch_codes?.length === 0
  )
    return false;
  if (page === "plans") return s.flags?.see_plan && s.flags?.see_purchase;
  return (
    reportsAllowed(user) &&
    user.role === "admin" &&
    s.branch_codes == null &&
    s.flags?.manage_rules &&
    s.flags?.publish_report
  );
}

export function Workspace({ children }: { children: ReactNode }) {
  const [collapsed, toggle] = useState(false);
  const pathname = usePathname();
  const [user, setUser] = useState<Schema["AuthContext"]>();
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [failed, setFailed] = useState(false);
  const retry = useRef<() => void>(() => {});
  useEffect(() => {
    let sequence = 0;
    async function check(shield = false) {
      if (shield) {
        setFailed(false);
        setChecking(true);
      }
      const request = ++sequence;
      try {
        const { data, error } = await api.GET("/api/auth/me");
        if (request !== sequence) return;
        setFailed(!data);
        setChecking(false);
        setUser((previous) =>
          JSON.stringify(previous) === JSON.stringify(data) ? previous : data,
        );
        setError(data ? "" : message(error));
      } catch (e) {
        if (request !== sequence) return;
        setError(message(e));
        setFailed(true);
        setChecking(false);
      }
    }
    // Giữ biểu mẫu chưa lưu trong lúc xác minh. Khóa mới của main sẽ
    // hủy dữ liệu và các yêu cầu cũ nếu tài khoản hoặc phạm vi thay đổi.
    const verify = () => void check(true);
    retry.current = verify;
    const visible = () => {
      if (!document.hidden) verify();
    };
    const expire = () => {
      sequence++;
      setUser(undefined);
    };
    const poll = () => {
      if (!document.hidden) void check();
    };
    void check();
    if (!pathname.startsWith("/quan-tri/"))
      return () => {
        sequence++;
      };
    const timer = window.setInterval(poll, 60000);
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("scope-denied", verify);
    window.addEventListener("session-expired", expire);
    return () => {
      sequence++;
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("scope-denied", verify);
      window.removeEventListener("session-expired", expire);
    };
  }, [pathname]);
  useEffect(() => {
    const link = document.querySelector<HTMLElement>(
      ".sidebar [aria-current=page]",
    );
    const strip = link?.parentElement;
    if (!link || !strip) return;
    const observer = new ResizeObserver(() => {
      if (strip.scrollWidth > strip.clientWidth)
        strip.scrollLeft +=
          link.getBoundingClientRect().left -
          strip.getBoundingClientRect().left -
          10;
    });
    observer.observe(strip);
    return () => observer.disconnect();
  }, [user, pathname]);
  async function logout() {
    try {
      const { response, error } = await api.POST("/api/auth/logout");
      if (response.ok) window.location.replace("/dang-nhap");
      else setError(message(error));
    } catch (e) {
      setError(message(e));
    }
  }
  const verification = failed ? (
    <div role="alert" className="m-auto p-6">
      {error}{" "}
      <button className="secondary" onClick={() => retry.current()}>
        Thử lại
      </button>
    </div>
  ) : (
    <div className="m-auto p-6" role="status">
      {checking ? "Đang xác minh quyền…" : "Đang tải…"}
    </div>
  );
  if (!user) return verification;
  const menu = pages.filter((page) =>
    "business" in page
      ? businessAllowed(user, page.business)
      : page.icon === "report"
        ? reportsAllowed(user)
        : !("flag" in page) || can(user, page.flag),
  );
  const allowed = menu.some((page) => page.url === pathname);
  return (
    <Session.Provider value={user}>
      {(checking || failed) && verification}
      <div
        className={collapsed ? "workspace compact" : "workspace"}
        style={checking || failed ? { display: "none" } : undefined}
      >
        <aside className="sidebar">
          <Brand />
          <nav aria-label="Điều hướng">
            {menu.map((page) => (
              <Link
                key={page.url}
                href={page.url}
                aria-label={page.title}
                title={page.title}
                aria-current={pathname === page.url ? "page" : undefined}
              >
                <Icon name={page.icon} size={19} />
                <span>{page.title}</span>
              </Link>
            ))}
          </nav>
          <details className="mobile-menu">
            <summary aria-label="Tài khoản">
              <Icon name="users" size={21} />
            </summary>
            <div>
              <strong>{user.full_name}</strong>
              <span>{roles[user.role]}</span>
              <button className="secondary" onClick={logout}>
                Đăng xuất
              </button>
            </div>
          </details>
        </aside>
        <div className="min-w-0">
          <header className="topbar">
            <button
              className="hidden md:block cursor-pointer"
              onClick={() => toggle(!collapsed)}
              aria-label="Thu gọn điều hướng"
              aria-expanded={!collapsed}
            >
              <Icon name="menu" />
            </button>
            <span className="hidden md:block text-slate-500">
              Quản lý Thiên Tiến　/　
              <strong className="text-slate-800">
                {menu.find((p) => p.url === pathname)?.title}
              </strong>
            </span>
            <span className="ml-auto leading-tight text-right">
              <b>{user.full_name}</b>
              {user.full_name !== roles[user.role] && (
                <small className="block text-slate-500">
                  {roles[user.role]}
                </small>
              )}
            </span>
            <button
              className="secondary flex gap-2 items-center"
              onClick={logout}
            >
              <Icon name="logout" size={15} />
              Đăng xuất
            </button>
          </header>
          <main
            key={JSON.stringify([user.user_id, user.role, user.scope])}
            className={
              pathname === "/quan-tri/bao-cao-ceo"
                ? "report-shell"
                : pathname.startsWith("/quan-tri/")
                  ? "business"
                  : "mx-auto w-full max-w-6xl px-5 py-8"
            }
          >
            {error && <p role="alert">{error}</p>}
            {allowed ? (
              children
            ) : (
              <p className="permission-message" role="alert">
                Tài khoản của bạn không có quyền xem trang này.
              </p>
            )}
          </main>
        </div>
      </div>
    </Session.Provider>
  );
}

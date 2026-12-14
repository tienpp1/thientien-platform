"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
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
] as const;

export function Workspace({ children }: { children: ReactNode }) {
  const [collapsed, toggle] = useState(false);
  const pathname = usePathname();
  const [user, setUser] = useState<Schema["AuthContext"]>();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    api
      .GET("/api/auth/me")
      .then(({ data, error }) => {
        if (active) {
          setUser(data);
          setError(data ? "" : message(error));
        }
      })
      .catch((e) => {
        if (active) setError(message(e));
      });
    return () => {
      active = false;
    };
  }, [pathname]);
  async function logout() {
    try {
      const { response, error } = await api.POST("/api/auth/logout");
      if (response.ok) window.location.replace("/dang-nhap");
      else setError(message(error));
    } catch (e) {
      setError(message(e));
    }
  }
  if (!user)
    return (
      <main className="m-auto p-6" role="status">
        {error || "Đang tải…"}
      </main>
    );
  const menu = pages.filter((page) =>
    page.icon === "report"
      ? reportsAllowed(user)
      : !("flag" in page) || can(user, page.flag),
  );
  const allowed = menu.some((page) => page.url === pathname);
  return (
    <Session.Provider value={user}>
      <div className={collapsed ? "workspace compact" : "workspace"}>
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
            className={
              pathname === "/quan-tri/bao-cao-ceo"
                ? "report-shell"
                : "mx-auto w-full max-w-6xl px-5 py-8"
            }
          >
            {error && <p role="alert">{error}</p>}
            {allowed ? (
              children
            ) : (
              <p role="alert">
                Tài khoản của bạn không có quyền xem trang này.
              </p>
            )}
          </main>
        </div>
      </div>
    </Session.Provider>
  );
}

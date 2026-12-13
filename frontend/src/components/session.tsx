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
import { Brand } from "@/components/brand";

const Session = createContext<Schema["AuthContext"] | null>(null);
export function useUser() {
  const user = useContext(Session);
  if (!user) throw new Error("Thiếu phiên đăng nhập.");
  return user;
}

const pages = [
  { url: "/tong-quan", title: "Tổng quan" },
  {
    url: "/cai-dat/nguoi-dung",
    title: "Người dùng và quyền",
    flag: "manage_users",
  },
  { url: "/cai-dat/nhat-ky", title: "Nhật ký", flag: "view_audit" },
] as const;

export function Workspace({ children }: { children: ReactNode }) {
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
  const menu = pages.filter(
    (page) => !("flag" in page) || can(user, page.flag),
  );
  const allowed = menu.some((page) => page.url === pathname);
  return (
    <Session.Provider value={user}>
      <header className="border-b border-border bg-white">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center gap-4 px-5 py-4">
          <Brand />
          <div className="ml-auto flex items-center gap-3 text-sm">
            <span className="hidden sm:inline">{user.full_name}</span>
            <button className="secondary" onClick={logout}>
              Đăng xuất
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-6xl gap-5 overflow-auto px-5 text-sm font-semibold text-slate-600">
          {menu.map((page) => (
            <Link
              key={page.url}
              href={page.url}
              aria-current={pathname === page.url ? "page" : undefined}
              className="whitespace-nowrap border-b-2 border-transparent py-3 hover:text-teal-800 aria-[current=page]:border-teal-700 aria-[current=page]:text-teal-800"
            >
              {page.title}
            </Link>
          ))}
        </nav>
      </header>
      <main className="mx-auto w-full max-w-6xl grow px-5 py-8">
        {error && <p role="alert">{error}</p>}
        {allowed ? (
          children
        ) : (
          <p role="alert">Tài khoản của bạn không có quyền xem trang này.</p>
        )}
      </main>
    </Session.Provider>
  );
}

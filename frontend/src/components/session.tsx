"use client";

import {
  createContext,
  useContext,
  useEffect,
  useState,
  useRef,
  type ReactNode,
} from "react";
import { groups } from "@/lib/destinations";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { flushSync } from "react-dom";
import {
  api,
  can,
  message,
  endSession,
  signedOut,
  logoutKey,
  type Schema,
} from "@/lib/api";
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
  {
    url: "/tong-quan/thang",
    title: "Tổng quan tháng",
    icon: "chart",
    business: "overview",
  },
  {
    url: "/quan-tri/ke-hoach-nam",
    title: "Kế hoạch năm",
    icon: "calendar",
    business: "annual",
  },
  { url: "/mo-chuoi/lo-trinh", title: "Lộ trình", icon: "file" },
  { url: "/mo-chuoi", title: "Mở chuỗi", icon: "file" },
  { url: "/mo-chuoi/quan-ly", title: "Quản lý tài liệu", icon: "sheet" },
  { url: "/tong-quan", title: "Tổng quan", icon: "home" },
  {
    url: "/quan-tri/tro-ly-ai",
    title: "Trợ lý AI",
    icon: "chat",
    business: "inventory",
  },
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
  { url: "/kiem-dem", title: "Kiểm đếm", icon: "sheet" },
  {
    url: "/cai-dat/trang-thai",
    title: "Trạng thái hệ thống",
    icon: "chart",
    flag: "view_status",
  },
] as const;

function businessAllowed(
  user: Schema["AuthContext"],
  page: string,
): boolean | undefined {
  const s = user.scope;
  if (!s.modules?.includes("quan_tri")) return false;
  if (page === "overview") return user.role === "ceo" && reportsAllowed(user);
  if (page === "annual")
    return (
      s.branch_codes == null &&
      s.flags?.see_margin &&
      businessAllowed(user, "plans")
    );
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
  const [expanded, expand] = useState(false);
  const opener = useRef<HTMLButtonElement>(null);
  const sessionChannel = useRef<BroadcastChannel | null>(null);
  const loggingOut = useRef(false);
  const [collapsed, toggle] = useState(false);
  const pathname = usePathname();
  const [user, setUser] = useState<Schema["AuthContext"]>();
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);
  const [failed, setFailed] = useState(false);
  const retry = useRef<() => void>(() => {});
  useEffect(() => {
    let sequence = 0;
    async function check(shield = false, passive = false) {
      if (loggingOut.current) return;
      if (signedOut()) {
        queueMicrotask(endSession);
        return;
      }
      if (shield) {
        setFailed(false);
        setChecking(true);
      }
      const request = ++sequence;
      try {
        const { data, error } = await api.GET("/api/auth/me", {
          headers: passive ? { "X-Session-Check": "passive" } : {},
        });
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
      // Gỡ cả hộp thoại và cảnh báo rời biểu mẫu trước khi đổi trang.
      flushSync(() => setUser(undefined));
    };
    const poll = () => {
      if (!document.hidden) void check(false, true);
    };
    const channel =
      typeof BroadcastChannel === "function"
        ? new BroadcastChannel("tt-session")
        : null;
    sessionChannel.current = channel;
    if (channel)
      channel.onmessage = ({ data }) => {
        if (data === "logout") endSession();
      };
    const storage = (event: StorageEvent) => {
      if (event.key === logoutKey && event.newValue) endSession();
    };
    if (!channel) window.addEventListener("storage", storage);
    const restore = (event: PageTransitionEvent) => {
      if (event.persisted) verify();
    };
    const hide = () => {
      sequence++;
      setChecking(true);
    };
    const timer = window.setInterval(poll, 20000);
    document.addEventListener("visibilitychange", visible);
    window.addEventListener("scope-denied", verify);
    window.addEventListener("session-expired", expire);
    window.addEventListener("pagehide", hide);
    window.addEventListener("pageshow", restore);
    void check();
    return () => {
      sequence++;
      sessionChannel.current = null;
      channel?.close();
      window.removeEventListener("storage", storage);
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visible);
      window.removeEventListener("scope-denied", verify);
      window.removeEventListener("session-expired", expire);
      window.removeEventListener("pagehide", hide);
      window.removeEventListener("pageshow", restore);
    };
  }, [pathname]);
  async function logout() {
    if (loggingOut.current) return;
    loggingOut.current = true;
    try {
      const { response, error } = await api.POST("/api/auth/logout");
      if (response.ok) {
        try {
          localStorage.setItem(logoutKey, String(Date.now()));
        } catch {
          // Không chặn đăng xuất khi trình duyệt cấm lưu trữ.
        }
        // Phát trên chính kênh đang nghe để tab này không tự hỏi lại
        // quyền của phiên vừa bị thu hồi trong lúc chuyển trang.
        sessionChannel.current?.postMessage("logout");
        endSession();
      } else setError(message(error));
    } catch (e) {
      setError(message(e));
    } finally {
      loggingOut.current = false;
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
  const documents = user.scope.modules?.includes("mo_chuoi");
  const menu = pages.filter((page) =>
    page.url === "/kiem-dem"
      ? user.scope.modules?.includes("kiem_dem") &&
        user.scope.modules.includes("quan_tri")
      : page.url === "/mo-chuoi" || page.url === "/mo-chuoi/lo-trinh"
        ? documents
        : page.url === "/mo-chuoi/quan-ly"
          ? documents && user.scope.flags?.manage_documents
          : page.url === "/tong-quan"
            ? !documents || user.scope.modules?.length !== 1
            : "business" in page
              ? businessAllowed(user, page.business)
              : page.icon === "report"
                ? reportsAllowed(user)
                : !("flag" in page) || can(user, page.flag),
  );
  const active = /^\/mo-chuoi\/\d+$/.test(pathname) ? "/mo-chuoi" : pathname;
  const ceo = user.role === "ceo";
  const title = (p: (typeof menu)[number]) =>
    ceo && p.url === "/tong-quan"
      ? "Tổng quan năm"
      : ceo && p.url === "/mo-chuoi"
        ? "Bộ tài liệu mở chuỗi"
        : p.title;
  const found = menu.find((p) => p.url === active);
  const label = found ? title(found) : "Danh mục";
  const item = (page: (typeof menu)[number]) => (
    <Link
      key={page.url}
      onClick={() => expand(false)}
      href={page.url}
      aria-label={title(page)}
      title={title(page)}
      aria-current={active === page.url ? "page" : undefined}
    >
      <Icon name={page.icon} size={19} />
      <span>{title(page)}</span>
    </Link>
  );
  const allowed = menu.some((page) => page.url === active);
  return (
    <Session.Provider value={user}>
      {(checking || failed) && verification}
      <div
        className={collapsed ? "workspace compact" : "workspace"}
        style={checking || failed ? { display: "none" } : undefined}
      >
        <aside
          className="sidebar"
          onKeyDown={(e) => {
            if (e.key === "Escape" && expanded) {
              expand(false);
              opener.current?.focus();
            }
          }}
        >
          <Brand />
          <button
            className="pages-toggle"
            ref={opener}
            aria-label="Mở điều hướng"
            aria-expanded={expanded}
            aria-controls="pages"
            onClick={() => expand(!expanded)}
          >
            <Icon name="menu" size={20} />
            {label}
          </button>
          <nav id="pages" data-open={expanded} aria-label="Điều hướng">
            {ceo
              ? groups.map(([name, ...paths]) => {
                  const items = paths.flatMap((path) =>
                    menu.filter((p) => p.url === path),
                  );
                  if (!items.length) return null;
                  if (paths.length === 1) return item(items[0]);
                  return (
                    <details
                      className="nav-group"
                      key={name + active}
                      open={items.some((p) => p.url === active)}
                    >
                      <summary title={name} aria-label={name}>
                        <Icon name={items[0].icon} size={19} />
                        <span>{name}</span>
                      </summary>
                      {items.map(item)}
                    </details>
                  );
                })
              : menu.map(item)}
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
              <strong className="text-slate-800">{label}</strong>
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
            key={JSON.stringify(user)}
            className={
              pathname.startsWith("/mo-chuoi")
                ? "library-shell"
                : pathname === "/quan-tri/bao-cao-ceo"
                  ? "report-shell"
                  : pathname === "/quan-tri/tro-ly-ai"
                    ? "min-w-0 px-3 py-4 sm:p-6"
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

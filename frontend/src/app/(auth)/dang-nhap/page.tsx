"use client";
import { useState, type FormEvent } from "react";
import { reportsAllowed } from "@/lib/report";
import { Brand } from "@/components/brand";
import { Card } from "@/components/ui/card";
import { api, message } from "@/lib/api";

export default function LoginPage() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [useOtp, setUseOtp] = useState(false);
  const [visible, setVisible] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const values = new FormData(event.currentTarget);
    setBusy(true);
    setError("");
    try {
      const result = await api.POST("/api/auth/login", {
        body: {
          username: String(values.get("username")).trim(),
          password: String(values.get("password")),
          otp: String(values.get("otp") ?? ""),
        },
      });
      if (result.data) {
        const modules = result.data.scope.modules ?? [];
        return window.location.replace(
          modules.length === 1 && modules[0] === "mo_chuoi"
            ? "/mo-chuoi"
            : result.data.role === "ceo" && reportsAllowed(result.data)
              ? "/quan-tri/bao-cao-ceo"
              : "/tong-quan",
        );
      }
      setError(message(result.error));
    } catch (e) {
      setError(message(e));
    }
    setBusy(false);
  }
  return (
    <main className="grid grow place-items-center p-5 py-12">
      <Card className="w-full max-w-md p-7 sm:p-10 shadow-lg shadow-slate-200/60">
        <Brand />
        <h1 className="mt-8 text-3xl font-bold tracking-tight">Đăng nhập</h1>
        <p className="mt-2 text-sm text-muted-foreground">
          Dùng tài khoản do quản trị viên cấp.
        </p>
        <form onSubmit={submit} className="mt-7 grid gap-5 text-sm font-medium">
          <label>
            Tên đăng nhập
            <input
              autoComplete="username"
              autoCapitalize="none"
              className="field"
              name="username"
              required
              maxLength={80}
            />
          </label>
          <div>
            <label htmlFor="password">Mật khẩu</label>
            <div className="relative">
              <input
                autoComplete="current-password"
                type={visible ? "text" : "password"}
                id="password"
                className="field pr-16"
                name="password"
                required
                maxLength={256}
              />
              <button
                type="button"
                aria-label={visible ? "Ẩn mật khẩu" : "Hiện mật khẩu"}
                onClick={() => setVisible(!visible)}
                className="absolute right-3 top-4 cursor-pointer text-teal-800"
              >
                {visible ? "Ẩn" : "Hiện"}
              </button>
            </div>
          </div>
          <label className="flex items-center gap-2 font-normal">
            <input
              type="checkbox"
              checked={useOtp}
              onChange={(e) => setUseOtp(e.target.checked)}
              className="size-4 accent-teal-700"
            />
            Dùng mã xác thực hai bước
          </label>
          {useOtp && (
            <label>
              Mã xác thực
              <input
                className="field"
                name="otp"
                autoComplete="one-time-code"
                inputMode="numeric"
                pattern="[0-9]{6}"
                required
              />
            </label>
          )}
          {error && (
            <p className="text-rose-700" role="alert">
              {error}
            </p>
          )}
          <button disabled={busy} className="button py-3 text-base">
            {busy ? "Đang đăng nhập…" : "Đăng nhập"}
          </button>
        </form>
      </Card>
    </main>
  );
}

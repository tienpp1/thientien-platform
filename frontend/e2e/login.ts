import type { Page } from "@playwright/test";
import { setTimeout as wait } from "node:timers/promises";

// make e2e uses one Playwright worker and one client IP across the suites.
// Match the backend's rolling login_ip_limit without changing it or retrying a 429.
const perMinute = 30;
const completed: number[] = [];

export function loginDelay(history: readonly number[], now: number) {
  const oldest = history.at(-perMinute);
  return oldest === undefined ? 0 : Math.max(0, oldest + 60_000 - now);
}

export async function submitLogin(page: Page) {
  let delay = loginDelay(completed, performance.now());
  while (delay > 0) {
    await wait(Math.ceil(delay));
    delay = loginDelay(completed, performance.now());
  }
  const auth = page.waitForResponse(
    (r) =>
      r.request().method() === "POST" && r.url().endsWith("/api/auth/login"),
  );
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  const response = await auth;
  completed.push(performance.now());
  return response.status();
}

export async function verifyCeoLanding(page: Page, account: string) {
  if (account !== "ceo.demo") return;
  await page.waitForURL("**/quan-tri/bao-cao-ceo");
  await page.locator("article[data-run]").waitFor({ timeout: 20000 });
  // Các kịch bản M1–M7 vẫn kiểm tra cả điều hướng từ Tổng quan.
  await page.goto("/tong-quan");
}

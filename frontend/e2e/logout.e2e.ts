import { test, expect, type Page } from "@playwright/test";
import { submitLogin } from "./login";
import { mkdirSync, writeFileSync } from "node:fs";

const evidence = "../data/m8/final/regression-m5/logout/";
async function login(page: Page, name = "admin.demo") {
  const password = process.env.DEMO_PASSWORD;
  if (
    !password ||
    process.env.APP_MODE !== "demo" ||
    (!(
      process.env.M7_DISPOSABLE === "1" &&
      /@127\.0\.0\.1(:\d+)?\/thientien_e2e$/.test(
        process.env.DATABASE_URL ?? "",
      )
    ) &&
      !process.env.DATABASE_URL?.match(
        /@(127\.0\.0\.1|localhost)(:\d+)?\/thientien_(m4|test)$/,
      ))
  )
    throw Error("Dùng bản sao demo riêng.");
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill(name);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  expect(await submitLogin(page)).toBe(200);
  await expect(page.getByText(name, { exact: true })).toBeVisible();
}
const logout = (p: Page) => p.getByRole("button", { name: "Đăng xuất" });
async function cleared(p: Page) {
  await expect(p).toHaveURL(/dang-nhap$/);
  await expect(p.getByLabel("Tên đăng nhập")).toBeVisible();
  await expect(p.locator(".workspace, dialog, table, input.money")).toHaveCount(
    0,
  );
}
if (process.env.M4_DISPOSABLE === "1") {
  for (const fallback of [false, true]) {
    const mode = fallback ? "storage" : "broadcast";
    test(
      "Đăng xuất ba tab, chi tiết, nhập dở và quay lại · " + mode,
      async ({ page, context }, info) => {
        const trace: string[] = [];
        const unexpected: string[] = [];
        const errors: string[] = [];
        let ended = false;
        if (fallback)
          await context.addInitScript(() =>
            Object.defineProperty(window, "BroadcastChannel", {
              value: undefined,
            }),
          );
        const detail = await context.newPage();
        const editor = await context.newPage();
        for (const [i, tab] of [page, detail, editor].entries()) {
          tab.on("pageerror", (e) => errors.push(e.name));
          tab.on("request", (r) => {
            const path = new URL(r.url()).pathname;
            if (!path.startsWith("/api/")) return;
            const entry = [i, ended ? "sau" : "trước", r.method(), path].join(
              " ",
            );
            trace.push(entry);
            if (ended) unexpected.push(entry);
          });
          tab.on("response", (r) => {
            const path = new URL(r.url()).pathname;
            if (path.startsWith("/api/"))
              trace.push([i, r.status(), path].join(" "));
            if (path === "/api/auth/logout" && r.ok()) ended = true;
            if (r.status() >= 400) errors.push(path + " " + r.status());
          });
        }
        await login(page);
        await page.goto("/quan-tri/ke-hoach");
        await expect(page.locator(".plan-branches button")).toHaveCount(4);
        await editor.goto("/quan-tri/ke-hoach");
        await editor
          .getByLabel("Bán hàng cũ", { exact: true })
          .fill("12345678");
        let release!: () => void;
        const pending = new Promise<void>((r) => {
          release = r;
        });
        let fetched!: () => void;
        const ready = new Promise<void>((r) => {
          fetched = r;
        });
        await detail.route("**/api/products/detail?*", async (route) => {
          const response = await route.fetch();
          fetched();
          if (!fallback) await pending;
          await route.fulfill({ response });
        });
        await detail.goto("/quan-tri/hang-hoa");
        const first = detail.locator("tbody button").first();
        const code = await first.innerText();
        await first.click();
        await ready;
        await expect(detail.locator("dialog")).toBeVisible();
        if (fallback)
          await expect(detail.locator("dialog")).toContainText(code);
        await page.bringToFront();
        await logout(page).evaluate((b: HTMLButtonElement) => {
          b.click();
          b.click();
        });
        await cleared(page);
        release();
        await Promise.all([cleared(detail), cleared(editor)]);
        await detail.bringToFront();
        await detail.reload();
        await cleared(detail);
        await page.goBack();
        await cleared(page);
        expect(ended).toBe(true);
        expect(
          trace.filter((x) => x.includes("POST /api/auth/logout")),
        ).toHaveLength(1);
        expect(unexpected).toEqual([]);
        expect(errors).toEqual([]);
        const root = process.env.M51_CAPTURE ? evidence : info.outputDir + "/";
        mkdirSync(root, { recursive: true });
        writeFileSync(root + mode + ".json", JSON.stringify(trace, null, 2));
        if (!fallback && process.env.M51_CAPTURE)
          await editor.screenshot({ path: root + "signed-out.png" });
        await login(detail, "nhanvien.demo");
        await detail.goto("/quan-tri/hang-hoa");
        await expect(detail.locator(".permission-message")).toBeVisible();
        await expect(detail.locator("dialog, table")).toHaveCount(0);
      },
    );
  }
  test("Hai yêu cầu đang chờ cùng mất phiên, chỉ chuyển trang một lần", async ({
    page,
    context,
  }) => {
    await login(page);
    await context.clearCookies();
    let arrive!: () => void;
    const both = new Promise<void>((resolve) => {
      arrive = resolve;
    });
    let auth = 0,
      redirects = 0;
    page.on("request", (r) => {
      if (r.isNavigationRequest() && r.url().endsWith("/dang-nhap"))
        redirects++;
    });
    await page.route("**/api/auth/me", async (route) => {
      const response = await route.fetch();
      expect(response.status()).toBe(401);
      if (++auth === 2) arrive();
      await both;
      await route.fulfill({ response });
    });
    // Observe each request leaving the page. The barrier above keeps both
    // responses pending until the server has rejected both session checks.
    for (let i = 0; i < 2; i++) {
      const issued = page.waitForRequest("**/api/auth/me", { timeout: 5000 });
      await page.evaluate(() =>
        window.dispatchEvent(new Event("scope-denied")),
      );
      await issued;
    }
    await cleared(page);
    expect({ auth, redirects }).toEqual({ auth: 2, redirects: 1 });
  });
}

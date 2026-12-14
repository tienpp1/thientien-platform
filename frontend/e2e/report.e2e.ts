import { test, expect } from "@playwright/test";
import { mkdirSync, readFileSync, existsSync, writeFileSync } from "node:fs";
import { parseEnv } from "node:util";
import { valueText } from "../src/lib/report";
import type { Schema } from "../src/lib/api";

const path = "../data/m4/screens";
const file = "../infra/.env";
const password =
  process.env.DEMO_PASSWORD ||
  (existsSync(file) ? parseEnv(readFileSync(file, "utf8")).DEMO_PASSWORD : "");
if (!password) throw Error("Cần cấu hình demo.");
test("Báo cáo đã phát hành, bản in và tệp xuất", async ({ page }) => {
  test.setTimeout(240000);
  mkdirSync(path, { recursive: true });
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.name));
  page.on("response", (r) => {
    if (r.status() >= 500) errors.push(String(r.status()));
  });
  page.on("console", (m) => {
    if (
      m.type() === "error" &&
      !m.text().includes("404") &&
      !m.text().includes("422")
    )
      errors.push(m.text());
  });
  await page.route("**/*", (route) => {
    if (new URL(route.request().url()).origin === "http://localhost:3000")
      return route.continue();
    errors.push("Yêu cầu ngoài ứng dụng");
    return route.abort();
  });
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill("ceo.demo");
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  await page.waitForURL("**/tong-quan");
  const nav = page.getByRole("navigation");
  const enter = page.waitForResponse((r) =>
    r.url().endsWith("/api/reports/ceo"),
  );
  await nav.getByText("Báo cáo CEO").click();
  const data: Schema["Report"] = await (await enter).json();
  const article = page.locator("[data-run]");
  await expect(article).toBeVisible({ timeout: 20000 });
  await expect(article).toContainText("W001");
  if (process.env.M4_DISPOSABLE === "1") {
    await expect(page.locator(".notice.blocked")).toContainText(
      /BLOCK.*C015.*C022/,
    );
    await page.screenshot({ path: path + "/blocked.png" });
  }
  await expect(article).not.toContainText(
    /NaN|Infinity|undefined|#DIV|#REF|#VALUE/,
  );
  expect(data.dates.length).toBeGreaterThanOrEqual(71);
  const ui = await page
    .locator("table tbody")
    .evaluateAll((tables) =>
      tables.map((tbl) =>
        Array.from(tbl.querySelectorAll("tr")).map((row) =>
          Array.from(row.querySelectorAll("th,td")).map((c) => c.textContent),
        ),
      ),
    );
  expect(ui).toEqual(
    data.tables
      .filter((t) => t.rows.length > 0)
      .map((t) =>
        t.rows.map((row) => [
          row.label,
          ...row.values.map((v, i) => valueText(v, t.columns[i].unit)),
        ]),
      ),
  );
  writeFileSync("../data/m4/ui.json", JSON.stringify(ui));
  writeFileSync("../data/m4/api.json", JSON.stringify(data));
  for (const [width, height] of [
    [1366, 768],
    [1920, 1080],
    [820, 1080],
    [390, 844],
    [1440, 900],
  ]) {
    await page.setViewportSize({ width, height });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
    if (width >= 1366) {
      for (const id of ["detail", "purchase", "sales"]) {
        const overflow = await page
          .locator("#" + id + " .sheet")
          .evaluate((el) => el.scrollWidth - el.clientWidth);
        expect(overflow, id + " tại " + width).toBeLessThanOrEqual(1);
      }
    }
    await page.screenshot({ path: path + "/ceo-" + width + ".png" });
  }
  for (const id of ["detail", "purchase", "sales", "year", "buyer", "group"]) {
    await page.locator('a[href="#' + id + '"]').click();
    await expect(page.locator("#" + id)).toBeInViewport();
    await page.screenshot({ path: path + "/" + id + ".png" });
  }
  await page.evaluate(() => window.scrollTo(0, 0));
  for (const [name, kind] of [
    ["Xuất PDF", "pdf"],
    ["Xuất Excel", "xlsx"],
  ]) {
    const down = page.waitForEvent("download", { timeout: 40000 });
    await page.getByRole("button", { name }).click();
    await (await down).saveAs("../data/m4/report." + kind);
  }
  await page.evaluate(() => {
    window.print = () => {
      document.body.dataset.printed = String(
        document.querySelectorAll(".printing table").length,
      );
    };
  });
  await page.getByRole("button", { name: "In", exact: true }).click();
  await expect(page.locator("body")).toHaveAttribute("data-printed", /^[1-9]/);
  await page.pdf({
    path: "../data/m4/print.pdf",
    preferCSSPageSize: true,
    printBackground: true,
  });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
  const day = page.getByRole("combobox", { name: "Ngày dữ liệu" });
  const branch = page.getByRole("combobox", { name: "Chi nhánh" });
  for (const d of [
    "2026-10-01",
    "2026-10-31",
    "2026-11-01",
    "2026-11-13",
    "2026-11-30",
    "2026-12-01",
    "2026-12-03",
    "2026-12-10",
  ]) {
    await day.selectOption(d);
    await expect(day).toHaveValue(d, { timeout: 12000 });
    if (["2026-11-13", "2026-12-03"].includes(d)) {
      await expect(page.locator("#year tbody td").first()).toBeEmpty();
      await page.screenshot({ path: path + "/gap-" + d + ".png" });
    }
  }
  for (const code of Object.keys(data.branches)) {
    await branch.selectOption(code);
    await expect(branch).toHaveValue(code, { timeout: 12000 });
    await expect(article).not.toContainText("Tổng công ty");
  }
  await branch.selectOption("DN");
  await expect(branch).toHaveValue("DN");
  const request = page.waitForResponse(
    (r) => r.url().includes("/api/reports/ceo?") && r.status() === 200,
  );
  await day.selectOption("2026-11-30");
  const filtered: Schema["Report"] = await (await request).json();
  await expect(day).toHaveValue("2026-11-30");
  await expect(branch).toHaveValue("DN");
  writeFileSync("../data/m4/filtered.json", JSON.stringify(filtered));
  for (const [name, kind] of [
    ["Xuất PDF", "pdf"],
    ["Xuất Excel", "xlsx"],
  ]) {
    const download = page.waitForEvent("download", { timeout: 40000 });
    await page.getByRole("button", { name }).click();
    await (await download).saveAs("../data/m4/filtered." + kind);
  }
  const route = "**/api/reports/ceo";
  for (const q of ["day=2025-01-01", "day=invalid"]) {
    await page.route(
      route,
      async (r) => {
        await new Promise((resolve) => setTimeout(resolve, 500));
        await r.continue({ url: r.request().url() + "?" + q });
      },
      { times: 1 },
    );
    await page.reload();
    await expect(page.locator(".skeleton")).toBeVisible();
    await expect(page.locator("main [role=alert]")).toBeVisible();
    await page.getByText("Thử lại").click();
    await expect(article).toBeVisible({ timeout: 10000 });
  }
  await page.getByRole("button", { name: "Đăng xuất" }).click();
  await page.waitForURL("**/dang-nhap");
  expect(errors).toEqual([]);
});

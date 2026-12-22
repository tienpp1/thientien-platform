import { verifyCeoLanding } from "./login";
import { paper } from "./paper";
import { submitLogin } from "./login";
import { test, expect } from "@playwright/test";
import { mkdirSync, readFileSync, existsSync, writeFileSync } from "node:fs";
import { parseEnv } from "node:util";
import { valueText } from "../src/lib/report";
import type { Schema } from "../src/lib/api";

const path = "../data/m8/final/regression/screens";
const file = "../infra/.env";
const password =
  process.env.DEMO_PASSWORD ||
  (existsSync(file) ? parseEnv(readFileSync(file, "utf8")).DEMO_PASSWORD : "");
if (!password) throw Error("Cần cấu hình demo.");
test("Báo cáo đã phát hành, bản in và tệp xuất", async ({ page }) => {
  test.setTimeout(480000);
  mkdirSync(path + "/../exports", { recursive: true });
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
  expect(await submitLogin(page)).toBe(200);
  await verifyCeoLanding(page, "ceo.demo");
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
  await expect(page.locator("#group")).toContainText("W001");
  await expect(page.locator("#group")).not.toContainText("C073");
  const issues = page.locator(".issues summary");
  await expect(issues).toContainText("Có " + data.issues.length + " vấn đề");
  await expect(page.locator(".delta").first()).toContainText("2.215.392.449 đ");
  await expect(page.locator(".delta").nth(1)).toContainText("1.646.736.549 đ");
  await expect(page.locator(".track .forecast").first()).toHaveCSS(
    "position",
    "absolute",
  );
  expect(
    await page
      .locator(".track .forecast")
      .first()
      .evaluate((e) => e.clientWidth),
  ).toBeGreaterThan(5);
  async function checkPlans(report: Schema["Report"]) {
    await issues.click();
    const assigned = report.allocations.filter((a) => a.difference !== "0");
    const visible = page.locator(".allocation");
    await expect(visible).toHaveCount(assigned.length);
    expect(
      await visible.evaluateAll((rows) =>
        rows.map((r) =>
          Array.from(r.querySelectorAll("b"), (b) => b.textContent),
        ),
      ),
    ).toEqual(
      assigned.map((a) => [
        a.branch +
          " · " +
          (a.segment === "SALE" ? "Bán hàng" : "Thu mua hàng cũ"),
        valueText(a.target),
        valueText(a.assigned),
        (a.difference.startsWith("-") ? "" : "+") + valueText(a.difference),
      ]),
    );
    if (report.data_date === data.data_date)
      await page.screenshot({ path: path + "/warnings.png" });
    await issues.click();
  }
  await checkPlans(data);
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
  async function checkRows(report: Schema["Report"]) {
    await expect(article).toHaveAttribute("data-run", String(report.run_id));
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
      report.tables
        .filter((t) => t.rows.length > 0)
        .map((t) =>
          t.rows.map((row) => [
            row.caption ?? row.label,
            ...row.values.map((v, i) => valueText(v, t.columns[i].unit)),
          ]),
        ),
    );
    return ui;
  }
  const ui = await checkRows(data);
  writeFileSync(
    "../data/m8/final/regression/exports/ui.json",
    JSON.stringify(ui),
  );
  writeFileSync(
    "../data/m8/final/regression/exports/api.json",
    JSON.stringify(data),
  );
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
    if (width === 390) {
      expect(
        await page
          .locator(".kpi")
          .first()
          .evaluate((e) => e.getBoundingClientRect().bottom),
      ).toBeLessThan(height);
      await page.getByText("Xuất báo cáo", { exact: true }).click();
      for (const name of ["In", "Xuất PDF", "Xuất Excel"])
        await expect(
          page.getByRole("button", { name, exact: true }),
        ).toBeVisible();
      await page.getByText("Xuất báo cáo", { exact: true }).click();
      await page.locator(".sidebar summary[aria-label='Tài khoản']").click();
      await expect(
        page.getByRole("button", { name: "Đăng xuất" }),
      ).toBeVisible();
      await page.locator(".sidebar summary[aria-label='Tài khoản']").click();
    }
    if (width <= 820) {
      for (const id of ["detail", "purchase", "year"]) {
        const section = page.locator("#" + id);
        await section.evaluate((e) => e.scrollIntoView());
        const box = section.locator(".sheet");
        const corner = box.locator("thead th").first();
        const position = await corner.boundingBox();
        const overflow = await box.evaluate(
          (e) => e.scrollWidth > e.clientWidth + 1,
        );
        if (overflow) await expect(section.getByRole("button")).toBeVisible();
        await box.evaluate((e) => {
          e.scrollLeft = 200;
          const rows = e.querySelectorAll("tbody tr");
          if (rows.length > 4)
            e.scrollTop =
              rows[4].getBoundingClientRect().top -
              rows[0].getBoundingClientRect().top;
        });
        expect(
          await box.evaluate((e) => {
            const [fixed, ...cells] = Array.from(
              e.querySelectorAll("thead th"),
              (c) => c.getBoundingClientRect(),
            );
            const right = e.getBoundingClientRect().right;
            return cells
              .filter((c) => c.right > fixed.right + 1 && c.left < right - 1)
              .every((c) => c.left >= fixed.right - 1 && c.right <= right + 1);
          }),
          id + " " + width,
        ).toBe(true);
        expect(await corner.boundingBox()).toEqual(position);
        if (overflow)
          expect(await box.evaluate((e) => e.scrollLeft)).toBeGreaterThan(0);
        await page.screenshot({ path: path + "/" + id + "-" + width + ".png" });
        await box.evaluate((e) => e.scrollTo(0, 0));
      }
      await page.evaluate(() => window.scrollTo(0, 0));
    }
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
    await (
      await down
    ).saveAs("../data/m8/final/regression/exports/report." + kind);
  }
  await paper(page, "../data/m8/final/regression/exports/print.pdf");
  const day = page.getByRole("combobox", { name: "Ngày dữ liệu" });
  const branch = page.getByRole("combobox", { name: "Chi nhánh" });
  for (const d of [...data.dates].reverse()) {
    const resp = page.waitForResponse(
      (r) => r.url().includes("/api/reports/ceo?") && r.status() === 200,
    );
    await day.selectOption(d);
    const historical: Schema["Report"] = await (await resp).json();
    expect(historical.data_date).toBe(d);
    await expect(day).toHaveValue(d, { timeout: 12000 });
    await checkRows(historical);
    await checkPlans(historical);
    if (d === "2026-10-01") {
      await expect(page.locator(".track b,.legend .target")).toHaveCount(0);
      await expect(page.locator(".pace").first()).not.toContainText("Cần đạt");
      await page.screenshot({ path: path + "/no-plan.png" });
      await page.setViewportSize({ width: 390, height: 844 });
      await page.screenshot({ path: path + "/no-plan-390.png" });
      await page.setViewportSize({ width: 1440, height: 900 });
    }
    if (d === "2026-12-03" || d === "2026-12-10") {
      const ahead = d === "2026-12-03";
      const card = page.locator(".kpi").nth(ahead ? 2 : 0);
      await expect(card).toContainText(ahead ? "Vượt tiến độ" : "Chậm tiến độ");
      await expect(card).toContainText(
        ahead ? "31.584.099 đ" : "2.215.392.449 đ",
      );
      await card.screenshot({
        path:
          path +
          (ahead ? "/kpi-ahead-of-schedule.png" : "/kpi-behind-schedule.png"),
      });
    }
    if (d.startsWith("2026-10"))
      await expect(page.locator(".delta").first()).toContainText("—");
    if (["2026-11-13", "2026-12-03"].includes(d)) {
      await expect(page.locator("#year tbody td").first()).toBeEmpty();
      await expect(page.locator("#group")).toContainText("thiếu bản chụp tồn");
      await page.screenshot({ path: path + "/gap-" + d + ".png" });
    }
    if (["2026-10-01", "2026-11-30", "2026-12-03"].includes(d)) {
      const base = "../data/m8/final/regression/exports/" + d;
      writeFileSync(base + ".json", JSON.stringify(historical));
      await paper(page, base + "-print.pdf");
      for (const [name, kind] of [
        ["Xuất PDF", "pdf"],
        ["Xuất Excel", "xlsx"],
      ]) {
        const download = page.waitForEvent("download", { timeout: 40000 });
        await page.getByRole("button", { name }).click();
        await (await download).saveAs(base + "." + kind);
      }
    }
  }
  for (const code of Object.keys(data.branches)) {
    const changed = page.waitForResponse(
      (r) => r.url().includes("/api/reports/ceo?") && r.status() === 200,
    );
    await branch.selectOption(code);
    const scoped: Schema["Report"] = await (await changed).json();
    expect(
      scoped.allocations.every((a) => a.branch === data.branches[code]),
    ).toBe(true);
    await checkRows(scoped);
    await expect(branch).toHaveValue(code, { timeout: 12000 });
    await expect(article).not.toContainText("Tổng công ty");
  }
  await branch.selectOption("DN");
  await expect(branch).toHaveValue("DN");
  await expect(article).toBeVisible();
  const request = page.waitForResponse(
    (r) => r.url().includes("/api/reports/ceo?") && r.status() === 200,
  );
  await day.selectOption("2026-11-30");
  const filtered: Schema["Report"] = await (await request).json();
  await expect(day).toHaveValue("2026-11-30");
  await expect(branch).toHaveValue("DN");
  writeFileSync(
    "../data/m8/final/regression/exports/filtered.json",
    JSON.stringify(filtered),
  );
  for (const [name, kind] of [
    ["Xuất PDF", "pdf"],
    ["Xuất Excel", "xlsx"],
  ]) {
    const download = page.waitForEvent("download", { timeout: 40000 });
    await page.getByRole("button", { name }).click();
    await (
      await download
    ).saveAs("../data/m8/final/regression/exports/filtered." + kind);
  }
  await paper(page, "../data/m8/final/regression/exports/filtered-print.pdf");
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

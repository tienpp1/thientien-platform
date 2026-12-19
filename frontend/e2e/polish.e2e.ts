import { verifyCeoLanding } from "./login";
import { test, expect, type Page } from "@playwright/test";
import { submitLogin } from "./login";
import { mkdirSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";
import type { Schema } from "../src/lib/api";
import { valueText } from "../src/lib/report";

const root = "../data/m8/final/regression/";
const screens = root + "screens/";
const sizes = [
  [320, 568],
  [360, 800],
  [375, 812],
  [390, 844],
  [430, 932],
  [768, 1024],
  [820, 1080],
  [844, 390],
  [1024, 768],
  [1280, 720],
  [1366, 768],
  [1440, 900],
  [1536, 864],
  [1920, 1080],
];
const ids = ["detail", "purchase", "sales", "year", "buyer", "group"];

async function openReport(page: Page, account = "ceo.demo") {
  mkdirSync(screens, { recursive: true });
  mkdirSync(root + "exports", { recursive: true });
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.name));
  page.on("response", (r) => {
    if (!r.ok() && r.status() >= 400) errors.push(String(r.status()));
  });
  page.on("requestfailed", (r) => {
    if (!r.failure()?.errorText.includes("ABORTED"))
      errors.push(new URL(r.url()).pathname);
  });
  await page.route("**/*", (route) =>
    new URL(route.request().url()).origin === "http://localhost:3000"
      ? route.continue()
      : route.abort(),
  );
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill(account);
  await page
    .getByLabel("Mật khẩu", { exact: true })
    .fill(
      process.env.DEMO_PASSWORD ||
        parseEnv(readFileSync("../infra/.env", "utf8")).DEMO_PASSWORD!,
    );
  expect(await submitLogin(page)).toBe(200);
  await verifyCeoLanding(page, account);
  await page.waitForURL("**/tong-quan");
  const done = page.waitForResponse((r) =>
    r.url().endsWith("/api/reports/ceo"),
  );
  await page.getByRole("link", { name: "Báo cáo CEO", exact: true }).click();
  const data: Schema["Report"] = await (await done).json();
  await expect(page.locator("#group")).toBeAttached();
  return { data, errors };
}
async function shot(page: Page, name: string) {
  await page.mouse.move(1, 1);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({
    path: screens + name + ".png",
    animations: "disabled",
  });
}
async function jump(page: Page, id: string) {
  const link = page.locator('.jump a[href="#' + id + '"]');
  // Trên điện thoại, mở phần bị khuất bằng nút mũi tên trước khi chạm.
  const direction = await link.evaluate((a) => {
    const box = a.parentElement!.getBoundingClientRect();
    const bounds = a.getBoundingClientRect();
    return bounds.right > box.right + 1
      ? "phải"
      : bounds.left < box.left - 1
        ? "trái"
        : "";
  });
  if (direction)
    await page
      .getByRole("button", { name: "Các mục bên " + direction })
      .click();
  await expect(link).toHaveCSS("opacity", "1");
  await link.click();
  await expect(link).toHaveAttribute("aria-current", "location");
  await expect(link).toBeInViewport({ ratio: 0.98 });
  const rect = (await page.locator("#" + id).boundingBox())!;
  const menu = (await page.locator(".jump").boundingBox())!;
  expect(rect.y, id).toBeGreaterThanOrEqual(menu.y + menu.height - 1);
  expect(rect.y, id).toBeLessThan(
    id === "group" ? page.viewportSize()!.height * 0.64 : 95,
  );
}
test("Điều hướng, cuộn và số liệu trên 14 khung nhìn", async ({ page }) => {
  test.setTimeout(180000);
  const { data, errors } = await openReport(page);
  const day = page.getByRole("combobox", { name: "Ngày dữ liệu" }),
    branch = page.getByRole("combobox", { name: "Chi nhánh" });
  const bar = page.locator(".jump > div");
  const issues = page.locator(".issues summary");
  const cdp = await page.context().newCDPSession(page);
  for (const [width, height] of sizes) {
    await page.setViewportSize({ width, height });
    await page.evaluate(() => window.scrollTo(0, 0));
    await expect(page.locator(".kpi")).toHaveCount(3);
    await expect(day).toHaveValue(data.data_date);
    await expect(branch).toHaveValue("");
    expect(await page.locator(".kpi strong").allTextContents()).toEqual(
      [
        data.progress[0].completed,
        data.progress[0].forecast,
        data.progress[0].purchase,
      ].map((m) => valueText(m.actual)),
    );
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth - innerWidth,
      ),
    ).toBe(0);
    expect(
      await page
        .locator(".kpi, .kpi dd, .bar, .sheet td, .sheet th, .filters select")
        .evaluateAll((nodes) =>
          nodes
            .filter((n) => n.scrollWidth > n.clientWidth + 1)
            .slice(0, 3)
            .map((n) => n.tagName + " " + n.textContent),
        ),
    ).toEqual([]);
    if ([320, 430, 768, 1024].includes(width)) await shot(page, "ceo-" + width);
    await issues.click();
    await expect(page.locator(".allocation").first()).toBeVisible();
    await expect(page.locator(".issues")).not.toContainText("§");
    if (width === 390) await shot(page, "warnings-390");
    await issues.click();
    if (width <= 760) {
      await page.getByText("Xuất báo cáo", { exact: true }).click();
      await expect(
        page.getByRole("button", { name: "Xuất PDF" }),
      ).toBeInViewport();
      if (width === 390) await shot(page, "export-menu-mobile");
      await page.getByText("Xuất báo cáo", { exact: true }).click();
    } else
      await expect(
        page.getByRole("button", { name: "Xuất PDF" }),
      ).toBeVisible();
    await jump(page, "detail");
    if (await bar.evaluate((e) => e.clientWidth < e.scrollWidth)) {
      if (width === 390) {
        const partial = bar
          .locator("a[data-partial]:not([aria-current])")
          .first();
        await expect(partial).toHaveCSS("opacity", "0");
        await expect(partial).toHaveCSS("pointer-events", "none");
        await shot(page, "navigation-mobile-start");
      }
      const b = (await bar.boundingBox())!;
      const x = Math.floor(b.x + b.width - 12),
        y = Math.floor(b.y + 18);
      // Đợi cả quán tính vuốt và căn chỉnh của trình duyệt trước khi
      // chuyển riêng tới cuối thanh, tránh hai chuyển động tranh nhau.
      await bar.evaluate((e) => {
        e.removeAttribute("data-swipe-end");
        e.addEventListener(
          "scrollend",
          () => e.setAttribute("data-swipe-end", ""),
          { once: true },
        );
      });
      for (const delta of [0, 40, 90, 150]) {
        await cdp.send("Input.dispatchTouchEvent", {
          type: delta ? "touchMove" : "touchStart",
          touchPoints: [{ x: x - delta, y }],
        });
      }
      await cdp.send("Input.dispatchTouchEvent", {
        type: "touchEnd",
        touchPoints: [],
      });
      await expect
        .poll(() => bar.evaluate((e) => e.scrollLeft))
        .toBeGreaterThan(0);
      await expect(bar).toHaveAttribute("data-swipe-end", "");
      await expect(bar.locator("a:not([data-partial])").first()).toBeInViewport(
        { ratio: 0.98 },
      );
      await bar.evaluate((e) => (e.scrollLeft = e.scrollWidth));
      // scrollLeft thay đổi trước khi trình duyệt phát scroll và React
      // cập nhật mép thanh. Kiểm tra mục cuối đã dùng được trước khi chụp.
      const last = bar.locator('a[href="#group"]');
      await expect(page.locator(".jump")).toHaveAttribute("data-edge", "end");
      await expect(last).toHaveCSS("opacity", "1");
      await expect(last).toHaveCSS("pointer-events", "auto");
      await expect(last).toBeInViewport({ ratio: 0.98 });
      await expect(
        page.getByRole("button", { name: "Các mục bên phải" }),
      ).toBeDisabled();
      if (width === 390) await shot(page, "navigation-mobile-end");
      await page.locator(".jump button").first().click();
      await bar.evaluate((e) => (e.scrollLeft = 0));
    }
    for (const id of ids) {
      await jump(page, id);
      if (
        (width === 390 && ["buyer", "sales", "group"].includes(id)) ||
        (width === 820 && id === "sales")
      )
        await shot(page, id + "-" + width);
      if (width === 390 && id === "year") {
        await shot(page, "navigation-mobile-active");
        await page.locator("#year .table-controls button").last().click();
        const sheet = page.locator("#year .sheet");
        await expect
          .poll(() => sheet.evaluate((e) => e.scrollLeft))
          .toBeGreaterThan(0);
        await sheet.evaluate((e) => (e.scrollLeft = e.scrollWidth));
        await expect(page.locator("#year .table-controls button")).toHaveCount(
          1,
        );
        await shot(page, "table-scroll-right");
        await page.locator("#year .table-controls button").first().click();
        await sheet.evaluate((e) => {
          e.scrollLeft = 0;
          e.scrollTop = 140;
        });
        await shot(page, "table-scroll-left");
        await sheet.evaluate((e) => (e.scrollTop = 0));
      }
      if (id !== "group") {
        const sheet = page.locator("#" + id + " .sheet");
        await sheet.evaluate((e) => e.scrollTo(e.scrollWidth, e.scrollHeight));
        expect(
          await sheet.evaluate(
            (e) => e.scrollWidth <= e.clientWidth + 1 || e.scrollLeft > 0,
          ),
        ).toBe(true);
        expect(await page.evaluate(() => window.scrollX)).toBe(0);
        await sheet.evaluate((e) => e.scrollTo(0, 0));
      }
    }
    await page
      .locator("#purchase")
      .evaluate((e) => window.scrollBy(0, e.getBoundingClientRect().top - 60));
    const buy = page.locator('.jump a[href="#purchase"]');
    await expect(buy).toHaveAttribute("aria-current", "location");
    await buy.focus();
    await page.keyboard.press("ArrowRight");
    await expect(page.locator(".jump a").nth(2)).toBeFocused();
    await expect(buy).toHaveAttribute("aria-current", "location");
    await page.keyboard.press("Enter");
    await expect(page.locator(".jump a").nth(2)).toHaveAttribute(
      "aria-current",
      "location",
    );
    await expect(day).toHaveValue(data.data_date);
    await expect(branch).toHaveValue("");
    console.log(
      width,
      height,
      "navigation, filters, scroll, KPI, warnings, export",
    );
  }
  await page.evaluate(() => window.scrollTo(0, 0));
  await jump(page, "year");
  await page.locator("#year .sheet").evaluate((e) => (e.scrollTop = 110));
  await shot(page, "inventory-special-labels");
  expect(errors).toEqual([]);
});

test("Quản lý Đà Nẵng chỉ thấy phạm vi được giao khi bảng nhóm bị chặn", async ({
  page,
}) => {
  const { data, errors } = await openReport(page, "qlcn.danang.demo");
  expect(Object.keys(data.branches)).toEqual(["DN"]);
  await expect(
    page.getByRole("combobox", { name: "Chi nhánh" }),
  ).toBeDisabled();
  await jump(page, "group");
  const group = page.locator("#group");
  await expect(group).toContainText("W001");
  await expect(group).not.toContainText(/27 sản phẩm|Hà Nội|Tổng công ty/);
  await expect(group).toContainText("14.456.689.470 đ");
  expect(errors).toEqual([]);
  // Tái hiện chọn phạm vi ngoài quyền, giữ nguyên phiên của quản lý.
  await page.route(
    "**/api/reports/ceo?*",
    (route) => {
      const url = new URL(route.request().url());
      url.searchParams.set("branch", "HN");
      return route.continue({ url: url.href });
    },
    { times: 1 },
  );
  await page
    .getByRole("combobox", { name: "Ngày dữ liệu" })
    .selectOption("2026-12-09");
  await expect(page.locator("main [role=alert]")).toContainText(
    "Chi nhánh ngoài phạm vi được xem.",
  );
  await expect(page.locator("[data-run]")).toHaveCount(0);
  await page.getByRole("button", { name: "Thử lại" }).click();
  await expect(page.locator("[data-run]")).toContainText(
    "09/12/2026 · Đà Nẵng",
  );
  expect(errors).toEqual(["403"]);
});

test("Phản hồi chậm, kế hoạch một phần, C073 và lỗi xuất", async ({ page }) => {
  const { data, errors } = await openReport(page);
  const day = page.getByRole("combobox", { name: "Ngày dữ liệu" });
  const branch = page.getByRole("combobox", { name: "Chi nhánh" });
  let release = () => {};
  const hold = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    "**/api/reports/ceo?*",
    async (route) => {
      await hold;
      await route.fulfill({ json: { ...data, data_date: "2026-12-09" } });
    },
    { times: 1 },
  );
  const pending = page.waitForRequest("**/api/reports/ceo?*");
  await day.selectOption("2026-12-09");
  await pending;
  await expect(page.locator(".skeleton")).toBeVisible();
  await expect(page.locator(".kpi")).toHaveCount(0);
  await branch.selectOption("HN");
  await expect(page.locator("[data-run]")).toContainText("09/12/2026 · Hà Nội");
  release();
  await expect(page.locator("#group")).toContainText("W001");
  await expect(page.locator("[data-run]")).not.toContainText("Tổng công ty");
  const partial = structuredClone(data);
  const first = partial.progress[0];
  Object.assign(first.purchase, {
    actual: "9007199254740993",
    plan: "0",
    target: "0",
    variance: "9007199254740993",
    pace: null,
    month: null,
    month_tone: "neutral",
    pace_tone: "neutral",
  });
  for (const row of [first, partial.progress[1]]) {
    for (const m of [row.completed, row.forecast])
      Object.assign(m, {
        month: null,
        pace: null,
        variance: null,
        target: null,
        plan: null,
        month_tone: "neutral",
        pace_tone: "neutral",
      });
  }
  partial.progress[2].purchase.month = "-0.012";
  partial.progress[3].purchase.month = "1.25";
  partial.progress[4].purchase.month = "0";
  partial.tables[1].rows[2].label = "Tên rất dài ".repeat(12);
  partial.tables[0].rows[0].values[0] = "9007199254740993";
  const conflict = {
    code: "C073",
    summary: "Xung đột giữa tên và nhóm sản phẩm",
    action: "Liên hệ quản trị viên.",
    impact: "Chỉ chặn bảng nhóm.",
  };
  for (const both of [true, false]) {
    partial.issues = [
      conflict,
      ...data.issues.filter((i) => both || i.code !== "W001"),
    ];
    await page.route(
      "**/api/reports/ceo?*",
      (r) => r.fulfill({ json: partial }),
      { times: 1 },
    );
    if (both) await branch.selectOption("");
    else await day.selectOption("2026-12-08");
    await expect(page.locator("#group")).toContainText("C073");
    await expect(page.locator("#group")).toContainText(
      both ? "W001" : "Xung đột",
    );
    if (!both) await expect(page.locator("#group")).not.toContainText("W001");
  }
  await page.setViewportSize({ width: 320, height: 568 });
  await expect(page.locator(".delta").nth(2)).toHaveText(/Kế hoạch bằng 0.*—/);
  await expect(page.locator(".delta").first()).toContainText(
    "Chưa có kế hoạch",
  );
  await expect(page.locator(".pace").first().locator(".track")).toHaveCount(6);
  await expect(page.locator(".legend .target")).toHaveCount(0);
  await expect(page.locator(".pace").last()).toContainText("-1,2%");
  await expect(page.locator(".pace").last()).toContainText("125%");
  await expect(page.locator(".pace").last()).toContainText("0%");
  await expect(page.locator(".kpi").last()).toContainText(
    "9.007.199.254.740.993 đ",
  );
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(
    320,
  );
  await page.locator(".bar").first().click();
  await expect(page.locator(".reading").first()).toBeVisible();
  await expect(page.locator("article")).not.toContainText(
    /NaN|Infinity|undefined|null/,
  );
  expect(errors).toEqual([]);
  await page.route("**/api/reports/ceo/pdf?*", (r) =>
    r.fulfill({ status: 403, json: {} }),
  );
  await page.getByText("Xuất báo cáo", { exact: true }).click();
  await page.getByRole("button", { name: "Xuất PDF" }).click();
  await expect(page.getByRole("status")).toContainText(
    "Không thể xuất báo cáo",
  );
  expect(errors).toEqual(["403"]);
});

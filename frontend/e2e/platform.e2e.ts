import { expect, test } from "@playwright/test";
import { submitLogin, verifyCeoLanding } from "./login";
import { readFileSync, existsSync } from "node:fs";
import { parseEnv } from "node:util";

const file = "../infra/.env";
const local = existsSync(file) ? parseEnv(readFileSync(file, "utf8")) : {};
const password = process.env.DEMO_PASSWORD || local.DEMO_PASSWORD;
if (!password || (process.env.APP_MODE || local.APP_MODE) !== "demo")
  throw new Error("Cần cấu hình demo.");

for (const account of [
  "admin.demo",
  "ceo.demo",
  "qlcn.danang.demo",
  "thumua.hoang.demo",
  "sales.demo",
  "nhanvien.demo",
]) {
  test("Đăng nhập và phân quyền — " + account, async ({ page }) => {
    const errors: string[] = [];
    page.on("pageerror", (error) => errors.push(error.name));
    page.on("console", (msg) => {
      if (msg.type() === "error") errors.push(msg.text());
    });
    page.on("response", (r) => {
      if (r.status() >= 500) errors.push(String(r.status()));
    });
    await page.route("**/*", (route) => {
      if (new URL(route.request().url()).origin === "http://localhost:3000")
        return route.continue();
      errors.push("Yêu cầu ngoài ứng dụng");
      return route.abort();
    });
    await page.goto("/dang-nhap");
    await page.getByLabel("Tên đăng nhập").fill(account);
    await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
    expect(await submitLogin(page)).toBe(200);
    await verifyCeoLanding(page, account);
    const staff = account === "nhanvien.demo";
    await expect(page).toHaveURL(staff ? /mo-chuoi$/ : /tong-quan$/, {
      timeout: 20000,
    });
    await expect(
      page.getByRole("heading", { name: staff ? "Mở chuỗi" : "Tổng quan" }),
    ).toBeVisible();
    await expect(page.getByText(account, { exact: true })).toBeVisible();
    const menu = page
      .getByRole("navigation", { name: "Điều hướng" })
      .getByRole("link");
    const allowed = ["admin.demo", "ceo.demo", "qlcn.danang.demo"].includes(
      account,
    );
    if (account === "ceo.demo") {
      await expect(page.locator("#pages > *")).toHaveCount(5);
      await expect(page.locator("#pages a")).toHaveCount(8);
      await expect(
        page.locator('#pages a[href*="hang-hoa"],#pages a[href*="chat-luong"]'),
      ).toHaveCount(0);
      for (const node of await page.locator("#pages details").all())
        if (!(await node.evaluate((el) => el.hasAttribute("open"))))
          await node.locator("summary").click();
    }
    await expect(menu.filter({ hasText: /mở chuỗi/i })).toHaveCount(
      allowed || staff ? 1 : 0,
    );
    await expect(menu.filter({ hasText: "Quản lý tài liệu" })).toHaveCount(
      account === "admin.demo" ? 1 : 0,
    );
    await expect(menu).toHaveCount(
      account === "admin.demo"
        ? 16
        : allowed
          ? 8
          : account === "nhanvien.demo"
            ? 2
            : 4,
    );
    await expect(menu.filter({ hasText: "Trợ lý AI" })).toHaveCount(
      account === "nhanvien.demo" ? 0 : 1,
    );
    await expect(menu.filter({ hasText: "Báo cáo CEO" })).toHaveCount(
      allowed ? 1 : 0,
    );
    await page.goto("/quan-tri/bao-cao-ceo");
    if (allowed) {
      await expect(page.locator("[data-run]")).toBeVisible({ timeout: 20000 });
      await expect(page.getByRole("button", { name: "Chạy lại" })).toHaveCount(
        account === "admin.demo" ? 1 : 0,
      );
      if (account === "ceo.demo") {
        const closing = page
          .locator("details")
          .filter({ hasText: "Đối soát V3" });
        await closing.locator("summary").click();
        for (const name of [
          "CEO · Toàn công ty",
          "Đà Nẵng · Mua mới",
          "Hà Nội · Long",
          "Hà Nội · Nghĩa",
          "Quy Nhơn · Tuyền",
        ]) {
          await expect(
            closing.getByRole("button", { name, exact: true }),
          ).toBeVisible();
        }
        await expect(
          closing.getByRole("button", { name: "Xác nhận đủ V3" }),
        ).toHaveCount(0);
      }
      if (account === "qlcn.danang.demo") {
        await expect(
          page.getByRole("combobox", { name: "Chi nhánh" }),
        ).toBeDisabled();
        await expect(page.locator("article")).not.toContainText(
          /Hà Nội|Tổng công ty/,
        );
        const denied = await page.request.get("/api/reports/ceo?branch=HN");
        expect(denied.status()).toBe(403);
      }
    } else {
      await expect(page.locator("main [role=alert]")).toContainText(
        "không có quyền",
      );
      const forbidden = await page.request.get("/api/reports/ceo");
      expect(forbidden.status()).toBe(403);
    }

    if (allowed && account !== "admin.demo") {
      if (account === "ceo.demo")
        await page.locator('#pages summary[aria-label="Kế hoạch"]').click();
      await menu.filter({ hasText: "Kế hoạch tháng" }).click();
      await expect(page.locator(".plan-branches button")).toHaveCount(
        account === "ceo.demo" ? 4 : 1,
      );
      await expect(page.locator("main")).toContainText("7.673.073.345");
      await expect(page.locator("input.money")).toHaveCount(0);
      await expect(
        page.getByRole("button", { name: "Lưu kế hoạch" }),
      ).toHaveCount(0);
      if (account === "qlcn.danang.demo")
        await expect(page.locator("main")).not.toContainText(
          /Hà Nội|Toàn công ty/,
        );
    }
    if (account === "admin.demo") {
      await menu.filter({ hasText: "Người dùng và quyền" }).click();
      const row = page.getByRole("row").filter({ hasText: "sales.demo" });
      await row.getByRole("button", { name: "Phân quyền" }).click();
      await expect(page.getByLabel("Giá vốn")).not.toBeChecked();
      await page.getByRole("button", { name: "Hủy" }).click();
      await menu.filter({ hasText: "Nhật ký" }).click();
      await expect(
        page.getByRole("cell", { name: "Đăng nhập", exact: true }).first(),
      ).toBeVisible();
    } else {
      if (account === "sales.demo")
        await expect(page.getByText("Giá vốn", { exact: false })).toHaveCount(
          0,
        );
      await page.goto("/cai-dat/nguoi-dung");
      await expect(
        page.getByText("Tài khoản của bạn không có quyền xem trang này."),
      ).toBeVisible();
      await expect(page.getByText("admin.demo")).toHaveCount(0);
    }
    let ended = false;
    page.on("response", (r) => {
      if (r.url().endsWith("/api/auth/logout") && r.ok()) ended = true;
    });
    page.on("request", (r) => {
      if (ended && r.url().endsWith("/api/auth/me"))
        errors.push("Xác minh lại phiên đã đăng xuất");
    });
    await page.getByRole("button", { name: "Đăng xuất" }).click();
    await expect(page).toHaveURL(/dang-nhap$/);
    expect(errors).toEqual([]);
  });
}

test("CEO · ngày chốt, chi nhánh và quyền theo dõi sau điều hướng", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.name));
  await page.route("**/*", (route) =>
    new URL(route.request().url()).origin === "http://localhost:3000"
      ? route.continue()
      : route.abort(),
  );
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill("ceo.demo");
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  expect(await submitLogin(page)).toBe(200);
  await verifyCeoLanding(page, "ceo.demo");
  const summary = page.locator("[data-overview]");
  await expect(summary).toContainText("76.133.909.960");
  await expect(summary).toContainText("3/12 tháng");
  await expect(summary.locator(".ex-trend a")).toHaveCount(12);
  await summary.locator(".ex-trend a").last().click();
  await expect(
    summary.getByRole("heading", { name: "Tổng quan tháng", exact: true }),
  ).toBeVisible();
  await expect(summary).toContainText("10.887.256.770");
  const scope = page.getByLabel("Chi nhánh tổng quan");
  await scope.selectOption("DN");
  await expect(summary).toContainText("14.456.689.470");
  await summary
    .getByRole("link", { name: /Mở báo cáo ngày 10\/12\/2026/ })
    .click();
  await expect(page.locator("[data-run]")).toContainText("14.456.689.470");
  await expect(
    page.getByRole("combobox", { name: "Chi nhánh", exact: true }),
  ).toHaveValue("DN");
  await page.goBack();
  await expect(scope).toHaveValue("DN");
  await page.reload();
  await expect(scope).toHaveValue("DN");
  await page.setViewportSize({ width: 360, height: 800 });
  await page.locator("button[aria-controls=pages]").click();
  const roadmap = page.locator('a[href="/mo-chuoi/lo-trinh"]');
  await page
    .locator("#pages details")
    .filter({ has: roadmap })
    .locator("summary")
    .click();
  await roadmap.click();
  await expect(page.locator("#pages")).toBeHidden();
  await expect(page.locator("main")).toContainText("Tiến độ chung");
  await page.locator("main details summary").first().click();
  await expect(page.locator("main details input")).toHaveCount(0);
  await page.goto("/quan-tri/ke-hoach-nam");
  await expect(page.locator("main")).toContainText("Chỉ xem");
  await expect(page.getByLabel("Cách phân bổ")).toHaveCount(0);
  expect(errors).toEqual([]);
});

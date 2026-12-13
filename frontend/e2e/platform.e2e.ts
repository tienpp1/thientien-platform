import { expect, test } from "@playwright/test";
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
    await page.getByRole("button", { name: "Đăng nhập" }).click();
    await expect(page).toHaveURL(/tong-quan$/, { timeout: 20000 });
    await expect(
      page.getByRole("heading", { name: "Tổng quan" }),
    ).toBeVisible();
    await expect(page.getByText(account, { exact: true })).toBeVisible();
    const menu = page.getByRole("navigation").getByRole("link");
    await expect(menu).toHaveCount(account === "admin.demo" ? 3 : 1);
    if (account === "admin.demo") {
      await menu.nth(1).click();
      const row = page.getByRole("row").filter({ hasText: "sales.demo" });
      await row.getByRole("button", { name: "Phân quyền" }).click();
      await expect(page.getByLabel("Giá vốn")).not.toBeChecked();
      await page.getByRole("button", { name: "Hủy" }).click();
      await menu.nth(2).click();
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
    await page.getByRole("button", { name: "Đăng xuất" }).click();
    await expect(page).toHaveURL(/dang-nhap$/);
    expect(errors).toEqual([]);
  });
}

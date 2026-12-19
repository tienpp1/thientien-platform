// Lượt thử độc lập cho make dev trên checkout sạch của CI.
import assert from "node:assert/strict";
import { chromium } from "@playwright/test";

assert.equal(process.env.APP_MODE, "demo");
assert(process.env.DEMO_PASSWORD);
const browser = await chromium.launch();
try {
  for (const user of [
    "admin",
    "ceo",
    "qlcn.danang",
    "thumua.hoang",
    "sales",
    "nhanvien",
  ]) {
    const page = await browser.newPage({ baseURL: "http://localhost:3000" });
    await page.goto("/dang-nhap");
    await page.getByLabel("Tên đăng nhập").fill(user + ".demo");
    await page
      .getByLabel("Mật khẩu", { exact: true })
      .fill(process.env.DEMO_PASSWORD);
    const result = page.waitForResponse((r) =>
      r.url().endsWith("/api/auth/login"),
    );
    await page.getByRole("button", { name: "Đăng nhập" }).click();
    assert.equal((await result).status(), 200);
    const landing =
      user === "ceo"
        ? "/quan-tri/bao-cao-ceo"
        : user === "nhanvien"
          ? "/mo-chuoi"
          : "/tong-quan";
    await page.waitForURL("**" + landing);
    await page
      .locator(user === "ceo" ? "article[data-run]" : "main h1")
      .first()
      .waitFor();
    await page.close();
    console.log(user, landing);
  }
} finally {
  await browser.close();
}

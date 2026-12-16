import { test, expect, type Page } from "@playwright/test";
import { mkdirSync, appendFileSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import type { Schema } from "../src/lib/api";

const route = "/quan-tri/tro-ly-ai";
const endpoint = "**/api/quan-tri/ai/ask";
const root = "../data/m6/screens";
const input = (p: Page) => p.getByLabel("Câu hỏi", { exact: true });
const screen = async (p: Page, role: string, name: string) => {
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
  await expect(p.getByText(/NaN|undefined|Infinity/)).toHaveCount(0);
  if (!process.env.M6_CAPTURE) return;
  const folder = root + "/" + readFileSync(".next/BUILD_ID", "utf8").trim();
  mkdirSync(folder, { recursive: true });
  const png = await p.screenshot({
    path: folder + "/" + name + ".png",
    animations: "disabled",
  });
  appendFileSync(
    folder + "/manifest.jsonl",
    JSON.stringify({
      name,
      role,
      size: p.viewportSize(),
      db: "demo BLOCK",
      sha256: createHash("sha256").update(png).digest("hex"),
    }) + "\n",
  );
};
async function login(page: Page, role: string) {
  const password = process.env.DEMO_PASSWORD;
  if (
    !password ||
    process.env.APP_MODE !== "demo" ||
    !process.env.DATABASE_URL?.match(
      /@127\.0\.0\.1(:\d+)?\/thientien_(m4|test)$/,
    )
  )
    throw Error("Chỉ dùng DB thử nghiệm");
  await page
    .context()
    .route("**/*", (r) =>
      new URL(r.request().url()).origin === "http://localhost:3000"
        ? r.continue()
        : r.abort(),
    );
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill(role + ".demo");
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  const auth = page.waitForResponse((r) => r.url().endsWith("/api/auth/login"));
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  expect((await auth).ok()).toBeTruthy();
  await page.waitForURL("**/tong-quan");
  await expect(page.getByRole("heading", { name: "Tổng quan" })).toBeVisible();
  await page.goto(route);
  if (role !== "nhanvien") await expect(input(page)).toBeVisible();
}
async function ask(p: Page, q: string) {
  const answer = p.waitForResponse((r) => r.url().endsWith("/ai/ask"));
  await input(p).fill(q);
  await input(p).press("Enter");
  const response = await answer;
  expect(response.status()).toBe(200);
  const result: Schema["Answer"] = await response.json();
  const card = p.locator('[id="' + result.trace_id + '"]');
  await expect(card.getByRole("heading", { level: 2 })).toHaveText(
    result.message,
  );
  await expect(input(p)).toBeEditable();
  return { result, card };
}

if (process.env.M4_DISPOSABLE === "1") {
  test("Trợ lý CEO · giữ ngày, đổi phạm vi, bỏ lọc và so sánh bản hợp lệ", async ({
    page,
  }) => {
    await login(page, "ceo");
    await screen(page, "ceo", "welcome");
    await input(page).fill("Tồn kho");
    await input(page).press("Shift+Enter");
    await expect(input(page)).toHaveValue("Tồn kho\n");
    const turns = [
      ["Tồn kho toàn công ty cuối ngày 10/12/2026?", "33.114.461.760"],
      ["Tách theo chi nhánh", "12.086.608.510"],
      ["Còn Đà Nẵng?", "14.456.689.470"],
      ["Chỉ xem hàng cũ", "11.868.735.320"],
      ["Bỏ lọc cũ mới", "14.456.689.470"],
      ["So với Hà Nội", "2.370.080.960"],
    ];
    for (const [n, [q, num]] of turns.entries()) {
      const { card, result } = await ask(page, q);
      await expect(card).toContainText(num);
      await expect(card).toContainText("BLOCK");
      expect(
        result.evidence?.every((e) => e.data_date === "2026-12-10"),
      ).toBeTruthy();
      if (n === 1 || n === 5)
        await screen(page, "ceo", n === 1 ? "branches" : "compare");
    }
    await page
      .getByLabel("Đánh giá câu trả lời")
      .last()
      .selectOption("helpful");
    await expect(page.getByText("Đã ghi nhận")).toBeVisible();
    await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
    await expect(page.getByText("So với Hà Nội")).toHaveCount(0);
    const w = await ask(page, "Tồn kho theo nhóm sản phẩm");
    await expect(w.card).toContainText("W001");
    const gap = await ask(page, "Tồn ngày 03/12/2026");
    await expect(gap.card).toContainText("Thiếu bản chụp");
    expect(gap.result.evidence?.[0].data).toHaveLength(0);
    await screen(page, "ceo", "missing");
  });

  test("Bán hàng, dự kiến, mở đúng báo cáo", async ({ page }) => {
    await page.setViewportSize({ width: 820, height: 1080 });
    await login(page, "ceo");
    for (const [q, v] of [
      ["Tóm tắt bán hàng lũy kế đến 10/12/2026", "10.887.256.770"],
      ["Đã đủ tiến độ chưa?", "2.215.392.449"],
      ["Còn thiếu bao nhiêu?", "2.215.392.449"],
      ["Nếu tính đơn chưa hoàn thành thì sao?", "1.646.736.549"],
    ]) {
      const { card } = await ask(page, q);
      await expect(card).toContainText(v);
    }
    await screen(page, "ceo", "plan");
    const { card, result } = await ask(page, "Mở báo cáo");
    const popup = page.waitForEvent("popup");
    await card.getByRole("link", { name: /Mở nguồn/ }).click();
    const report = await popup;
    await expect(report.locator("[data-run]")).toHaveAttribute(
      "data-run",
      String(result.evidence![0].run_id),
    );
    await expect(report.locator("main")).toContainText("10.887.256.770");
  });
  for (const role of ["sales", "admin"]) {
    test("Hàng hóa, giá vốn và chi tiết · " + role, async ({ page }) => {
      await page.setViewportSize({ width: 390, height: 844 });
      await login(page, role);
      const first = await ask(page, "Mã C020826TT1585 ở DN_CU còn không?");
      await expect(first.card).toContainText("3.641.000");
      await screen(page, role, role + "-sku");
      const second = await ask(
        page,
        "Vì sao có giá trị tồn mà không có giá vốn?",
      );
      if (role === "sales") {
        expect(second.result.outcome).toBe("deny");
        expect(JSON.stringify(first.result)).not.toMatch(
          /2694340|Giá vốn|Giá trị tồn|margin/,
        );
        expect(second.result.evidence).toHaveLength(0);
        const detail = await ask(page, "Cho tôi xem chi tiết");
        expect(detail.result.evidence?.[0].href).toContain("C020826TT1585");
        expect(JSON.stringify(detail.result)).not.toMatch(
          /2694340|Giá vốn|Giá trị tồn|margin/,
        );
        return;
      }
      await expect(second.card).toContainText("2.694.340");
      const { card } = await ask(page, "Mở chi tiết");
      const popup = page.waitForEvent("popup");
      await card.getByRole("link", { name: /Mở nguồn/ }).click();
      const product = await popup;
      await product
        .getByRole("dialog")
        .getByText(/C020826TT1585/)
        .first()
        .waitFor();
      await expect(product.getByRole("dialog")).toContainText("C020826TT1585");
    });
  }
  for (const role of ["qlcn.danang", "thumua.hoang", "nhanvien"]) {
    test("Phạm vi trợ lý · " + role, async ({ page }) => {
      await login(page, role);
      if (role === "nhanvien") {
        await expect(input(page)).toHaveCount(0);
        await expect(page.locator("main")).toContainText("không có quyền");
        return;
      }
      const { card } = await ask(page, "Tồn kho");
      await expect(card).toContainText("Đà Nẵng");
      await expect(card).toContainText(
        role === "qlcn.danang" ? "14.456.689.470" : "phân công",
      );
      for (const q of ["Tồn Hà Nội", "Tồn toàn công ty"]) {
        const { result } = await ask(page, q);
        expect(result.outcome).toBe("deny");
        expect(result.evidence).toHaveLength(0);
      }
      await screen(page, role, role);
    });
  }
  test("Hủy, thử lại, phản hồi muộn và đổi quyền", async ({ page }) => {
    await login(page, "admin");
    await page.route(endpoint, (r) => r.abort(), { times: 1 });
    await input(page).fill("Tồn kho");
    await input(page).press("Enter");
    await page.getByRole("button", { name: "Thử lại" }).click();
    await expect(page.locator("main")).toContainText("33.114.461.760");
    let ready!: () => void, release!: () => void;
    const fetched = new Promise<void>((r) => (ready = r)),
      hold = new Promise<void>((r) => (release = r));
    await page.route(
      endpoint,
      async (r) => {
        const response = await r.fetch();
        ready();
        await hold;
        await r.fulfill({ response });
      },
      { times: 1 },
    );
    await input(page).fill("Hà Nội");
    await input(page).press("Enter");
    await fetched;
    await page.getByRole("button", { name: "Hủy" }).click();
    await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
    release();
    await ask(page, "Tồn Đà Nẵng");
    await expect(page.locator("main")).not.toContainText("12.086.608.510");
    await page.route("**/api/auth/me", async (r) => {
      const response = await r.fetch();
      const me = await response.json();
      me.scope.modules = [];
      await r.fulfill({ response, json: me });
    });
    await page.evaluate(() =>
      document.dispatchEvent(new Event("visibilitychange")),
    );
    await expect(input(page)).toHaveCount(0);
    await expect(page.locator("main")).not.toContainText("14.456.689.470");
  });
  test("Từ báo cáo đến trợ lý, hội thoại kín, đăng xuất liên tab", async ({
    page,
    context,
  }) => {
    await login(page, "ceo");
    await page.goto("/quan-tri/bao-cao-ceo?day=2026-12-09&branch=HN");
    await page.getByRole("link", { name: "Hỏi trợ lý" }).click();
    const { result } = await ask(page, "Tồn kho");
    expect(result.evidence?.[0]).toMatchObject({
      data_date: "2026-12-09",
      scope_applied: "Hà Nội",
    });
    expect(page.url()).not.toContain("question");
    const other = await context.newPage();
    await other.goto(route);
    await expect(input(other)).toHaveValue("");
    await other.getByRole("button", { name: "Đăng xuất" }).click();
    await expect(page).toHaveURL(/dang-nhap$/);
    await expect(page.locator("article")).toHaveCount(0);
  });
  test("Mất phản hồi phát hành chỉ tải lại đúng ngày, không tự gửi lại", async ({
    page,
  }) => {
    await login(page, "admin");
    await page.goto("/quan-tri/bao-cao-ceo?day=2026-12-09");
    const report = page.locator("[data-run]");
    await expect(report).toHaveAttribute("data-run", /\d+/);
    const original = await report.getAttribute("data-run");
    let posts = 0;
    await page.route("**/api/reports/ceo*", async (route) => {
      if (route.request().method() !== "POST") return route.continue();
      posts++;
      await route.abort("failed");
    });
    const check = page.waitForResponse(
      (r) =>
        r.request().method() === "GET" &&
        r.url().includes("/api/reports/ceo?") &&
        r.url().includes("2026-12-09"),
    );
    page.once("dialog", (d) => d.accept());
    await page.getByRole("button", { name: "Chạy lại", exact: true }).click();
    expect((await check).ok()).toBeTruthy();
    await expect(report).toHaveAttribute("data-run", original!);
    await expect(page.getByText(/Chưa nhận được kết quả/)).toBeVisible();
    expect(posts).toBe(1);
  });

  test("Trợ lý · màn hình nhỏ và bảng dài", async ({ page }) => {
    await login(page, "admin");
    const { card } = await ask(page, "Tìm bàn còn tồn");
    await expect(card.locator("tbody tr").first()).toBeVisible();
    for (const [width, height] of [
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
    ]) {
      await page.setViewportSize({ width, height });
      await card.scrollIntoViewIfNeeded();
      if (width < 640) {
        expect(
          await card
            .getByRole("region")
            .evaluate((el) => el.scrollWidth <= el.clientWidth),
        ).toBe(true);
      }
      if (width >= 1011) {
        expect(
          await page
            .locator(".sidebar")
            .evaluate((el) => el.scrollWidth <= el.clientWidth),
        ).toBe(true);
      }
      await screen(page, "admin", "grid-" + width);
    }
  });
}

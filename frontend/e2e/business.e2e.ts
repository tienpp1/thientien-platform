import { verifyCeoLanding } from "./login";
import { test, expect, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync, appendFileSync } from "node:fs";
import type { Schema } from "../src/lib/api";
import { paper } from "./paper";

test.use({ locale: "vi-VN" });
test.use({ actionTimeout: 20000 });
// Đối soát đủ 25.000 mã có thể mất 24,48 giây khi máy cùng chạy pytest.
// Đặt giới hạn riêng cho hai POST phát hành, vẫn kiểm tra trạng thái và bản mới.
const publication = { timeout: 30000 };
const root =
  process.env.M51_RECHECK === "1"
    ? "../data/m8/final/regression-m5/recheck/"
    : "../data/m8/final/regression-m5/";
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
const screen = async (
  page: Page,
  name: string,
  expected: string,
  role = "admin",
  day = "2026-12-10",
) => {
  await page.screenshot({
    path: root + "screens/" + name + ".png",
    animations: "disabled",
  });
  appendFileSync(
    root + "screens/index.jsonl",
    JSON.stringify({
      name,
      role,
      day,
      size: page.viewportSize(),
      expected,
      db: "thientien_m5",
    }) + "\n",
  );
};
const failures = new Map<Page, string[]>();
async function start(page: Page, account = "admin.demo") {
  const password = process.env.DEMO_PASSWORD;
  if (
    !password ||
    process.env.APP_MODE !== "demo" ||
    !process.env.DATABASE_URL?.endsWith("/thientien_m5")
  )
    throw Error("Cần thientien_m5 dùng riêng.");
  for (const dir of ["screens", "performance", "exports", "comparisons"])
    mkdirSync(root + dir, { recursive: true });
  const errors: string[] = [];
  failures.set(page, errors);
  page.on("pageerror", (e) =>
    errors.push(
      e.name +
        " " +
        e.message.slice(0, 130) +
        " @ " +
        new URL(page.url()).pathname,
    ),
  );
  page.on("response", (r) => {
    if (r.status() >= 400)
      errors.push(new URL(r.url()).pathname + " " + r.status());
  });
  await page.route("**/*", (route) => {
    if (new URL(route.request().url()).origin === "http://localhost:3000")
      return route.continue();
    errors.push("Ngoài ứng dụng");
    return route.abort();
  });
  await page.goto("/dang-nhap");
  await page.getByLabel("Tên đăng nhập").fill(account);
  await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
  await page.getByRole("button", { name: "Đăng nhập" }).click();
  const staff = account === "nhanvien.demo";
  await verifyCeoLanding(page, account);
  await page.waitForURL(staff ? "**/mo-chuoi" : "**/tong-quan");
  await page
    .getByRole("heading", { name: staff ? "Mở chuỗi" : "Tổng quan" })
    .waitFor();
}
const button = (page: Page, name: string) =>
  page.getByRole("button", { name, exact: true });
const open = async (page: Page, name: string) => {
  const toggle = button(page, "Mở điều hướng");
  if (
    (await toggle.isVisible()) &&
    (await toggle.getAttribute("aria-expanded")) === "false"
  )
    await toggle.click();
  await page.getByRole("link", { name, exact: true }).click();
};
const capture = async (page: Page, name: string) => {
  const run = await page.locator("[data-run]").getAttribute("data-run");
  const day = await page
    .getByRole("combobox", { name: "Ngày dữ liệu", exact: true })
    .inputValue();
  const branch = await page
    .getByRole("combobox", { name: "Chi nhánh", exact: true })
    .inputValue();
  const params = { day, ...(branch ? { branch } : {}), run_id: String(run) };
  const response = await page.request.get("/api/reports/ceo", { params });
  expect(response.ok()).toBeTruthy();
  const report: Schema["Report"] = await response.json();
  const f = root + "exports/" + name;
  writeFileSync(f + ".json", JSON.stringify(report));
  for (const type of ["xlsx", "pdf"]) {
    const file = await page.request.get("/api/reports/ceo/" + type, { params });
    expect(file.ok()).toBeTruthy();
    writeFileSync(f + "." + type, await file.body());
    await file.dispose();
  }
  await paper(page, f + "-print.pdf");
  return report;
};
async function dashboard(page: Page, oct = false, scoped = true) {
  await open(page, "Báo cáo CEO");
  await page.locator("[data-run]").waitFor();
  if (oct) {
    await page
      .getByRole("combobox", { name: "Ngày dữ liệu", exact: true })
      .selectOption("2026-10-10");
    await expect(page.locator("h1")).toContainText("10/10/2026");
    if (scoped)
      await page
        .getByRole("combobox", { name: "Chi nhánh", exact: true })
        .selectOption("DN");
    await expect(page.locator(".kpi")).toHaveCount(3);
  }
}
const measure: Record<string, number[]> = {};
async function elapsed(key: string, task: () => Promise<void>) {
  const time = performance.now();
  await task();
  (measure[key] ??= []).push(Math.round(performance.now() - time));
  writeFileSync(root + "performance/actions.json", JSON.stringify(measure));
}
async function layout(page: Page) {
  const dimensions = await page.evaluate(() => ({
    width: document.documentElement.scrollWidth,
    screen: window.innerWidth,
    clipped: [
      ...document.querySelectorAll(
        "main button, main h1, main h2, main input.money,dialog[open]",
      ),
    ]
      .filter((e) => e.clientWidth && e.scrollWidth > e.clientWidth + 2)
      .map((e) => e.tagName),
  }));
  expect(dimensions.width).toBeLessThanOrEqual(dimensions.screen);
  expect(dimensions.clipped).toEqual([]);
}
if (process.env.M5_DISPOSABLE === "1") {
  test.afterEach(async ({ page }) => {
    expect(failures.get(page)).toEqual([]);
  });
  if (process.env.M5_BLOCK === "1") {
    test("14 khung nhìn · đối chiếu, lịch sử và chỉnh quy tắc", async ({
      page,
    }) => {
      await start(page);
      async function inspect(area: string) {
        for (const [width, height] of sizes) {
          await page.setViewportSize({ width, height });
          await page.evaluate(
            () =>
              new Promise<void>((resolve) =>
                requestAnimationFrame(() => resolve()),
              ),
          );
          await layout(page);
          const dialog = page.getByRole("dialog");
          if (await dialog.count()) {
            const box = await dialog.boundingBox();
            expect(box!.y).toBeGreaterThanOrEqual(0);
            expect(box!.y + box!.height).toBeLessThanOrEqual(height + 1);
          }
          console.log(area, width, height, "PASS");
        }
      }
      await open(page, "Kế hoạch tháng");
      await button(page, "Thu mua cũ").click();
      await expect(page.locator(".plan-people")).toContainText("Kho kiểm");
      await inspect("phân bổ");
      await button(page, "Lịch sử").click();
      await expect(page.getByRole("dialog")).toBeVisible();
      await inspect("lịch sử");
      await page.keyboard.press("Escape");
      await open(page, "Chất lượng dữ liệu");
      await page.locator(".criteria button").first().waitFor();
      await inspect("chất lượng");
      await open(page, "Cài đặt nghiệp vụ");
      await page.getByText("Đối tác nội bộ", { exact: true }).waitFor();
      await inspect("cài đặt");
      await button(page, "Lịch sử thay đổi").click();
      await page.locator(".line").first().waitFor();
      await screen(page, "decision-history", "Các lần phê duyệt và phạm vi");
      await open(page, "Phân loại");
      await button(page, "Quy tắc và lịch sử").click();
      const action = button(page, "Sửa hoặc vô hiệu hóa").first();
      await action.waitFor();
      await inspect("quy tắc");
      await action.click();
      await expect(page.getByLabel("Nhóm sản phẩm")).toBeVisible();
      await inspect("chỉnh quy tắc");
      await page.setViewportSize({ width: 375, height: 812 });
      await screen(page, "edit-rule", "Sửa hay vô hiệu hóa cần xác nhận riêng");
      await page.keyboard.press("Escape");
    });
    test("Tên dài và thu hồi quyền khi trở lại tab", async ({ page }) => {
      await start(page);
      const marker = "Bộ sản phẩm dùng để thử tên dài ".repeat(4);
      await page.setViewportSize({ width: 320, height: 568 });
      await page.route(/\/api\/plans$/, async (route) => {
        const response = await route.fetch();
        const result: Schema["Grid"] = await response.json();
        result.branches.DN =
          "Chi nhánh bán hàng và thu mua tại khu vực Đà Nẵng";
        result.rows.find(
          (r) => r.branch === "DN" && r.level === "SELLER",
        )!.name = "Nhân viên bán hàng có tên rất dài để kiểm tra bố cục";
        await route.fulfill({ response, json: result });
      });
      await open(page, "Kế hoạch tháng");
      await expect(page.locator(".plan-people")).toContainText(
        "kiểm tra bố cục",
      );
      await layout(page);
      await page.route(/\/api\/products\?/, async (route) => {
        const response = await route.fetch();
        const result: Schema["CatalogPage"] = await response.json();
        result.rows[0].name = marker;
        await route.fulfill({ response, json: result });
      });
      await open(page, "Hàng hóa");
      await page.locator("tbody tr").first().getByRole("button").click();
      await expect(page.getByRole("dialog")).toContainText("thử tên dài");
      await layout(page);
      let release!: () => void;
      const pending = new Promise<void>((resolve) => {
        release = resolve;
      });
      await page.route("**/api/auth/me", async (route) => {
        await pending;
        const response = await route.fetch();
        const me: Schema["AuthContext"] = await response.json();
        me.scope.modules = [];
        await route.fulfill({ response, json: me });
      });
      await page.evaluate(() =>
        document.dispatchEvent(new Event("visibilitychange")),
      );
      await expect(page.getByRole("status")).toHaveText("Đang xác minh quyền…");
      await expect(page.locator("dialog")).not.toBeVisible();
      release();
      await expect(page.locator("main")).toContainText("không có quyền");
      await expect(page.locator("dialog")).toHaveCount(0);
      await expect(page.locator("table")).toHaveCount(0);
    });
    test("Đổi tài khoản khi đang chờ chi tiết, hết phiên khi mở bảng", async ({
      page,
      context,
    }) => {
      await start(page);
      let release!: () => void;
      const pending = new Promise<void>((resolve) => {
        release = resolve;
      });
      let fetched!: () => void;
      const ready = new Promise<void>((resolve) => {
        fetched = resolve;
      });
      await page.route("**/api/products/detail?*", async (route) => {
        const response = await route.fetch();
        fetched();
        await pending;
        await route.fulfill({ response });
      });
      await open(page, "Hàng hóa");
      await page.locator("tbody button").first().click();
      await ready;
      await expect(page.locator("dialog")).toBeVisible();
      await context.clearCookies();
      const other = await context.newPage();
      await start(other, "qlcn.danang.demo");
      await page.evaluate(() =>
        document.dispatchEvent(new Event("visibilitychange")),
      );
      await expect(page.locator("dialog")).toHaveCount(0);
      release();
      await expect(page.locator("tbody tr").first()).toBeVisible();
      const branch = page.getByRole("combobox", {
        name: "Chi nhánh",
        exact: true,
      });
      await expect(branch.locator("option")).toHaveText(["Tất cả", "Đà Nẵng"]);
      await expect(page.locator("dialog")).toHaveCount(0);
      await context.clearCookies();
      const expired = page.waitForResponse(
        (r) => r.url().endsWith("/api/auth/me") && r.status() === 401,
      );
      await page.evaluate(() =>
        document.dispatchEvent(new Event("visibilitychange")),
      );
      await expired;
      await page.waitForURL("**/dang-nhap");
      await expect(page.locator("table")).toHaveCount(0);
      expect(failures.get(page)).toEqual(["/api/auth/me 401"]);
      failures.set(page, []);
    });
    test("403 khi đổi quyền ở tab khác, bỏ dữ liệu đã mở", async ({
      page,
      context,
    }) => {
      await start(page);
      await open(page, "Hàng hóa");
      await page.locator("tbody tr").first().waitFor();
      await context.clearCookies();
      const other = await context.newPage();
      await start(other, "nhanvien.demo");
      const denied = page.waitForResponse(
        (r) => r.url().includes("/api/products?") && r.status() === 403,
      );
      await button(page, "Áp dụng").click();
      await denied;
      await expect(page.locator("main")).toContainText("không có quyền");
      await expect(page.locator("table,dialog")).toHaveCount(0);
      expect(failures.get(page)).toEqual(["/api/products 403"]);
      failures.set(page, []);
    });
    test("Mất phản hồi sau lưu, gửi lại cùng biên nhận", async ({ page }) => {
      await start(page);
      await open(page, "Kế hoạch tháng");
      const month = page.getByLabel("Tháng kế hoạch");
      const saved = page.waitForResponse((r) =>
        r.url().includes("/api/plans?month=2027-09-01"),
      );
      await month.fill("09/2027");
      await saved;
      const amount = page.getByLabel("Bán hàng cũ", { exact: true });
      await expect(amount).toHaveValue("");
      await amount.fill("400000001");
      await amount.press("Tab");
      const attempts: string[] = [];
      const receipts: Schema["Receipt"][] = [];
      let consultations = 0;
      await page.route(/\/api\/plans(\/receipt)?$/, async (route) => {
        if (route.request().url().endsWith("/receipt")) consultations++;
        if (route.request().method() !== "POST") return route.continue();
        attempts.push(route.request().postDataJSON().request_id);
        const response = await route.fetch();
        receipts.push(await response.json());
        if (receipts.length === 1) return route.abort("connectionreset");
        return route.fulfill({ response });
      });
      for (let i = 0; i < 2; i++) {
        await button(page, "Lưu kế hoạch").click();
        await button(page, "Xác nhận lưu").click();
        if (!i) {
          await expect(page.locator("main").getByRole("alert")).toContainText(
            "Không thể kết nối",
          );
          await expect(amount).toHaveValue("400.000.001");
        }
      }
      await expect(page.getByText(/Đã lưu kế hoạch #/)).toBeVisible();
      expect(consultations).toBe(1);
      expect(attempts).toEqual([attempts[0], attempts[0]]);
      expect(receipts).toEqual([
        { change: receipts[0].change, run: null, repeated: false },
        { ...receipts[0], repeated: true },
      ]);
      await button(page, "Lịch sử").click();
      await expect(page.locator("dialog .line")).toHaveCount(1);
      await expect(page.locator("dialog")).toContainText("400.000.001");
    });
    test("Ngắt phản hồi phân loại, giữ khóa thao tác và tôn trọng BLOCK", async ({
      page,
    }) => {
      await start(page);
      await page.setViewportSize({ width: 390, height: 844 });
      const report = await page.request.get("/api/reports/ceo");
      expect((await report.json()).blocked).toBeTruthy();
      await open(page, "Phân loại");
      await button(page, "Quy tắc và lịch sử").click();
      const edit = button(page, "Sửa hoặc vô hiệu hóa");
      await edit.first().click();
      await page.getByLabel("Nhóm sản phẩm").selectOption("G2");
      await page.getByLabel("Sản phẩm mẹ").fill("Bàn mẫu thử nghiệm");
      await page
        .getByLabel("Căn cứ xác nhận")
        .fill("Bộ mẫu giả lập đã đối chiếu riêng cho thử nghiệm");
      await button(page, "Tiếp tục").click();
      let release!: () => void;
      const pending = new Promise<void>((resolve) => {
        release = resolve;
      });
      const keys: string[] = [];
      let checks = 0;
      await page.route("**/api/classification/receipt", async (route) => {
        checks++;
        await route.continue();
      });
      await page.route("**/api/classification", async (route) => {
        if (route.request().method() !== "POST") return route.continue();
        keys.push(route.request().postDataJSON().request_id);
        if (keys.length === 1) {
          await pending;
          return route.abort("connectionreset");
        }
        if (keys.length === 2)
          return route.fulfill({
            status: 502,
            json: { message_vi: "Cổng tạm ngắt" },
          });
        return route.continue();
      });
      const dialog = page.getByRole("dialog");
      const confirm = button(page, "Xác nhận và xử lý");
      await confirm.click();
      await expect(dialog.getByRole("status")).toContainText("Đang đối soát");
      await expect(confirm).toHaveCount(0);
      await expect(button(page, "Đóng")).toBeDisabled();
      await page.keyboard.press("Escape");
      await expect(dialog).toBeVisible();
      await screen(page, "decision-busy", "Đang xử lý, ngăn thao tác trùng");
      release();
      await expect(dialog.getByRole("alert")).toContainText(
        "Không thể kết nối",
      );
      await button(page, "Thử lại").click();
      await expect(dialog.getByRole("alert")).toContainText("Chưa rõ kết quả");
      await expect.poll(() => keys.length).toBe(2);
      expect(checks).toBe(1);
      await button(page, "Thử lại").click();
      await expect(dialog.getByRole("alert")).toContainText("Bản mới bị chặn");
      await expect(page.locator("main")).not.toContainText("Đã lưu quyết định");
      expect(keys).toHaveLength(3);
      expect(keys[1]).toEqual(keys[0]);
      expect(keys[2]).toEqual(keys[0]);
      expect(checks).toBe(2);
      expect(failures.get(page)).toEqual([
        "/api/classification 502",
        "/api/classification 409",
      ]);
      failures.set(page, []);
      await screen(
        page,
        "decision-block",
        "Không báo thành công khi bản mới bị chặn",
      );
    });
    test("Bản đã phân loại vẫn dùng sau sai lệch một đồng", async ({
      page,
    }) => {
      await start(page, "ceo.demo");
      await dashboard(page);
      await expect(page.locator(".blocked")).toContainText(
        "Báo cáo mới chưa thể phát hành",
      );
      await expect(page.locator("#group tbody tr").first()).toBeAttached();
      await screen(page, "block-after", "Giữ bản hợp lệ sau BLOCK", "ceo");
      await capture(page, "blocked");
    });
  } else {
    test("14 khung nhìn · nhập, xác nhận, lọc và cuộn", async ({ page }) => {
      test.setTimeout(360000);
      await start(page);
      await open(page, "Kế hoạch tháng");
      const input = page.getByLabel("Bán hàng cũ", { exact: true });
      await input.waitFor();
      for (const [width, height] of sizes) {
        await page.setViewportSize({ width, height });
        await layout(page);
        if ([320, 360, 375, 390, 820, 844, 1366, 1536, 1920].includes(width))
          await screen(page, "plans-" + width, "Kế hoạch và chi nhánh");
        await input.fill("13.023.457");
        await input.press("Tab");
        await expect(input).toHaveValue("13.023.457");
        await button(page, "Lưu kế hoạch").click();
        await expect(page.getByRole("dialog")).toContainText("13.023.457");
        await layout(page);
        if (width === 390)
          await screen(page, "confirm-mobile", "Kiểm tra giá trị cũ, mới");
        await page.keyboard.press("Escape");
        page.once("dialog", (d) => d.accept());
        await button(page, "Hoàn tác").click();
        await expect(button(page, "Hoàn tác")).toBeDisabled();
        await page.evaluate(() => window.scrollTo(0, 0));
      }
      await button(page, "Thu mua cũ").click();
      await expect(page.getByText(/Phân bổ vượt 302.259.726/)).toBeVisible();
      await page.locator(".plan-people").scrollIntoViewIfNeeded();
      await screen(page, "allocation", "Đối chiếu thu mua cũ");
      await open(page, "Hàng hóa");
      await page.locator("tbody tr").first().waitFor();
      await expect(page.locator("main")).toContainText("33.114.461.760");
      for (const [width, height] of sizes) {
        await page.setViewportSize({ width, height });
        await layout(page);
        if ([360, 375, 390, 820, 844, 1440, 1536].includes(width))
          await screen(
            page,
            "products-" + width,
            "Lưới hàng hóa tại ngày dữ liệu",
          );
        const area = page.locator(".biz-scroll");
        await area.evaluate((el) => {
          el.scrollLeft = el.scrollWidth;
        });
        expect(await area.evaluate((el) => el.scrollLeft)).toBeGreaterThan(0);
        await area.evaluate((el) => {
          el.scrollLeft = 0;
        });
        await page.locator("tbody tr").first().getByRole("button").click();
        await expect(page.getByRole("dialog")).toContainText(
          "Quy tắc đã áp dụng",
          { timeout: 15000 },
        );
        await layout(page);
        if (width === 390 || width === 1366)
          await screen(page, "product-" + width, "Chi tiết mã và lịch sử");
        await page.keyboard.press("Escape");
        await page.evaluate(() => window.scrollTo(0, 0));
      }
      await page.getByLabel("Mã hoặc tên hàng").fill("khongtimthaydulieu");
      await button(page, "Áp dụng").click();
      await expect(page.locator(".empty")).toBeVisible();
      await screen(page, "empty", "Không có hàng phù hợp");
      await page.getByLabel("Mã hoặc tên hàng").fill("ghe");
      await button(page, "Áp dụng").click();
      await page.locator("tbody tr").first().waitFor();
      await expect(page).toHaveURL(/q=ghe/);
      const download = page.waitForEvent("download");
      await button(page, "Xuất Excel").click();
      await (await download).saveAs(root + "exports/products.xlsx");
      await open(page, "Chất lượng dữ liệu");
      await page.locator(".criteria button").first().waitFor();
      await screen(page, "quality", "Số mã theo cảnh báo");
      const qualityFile = page.waitForEvent("download");
      await button(page, "Xuất Excel").click();
      await (await qualityFile).saveAs(root + "exports/quality.xlsx");
      await open(page, "Cài đặt nghiệp vụ");
      await page.getByText("Đối tác nội bộ", { exact: true }).waitFor();
      await screen(page, "settings", "Tiền tố và đối tác nội bộ");
      await open(page, "Phân loại");
      await button(page, "Xem và phân loại").first().waitFor();
      for (const [width, height] of sizes) {
        await page.setViewportSize({ width, height });
        await layout(page);
        if ([390, 820, 1366].includes(width))
          await screen(page, "queue-" + width, "Danh sách theo họ");
        await button(page, "Xem và phân loại").first().click();
        await page.getByLabel("Nhóm sản phẩm").selectOption("G1");
        await page.getByLabel("Phạm vi áp dụng").selectOption("family");
        await layout(page);
        if (width === 390)
          await screen(page, "decision-390", "Phạm vi duyệt theo họ");
        await page.keyboard.press("Escape");
        await page.evaluate(() => window.scrollTo(0, 0));
        console.log(width, height, "PASS");
      }
    });
    test("Mẫu Excel, sao chép và nhập nhiều chữ số trên điện thoại", async ({
      page,
    }) => {
      await start(page);
      await page.setViewportSize({ width: 390, height: 844 });
      await open(page, "Kế hoạch tháng");
      const download = page.waitForEvent("download");
      await button(page, "Tải mẫu Excel").click();
      const file = root + "exports/template.xlsx";
      await (await download).saveAs(file);
      await page.getByLabel("Tệp kế hoạch").setInputFiles(file);
      await expect(page.locator("main")).toContainText("Đã đọc mẫu");
      await page.getByLabel("Tháng kế hoạch").fill("01/2027");
      await button(page, "Sao chép tháng trước").click();
      await expect(page.locator("dialog")).toContainText(
        "Từ 12/2026 sang 01/2027",
      );
      await screen(
        page,
        "copy-normal",
        "Sao chép từ 12/2026, chưa sửa giá trị",
        "admin",
        "2027-01",
      );
      await page.locator("dialog .button").click();
      const sale = page.getByLabel("Bán hàng cũ", { exact: true });
      await expect(sale).toHaveValue("7.673.073.345");
      await sale.fill("999999999999999999");
      await sale.press("Tab");
      await expect(sale).toHaveValue("999.999.999.999.999.999");
      await layout(page);
      await button(page, "Lưu kế hoạch").click();
      await layout(page);
      await expect(page.getByRole("dialog")).toContainText(
        "999.999.999.999.999.999",
      );
      await screen(
        page,
        "copy-review",
        "Sao chép tháng trước và kiểm tra 18 chữ số trước khi lưu",
        "admin",
        "2027-01",
      );
      await page.keyboard.press("Escape");
      page.once("dialog", (d) => d.accept());
      await button(page, "Hoàn tác").click();
      await button(page, "Chỉ xem người chưa được giao").click();
      const person = page.locator(".plan-people input").first();
      await person.pressSequentially("12345");
      await person.press("Tab");
      await expect(person).toHaveValue("12.345");
      page.once("dialog", (d) => d.dismiss());
      await open(page, "Phân loại");
      await expect(person).toHaveValue("12.345");
    });
    test("Tải chậm, thử lại, phản hồi cũ và phóng to", async ({ page }) => {
      await start(page);
      await page.setViewportSize({ width: 820, height: 1080 });
      let release!: () => void;
      const pending = new Promise<void>((resolve) => {
        release = resolve;
      });
      await page.route(
        /\/api\/products\?/,
        async (route) => {
          await pending;
          await route.abort();
        },
        { times: 1 },
      );
      await open(page, "Hàng hóa");
      await button(page, "Áp dụng").waitFor();
      await expect(page.getByText("Đang tải dữ liệu…")).toBeVisible();
      await screen(page, "loading", "Chờ phản hồi danh mục");
      release();
      await button(page, "Thử lại").waitFor();
      await screen(page, "retry", "Mất kết nối khi đọc và cho phép thử lại");
      await button(page, "Thử lại").click();
      await page.locator("tbody tr").first().waitFor();
      const search = page.getByLabel("Mã hoặc tên hàng");
      let resume!: () => void;
      const delayed = new Promise<void>((resolve) => {
        resume = resolve;
      });
      let seen!: () => void;
      const held = new Promise<void>((resolve) => {
        seen = resolve;
      });
      await page.route("**/api/products?*q=khongcoketqua*", async (route) => {
        const response = await route.fetch();
        seen();
        await delayed;
        await route.fulfill({ response });
      });
      await search.fill("khongcoketqua");
      await button(page, "Áp dụng").click();
      await held;
      await search.fill("ghe");
      await button(page, "Áp dụng").click();
      await page.locator("tbody tr").first().waitFor();
      resume();
      const session = await page.context().newCDPSession(page);
      await session.send("Emulation.setPageScaleFactor", {
        pageScaleFactor: 2,
      });
      await expect
        .poll(() => page.evaluate(() => window.visualViewport?.scale))
        .toBe(2);
      await expect(page.locator("tbody tr").first()).toBeVisible();
      await expect(search).toHaveValue("ghe");
      await layout(page);
      await session.send("Emulation.setPageScaleFactor", {
        pageScaleFactor: 1,
      });
    });
    test("Quyền tài khoản bán hàng", async ({ page }) => {
      await start(page, "sales.demo");
      await page.goto("/quan-tri/phan-loai");
      await expect(page.locator("main")).toContainText("không có quyền");
      await screen(page, "denied", "Không được phân loại", "sales");
      await open(page, "Hàng hóa");
      await page.locator("tbody tr").first().waitFor();
      await expect(page.locator("table")).not.toContainText(
        /Giá vốn|Giá trị tồn|Biên dự kiến/,
      );
      await screen(page, "sales", "Ẩn dữ liệu giá vốn", "sales");
    });
    test.describe("Tiếng Việt và phạm vi công việc", () => {
      test.use({ locale: "vi-VN" });
      test("Xem kế hoạch chi nhánh và hàng hóa theo quyền quản lý", async ({
        page,
      }) => {
        await start(page, "qlcn.danang.demo");
        await open(page, "Kế hoạch tháng");
        await expect(page.getByLabel("Tháng kế hoạch")).toHaveValue("12/2026");
        await expect(page.locator("main")).toContainText("Đà Nẵng");
        await expect(page.locator("main")).not.toContainText("Hà Nội");
        await expect(page.locator("main .money")).toHaveCount(0);
        await expect(
          page.locator("main .fields:not(.plan-branches)"),
        ).toContainText("7.673.073.345");
        await expect(button(page, "Lưu kế hoạch")).toHaveCount(0);
        await screen(
          page,
          "plans-dn",
          "Kế hoạch chi nhánh chỉ xem",
          "branch_manager",
        );
        await open(page, "Hàng hóa");
        await page.locator("tbody tr").first().waitFor();
        await expect(
          page.locator("tbody tr").filter({ hasNotText: "Đà Nẵng" }),
        ).toHaveCount(0);
      });
      test("Thu mua chỉ xem mã của mình, nhân viên khác không thấy hàng hóa", async ({
        page,
        context,
      }) => {
        await start(page, "thumua.hoang.demo");
        await open(page, "Hàng hóa");
        await page.locator("tbody tr").first().waitFor();
        await expect(
          page.locator("tbody tr").filter({ hasNotText: "Hoàng" }),
        ).toHaveCount(0);
        await expect(
          page.getByRole("link", { name: "Kế hoạch tháng" }),
        ).toHaveCount(0);
        await screen(
          page,
          "buyer-only",
          "Đúng người thu mua được gán",
          "buyer",
        );
        const url = page.url();
        await context.clearCookies();
        await start(page, "nhanvien.demo");
        await expect(page.getByRole("link", { name: "Hàng hóa" })).toHaveCount(
          0,
        );
        await page.goto(url);
        await expect(page.locator(".permission-message")).toBeVisible();
        await expect(page.locator("table,dialog")).toHaveCount(0);
        await screen(
          page,
          "staff-denied",
          "Không truy cập bằng liên kết cũ",
          "staff",
        );
      });
      test("Hủy sao chép khi có dữ liệu và đăng xuất từ tab khác", async ({
        page,
        context,
      }) => {
        await start(page);
        await open(page, "Kế hoạch tháng");
        const sale = page.getByLabel("Bán hàng cũ", { exact: true });
        await expect(sale).toHaveValue("7.673.073.345");
        const copy = button(page, "Sao chép tháng trước");
        // Bộ 71 ngày có dữ liệu tháng 11. CI hai ngày chỉ có nguồn tháng 12.
        const full = await copy.isEnabled();
        if (!full) {
          await page.getByLabel("Tháng kế hoạch").fill("01/2027");
          await expect(sale).toHaveValue("");
          await sale.fill("0");
        }
        await copy.click();
        await expect(page.getByRole("dialog")).toContainText(
          full ? "Từ 11/2026 sang 12/2026" : "Từ 12/2026 sang 01/2027",
        );
        await expect(page.getByRole("dialog")).toContainText(
          "giá trị đã nhập ở tháng đích",
        );
        await screen(
          page,
          "copy-existing",
          "Cảnh báo thay khoản tháng đích, hủy trước khi lưu",
        );
        await page.keyboard.press("Escape");
        await expect(copy).toBeFocused();
        await expect(sale).toHaveValue(full ? "7.673.073.345" : "0");
        const second = await context.newPage();
        await second.goto("/tong-quan");
        await sale.fill("12345678");
        page.on("dialog", (d) => d.accept());
        await button(second, "Đăng xuất").click();
        await page.waitForURL("**/dang-nhap");
        await expect(sale).toHaveCount(0);
        await page.goBack();
        await expect(page.getByLabel("Tên đăng nhập")).toBeVisible();
        await expect(page.locator("main .money")).toHaveCount(0);
        expect(failures.get(page)).toEqual([]);
      });
    });
    test("Kế hoạch mới, điều chỉnh, lịch sử và phát hành", async ({ page }) => {
      test.setTimeout(240000);
      await start(page);
      await page.setViewportSize({ width: 1440, height: 900 });
      await dashboard(page, true);
      await expect(page.locator(".delta").first()).toContainText(
        "Chưa có kế hoạch",
      );
      await screen(
        page,
        "no-plan",
        "Không có mục tiêu giả",
        "admin",
        "2026-10-10",
      );
      const blank = await capture(page, "before-plan");
      expect(blank.progress[0].completed.plan).toBeNull();
      for (const amount of ["10000000000", "11000000000"]) {
        await open(page, "Kế hoạch tháng");
        await page.getByLabel("Tháng kế hoạch").fill("10/2026");
        const sale = page.getByLabel("Bán hàng cũ", { exact: true });
        if (amount === "10000000000") {
          await expect(sale).toHaveValue("");
          await screen(
            page,
            "create",
            "Lưới trống tháng 10",
            "admin",
            "2026-10",
          );
          await sale.fill("-7");
          await expect(sale).toHaveAttribute("aria-invalid", "true");
          await screen(
            page,
            "invalid",
            "Lỗi tại trường âm",
            "admin",
            "2026-10",
          );
          await page.getByLabel("Bán hàng mới", { exact: true }).fill("0");
        } else await expect(sale).toHaveValue("10.000.000.000");
        await sale.fill(amount);
        await sale.press("Tab");
        await screen(
          page,
          "edit-" + amount.slice(0, 2),
          "Chỉ tiêu bán hàng và số 0",
          "admin",
          "2026-10",
        );
        await button(page, "Lưu kế hoạch").click();
        await elapsed("save", async () => {
          await button(page, "Xác nhận lưu").click();
          await page.getByText(/Đã lưu kế hoạch #/).waitFor();
        });
        await button(page, "Lịch sử").click();
        await expect(page.getByRole("dialog")).toContainText(
          BigInt(amount).toLocaleString("vi-VN"),
        );
        await screen(
          page,
          "history-" + amount.slice(0, 2),
          "Truy vết giá trị trước và sau",
          "admin",
          "2026-10",
        );
        await page.keyboard.press("Escape");
        await dashboard(page, true, false);
        const prev = page.locator("[data-run]");
        const run = await prev.getAttribute("data-run");
        page.once("dialog", (d) => d.accept());
        const posted = page.waitForResponse(
          (r) =>
            r.request().method() === "POST" &&
            r.url().endsWith("/api/reports/ceo"),
          publication,
        );
        await button(page, "Chạy lại").click();
        expect((await posted).ok()).toBeTruthy();
        await expect(prev).toHaveAttribute("data-run", /[0-9]+/);
        await expect(prev).not.toHaveAttribute("data-run", run!);
        await page
          .getByRole("combobox", { name: "Chi nhánh", exact: true })
          .selectOption("DN");
        await expect(page.locator(".kpi")).toHaveCount(3);
        await expect(prev).toContainText(
          BigInt(amount).toLocaleString("vi-VN"),
        );
        const report = await capture(page, "plan-" + amount.slice(0, 2));
        const m = report.progress[0].completed;
        expect(m.actual).toBe(blank.progress[0].completed.actual);
        expect(m.plan).toBe(amount);
        const [integer, fraction = ""] = String(m.pace).split(".");
        const scaled = BigInt(integer + fraction);
        const expected =
          (BigInt(m.actual) * 31n * 10n ** BigInt(fraction.length)) /
          (BigInt(amount) * 10n);
        expect(scaled >= expected && scaled <= expected + 1n).toBeTruthy();
        await screen(
          page,
          "dashboard-" + amount.slice(0, 2),
          "KPI Đà Nẵng sau phát hành",
          "admin",
          "2026-10-10",
        );
      }
    });
    test("Duyệt một mã rồi hai họ · W001 và C073", async ({ page }) => {
      test.setTimeout(300000);
      await start(page);
      await page.setViewportSize({ width: 1440, height: 900 });
      await dashboard(page);
      await page.locator('a[href="#group"]').click();
      await expect(page.locator("#group")).toContainText("W001");
      await screen(page, "w001", "Chặn riêng nhóm");
      await open(page, "Phân loại");
      for (const [i, total] of [27, 26, 1].entries()) {
        await expect(page.locator(".tabs")).toContainText(
          "Chờ phân loại · " + total,
        );
        if (i < 2) {
          await page
            .getByLabel("Mã, tên hoặc họ sản phẩm")
            .fill("phu kien roi");
          await button(page, "Tìm kiếm").click();
          await expect(page.locator("main h2").first()).toHaveText(
            total - 1 + " mã phù hợp",
          );
        } else {
          await expect(page.locator("main")).toContainText(
            "Toàn công ty vẫn còn 1 mã",
          );
          await button(page, "Xóa bộ lọc · Xem 1 mã chờ").click();
          await expect(page.locator("main h2").first()).toHaveText(
            "1 mã phù hợp",
          );
        }
        await button(page, "Xem và phân loại").first().click();
        await page.getByLabel("Nhóm sản phẩm").selectOption("G1");
        if (i) await page.getByLabel("Phạm vi áp dụng").selectOption("family");
        await page.getByLabel("Sản phẩm mẹ").fill("Bàn mẫu thử nghiệm");
        await page
          .getByLabel("Căn cứ xác nhận")
          .fill("Bộ mẫu giả lập đã đối chiếu riêng cho thử nghiệm");
        await button(page, "Tiếp tục").click();
        const impact = page.locator("dialog .impact");
        await expect(impact).toContainText(
          "Giải quyết " + [1, 25, 1][i] + " mã chờ",
        );
        if (i === 1) {
          // 25 chờ, một quyết định theo mã và một mã Hà Nội đã thuộc G1 theo nhóm nguồn.
          await expect(impact).toContainText("27 mã khớp");
          await expect(impact).toContainText("25 đổi nhóm");
          await expect(impact).toContainText("0 mã đã có nhóm sẽ đổi");
          await expect(impact).toContainText("1 giữ theo ưu tiên");
          await impact.locator("summary").click();
        }
        await screen(page, "impact-" + i, "Kiểm tra tác động trước khi duyệt");
        await elapsed("approve", async () => {
          const response = page.waitForResponse(
            (r) =>
              r.request().method() === "POST" &&
              r.url().endsWith("/api/classification"),
            publication,
          );
          await button(page, "Xác nhận và xử lý").click();
          expect((await response).ok()).toBeTruthy();
          await page.getByText(/Đã lưu quyết định/).waitFor();
        });
        await expect(page.locator(".tabs")).toContainText(
          "Chờ phân loại · " + [26, 1, 0][i],
        );
        await screen(page, "approved-" + i, "Còn " + [26, 1, 0][i] + " mã chờ");
      }
      await button(page, "Quy tắc và lịch sử").click();
      await screen(page, "rules", "Lịch sử duyệt và phạm vi");
      await dashboard(page);
      await page.locator('a[href="#group"]').click();
      await expect(page.locator("#group tbody tr").first()).toBeVisible();
      await screen(page, "group", "Đủ bốn nhóm");
      const report = await capture(page, "group-ready");
      expect(report.issues.map((i) => i.code)).not.toContain("W001");
      expect(report.issues.map((i) => i.code)).not.toContain("C073");
      expect(
        report.tables.find((t) => t.key === "group")!.rows[0].values[0],
      ).toBe("33114461760");
    });
  }
}

if (process.env.M5_DISPOSABLE === "1" && !process.env.M5_BLOCK) {
  test.describe("Điều hướng và định dạng độc lập ngôn ngữ máy", () => {
    test.use({ locale: "en-US", hasTouch: true });
    test("Kỳ, ngày và menu đầy đủ, giữ bộ lọc sau khi xem mã", async ({
      page,
    }) => {
      await start(page);
      await page.setViewportSize({ width: 390, height: 844 });
      await open(page, "Kế hoạch tháng");
      await expect(page.getByLabel("Tháng kế hoạch")).toHaveValue("12/2026");
      await button(page, "Thu mua cũ").click();
      await expect(page.locator(".plan-people input")).toHaveCount(1);
      await expect(page.locator(".plan-people")).toContainText(
        "Bộ phận cần xác minh",
      );
      const menu = button(page, "Mở điều hướng");
      const adminPages = [
        "Kế hoạch năm",
        "Lộ trình",
        "Mở chuỗi",
        "Quản lý tài liệu",
        "Tổng quan",
        "Trợ lý AI",
        "Báo cáo CEO",
        "Người dùng và quyền",
        "Nhật ký",
        "Hàng hóa",
        "Chất lượng dữ liệu",
        "Kế hoạch tháng",
        "Phân loại",
        "Cài đặt nghiệp vụ",
        "Kiểm đếm",
        "Trạng thái hệ thống",
      ];
      for (const [width, height] of sizes) {
        await page.setViewportSize({ width, height });
        if (width <= 1010) await menu.tap();
        const nav = page.locator(".sidebar nav");
        await expect(nav).toBeVisible();
        await expect(nav.getByRole("link")).toHaveText(adminPages);
        await expect(nav.locator("[aria-current]")).toHaveText(
          "Kế hoạch tháng",
        );
        expect(
          await nav
            .getByRole("link")
            .evaluateAll((links) =>
              links.every(
                (el) =>
                  el.clientWidth + 1 >= el.scrollWidth &&
                  el.getBoundingClientRect().right <= innerWidth,
              ),
            ),
        ).toBe(true);
        if (width <= 1010) {
          if ([320, 820, 844].includes(width))
            await screen(
              page,
              "menu-" + width,
              "Đủ các mục Quản trị và Mở chuỗi",
            );
          await page.keyboard.press("Escape");
          await expect(menu).toBeFocused();
        }
      }
      await page.setViewportSize({ width: 390, height: 844 });
      await open(page, "Hàng hóa");
      await page.locator("tbody tr").first().waitFor();
      const filters = page.locator(".search-toggle");
      await filters.tap();
      await page.getByLabel("Ngày dữ liệu").fill("29/02/2026");
      await button(page, "Áp dụng").tap();
      await expect(page.locator("main").getByRole("alert")).toContainText(
        "Ngày không hợp lệ",
      );
      await page.getByLabel("Ngày dữ liệu").fill("10/12/2026");
      const search = page.getByLabel("Mã hoặc tên hàng");
      await search.fill("C020826TT1585");
      const found = page.waitForResponse(
        (r) =>
          r.url().includes("/api/products?") &&
          r.url().includes("day=2026-12-10"),
      );
      await button(page, "Áp dụng").tap();
      expect((await found).ok()).toBe(true);
      const item = page.locator("tbody button").first();
      await expect(item).toHaveText("C020826TT1585");
      const trigger = await item.elementHandle();
      await item.tap();
      const dialog = page.getByRole("dialog");
      await expect(dialog).toContainText("2.694.340 đ");
      await expect(dialog).toContainText("Không suy ngược");
      expect(
        await trigger!.evaluate((node) => node.isConnected),
        "Giữ nút đã mở chi tiết trong bảng",
      ).toBe(true);
      await trigger!.dispose();
      await screen(
        page,
        "product-independent",
        "Giá trị tồn độc lập với giá vốn thiếu",
      );
      await page.keyboard.press("Escape");
      await expect(item).toBeFocused();
      await expect(search).toHaveValue("C020826TT1585");
      await expect(filters).toContainText("2");
    });
  });
}

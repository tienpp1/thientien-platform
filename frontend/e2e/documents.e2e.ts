import { verifyCeoLanding } from "./login";
import { test, expect, type Page } from "@playwright/test";
import { createHash, randomUUID } from "node:crypto";
import { readFile } from "node:fs/promises";
import type { Schema } from "../src/lib/api";
import { submitLogin } from "./login";

const shots = process.env.M7_SCREENS;
async function shot(page: Page, name: string) {
  await expect
    .poll(() =>
      page.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
    )
    .toBe(true);
  if (shots)
    await page.screenshot({
      path: shots + "/" + name + ".png",
      fullPage: true,
    });
}
async function login(p: Page, name: string, errors: string[]) {
  p.on("pageerror", (e) => errors.push(e.name));
  p.on("response", (r) => {
    if (r.status() >= 500) errors.push("HTTP " + r.status());
  });
  p.on("console", (m) => {
    if (m.type() === "error" && !m.text().includes("404 (Not Found)"))
      errors.push(m.text());
  });
  await p.route("**/*", (route) => {
    const url = new URL(route.request().url());
    if (url.origin === "http://localhost:3000") return route.continue();
    errors.push("Ngoài ứng dụng");
    return route.abort();
  });
  await p.goto("/dang-nhap");
  await p.getByLabel("Tên đăng nhập").fill(name);
  await p
    .getByLabel("Mật khẩu", { exact: true })
    .fill(process.env.DEMO_PASSWORD!);
  expect(await submitLogin(p)).toBe(200);
  await verifyCeoLanding(p, name);
  await expect(
    p.getByRole("heading", {
      name:
        name === "ceo.demo"
          ? "Tổng quan năm"
          : name === "nhanvien.demo"
            ? "Mở chuỗi"
            : "Tổng quan",
      exact: true,
    }),
  ).toBeVisible();
}
const button = (p: Page, name: string) =>
  p.getByRole("button", { name, exact: true });
const main = (p: Page) => p.locator("main");
if (process.env.M7_DISPOSABLE === "1") {
  if (
    process.env.APP_MODE !== "demo" ||
    !/@127\.0\.0\.1(:\d+)?\/thientien_(test|e2e|m4)$/.test(
      process.env.DATABASE_URL ?? "",
    )
  )
    throw Error("Cần database thử nghiệm M7.");
  test("M7 · giao đích danh, đọc lại và đối chiếu danh sách", async ({
    page: admin,
    browser,
  }) => {
    const errors: string[] = [];
    await admin.setViewportSize({ width: 1366, height: 850 });
    await login(admin, "admin.demo", errors);
    const base = "/api/documents";
    const versions: Schema["Managed"][] = await (
      await admin.request.get(base + "/manage")
    ).json();
    const source = versions.find(
      (v) => v.title === "Chụp ảnh hàng hóa" && v.version_no === 1,
    )!;
    const url = (v: Schema["Managed"]) =>
      base + "/" + v.document_id + "/" + v.version_id + "/file";
    const input = await (
      await admin.request.get(url(source) + "?manage=true")
    ).body();
    expect(input.subarray(0, 5).toString()).toEqual("%PDF-");
    const title = "Quy trình thử " + randomUUID().slice(0, 8);
    await admin.getByRole("link", { name: "Quản lý tài liệu" }).click();
    await button(admin, "+ Tạo tài liệu").click();
    await admin.getByLabel("Tên tài liệu", { exact: true }).fill(title);
    await admin
      .locator('select[name="category"]')
      .selectOption({ label: "Bộ quy chuẩn" });
    await button(admin, "+ Thêm điều kiện").click();
    const staff = admin.getByLabel("Đích danh 1");
    await staff.selectOption({
      label: await staff
        .locator("option")
        .filter({ hasText: "Nhân viên (" })
        .innerText(),
    });
    await shot(admin, "editor");
    await admin.setViewportSize({ width: 390, height: 844 });
    await shot(admin, "editor-mobile");
    await admin.setViewportSize({ width: 1366, height: 850 });
    async function publish(n: number) {
      await admin.locator('input[type="file"]').setInputFiles({
        name: "Hướng dẫn nội bộ " + n + ".pdf",
        mimeType: "application/pdf",
        buffer: input,
      });
      // Saving metadata and attaching the file are two separate transactions.
      const [created, uploaded] = await Promise.all([
        admin.waitForResponse(
          (r) =>
            r.request().method() === "POST" &&
            new URL(r.url()).pathname === base + "/manage/draft",
        ),
        admin.waitForResponse(
          (r) =>
            r.request().method() === "PUT" &&
            /^\/api\/documents\/manage\/\d+\/\d+\/file$/.test(
              new URL(r.url()).pathname,
            ),
        ),
        button(admin, "Lưu bản nháp").click(),
      ]);
      expect(created.status()).toBe(200);
      expect(uploaded.status()).toBe(200);
      const metadata: Schema["Managed"] = await created.json();
      expect(metadata.title).toBe(title);
      expect(await uploaded.json()).toMatchObject({
        document_id: metadata.document_id,
        version_id: metadata.version_id,
        version_no: n,
        sha256: createHash("sha256").update(input).digest("hex"),
      });
      await expect(main(admin)).toContainText("Đã lưu bản nháp và tệp.");
      await shot(admin, "manage-" + n);
      await button(admin, "Xem trước phát hành").click();
      await button(admin, "Kiểm tra người nhận").click();
      await expect(
        admin.getByRole("heading", { name: "1 người nhận" }),
      ).toBeVisible();
      if (n === 2)
        await expect(main(admin)).toContainText(
          "1 người đã xác nhận bản trước cần đọc lại",
        );
      await shot(admin, "audience-" + n);
      await button(admin, "Xác nhận phát hành").click();
      await expect(main(admin)).toContainText("Đã phát hành bản " + n);
    }
    await publish(1);
    const v: Schema["Managed"] = (
      await (await admin.request.get(base + "/manage")).json()
    ).find((x: Schema["Managed"]) => x.title === title);
    const reader = await browser.newPage({
      viewport: { width: 390, height: 844 },
    });
    await login(reader, "nhanvien.demo", errors);
    await expect(main(reader)).toContainText("Tiếp nhận hàng cũ");
    await shot(reader, "todo-mobile");
    for (const width of [1920, 1440, 1366, 1024, 820, 768, 360]) {
      await reader.setViewportSize({ width, height: 900 });
      await shot(reader, "library-" + width);
    }
    await reader.getByLabel("Tìm tài liệu").fill("tray xuoc " + title);
    await button(reader, "Tìm kiếm").click();
    const results = reader.locator("#thu-vien");
    await expect(results.getByRole("link")).toHaveCount(1);
    await shot(reader, "body-search");
    await results.getByText(title).click();
    await expect(reader).toHaveURL(
      new RegExp("/mo-chuoi/" + v.document_id + "$"),
    );
    const confirm = button(reader, "Tôi đã đọc và hiểu");
    await expect(confirm).toBeDisabled();
    const file = reader.waitForEvent("download");
    await button(reader, "Tải tệp").click();
    const downloaded = await file;
    expect(downloaded.suggestedFilename()).toBe("Hướng dẫn nội bộ 1.pdf");
    expect(input.equals(await readFile(await downloaded.path()))).toBe(true);
    await confirm.click();
    await expect(main(reader)).toContainText("Đã xác nhận lúc");
    await shot(reader, "confirmed");
    const denied = await browser.newPage({
      viewport: { width: 820, height: 1080 },
    });
    await login(denied, "ceo.demo", errors);
    const html = await denied.goto("/mo-chuoi/" + v.document_id);
    expect(await html!.text()).not.toContain(title);
    await expect(main(denied).getByRole("alert")).toContainText(
      "Không tìm thấy tài liệu",
    );
    expect((await denied.request.get(url(v))).status()).toBe(404);
    await expect(main(denied)).not.toContainText(title);
    await shot(denied, "denied");
    await denied.close();
    await button(admin, "Thêm phiên bản").click();
    await admin.getByLabel("Nội dung thay đổi").fill("Kiểm tra lại quy trình");
    await publish(2);
    await reader.reload();
    await expect(main(reader)).toContainText("Bản mới cần đọc lại");
    await expect(confirm).toBeDisabled();
    await shot(reader, "reread");
    await button(admin, "Theo dõi xác nhận").click();
    await button(admin, "1 Chưa xác nhận").click();
    await expect(
      admin.getByRole("heading", { name: "Chưa xác nhận · 1" }),
    ).toBeVisible();
    await expect(admin.locator("#workspace .doc-item")).toHaveCount(1);
    await expect(admin.locator("#workspace .doc-item")).toContainText(
      "Nhân viên",
    );
    await admin
      .getByRole("combobox", { name: "Chi nhánh", exact: true })
      .selectOption("HN");
    await expect(
      admin.getByRole("heading", { name: "Chưa xác nhận · 0" }),
    ).toBeVisible();
    await admin
      .getByRole("combobox", { name: "Chi nhánh", exact: true })
      .selectOption("DN");
    await expect(
      admin.getByRole("heading", { name: "Chưa xác nhận · 1" }),
    ).toBeVisible();
    await shot(admin, "report");
    await admin.setViewportSize({ width: 390, height: 844 });
    await shot(admin, "report-mobile");
    await button(admin, "← Quay lại hồ sơ").click();
    await admin
      .locator("#workspace .doc-item")
      .filter({ hasText: "Bản 1" })
      .click();
    await button(admin, "Theo dõi xác nhận").click();
    await expect(button(admin, "1 Đã xác nhận")).toBeVisible();
    await reader.close();
    expect(errors).toEqual([]);
  });
}

if (process.env.M7_DISPOSABLE === "1") {
  test("M7 · điều hướng bàn phím, lọc, phản hồi chậm và đổi tài khoản", async ({
    page,
    context,
  }) => {
    const errors: string[] = [];
    await login(page, "nhanvien.demo", errors);
    const library = page.locator("#thu-vien");
    await expect(library.getByRole("link")).toHaveCount(10);
    await button(page, "Sau").click();
    await expect(library).toContainText("Trang 2");
    await page.getByLabel("Yêu cầu đọc").selectOption("optional");
    const rows = library.getByRole("link");
    await expect(rows).toHaveCount(4);
    await expect(rows.filter({ hasText: "Tham khảo" })).toHaveCount(4);
    await expect(rows.filter({ hasText: "Quá hạn" })).toHaveCount(0);
    await expect(rows).toContainText([
      "Hàng chờ phân loại",
      "Xác nhận đọc tài liệu",
      "Đóng gói đồ dễ vỡ",
      "Gắn nhãn sản phẩm",
    ]);
    await button(page, "Xóa lọc").click();
    await page.getByLabel("Tìm tài liệu").fill("khongcocumtu" + randomUUID());
    await page.getByLabel("Tìm tài liệu").press("Enter");
    await expect(library).toContainText("Không có tài liệu phù hợp");
    await shot(page, "empty");
    await button(page, "Xóa lọc").click();
    await button(page, "Bộ quy chuẩn").click();
    await expect(library.getByRole("link").first()).toBeVisible();
    await expect(library).toContainText("Chụp ảnh hàng hóa");
    await expect(library).not.toContainText("Bàn giao ca");
    const docs = await (
      await page.request.get("/api/documents?size=50")
    ).json();
    const personal: Schema["Edition"] = docs.items.find(
      (d: Schema["Edition"]) => d.title === "Trưng bày bàn ghế",
    );
    const url = "/mo-chuoi/" + personal.document_id;
    const apiUrl = "**/api/documents/" + personal.document_id;
    const original = await page.request.get(
      "/api/documents/" + personal.document_id,
    );
    expect(original.status()).toBe(200);
    const other = await context.newPage();
    await other.goto("/mo-chuoi");
    await expect(main(other)).toContainText("Cần tôi đọc");
    let resume!: () => void, started!: () => void;
    const delayed = new Promise<void>((resolve) => {
      resume = resolve;
    });
    const received = new Promise<void>((resolve) => {
      started = resolve;
    });
    await page.route(
      apiUrl,
      async (r) => {
        const res = await r.fetch();
        expect((await res.json()).title).toBe(personal.title);
        started();
        await delayed;
        await r.fulfill({ response: res }).catch(() => {});
      },
      { times: 1 },
    );
    await page.goto(url);
    await received;
    await expect(main(page)).toContainText("Đang tải tài liệu");
    await shot(page, "loading");
    await button(other, "Đăng xuất").click();
    await expect(page).toHaveURL(/dang-nhap$/);
    await expect(other).toHaveURL(/dang-nhap$/);
    await login(other, "qlcn.danang.demo", errors);
    resume();
    await page.goto(url);
    await expect(main(page).getByRole("alert")).toContainText(
      "Không tìm thấy tài liệu",
    );
    await expect(main(page)).not.toContainText(personal.title);
    await expect(main(page)).not.toContainText(personal.filename);
    const denied = await page.request.get(
      "/api/documents/" +
        personal.document_id +
        "/" +
        personal.version_id +
        "/file",
    );
    expect(denied.status()).toBe(404);
    expect(await denied.text()).not.toContain(personal.filename);
    await page.goto("/mo-chuoi");
    await page.getByLabel("Tìm tài liệu").fill("trung bay ban ghe");
    await button(page, "Tìm kiếm").click();
    await expect(library).toContainText("Không có tài liệu phù hợp");
    await page.getByLabel("Tìm tài liệu").fill("tiep nhan hang cu");
    await button(page, "Tìm kiếm").click();
    await expect(library.getByRole("link")).toHaveCount(1);
    await library.getByRole("link").click();
    await expect(main(page)).toContainText("Tiếp nhận hàng cũ");
    await expect(page.getByRole("link", { name: "Mở tệp" })).toBeVisible();
    const inline = await page.request.get(
      (await page.getByRole("link", { name: "Mở tệp" }).getAttribute("href"))!,
    );
    expect(inline.headers()["content-disposition"]).toContain("inline");
    expect((await inline.body()).subarray(0, 5).toString()).toBe("%PDF-");
    expect(errors).toEqual([]);
  });
}

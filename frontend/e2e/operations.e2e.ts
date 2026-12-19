import { expect, test } from "@playwright/test";
import { submitLogin } from "./login";

if (process.env.M4_DISPOSABLE === "1") {
  test("M8 · trạng thái và kiểm đếm xem trước trên điện thoại", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await page.goto("/dang-nhap");
    await page.getByLabel("Tên đăng nhập").fill("admin.demo");
    await page
      .getByLabel("Mật khẩu", { exact: true })
      .fill(process.env.DEMO_PASSWORD!);
    expect(await submitLogin(page)).toBe(200);
    await page.waitForURL("**/tong-quan");
    await page.goto("/cai-dat/trang-thai");
    await expect(
      page.getByText("Đã nhận dữ liệu mẫu", { exact: true }),
    ).toHaveCount(5);
    await expect(page.getByText("Chưa có tín hiệu mới")).toBeVisible();
    await expect(page.getByText("Mô phỏng ngày tiếp theo")).toHaveCount(0);
    await page.goto("/kiem-dem");
    await page.locator('select[name="branch"]').selectOption("DN");
    const result = page.waitForResponse((r) =>
      r.url().includes("/api/operations/count?"),
    );
    await page.getByRole("button", { name: "Tạo phiếu thử" }).click();
    const { rows } = await (await result).json();
    expect(rows.length).toBeGreaterThan(0);
    const i = rows.findIndex(
      (r: { quantity: string; cost?: string }) =>
        BigInt(r.quantity) > 0 && Number(r.cost) > 0,
    );
    expect(i).toBeGreaterThanOrEqual(0);
    const field = page.getByPlaceholder("Chưa đếm").nth(i);
    const row = field.locator("../..");
    const qty = BigInt(rows[i].quantity);
    await field.fill(String(qty - BigInt(1)));
    await expect(row).toContainText("Thiếu -1 đơn vị");
    await expect(row).toContainText(
      "-" + BigInt(rows[i].cost).toLocaleString("vi-VN") + " đ",
    );
    await field.fill(String(qty));
    await expect(row).toContainText("Khớp");
    await field.fill(String(qty + BigInt(1)));
    await expect(row).toContainText("Thừa +1 đơn vị");
    await page.getByRole("button", { name: "Sau", exact: true }).click();
    await expect(page.getByText(/Trang 2 \//)).toBeVisible();
    await page.getByRole("button", { name: "Trước", exact: true }).click();
    await expect(field).toHaveValue(String(qty + BigInt(1)));
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  });
}

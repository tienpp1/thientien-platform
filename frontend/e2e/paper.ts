import { expect, type Page } from "@playwright/test";

export async function paper(page: Page, path: string) {
  await page.evaluate(() => {
    delete document.body.dataset.printed;
    window.print = () => {
      document.body.dataset.printed = String(
        document.querySelectorAll(".printing table").length,
      );
    };
  });
  // Nút In xác thực lại quyền và tải đúng bản đã phát hành trước khi dựng bảng.
  const run = await page.locator("[data-run]").getAttribute("data-run");
  const printing = page.waitForResponse((response) => {
    const url = new URL(response.url());
    return (
      url.pathname === "/api/reports/ceo/print" &&
      url.searchParams.get("run_id") === run
    );
  });
  await page.getByRole("button", { name: "In", exact: true }).click();
  const response = await printing;
  expect(response.ok()).toBeTruthy();
  expect(await response.finished()).toBeNull();
  await expect(page.locator("body")).toHaveAttribute("data-printed", /^[1-9]/);
  await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
}

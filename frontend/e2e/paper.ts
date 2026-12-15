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
  await page.getByRole("button", { name: "In", exact: true }).click();
  await expect(page.locator("body")).toHaveAttribute("data-printed", /^[1-9]/);
  await page.pdf({ path, preferCSSPageSize: true, printBackground: true });
  await page.evaluate(() => window.dispatchEvent(new Event("afterprint")));
}

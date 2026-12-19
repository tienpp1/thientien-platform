import { verifyCeoLanding } from "./login";
import { paper } from "./paper";
import { test, expect } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import type { Schema } from "../src/lib/api";
import { valueText } from "../src/lib/report";

if (process.env.M41_GROUP === "1") {
  for (const [account, file] of [
    ["ceo.demo", "group-ready"],
    ["qlcn.danang.demo", "group-dn"],
  ]) {
    test(
      "Bản hợp lệ có đủ bốn nhóm sau BLOCK · " + account,
      async ({ page }) => {
        test.setTimeout(90000);
        const path = "../data/m8/final/regression/exports/";
        mkdirSync(path, { recursive: true });
        mkdirSync(path + "../screens", { recursive: true });
        const errors: string[] = [];
        page.on("pageerror", (e) => errors.push(e.name));
        page.on("console", (m) => {
          if (m.type() === "error") errors.push(m.text());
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
        await page.setViewportSize({ width: 1440, height: 900 });
        await page.goto("/dang-nhap");
        await page.getByLabel("Tên đăng nhập").fill(account);
        await page
          .getByLabel("Mật khẩu", { exact: true })
          .fill(process.env.DEMO_PASSWORD!);
        await page.getByRole("button", { name: "Đăng nhập" }).click();
        await verifyCeoLanding(page, account);
        await page.waitForURL("**/tong-quan");
        const load = page.waitForResponse((r) =>
          r.url().endsWith("/api/reports/ceo"),
        );
        await page
          .getByRole("link", { name: "Báo cáo CEO", exact: true })
          .click();
        const report: Schema["Report"] = await (await load).json();
        await expect(page.locator(".blocked")).toContainText(
          "Báo cáo mới chưa thể phát hành",
        );
        await page.getByText("Xem nguyên nhân").click();
        await expect(page.locator(".blocked")).toContainText(
          /BLOCK.*C015.*C022/,
        );
        await expect(page.locator(".track b, .legend .target")).toHaveCount(0);
        await expect(page.locator(".delta").first()).toContainText(
          "Chưa có kế hoạch",
        );
        if (file === "group-ready") {
          await page.screenshot({ path: path + "../screens/blocked.png" });
          await page.setViewportSize({ width: 390, height: 844 });
          await page.screenshot({ path: path + "../screens/blocked-390.png" });
          await page.setViewportSize({ width: 1440, height: 900 });
        }
        await page.getByText("Xem nguyên nhân").click();
        const table = report.tables.find((t) => t.key === "group")!;
        expect(table.rows.length).toBeGreaterThan(0);
        expect(report.issues.map((i) => i.code)).not.toContain("W001");
        await page.locator('a[href="#group"]').click();
        const rows = page.locator("#group tbody tr");
        await expect(rows).toHaveCount(table.rows.length);
        const ui = await rows.evaluateAll((rows) =>
          rows.map((r) => [
            r.children[0].textContent,
            r.children[1].textContent,
          ]),
        );
        expect(ui).toEqual(
          table.rows.map((r) => [r.label, valueText(r.values[0], "day")]),
        );
        writeFileSync(path + file + "-ui.json", JSON.stringify(ui));
        writeFileSync(path + file + ".json", JSON.stringify(report));
        await page.screenshot({ path: path + "../screens/" + file + ".png" });
        for (const [name, kind] of [
          ["Xuất PDF", "pdf"],
          ["Xuất Excel", "xlsx"],
        ]) {
          const wait = page.waitForEvent("download");
          await page.getByRole("button", { name }).click();
          await (await wait).saveAs(path + file + "." + kind);
        }
        await paper(page, path + file + "-print.pdf");
        expect(errors).toEqual([]);
      },
    );
  }
}

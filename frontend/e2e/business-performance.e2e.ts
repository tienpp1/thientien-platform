import { test, expect, type Page } from "@playwright/test";
import { mkdirSync, writeFileSync } from "node:fs";
import { performance } from "node:perf_hooks";
const path = process.env.M6_FINAL
  ? "../data/m6/benchmarks/final/products/"
  : "../data/m6/regression-m5/benchmarks/";
function summary(input: number[]) {
  const ordered = [...input].sort((a, b) => a - b);
  const rank = (p: number) => ordered[Math.ceil((input.length * p) / 100) - 1];
  return {
    n: input.length,
    p50: rank(50),
    p90: rank(90),
    p95: rank(95),
    max: rank(100),
  };
}
const open = (page: Page, name: string) =>
  page.getByRole("link", { name, exact: true }).click();
if (process.env.MEASURE_BUSINESS === "1") {
  test("Đo thao tác đọc, ghi và số yêu cầu M5", async ({ page }) => {
    test.setTimeout(1200000);
    page.setDefaultTimeout(15000);
    const password = process.env.DEMO_PASSWORD;
    const readOnly = process.env.MEASURE_BUSINESS_READ === "1";
    if (
      !password ||
      (readOnly
        ? process.env.M4_DISPOSABLE !== "1" ||
          !process.env.DATABASE_URL?.endsWith("/thientien_m4")
        : process.env.M5_DISPOSABLE !== "1" ||
          !process.env.DATABASE_URL?.endsWith("/thientien_m5")) ||
      process.env.APP_MODE !== "demo"
    )
      throw Error("Chỉ đo trên DB thử nghiệm");
    mkdirSync(path, { recursive: true });
    const extended = process.env.MEASURE_FILTERS === "1";
    const errors: string[] = [];
    const cancelled: string[] = [];
    const requests: string[] = [];
    page.on("pageerror", (e) => errors.push(e.name));
    page.on("request", (r) => {
      if (r.url().includes("/api/")) requests.push(new URL(r.url()).pathname);
    });
    page.on("requestfailed", (r) => {
      if (r.url().includes("/api/")) {
        errors.push(new URL(r.url()).pathname);
        if (r.failure()?.errorText.includes("ABORTED"))
          cancelled.push(new URL(r.url()).pathname);
      }
    });
    page.on("response", (r) => {
      if (r.status() >= 400)
        errors.push(new URL(r.url()).pathname + " " + r.status());
    });
    await page.route("**/*", (route) =>
      new URL(route.request().url()).origin === "http://localhost:3000"
        ? route.continue()
        : route.abort(),
    );
    await page.goto("/dang-nhap");
    await page.getByLabel("Tên đăng nhập").fill("admin.demo");
    await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Đăng nhập" }).click();
    await page.getByRole("heading", { name: "Tổng quan" }).waitFor();
    const samples: Record<string, number[]> = {},
      calls: Record<string, string[][]> = {};
    const memory: number[] = [];
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Performance.enable");
    async function time(key: string, fn: () => Promise<void>) {
      console.log("Start", key);
      const first = requests.length;
      const start = performance.now();
      await fn();
      await page.evaluate(
        () =>
          new Promise<void>((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
          ),
      );
      (samples[key] ??= []).push(Math.round(performance.now() - start));
      (calls[key] ??= []).push(requests.slice(first));
    }
    const button = (name: string) =>
      page.getByRole("button", { name, exact: true });
    async function applyFilter(key: string, value: string) {
      // URL đổi trước khi React thay bảng. Chờ đúng phản hồi và dòng đầu của lần lọc này.
      const response = page.waitForResponse((r) => {
        const url = new URL(r.url());
        return (
          url.pathname === "/api/products" &&
          url.searchParams.get(key) === value
        );
      });
      await button("Áp dụng").click();
      const result = await response;
      expect(result.ok()).toBe(true);
      const { rows, count } = await result.json();
      await expect(page.locator("tbody button").first()).toHaveText(
        rows[0].code,
      );
      await expect(page.locator("section.panel h2")).toContainText(
        count.toLocaleString("vi-VN") + " mã",
      );
      expect(new URL(page.url()).searchParams.get(key)).toBe(value);
    }
    const report = () => {
      const metrics = Object.fromEntries(
        Object.entries(samples).map(([k, v]) => [
          k,
          { ...summary(v), requests: calls[k].flat().length },
        ]),
      );
      writeFileSync(
        path +
          (extended
            ? "filters.json"
            : readOnly
              ? "final-read.json"
              : "business.json"),
        JSON.stringify(
          { metrics, memory, samples, calls, errors, cancelled },
          null,
          2,
        ),
      );
    };
    if (extended) {
      await open(page, "Hàng hóa");
      const table = page.locator("tbody button");
      await table.first().waitFor();
      const cases: [string, Record<string, string>][] = [
        ["HN", { branch: "HN" }],
        ["DN", { branch: "DN" }],
        ["QN", { branch: "QN" }],
        ["HCM", { branch: "HCM" }],
        ["company", {}],
        ["page", { page: "2" }],
        ["buyer", { buyer: "Hoàng" }],
        ["kiot", { kiot: "DN_CU" }],
        ["group", { group: "G1" }],
        ["accent", { q: "ghế" }],
        ["plain", { q: "ghe" }],
        ["none", { q: "khongtimthaydulieu" }],
        ["combined", { q: "ghế", branch: "DN", stocked: "true" }],
        ["out", { stocked: "false" }],
        ["negative", { negative: "true" }],
        ["warning", { warning: "NO_IMAGE" }],
      ];
      for (let round = 0; round < 30; round++) {
        let accentCount = 0;
        for (const [label, values] of cases) {
          await time(label, async () => {
            const ready = page.waitForResponse((r) => {
              const u = new URL(r.url());
              return (
                u.pathname === "/api/products" &&
                Object.entries(values).every(
                  ([k, v]) => u.searchParams.get(k) === v,
                )
              );
            });
            if (label === "page") await button("Sau").click();
            else if (label === "company") await button("Xóa bộ lọc").click();
            else
              await page.evaluate(
                (v) =>
                  window.history.pushState(
                    null,
                    "",
                    "?" + new URLSearchParams(v),
                  ),
                values,
              );
            const received = await ready;
            expect(received.ok()).toBe(true);
            const { rows, count } = await received.json();
            if (rows.length)
              await expect(table).toHaveText(
                rows.map((r: { code: string }) => r.code),
              );
            else await expect(page.locator(".empty")).toBeVisible();
            await expect(page.locator("section.panel h2")).toContainText(
              count.toLocaleString("vi-VN") + " mã",
            );
            if (label === "company") expect(count).toBe(25001);
            if (label === "accent") accentCount = count;
            if (label === "plain") expect(count).toBe(accentCount);
            if (label === "none") expect(count).toBe(0);
            if (label === "negative")
              expect(
                rows.every(
                  (r: { quantity: string }) => BigInt(r.quantity) < 0n,
                ),
              ).toBe(true);
          });
          expect(
            calls[label].at(-1)?.filter((k) => k === "/api/products"),
          ).toHaveLength(1);
        }
        report();
        console.log(round + 1, "filters", errors.length);
      }
      expect(errors).toEqual([]);
      return;
    }
    for (let i = 0; i < 30; i++) {
      await time("plans", async () => {
        await open(page, "Kế hoạch tháng");
        await page.getByLabel("Bán hàng cũ", { exact: true }).waitFor();
      });
      await time("history", async () => {
        await button("Lịch sử").click();
        await page
          .locator("dialog .line,dialog .dialog-body p:not(.notice)")
          .first()
          .waitFor();
      });
      await page.keyboard.press("Escape");
      await time("pending", async () => {
        await open(page, "Phân loại");
        await button("Xem và phân loại").first().waitFor();
      });
      await time("decision", async () => {
        await button("Xem và phân loại").first().click();
        await page.getByRole("dialog").waitFor();
      });
      await page.keyboard.press("Escape");
      await time("products", async () => {
        await open(page, "Hàng hóa");
        await page.locator("tbody tr").first().waitFor();
      });
      await time("filter", async () => {
        await page
          .getByRole("combobox", { name: "Chi nhánh", exact: true })
          .selectOption(i % 2 ? "DN" : "HN");
        await applyFilter("branch", i % 2 ? "DN" : "HN");
      });
      await time("search", async () => {
        await page.getByLabel("Mã hoặc tên hàng").fill(i % 2 ? "ghe" : "ban");
        await applyFilter("q", i % 2 ? "ghe" : "ban");
      });
      await time("stocked", async () => {
        await page.getByText("Bộ lọc chi tiết", { exact: true }).click();
        await page.getByLabel("Trạng thái tồn").selectOption("true");
        await applyFilter("stocked", "true");
      });
      await time("detail", async () => {
        await page.locator("tbody button").first().click();
        await page.getByText(/Quy tắc đã áp dụng/).waitFor();
      });
      await page.keyboard.press("Escape");
      await time("quality", async () => {
        await open(page, "Chất lượng dữ liệu");
        await page.locator(".criteria button").first().waitFor();
      });
      await time("settings", async () => {
        await open(page, "Cài đặt nghiệp vụ");
        await page.getByText("Đối tác nội bộ", { exact: true }).waitFor();
      });
      await time("dashboard", async () => {
        await open(page, "Báo cáo CEO");
        await page.locator("[data-run] #year").waitFor();
      });
      const stats = await cdp.send("Performance.getMetrics");
      memory.push(
        stats.metrics.find((m) => m.name === "JSHeapUsedSize")!.value,
      );
      report();
      console.log(
        i + 1,
        samples.filter.at(-1),
        samples.dashboard.at(-1),
        errors.length,
      );
    }
    for (const key of ["products", "search", "filter", "stocked"]) {
      expect(summary(samples[key]).p90, key).toBeLessThanOrEqual(2000);
    }
    expect(errors).toEqual([]);
    if (readOnly) return;
    await open(page, "Kế hoạch tháng");
    await page.getByLabel("Tháng kế hoạch").fill("02/2027");
    await expect(page.getByLabel("Tháng kế hoạch")).toHaveValue("02/2027");
    for (let i = 1; i <= 10; i++) {
      const allocation = i % 2 === 0;
      const field = allocation
        ? page.locator(".plan-people input").first()
        : page.getByLabel("Bán hàng cũ", { exact: true });
      await field.fill(String(10000000 + i));
      await field.press("Tab");
      await button("Lưu kế hoạch").click();
      await time(allocation ? "allocation" : "write", async () => {
        await button("Xác nhận lưu").click();
        await page.getByText(/Đã lưu kế hoạch #/).waitFor();
      });
      await expect(field).toHaveValue((10000000 + i).toLocaleString("vi-VN"));
      report();
    }
    expect(errors).toEqual([]);
    expect(summary(samples.filter).p90).toBeLessThanOrEqual(2000);
  });
}

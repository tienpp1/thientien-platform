import { verifyCeoLanding } from "./login";
import { test, expect } from "@playwright/test";
import { writeFileSync, mkdirSync } from "node:fs";
import { performance } from "node:perf_hooks";

function summary(input: number[]) {
  const samples = [...input].sort((a, b) => a - b);
  const rank = (p: number) =>
    Math.round(samples[Math.ceil(samples.length * p) - 1]);
  return {
    n: samples.length,
    first: Math.round(input[0]),
    mean: Math.round(samples.reduce((a, b) => a + b, 0) / samples.length),
    p50: rank(0.5),
    p90: rank(0.9),
    p95: rank(0.95),
    max: rank(1),
  };
}
if (process.env.MEASURE_REPORT === "1") {
  test("Đo báo cáo trên bản production", async ({ page }) => {
    test.setTimeout(1200000);
    const path = process.env.M6_FINAL
      ? "../data/m6/benchmarks/final/reports/"
      : "../data/m8/final/regression-m5/regression/benchmarks/";
    mkdirSync(path, { recursive: true });
    const password = process.env.DEMO_PASSWORD;
    if (!password) throw Error("Cần cấu hình demo");
    await page.route("**/*", (r) =>
      new URL(r.request().url()).origin === "http://localhost:3000"
        ? r.continue()
        : r.abort(),
    );
    await page.setViewportSize({ width: 1440, height: 900 });
    await page.goto("/dang-nhap");
    await page.getByLabel("Tên đăng nhập").fill("ceo.demo");
    await page.getByLabel("Mật khẩu", { exact: true }).fill(password);
    await page.getByRole("button", { name: "Đăng nhập" }).click();
    await verifyCeoLanding(page, "ceo.demo");
    await page.waitForURL("**/tong-quan");
    // Đợi phiên và thông báo tải xong trước lần điều hướng đầu tiên.
    await expect(page.getByText(/Đã phát hành ngày dữ liệu/)).toBeVisible();
    let requests = 0;
    const errors: string[] = [];
    page.on("pageerror", (e) => errors.push(e.name));
    page.on("request", (r) => {
      if (r.url().includes("/api/reports/ceo")) requests++;
    });
    page.on("requestfailed", (r) => {
      if (r.url().includes("/api/")) errors.push(new URL(r.url()).pathname);
    });
    page.on("response", (r) => {
      if (r.status() >= 400) errors.push(String(r.status()));
    });
    const cdp = await page.context().newCDPSession(page);
    await cdp.send("Performance.enable");
    const memory = [];
    const samples: Record<
      string,
      { api: number[]; screen: number[]; before: number[]; after: number[] }
    > = {};
    async function measure(name: string, act: () => Promise<unknown>) {
      const previous = requests;
      const request = page.waitForResponse(
        (r) => r.url().includes("/api/reports/ceo") && r.status() === 200,
      );
      const start = performance.now();
      const epoch = Date.now();
      await act();
      const resp = await request;
      await resp.finished();
      await page.locator("[data-run] #year").waitFor({ state: "attached" });
      await page.evaluate(
        () =>
          new Promise<void>((resolve) =>
            requestAnimationFrame(() => requestAnimationFrame(() => resolve())),
          ),
      );
      const elapsed = performance.now() - start;
      const timing = resp.request().timing();
      expect(timing.responseEnd).toBeGreaterThan(0);
      const result = (samples[name] ??= {
        api: [],
        screen: [],
        before: [],
        after: [],
      });
      // Trình duyệt và Node chạy cùng máy. Giữ cả thời gian điều hướng và đợi vẽ.
      result.before.push(timing.startTime - epoch);
      result.after.push(
        elapsed - (timing.startTime - epoch) - timing.responseEnd,
      );
      result.api.push(timing.responseEnd);
      result.screen.push(elapsed);
      expect(requests - previous).toBe(1);
    }
    for (let i = 0; i < 30; i++) {
      await measure("open", () =>
        page.goto("/quan-tri/bao-cao-ceo", { waitUntil: "commit" }),
      );
      for (const branch of ["DN", "HN", "QN", "HCM", ""]) {
        await measure(branch || "company", () =>
          page
            .getByRole("combobox", { name: "Chi nhánh" })
            .selectOption(branch),
        );
      }
      await measure("date", () =>
        page
          .getByRole("combobox", { name: "Ngày dữ liệu" })
          .selectOption("2026-11-30"),
      );
      const { metrics } = await cdp.send("Performance.getMetrics");
      memory.push({
        round: i + 1,
        dom: await page.locator("*").count(),
        ...Object.fromEntries(
          metrics
            .filter((m) =>
              ["JSHeapUsedSize", "Nodes", "JSEventListeners"].includes(m.name),
            )
            .map((m) => [m.name, m.value]),
        ),
      });
      writeFileSync(path + "raw.json", JSON.stringify(samples));
    }
    const ref = await page.request.get("/api/reports/ceo");
    expect(ref.ok()).toBeTruthy();
    const { run_id, data_date } = await ref.json();
    const exports: Record<string, number[]> = { pdf: [], xlsx: [] };
    for (let i = 0; i < 10; i++) {
      for (const kind of Object.keys(exports)) {
        const start = performance.now();
        const download = await page.request.get(
          `/api/reports/ceo/${kind}?day=${data_date}&run_id=${run_id}`,
        );
        expect(download.ok()).toBeTruthy();
        await download.body();
        exports[kind].push(performance.now() - start);
        await download.dispose();
      }
    }
    writeFileSync(
      path + "exports.json",
      JSON.stringify(
        {
          pdf: summary(exports.pdf),
          xlsx: summary(exports.xlsx),
          samples: exports,
        },
        null,
        2,
      ),
    );
    const stats = Object.fromEntries(
      Object.entries(samples).map(([key, s]) => [
        key,
        {
          api: summary(s.api),
          screen: summary(s.screen),
          before: summary(s.before),
          after: summary(s.after),
        },
      ]),
    );
    writeFileSync(path + "metrics.json", JSON.stringify(stats, null, 2));
    writeFileSync(
      path + "diagnostics.json",
      JSON.stringify({ requests, errors, memory }, null, 2),
    );
    expect(errors).toEqual([]);
    expect(requests).toBe(210);
    for (const kind of Object.values(exports))
      expect(summary(kind).p90).toBeLessThan(3000);
    for (const row of Object.values(stats))
      expect(Math.max(row.api.p90, row.screen.p90)).toBeLessThanOrEqual(3000);
  });
}

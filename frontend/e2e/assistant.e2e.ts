import { verifyCeoLanding } from "./login";
import { test, expect, type Page } from "@playwright/test";
import { submitLogin } from "./login";
import { mkdirSync, appendFileSync, readFileSync } from "node:fs";
import { createHash } from "node:crypto";
import type { Schema } from "../src/lib/api";

const route = "/quan-tri/tro-ly-ai";
const endpoint = "**/api/quan-tri/ai/ask";
const root = "../data/m8/final/assistant";
const input = (p: Page) => p.getByLabel("Câu hỏi", { exact: true });
const screen = async (p: Page, role: string, name: string) => {
  expect(
    await p.evaluate(() => document.documentElement.scrollWidth <= innerWidth),
  ).toBeTruthy();
  await expect(p.getByText(/NaN|undefined|Infinity/)).toHaveCount(0);
  if (
    !process.env.M6_CAPTURE &&
    !(process.env.M6_REVIEW_CAPTURE && name.startsWith("review-"))
  )
    return;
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
    (!(
      process.env.M7_DISPOSABLE === "1" &&
      /@127\.0\.0\.1(:\d+)?\/thientien_e2e$/.test(
        process.env.DATABASE_URL ?? "",
      )
    ) &&
      !process.env.DATABASE_URL?.match(
        /@127\.0\.0\.1(:\d+)?\/thientien_(m4|test)$/,
      ))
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
  expect(await submitLogin(page)).toBe(200);
  const staff = role === "nhanvien";
  await verifyCeoLanding(page, role + ".demo");
  await page.waitForURL(staff ? "**/mo-chuoi" : "**/tong-quan");
  await expect(
    page.getByRole("heading", { name: staff ? "Mở chuỗi" : "Tổng quan" }),
  ).toBeVisible();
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
  if (process.env.M6_HTTP_FIXTURE === "1") {
    const calls = await response.headerValue("x-test-sdk-calls");
    if (
      result.outcome === "deny" ||
      process.env.LLM_ALLOW_EXTERNAL === "false" ||
      process.env.LLM_PROVIDER === "mock"
    ) {
      expect(calls).toBe("0");
    } else if (
      ["answer", "partial"].includes(result.outcome) &&
      result.evidence?.length &&
      process.env.LLM_PROVIDER === "openai"
    ) {
      expect(result.provider).toBe("openai");
      expect(calls).toBe("2");
    }
  }
  const card = p.locator('[id="' + result.trace_id + '"]');
  await expect(card.getByRole("heading", { level: 2 })).toHaveText(
    result.message,
  );
  await expect(input(p)).toBeEditable();
  return { result, card };
}

if (process.env.M4_DISPOSABLE === "1") {
  test("Chỉ tiêu chính · toàn chuỗi, toàn công ty và đổi chỉ tiêu", async ({
    page,
  }) => {
    await login(page, "ceo");
    for (const [name, scope] of [
      ["chain", "toàn chuỗi"],
      ["company", "toàn công ty"],
    ]) {
      await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
      const { card, result } = await ask(
        page,
        "Đơn chờ " + scope + " ngày 08/12/2026",
      );
      await screen(page, "ceo", "review-pending-" + name);
      const title = await card.getByRole("heading", { level: 2 }).innerText();
      expect.soft(title).toContain("Đơn chưa hoàn thành · 62.268.390 đ");
      await expect(card.locator("dt").first()).toHaveText(
        "Đơn chưa hoàn thành",
      );
      await expect(card.locator("dd").first()).toHaveText("62.268.390 đ");
      expect(result.evidence).toMatchObject([
        {
          tool: "get_sales",
          period: "08/12/2026",
          scope_applied: "Toàn công ty",
          source: "V1 đã phát hành",
        },
      ]);
      await expect(
        card.getByRole("link", { name: /Mở nguồn/ }),
      ).toHaveAttribute(
        "href",
        new RegExp(
          "day=2026-12-08.*run_id=" + result.evidence![0].run_id + "$",
        ),
      );
    }
    for (const [question, headline] of [
      ["Doanh thu không tính đơn chờ", "Hoàn thành · 1.122.105.600 đ"],
      ["Nếu tính cả đơn chờ?", "Dự kiến · 1.184.373.990 đ"],
      ["Chỉ tính đơn chưa hoàn thành", "Đơn chưa hoàn thành · 62.268.390 đ"],
      ["Còn ngày trước?", "Đơn chưa hoàn thành · 44.206.800 đ"],
    ]) {
      const { card } = await ask(page, question);
      expect.soft(await card.locator("h2").innerText()).toContain(headline);
    }
    await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
    const { card } = await ask(
      page,
      "Chi nhánh nào có đơn chờ cao nhất toàn công ty ngày 08/12/2026?",
    );
    await screen(page, "ceo", "review-company-rank");
    await expect(card.locator("h2")).toContainText(
      "Đà Nẵng đứng đầu · Đơn chưa hoàn thành · 30.729.820 đ",
    );
    await expect(card.locator("tbody tr").first()).toContainText("Đà Nẵng");
    await expect(
      card.locator("tbody tr").first().locator("td").nth(1),
    ).toContainText("30.729.820 đ");
  });

  test("Chỉ tiêu chính · từ chối toàn công ty và giữ lần hỏi hợp lệ", async ({
    page,
  }) => {
    await login(page, "qlcn.danang");
    await ask(page, "Đơn chờ tại Đà Nẵng ngày 08/12/2026");
    for (const q of [
      "So với Hà Nội?",
      "Còn toàn công ty?",
      "Chi nhánh nào có đơn chờ cao nhất toàn công ty?",
    ]) {
      const { card, result } = await ask(page, q);
      expect.soft(result).toMatchObject({
        outcome: "deny",
        evidence: [],
        reference: "",
        suggestions: [],
      });
      expect.soft(result.message).not.toMatch(/\d|Hà Nội|chênh/i);
      expect.soft(await card.getByRole("link").count()).toBe(0);
    }
    const { card, result } = await ask(page, "Còn ngày trước?");
    await screen(page, "qlcn.danang", "review-last-authorized");
    expect(result.evidence).toMatchObject([
      { period: "07/12/2026", scope_applied: "Đà Nẵng", tool: "get_sales" },
    ]);
    await expect(card.locator("h2")).toContainText(
      "Đơn chưa hoàn thành · 21.101.670 đ",
    );
  });

  test("Kỳ ngày · lời dẫn, hai ngày riêng và hai mốc lũy kế", async ({
    page,
  }) => {
    await page.setViewportSize({ width: 1200, height: 1100 });
    await login(page, "ceo");
    const day = "08/12/2026",
      previous = "07/12/2026";
    const daily = [day, previous];
    const figures = ["1.122.105.600", "1.100.070.840"];
    for (const [name, question, periods, amounts, headline] of [
      [
        "polite",
        "Cho tôi xem doanh thu ngày 08/12/2026",
        [day],
        [figures[0]],
        figures[0],
      ],
      [
        "ascii",
        "Cho toi xem doanh thu ngay 08/12/2026",
        [day],
        [figures[0]],
        figures[0],
      ],
      [
        "purchase",
        "Tôi muốn xem thu mua ngày 08/12/2026",
        [day],
        ["531.039.050"],
        "531.039.050",
      ],
      [
        "dates",
        "So sánh doanh thu ngày 08/12/2026 với ngày 07/12/2026",
        daily,
        figures,
        "22.034.760",
      ],
      [
        "relative",
        "Doanh thu ngày 08/12/2026 so với ngày trước",
        daily,
        figures,
        "22.034.760",
      ],
      [
        "mtd",
        "So sánh doanh thu lũy kế đến ngày 08/12/2026 với ngày 07/12/2026",
        daily.map((d) => "01/12/2026 - " + d),
        ["8.721.239.090", "7.599.133.490"],
        "1.122.105.600",
      ],
    ] as const) {
      await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
      const { card, result } = await ask(page, question);
      expect(result.evidence?.map((e) => e.period)).toEqual(periods);
      const title = card.getByRole("heading", { level: 2 });
      await expect(title).toContainText(headline + " đ");
      for (const [n, period] of periods.entries()) {
        const source = result.evidence![n];
        expect(source.scope_applied).toBe("Toàn công ty");
        expect(source.source).toBe("V1 đã phát hành");
        await expect(card).toContainText(period);
        await expect(card).toContainText(amounts[n] + " đ");
        await expect(
          card.getByRole("link", { name: /Mở nguồn/ }).nth(n),
        ).toHaveAttribute("href", new RegExp("run_id=" + source.run_id + "$"));
        if (periods.length === 2) await expect(title).toContainText(period);
      }
      await expect(card).toContainText("V1 đã phát hành");
      await screen(page, "ceo", "review-day-" + name);
    }
    for (const [metric, label, value] of [
      ["doanh thu dự kiến", "Dự kiến", "547.067.160"],
      ["đơn chưa hoàn thành", "Đơn chưa hoàn thành", "30.729.820"],
    ]) {
      await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
      const { card } = await ask(
        page,
        "Chi nhánh nào có " + metric + " cao nhất ngày 08/12/2026?",
      );
      await expect(card.getByRole("heading", { level: 2 })).toContainText(
        "Đà Nẵng đứng đầu · " + label + " · " + value + " đ",
      );
      await screen(
        page,
        "ceo",
        metric.startsWith("doanh thu")
          ? "review-rank-forecast"
          : "review-rank-pending",
      );
    }
  });

  for (const role of ["ceo", "qlcn.danang"]) {
    test(
      "Kỳ ngày · giữ phạm vi Đà Nẵng khi lùi một ngày · " + role,
      async ({ page }) => {
        await page.setViewportSize({
          width: role === "ceo" ? 1200 : 390,
          height: role === "ceo" ? 1080 : 844,
        });
        await login(page, role);
        for (const [name, question, day, amount] of [
          [
            "branch",
            "Cho tôi xem doanh thu ngày 09/12/2026" +
              (role === "ceo" ? " ở Đà Nẵng" : ""),
            "09/12/2026",
            "475.037.000",
          ],
          ["follow", "Còn ngày trước?", "08/12/2026", "516.337.340"],
        ]) {
          const { card, result } = await ask(page, question);
          expect(result.evidence).toMatchObject([
            {
              period: day,
              scope_applied: "Đà Nẵng",
              source: "V1 đã phát hành",
            },
          ]);
          await expect(card.getByRole("heading", { level: 2 })).toContainText(
            amount + " đ",
          );
          for (const s of [day, "Đà Nẵng", "V1 đã phát hành"])
            await expect(card).toContainText(s);
          await screen(page, role, "review-day-" + name + "-" + role);
        }
        const comparison = await ask(page, "So với Hà Nội?");
        if (role === "ceo") {
          expect(comparison.result.evidence).toMatchObject(
            ["Đà Nẵng", "Hà Nội"].map((scope_applied) => ({
              period: "08/12/2026",
              scope_applied,
              source: "V1 đã phát hành",
            })),
          );
          for (const value of ["516.337.340", "370.774.600", "145.562.740"])
            await expect(comparison.card).toContainText(value + " đ");
        } else {
          expect(comparison.result).toMatchObject({
            outcome: "deny",
            evidence: [],
            suggestions: [],
            reference: "",
          });
          expect(comparison.result.message).not.toMatch(/\d|Hà Nội|chênh/i);
          await expect(comparison.card.getByRole("link")).toHaveCount(0);
        }
        await screen(page, role, "review-scope-" + role);
        if (role !== "ceo") {
          const next = await ask(page, "Doanh thu ngày 08/12/2026 tại Đà Nẵng");
          expect(next.result.evidence).toMatchObject([
            { period: "08/12/2026", scope_applied: "Đà Nẵng" },
          ]);
          await expect(
            next.card.getByRole("heading", { level: 2 }),
          ).toContainText("516.337.340 đ");
        }
      },
    );
  }

  test("Rà PR10 · loại giao dịch, ngày rút gọn và ngữ cảnh", async ({
    page,
  }) => {
    await login(page, "ceo");
    const base = "Thu mua thuần toàn công ty lũy kế đến 10/12/2026";
    const full = "01/12/2026 - 10/12/2026";
    for (const [name, q, value, period, selection] of [
      ["net", base, "6.376.839.120", full, "exclude"],
      [
        "exclude",
        base + ", không tính nhập nội bộ",
        "6.376.839.120",
        full,
        "exclude",
      ],
      ["only", "Chỉ xem nhập nội bộ đến 10/12/2026", "950.000", full, "only"],
      [
        "transfer",
        "Doanh thu lũy kế đến 10/12/2026, loại trừ điều chuyển nội bộ",
        "10.887.256.770",
        full,
        "exclude",
      ],
      ...["05/12", "05/12/2026", "5"].map((first, j) => [
        "interval-" + j,
        "Doanh thu từ " + first + " đến 10/12/2026",
        "6.512.188.680",
        "05/12/2026 - 10/12/2026",
        "exclude",
      ]),
      [
        "daily",
        "Doanh thu riêng ngày 09/12/2026",
        "1.041.379.240",
        "09/12/2026",
        "exclude",
      ],
      ["previous", "Còn ngày trước?", "1.122.105.600", "08/12/2026", "exclude"],
    ]) {
      if (name !== "previous")
        await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
      const { card, result } = await ask(page, q);
      expect(result.evidence).toHaveLength(1);
      const e = result.evidence![0];
      expect(e.filters?.transactions).toBe(selection);
      expect(e.scope_applied).toBe("Toàn công ty");
      await expect(card).toContainText(period);
      await expect(card.getByRole("heading", { level: 2 })).toContainText(
        value + " đ",
      );
      await expect(card).toContainText("V1 đã phát hành");
      await expect(
        card.getByRole("link", { name: /Mở nguồn/ }),
      ).toHaveAttribute("href", new RegExp("run_id=" + e.run_id + "$"));
      if (name === "only") await expect(card).toContainText("Nhập nội bộ");
      if (name === "exclude")
        await expect(card).toContainText("Đã tách nhập nội bộ");
      if (!name.startsWith("interval-") || name === "interval-0")
        await screen(page, "ceo", "review-" + name);
    }
    await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
    const only = await ask(page, "Riêng nhập nội bộ đến 10/12/2026");
    await expect(only.card).toContainText(full);
    await expect(only.card).toContainText("950.000 đ");
    const normal = await ask(page, "Thu mua lũy kế");
    await expect(normal.card).toContainText(full);
    await expect(normal.card).toContainText("6.376.839.120 đ");
    expect(normal.result.evidence![0].filters?.transactions).toBe("exclude");
    const bad = await ask(page, "Doanh thu ngày 31/11/2026");
    expect(bad.result.outcome).toBe("clarify");
    expect(bad.result.evidence).toHaveLength(0);
  });

  test("Rà PR10 · mục tiêu, lũy kế và so sánh hai mốc", async ({ page }) => {
    await page.setViewportSize({ width: 390, height: 844 });
    await login(page, "ceo");
    for (const [q, key, value] of [
      [
        "Tiến độ bán đã hoàn thành tính đến 10/12/2026, theo thời gian",
        "sales_required",
        "13.102.649.219",
      ],
      [
        "Đến 10/12/2026 doanh thu còn thiếu bao nhiêu so với tiến độ?",
        "sales_gap",
        "2.215.392.449",
      ],
      [
        "Tính cả đơn chờ còn thiếu bao nhiêu theo tiến độ?",
        "forecast_gap",
        "1.646.736.549",
      ],
      [
        "Đến ngày 10/12/2026, thu mua còn thiếu bao nhiêu so với mức cần đạt?",
        "purchase_gap",
        "365.811.282",
      ],
    ]) {
      const { card, result } = await ask(page, q);
      expect(result.evidence).toHaveLength(1);
      const e = result.evidence![0];
      expect(e.period).toBe("01/12/2026 - 10/12/2026");
      expect(e.data?.find((f) => f.key === key)?.formatted).toBe(value + " đ");
      await expect(card).toContainText(value);
      await expect(card).toContainText("So với tiến độ");
      await expect(card).toContainText("Tỷ lệ tháng");
      if (key.includes("gap"))
        await expect(card.getByRole("heading", { level: 2 })).toContainText(
          value,
        );
      if (key === "purchase_gap") await screen(page, "ceo", "review-pace");
    }
    const pair = await ask(
      page,
      "Doanh thu riêng ngày 09/12/2026 so với 08/12",
    );
    expect(pair.result.evidence?.map((e) => e.period)).toEqual([
      "09/12/2026",
      "08/12/2026",
    ]);
    await expect(pair.card).toContainText("-80.726.360");
  });

  test("Rà PR10 · giới hạn chi nhánh sau khi chuyển bộ lọc", async ({
    page,
  }) => {
    await login(page, "qlcn.danang");
    const ok = await ask(
      page,
      "Doanh thu luy ke den 10/12/2026 khong tinh dieu chuyen noi bo",
    );
    await expect(ok.card).toContainText("5.223.127.940");
    await expect(ok.card).toContainText("Đà Nẵng");
    const no = await ask(page, "Còn Hà Nội?");
    expect(no.result.outcome).toBe("deny");
    expect(no.result.evidence).toHaveLength(0);
    await screen(page, "qlcn.danang", "review-scope");
  });

  test("Rà PR10 · hai tín hiệu ngữ nghĩa qua SDK hoặc hỏi lại", async ({
    page,
  }) => {
    const emulated =
      process.env.M6_HTTP_FIXTURE === "1" &&
      process.env.LLM_PROVIDER !== "mock" &&
      process.env.LLM_ALLOW_EXTERNAL === "true";
    await login(page, "ceo");
    for (const [q, tool, value, scope, period] of [
      [
        "Tổng giá trị hàng đã bán ra lũy kế ở Đà Nẵng đến 10/12/2026",
        "get_sales",
        "5.223.127.940",
        "Đà Nẵng",
        "01/12/2026 - 10/12/2026",
      ],
      [
        "Giá trị hàng gom về từ 5 đến 10/12/2026 tại Hà Nội",
        "get_purchases",
        "1.232.866.850",
        "Hà Nội",
        "05/12/2026 - 10/12/2026",
      ],
    ]) {
      await page.getByRole("button", { name: "+ Hội thoại mới" }).click();
      const { card, result } = await ask(page, q);
      if (emulated) {
        expect(result.provider).toBe("openai");
        await expect(card).toContainText("Đang dùng OpenAI");
        expect(result.evidence).toHaveLength(1);
        expect(result.evidence![0]).toMatchObject({
          tool,
          scope_applied: scope,
          period,
          source: "V1 đã phát hành",
        });
        await expect(card).toContainText(value + " đ");
      } else {
        expect(result.outcome).toBe("clarify");
        expect(result.evidence).toHaveLength(0);
        await expect(card).toContainText("Chế độ cơ bản");
      }
      await screen(
        page,
        "ceo",
        "review-" + (emulated ? "simulated-" : "basic-") + tool,
      );
    }
    if (process.env.LLM_PROVIDER === "auto") {
      const clear = await ask(
        page,
        "Doanh thu lũy kế toàn công ty đến 10/12/2026",
      );
      expect(clear.result.provider).toBe("mock");
      await expect(clear.card).toContainText("10.887.256.770");
    }
  });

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
      await expect(card.locator("h2")).toContainText(v);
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

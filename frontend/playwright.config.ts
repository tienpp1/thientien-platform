import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./e2e",
  testMatch: "**/*.e2e.ts",
  workers: 1,
  timeout: 60000,
  use: {
    baseURL: "http://localhost:3000",
    serviceWorkers: "block",
    launchOptions: process.env.PLAYWRIGHT_LIBS
      ? {
          env: { ...process.env, LD_LIBRARY_PATH: process.env.PLAYWRIGHT_LIBS },
        }
      : {},
  },
  webServer: [
    {
      command:
        process.env.M6_HTTP_FIXTURE === "1"
          ? "cd ../backend && uv run --locked uvicorn tests.ai_eval.http_app:app --no-access-log"
          : "cd ../backend && uv run --locked uvicorn app.main:app --no-access-log",
      url: "http://127.0.0.1:8000/health",
      timeout: 90000,
    },
    {
      command: "pnpm start",
      url: "http://127.0.0.1:3000/dang-nhap",
      timeout: 90000,
    },
  ],
});

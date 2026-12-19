import { existsSync, readFileSync } from "node:fs";
import { parseEnv } from "node:util";

const sharedEnvFile = new URL("../infra/.env", import.meta.url);
if (!process.env.APP_MODE && existsSync(sharedEnvFile)) {
  const { APP_MODE } = parseEnv(
    readFileSync(sharedEnvFile, "utf8").replace(/^\uFEFF/, ""),
  );
  if (APP_MODE) process.env.APP_MODE = APP_MODE;
}

/** @type {import("next").NextConfig} */
const config = {
  output: process.env.TT_STANDALONE ? "standalone" : undefined,
  poweredByHeader: false,
  devIndicators: false,
  async rewrites() {
    return [
      {
        source: "/api/:path*",
        destination: "http://127.0.0.1:8000/api/:path*",
      },
    ];
  },
  experimental:
    process.platform === "win32"
      ? { workerThreads: true, useTypeScriptCli: false }
      : { proxyClientMaxBodySize: "26mb" },
};

export default config;

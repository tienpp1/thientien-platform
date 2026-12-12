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
  poweredByHeader: false,
  experimental:
    process.platform === "win32"
      ? { workerThreads: true, useTypeScriptCli: false }
      : {},
};

export default config;

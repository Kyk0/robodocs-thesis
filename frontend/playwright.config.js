/** Settings of the browser tests: one server per sign-in mode, on ports from E2E_PORT. */
import { randomUUID } from "node:crypto";
import { defineConfig } from "@playwright/test";

const base = Number(process.env.E2E_PORT ?? 18571);
const python = process.env.PYTHON ?? "python3";

process.env.E2E_ACCESS_CODE ??= randomUUID();
export const SERVERS = {
  accounts: { app: base, llm: base + 1 },
  code: { app: base + 2, llm: base + 3 },
};

const server = (mode) => ({
  command: `${python} test/e2e/stub_server.py ${SERVERS[mode].app} ${SERVERS[mode].llm} ${mode} e2e-site`,
  url: `http://127.0.0.1:${SERVERS[mode].app}/health`,
  reuseExistingServer: false,
  env: { E2E_ACCESS_CODE: process.env.E2E_ACCESS_CODE },
  timeout: 30_000,
});

const project = (mode) => ({
  name: mode,
  testMatch: new RegExp(`${mode}\\.spec\\.js$`),
  use: { baseURL: `http://127.0.0.1:${SERVERS[mode].app}` },
});

export default defineConfig({
  testDir: "test/e2e",
  outputDir: "test-results",
  timeout: 20_000,
  expect: { timeout: 5_000 },
  workers: 1,
  reporter: "list",
  use: { headless: true, trace: "off" },
  projects: [project("accounts"), project("code")],
  webServer: [server("accounts"), server("code")],
});

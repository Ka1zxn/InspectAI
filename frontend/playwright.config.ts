import { defineConfig } from "@playwright/test";
import { existsSync } from "node:fs";
import { resolve } from "node:path";
import { randomUUID } from "node:crypto";

const win = process.platform === "win32";
const edge = "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe";
const python =
  process.env.INSPECTAI_TEST_PYTHON ||
  (win ? ".venv/Scripts/python.exe" : "python");
const data = resolve("test-results", "data-" + randomUUID());
const baseURL = "http://127.0.0.1:5174";
export default defineConfig({
  testDir: "./e2e",
  workers: 1,
  timeout: 60000,
  expect: { timeout: 10000 },
  use: {
    baseURL,
    headless: true,
    launchOptions: {
      executablePath: process.env.INSPECTAI_TEST_BROWSER || undefined,
    },
    channel:
      !process.env.INSPECTAI_TEST_BROWSER && win && existsSync(edge)
        ? "msedge"
        : undefined,
    screenshot: "only-on-failure",
  },
  webServer: [
    {
      cwd: "..",
      command:
        '"' +
        python +
        '" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8002 --app-dir src --no-access-log',
      env: {
        INSPECTAI_DATA_DIR: data,
        INSPECTAI_DATABASE: resolve(data, "test.sqlite"),
      },
      url: "http://127.0.0.1:8002/ready",
      reuseExistingServer: false,
      timeout: 30000,
    },
    {
      command: "npm run dev",
      url: baseURL,
      reuseExistingServer: false,
      timeout: 30000,
    },
  ],
});

import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  timeout: 30_000,
  retries: 0,
  use: {
    baseURL: process.env.BASE_URL || "http://127.0.0.1:8080",
    viewport: { width: 1440, height: 900 },
    screenshot: "only-on-failure",
    launchOptions: process.env.PLAYWRIGHT_EXECUTABLE_PATH
      ? { executablePath: process.env.PLAYWRIGHT_EXECUTABLE_PATH }
      : undefined,
  },
  webServer: process.env.BASE_URL
    ? undefined
    : {
        command:
          process.env.DASHBOARD_CMD ||
          "uvicorn app:app --host 127.0.0.1 --port 8080",
        cwd: "../dashboard",
        url: "http://127.0.0.1:8080/api/health",
        reuseExistingServer: true,
        timeout: 20_000,
      },
});

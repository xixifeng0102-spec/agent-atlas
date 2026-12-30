import { defineConfig, devices } from "@playwright/test";
// ATLAS_PREVIEW=1 改用生产构建预览跑用例，验证行为不依赖开发服务器。
const preview = process.env.ATLAS_PREVIEW === "1";
const baseURL = preview ? "http://127.0.0.1:4173" : "http://127.0.0.1:5173";
export default defineConfig({
  testDir: "tests",
  testMatch: ["browser.spec.ts", "live-browser.spec.ts", "sites-pre-release.spec.ts"],
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL,
    channel: "chrome",
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "desktop", use: { viewport: { width: 1440, height: 1000 } } },
    {
      name: "mobile",
      use: {
        ...devices["iPhone 13"],
        defaultBrowserType: "chromium",
        channel: "chrome",
      },
    },
  ],
  webServer: preview
    ? {
        command: "pnpm build && pnpm preview",
        url: baseURL,
        reuseExistingServer: false,
        timeout: 180_000,
      }
    : { command: "pnpm dev", url: baseURL, reuseExistingServer: true },
});

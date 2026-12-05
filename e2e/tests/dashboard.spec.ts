import { expect, test } from "@playwright/test";
import path from "path";

const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || path.resolve(__dirname, "../screenshots");

test.describe("Scamurai Dashboard E2E (Swiss Clarity)", () => {
  test("loads Swiss Clarity at /, toggles Screener/Honeypot personas, simulates calls, and streams WAV recordings", async ({
    page,
    request,
  }) => {
    // 1. Open default root (Design 2: Swiss Clarity)
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Scamurai Fraud Console/i })).toBeVisible();

    // 2. Verify Screener mode and simulate a MAS/SPF impersonation call
    await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/config/persona") && r.status() === 200),
      page.locator("#btn-screener").click(),
    ]);
    await expect(page.locator("#btn-screener")).toHaveAttribute("aria-pressed", "true");
    await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/demo/seed") && r.status() === 200),
      page.locator("#btn-seed").click(),
    ]);
    await expect(page.locator("#active-badge")).toHaveText("SCAM");
    await expect(page.locator("#risk-score")).toHaveText("94");
    await expect(page.locator("#transcript")).toContainText("Inspector David Tan");

    // Verify WAV recording endpoint returns real audio/wav bytes
    const src = await page.locator("#audio-player").getAttribute("src");
    expect(src).toBeTruthy();
    const wavRes = await request.get(src!);
    expect(wavRes.status()).toBe(200);
    expect(wavRes.headers()["content-type"]).toContain("audio/wav");
    expect((await wavRes.body()).byteLength).toBeGreaterThan(1000);

    // 3. Switch to Honeypot mode and simulate a SingPost scam call
    await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/config/persona") && r.status() === 200),
      page.locator("#btn-honeypot").click(),
    ]);
    await expect(page.locator("#btn-honeypot")).toHaveAttribute("aria-pressed", "true");
    await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/demo/seed") && r.status() === 200),
      page.locator("#btn-seed").click(),
    ]);
    await expect(page.locator("#risk-score")).toHaveText("96");
    await expect(page.locator("#intel-grid")).toContainText("singpost-clearance-sg.example");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "scamurai-swiss-clarity-final.png"), fullPage: true });
  });
});

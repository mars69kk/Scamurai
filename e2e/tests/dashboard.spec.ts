import { expect, test } from "@playwright/test";
import path from "path";

const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || path.resolve(__dirname, "../screenshots");

test.describe("Scamurai Dashboard E2E & Design Showcase", () => {
  test("toggles Screener/Honeypot persona, simulates calls, verifies WAV playback, and screenshots all 3 designs", async ({
    page,
    request,
  }) => {
    // 1. Open Design 1 (Sentinel Obsidian)
    await page.goto("/design/1");
    await expect(page.getByRole("heading", { name: /SCAMURAI/i })).toBeVisible();

    // 2. Ensure Screener mode and simulate a MAS/SPF impersonation call
    await page.locator("#btn-screener").click();
    await expect(page.locator("#btn-screener")).toHaveAttribute("aria-pressed", "true");
    await page.locator("#btn-seed").click();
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

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "design1-obsidian.png"), fullPage: true });

    // 3. Switch to Honeypot mode on Design 2 (Swiss Clarity) and simulate a SingPost scam call
    await page.goto("/design/2");
    await page.locator("#btn-honeypot").click();
    await expect(page.locator("#btn-honeypot")).toHaveAttribute("aria-pressed", "true");
    await page.locator("#btn-seed").click();
    await expect(page.locator("#risk-score")).toHaveText("96");
    await expect(page.locator("#intel-grid")).toContainText("singpost-clearance-sg.example");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "design2-swiss.png"), fullPage: true });

    // 4. Verify Design 3 (Katana Studio) renders live call dossier cleanly
    await page.goto("/design/3");
    await expect(page.locator("#risk-score")).toHaveText("96");
    await expect(page.locator("#transcript")).toContainText("Officer Jason Lim");
    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "design3-katana.png"), fullPage: true });
  });
});

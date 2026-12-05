import { expect, test } from "@playwright/test";
import path from "path";

const SCREENSHOT_DIR = process.env.SCREENSHOT_DIR || path.resolve(__dirname, "../screenshots");
const OPERATOR_PIN = process.env.OPERATOR_PIN || "";

test.describe("Scamurai Dashboard E2E (Swiss Clarity + Hardening)", () => {
  test("enforces Operator PIN guard, demo seed gate, Screener/Honeypot toggle, and WAV streaming", async ({
    page,
    request,
  }) => {
    const healthRes = await request.get("/api/health");
    expect(healthRes.status()).toBe(200);
    const health = await healthRes.json();

    // 1. Open default root (Design 2: Swiss Clarity)
    await page.goto("/");
    await expect(page.getByRole("heading", { name: /Scamurai Fraud Console/i })).toBeVisible();

    // 2. If Operator PIN is enabled, confirm unauthenticated persona change is rejected with 401
    if (health.pin_required) {
      await expect(page.locator("#operator-pin")).toBeVisible();
      const unauth = await request.post("/api/config/persona", {
        data: { mode: "honeypot" },
      });
      expect(unauth.status()).toBe(401);

      expect(OPERATOR_PIN).toBeTruthy();
      await page.locator("#operator-pin").fill(OPERATOR_PIN);
    }

    // 3. Verify Screener mode toggle works with valid PIN (or open mode)
    await Promise.all([
      page.waitForResponse((r) => r.url().includes("/api/config/persona") && r.status() === 200),
      page.locator("#btn-screener").click(),
    ]);
    await expect(page.locator("#btn-screener")).toHaveAttribute("aria-pressed", "true");

    // 4. Verify demo seed gate (enabled in CI / disabled in hardened production)
    if (health.allow_demo_seed) {
      await expect(page.locator("#btn-seed")).toBeVisible();
      await Promise.all([
        page.waitForResponse((r) => r.url().includes("/api/demo/seed") && r.status() === 200),
        page.locator("#btn-seed").click(),
      ]);
      await expect(page.locator("#active-badge")).toHaveText("SCAM");
      await expect(page.locator("#risk-score")).toHaveText("94");
      await expect(page.locator("#transcript")).toContainText("Inspector David Tan");

      const src = await page.locator("#audio-player").getAttribute("src");
      expect(src).toBeTruthy();
      const wavRes = await request.get(src!);
      expect(wavRes.status()).toBe(200);
      expect(wavRes.headers()["content-type"]).toContain("audio/wav");
      expect((await wavRes.body()).byteLength).toBeGreaterThan(1000);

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
    } else {
      await expect(page.locator("#btn-seed")).toBeHidden();
      const blocked = await request.post("/api/demo/seed");
      expect(blocked.status()).toBe(403);

      // Still verify switching back to Honeypot and then Screener with valid PIN
      await Promise.all([
        page.waitForResponse((r) => r.url().includes("/api/config/persona") && r.status() === 200),
        page.locator("#btn-honeypot").click(),
      ]);
      await expect(page.locator("#btn-honeypot")).toHaveAttribute("aria-pressed", "true");
    }

    await page.screenshot({ path: path.join(SCREENSHOT_DIR, "scamurai-hardened.png"), fullPage: true });
  });
});

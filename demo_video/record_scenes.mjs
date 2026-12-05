import pkg from "../e2e/node_modules/@playwright/test/index.js";
const { chromium } = pkg;
import { spawn } from "child_process";
import fs from "fs";
import path from "path";
import { fileURLToPath } from "url";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const VIDEOS_DIR = path.join(__dirname, "clips");
fs.mkdirSync(VIDEOS_DIR, { recursive: true });

const CLOUD_RUN_URL = "https://scamurai-dashboard-747570630773.asia-southeast1.run.app";
const CHROME_EXE = process.env.PLAYWRIGHT_EXECUTABLE_PATH;

function runWslCaller(scenario) {
  return new Promise((resolve, reject) => {
    const proc = spawn(
      "wsl",
      [
        "-d",
        "Ubuntu-24.04",
        "--",
        "/home/kians/.venvs/justbuildlah-bridge/bin/python",
        "/mnt/c/Projects/JustBuildLah/demo_video/live_audiosocket_caller.py",
        scenario,
      ],
      { stdio: "inherit" }
    );
    proc.on("exit", (code) => {
      if (code === 0) resolve();
      else reject(new Error(`Caller ${scenario} exited with code ${code}`));
    });
  });
}

async function recordSlide(slideName, durationMs, outFile) {
  const browser = await chromium.launch({ executablePath: CHROME_EXE, headless: true });
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: VIDEOS_DIR, size: { width: 1920, height: 1080 } },
  });
  const page = await context.newPage();
  const fileUrl = `file:///${path.join(__dirname, "slides.html").replaceAll("\\", "/")}?slide=${slideName}`;
  await page.goto(fileUrl);
  await page.waitForTimeout(durationMs);
  const videoPath = await page.video().path();
  await context.close();
  await browser.close();
  fs.renameSync(videoPath, path.join(VIDEOS_DIR, outFile));
  console.log(`Recorded slide ${outFile}`);
}

async function recordLiveTake(scenario, mode, introMs, outroMs, outFile) {
  const browser = await chromium.launch({ executablePath: CHROME_EXE, headless: true });
  const context = await browser.newContext({
    viewport: { width: 1920, height: 1080 },
    recordVideo: { dir: VIDEOS_DIR, size: { width: 1920, height: 1080 } },
  });
  const page = await context.newPage();
  await page.goto(CLOUD_RUN_URL, { waitUntil: "networkidle" });

  // Switch persona on camera cleanly
  const btnId = mode === "honeypot" ? "#btn-honeypot" : "#btn-screener";
  await Promise.all([
    page.waitForResponse((r) => r.url().includes("/api/config/persona") && r.status() === 200),
    page.locator(btnId).click(),
  ]);

  const recordStart = Date.now();
  await page.waitForTimeout(introMs);

  const callStartOffsetSec = (Date.now() - recordStart) / 1000;
  console.log(`[${scenario}] Starting LIVE Gemini 3.8 Live call at t=${callStartOffsetSec.toFixed(2)}s...`);

  // Snapshot existing top call id so we immediately auto-select the new LIVE call when SSE pushes it
  const prevTopId = await page.locator(".call-item").first().getAttribute("data-id").catch(() => null);
  let active = true;
  const autoSelectLoop = (async () => {
    let lastClicked = prevTopId;
    while (active) {
      try {
        const top = page.locator(".call-item").first();
        if (await top.count()) {
          const topId = await top.getAttribute("data-id");
          if (topId && topId !== lastClicked) {
            await top.click();
            lastClicked = topId;
            console.log(`[${scenario}] Auto-focused live call ${topId} on Cloud Run UI`);
          }
        }
      } catch {}
      await page.waitForTimeout(400);
    }
  })();

  // Trigger REAL live AudioSocket call into WSL2 bridge -> Gemini 3.8 Live -> Firestore -> Cloud Run SSE!
  await runWslCaller(scenario);

  // Give Cloud Run SSE 2.5s to render final verdict + GCS recording
  await page.waitForTimeout(2500);
  active = false;
  await autoSelectLoop;
  const callEndOffsetSec = (Date.now() - recordStart) / 1000;
  await page.waitForTimeout(outroMs);

  const videoPath = await page.video().path();
  await context.close();
  await browser.close();
  fs.renameSync(videoPath, path.join(VIDEOS_DIR, outFile));

  const timing = {
    scenario,
    video_file: outFile,
    call_start_sec: Number(callStartOffsetSec.toFixed(2)),
    call_end_sec: Number(callEndOffsetSec.toFixed(2)),
  };
  fs.writeFileSync(path.join(__dirname, `${scenario}_timing.json`), JSON.stringify(timing, null, 2));
  console.log(`Recorded live take ${outFile}:`, timing);
}

async function main() {
  const durations = JSON.parse(fs.readFileSync(path.join(__dirname, "audio_durations.json"), "utf-8"));
  if (!fs.existsSync(path.join(VIDEOS_DIR, "hook.webm"))) {
    await recordSlide("hook", Math.ceil((durations["narration_hook.wav"] + 1.0) * 1000), "hook.webm");
  }
  await recordLiveTake(
    "take1",
    "screener",
    Math.ceil((durations["narration_take1_intro.wav"] + 0.6) * 1000),
    Math.ceil((durations["narration_take1_outro.wav"] + 1.0) * 1000),
    "take1.webm"
  );
  await recordLiveTake(
    "take2",
    "honeypot",
    Math.ceil((durations["narration_take2_intro.wav"] + 0.6) * 1000),
    Math.ceil((durations["narration_take2_outro.wav"] + 1.0) * 1000),
    "take2.webm"
  );
  if (!fs.existsSync(path.join(VIDEOS_DIR, "closer.webm"))) {
    await recordSlide("closer", Math.ceil((durations["narration_closer.wav"] + 1.2) * 1000), "closer.webm");
  }
  console.log("ALL_VIDEO_CLIPS_RECORDED");
}

main().catch((err) => {
  console.error(err);
  process.exit(1);
});

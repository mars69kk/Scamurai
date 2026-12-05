# Scamurai — Real-Time AI Scam Call Terminator & Honeypot

**Scamurai** is a real-time AI voice defense and scam-intelligence platform built at the **JustBuildLah with Gemini 4 Hackathon** to combat Singapore's growing wave of phone scams—from fake Monetary Authority of Singapore (MAS) officers and bank fraud alerts to bogus SingPost customs demands. Because scammers routinely spoof fresh caller IDs every minute, static blocklists fall short; Scamurai tackles the problem at the voice layer by answering suspicious calls live and turning every call into immediate protection and actionable intelligence.

Notably, Scamurai demonstrates what a solo novice builder can ship in a single hackathon sprint with **Antigravity and Gemini**. Starting from research into the strict call-interception limits of consumer Android, iOS, and mobile carrier networks, the project pivoted to a practical carrier-agnostic architecture: rerouting calls into an **Asterisk 20 SIP** server, streaming bidirectional telephony audio over **AudioSocket** through a custom Python bridge to **Gemini 3.8 Live**, and syncing real-time transcripts, risk scores, extracted artifacts, and stereo call recordings to **Google Cloud Run**, **Cloud Firestore**, and **Cloud Storage** in Singapore (`asia-southeast1`).

Through its live **Scamurai Fraud Console**, operators can switch with a single click between two distinct defense modes:
- **Scam Call Screener Mode:** Automatically interrogates unknown callers, detects Singapore-specific scam red flags in real time via non-blocking Gemini tool calls, logs a structured verdict (`0–100` risk score), and terminates confirmed scam calls without user intervention.
- **Honeypot Operations Mode:** Flips the script by engaging scammers in a natural Singlish-speaking persona to waste their time while drawing out high-value threat intelligence—including the scammer's **PayNow ID**, callback number, spoofed agency, officer ID, and phishing URLs—backed by stereo audio evidence stored in the cloud.

By combining real SIP telephony, low-latency native audio AI, and cloud-hosted fraud telemetry, Scamurai aims to slice off a meaningful share of Singapore's phone scams while transforming nuisance calls into verifiable anti-scam intelligence.

- **Demo Video (`1080p`, 2m 43s):** [Watch / Download `Scamurai-JustBuildLah-Demo.mp4`](https://github.com/mars69kk/Scamurai/releases/download/v1.0.0/Scamurai-JustBuildLah-Demo.mp4) ([Release `v1.0.0`](https://github.com/mars69kk/Scamurai/releases/tag/v1.0.0))
- **Live Fraud Console (Google Cloud Run · `asia-southeast1`):** https://scamurai-dashboard-747570630773.asia-southeast1.run.app
- **Project Tracker:** [`Task.md`](Task.md)
- **Demo Script:** [`demo_script.md`](demo_script.md)

---

## Architecture

```text
Incoming Call (SIP Softphone / Singtel Call Forwarding -> SIP Trunk)
  └─ Asterisk 20 PJSIP (Docker, UDP 5060 + RTP 10000-10020)
       ├─ MixMonitor backup recording
       └─ AudioSocket (8 kHz s16le PCM -> TCP :9092)
            └─ Python Async Bridge (bridge/)
                 ├─ 8 kHz <-> 16/24 kHz PCM resampling + Stereo WAV recorder
                 ├─ Gemini 3.8 Live (v1beta WebSocket + NON_BLOCKING risk & verdict tools)
                 ├─ Cloud Firestore (Project: scamurai-516806, DB: scamurai)
                 └─ Google Cloud Storage (gs://scamurai-recordings-516806)
                           ▲
                           │ Live SSE stream, WAV playback, Screener <-> Honeypot toggle
                           ▼
             Scamurai Fraud Console (Swiss Clarity UI on Cloud Run)
```

---

## Repository Layout

- `asterisk/` — Asterisk 20.6.0 Dockerfile, `pjsip.conf`, `extensions.conf`, and `rtp.conf`
- `bridge/` — Async Python AudioSocket ↔ Gemini 3.8 Live bridge (`audiosocket.py`, `audio_utils.py`, `personas.py`, `gemini_session.py`, `gcp_sync.py`, `main.py`, `smoke_test.py`)
- `dashboard/` — FastAPI SSE backend + Swiss Clarity Fraud Console (`dashboard/app.py`, `dashboard/static/`, `Dockerfile`)
- `e2e/` — Playwright E2E test suite verifying UI rendering, persona switching, call simulation, and WAV playback
- `demo_video/` — Automated Gemini 3.8 TTS + live AudioSocket caller + Playwright 1080p capture & `ffmpeg` assembly pipeline
- `.github/workflows/ci.yml` — GitHub Actions CI running bridge smoke tests and Playwright E2E tests on every push and PR

---

## Quick Start (Local WSL2 + Cloud Run)

1. Copy `.env.example` to `.env` and fill in your `GEMINI_API_KEY`.
2. Start Asterisk 20 container:
   ```bash
   bash scripts/start_asterisk.sh
   ```
3. Start the Python AudioSocket ↔ Gemini 3.8 Live bridge:
   ```bash
   bash scripts/start_bridge.sh
   ```
4. Connect a SIP softphone (e.g. MicroSIP: server `127.0.0.1`, user `1000`, pass `justbuildlah1000`), dial `999` for an Echo audio check, or dial `1001` to converse live with Scamurai while monitoring the Cloud Run Fraud Console.

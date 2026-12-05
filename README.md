# Scamurai — Real-Time AI Scam Call Terminator & Honeypot

> *"Every year, Singaporeans lose hundreds of millions to phone scams—fake MAS officers, fake DBS alerts, fake SingPost fines. Blocking numbers fails because scammers spoof a new number every minute. So we built **Scamurai**—an AI voice defense blade powered by Asterisk and Gemini 3.8 Live that answers suspicious calls in real time, scores scam risk live, and even baits scammers into revealing their PayNow numbers and phishing links."*

Built at the **JustBuildLah with Gemini 4 Hackathon** with Antigravity + Gemini.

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

## Two Defense Modes

1. **Scam Call Screener Mode:** Answers incoming calls calmly, probes red flags (MAS/SPF impersonation, bank OTP / safety account demands), spikes the live risk score (`0–100`), logs every red flag to Firestore, uploads the stereo WAV to Cloud Storage, and automatically hangs up on confirmed scams.
2. **Honeypot Operations Mode:** Flips with one click on the live Cloud Run console into a natural Singlish-speaking persona (*"Alamak, police? Wait ah, let me grab a pen..."*) that keeps scammers engaged and extracts actionable threat intelligence—**PayNow ID**, **callback number**, **officer staff ID**, **spoofed agency**, and **phishing URL**—all captured live on the Fraud Console.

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

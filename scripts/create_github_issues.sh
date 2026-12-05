#!/usr/bin/env bash
set -euo pipefail

cd /mnt/c/Projects/JustBuildLah

# Ensure README.md from origin/main is present
git checkout origin/main -- README.md

# Create Issues if none exist yet
EXISTING=$(gh issue list --repo mars69kk/Scamurai --state all --json number --jq 'length')
if [ "${EXISTING}" = "0" ]; then
  gh issue create --repo mars69kk/Scamurai \
    --title "Phase 1 & 2: WSL2 Asterisk 20 + Python AudioSocket Gemini 3.8 Live Bridge" \
    --body "Build containerized Asterisk 20.6.0 (PJSIP + MixMonitor + AudioSocket) and Python async bridge with 8kHz<->16/24kHz PCM resampling, Gemini 3.8 Live NON_BLOCKING tools (report_risk_update, finalize_verdict), stereo WAV recording, and Firestore/GCS sync."

  gh issue create --repo mars69kk/Scamurai \
    --title "Phase 3: Scamurai Live SOC Dashboard (3 Design Concepts) + Playwright E2E CI" \
    --body "Build FastAPI SSE live dashboard with Screener/Honeypot toggle, WAV audio playback, 3 modern UI concepts (/design/1 Sentinel Obsidian, /design/2 Swiss Clarity, /design/3 Katana Studio), Playwright E2E suite, and GitHub Actions CI."

  gh issue create --repo mars69kk/Scamurai \
    --title "Phase 3b: Enable Cloud Firestore & Deploy Dashboard to Google Cloud Run (asia-southeast1)" \
    --body "Enable firestore.googleapis.com, create (default) Native-mode Firestore DB in asia-southeast1 on ple-engineering-dev, lock chosen dashboard design as /, and deploy to Cloud Run."

  gh issue create --repo mars69kk/Scamurai \
    --title "Phase 4: Stage 2 PSTN SIP Trunk (Outbound Reg) & Singtel Mobile Call Forwarding" \
    --body "Configure Telnyx/VoIP.ms outbound SIP registration in asterisk/pjsip.conf and forward Singtel mobile (**21*+<DID>#) to test real PSTN calls into WSL2 Asterisk + Gemini 3.8 Live."

  gh issue create --repo mars69kk/Scamurai \
    --title "Phase 5: Hackathon Demo Rehearsal & 2-3 Minute Video Recording" \
    --body "Rehearse Scenario A (Screener vs fake MAS/DBS officer) and Scenario B (Honeypot vs fake SingPost customs scammer), record demo video, and clear Singtel call forwarding (##21#)."
fi

gh issue list --repo mars69kk/Scamurai --state all

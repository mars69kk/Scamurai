#!/usr/bin/env bash
set -euo pipefail

cd /mnt/c/Projects/JustBuildLah

# Update Task.md before commit
git checkout -B feat/phase1-3-bridge-dashboard-e2e
git add .gitignore .env.example .github/workflows/ci.yml Task.md asterisk/ bridge/ dashboard/ e2e/package.json e2e/package-lock.json e2e/playwright.config.ts e2e/tests/ scripts/
git status -s

if ! git diff --cached --quiet; then
  git commit -m "feat: add WSL2 Asterisk, Gemini 3.8 Live bridge, 3 dashboard designs, and Playwright E2E CI"
fi

git push -u origin feat/phase1-3-bridge-dashboard-e2e

# Create PR if one does not already exist for this branch
EXISTING_PR=$(gh pr list --repo mars69kk/Scamurai --head feat/phase1-3-bridge-dashboard-e2e --json url --jq '.[0].url // empty')
if [ -z "${EXISTING_PR}" ]; then
  gh pr create --repo mars69kk/Scamurai \
    --base main \
    --head feat/phase1-3-bridge-dashboard-e2e \
    --title "feat: Phase 1-3 WSL2 Asterisk, Gemini 3.8 Live Bridge, 3 Dashboard Designs & Playwright E2E CI" \
    --body "Implements the core Scamurai hackathon architecture:

- **Closes #1 (code & local verification):** Containerized Asterisk 20.6.0 (PJSIP ext 1000, Echo test 999, MixMonitor, AudioSocket) + WSL2 Python async bridge with 8kHz<->16/24kHz PCM resampling, Gemini 3.8 Live NON_BLOCKING tools (\`report_risk_update\`, \`finalize_verdict\`), stereo WAV recorder, and Firestore/GCS sync.
- **Closes #2:** FastAPI SSE dashboard backend + 3 modern UI concepts (\`/design/1\` Sentinel Obsidian, \`/design/2\` Swiss Clarity, \`/design/3\` Katana Studio) + Playwright E2E suite + GitHub Actions CI (\`.github/workflows/ci.yml\`).
- **Tracking:** \`Task.md\` keeps live progress and outstanding work synced with Issues #3, #4, and #5."
else
  echo "PR already exists: ${EXISTING_PR}"
fi

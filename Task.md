# Scamurai — Hackathon Build Tracker (`Task.md`)

**Repo:** `https://github.com/mars69kk/Scamurai`
**GCP Project:** `ple-engineering-dev` (`asia-southeast1`)
**Target:** End-to-end AI Scam Screener & Scambaiter Honeypot + recorded demo

---

## Live Progress

### Phase 1: GCP Infrastructure & WSL2 Asterisk
- [x] Verify local `gcloud` CLI (updated to `594.0.1`) and WSL2 `Ubuntu-24.04` environment
- [x] Create GCS recordings bucket `gs://justbuildlah-recordings-ple-dev` (`asia-southeast1`)
- [x] Build & launch Asterisk 20.6.0 Docker container (`--network host`) with PJSIP ext `1000`, Echo test (`999`), `MixMonitor`, and `AudioSocket`
- [x] Connect workspace to `https://github.com/mars69kk/Scamurai.git` with CI/CD (`.github/workflows/ci.yml`), Issues, PRs, and `Task.md`
- [ ] **ACTION NEEDED:** Approve enabling Cloud Firestore API (`firestore.googleapis.com`) and creating `(default)` Native-mode Firestore database in `ple-engineering-dev` (`asia-southeast1`)

### Phase 2: WSL2 Python AudioSocket ↔ Gemini 3.8 Live Bridge
- [x] Create `bridge/` (`audiosocket.py`, `audio_utils.py`, `personas.py`, `gemini_session.py`, `gcp_sync.py`, `main.py`)
- [x] Install dependencies via `uv` and pass `bridge/smoke_test.py` (`SMOKE_TEST_OK`)
- [ ] **ACTION NEEDED:** Populate `.env` with `GEMINI_API_KEY`
- [ ] Verify Stage 1 end-to-end call: Windows SIP Softphone (MicroSIP) → WSL2 Asterisk → Bridge → Gemini 3.8 Live → Firestore + GCS WAV

### Phase 3: Public Cloud Run Live Dashboard + Playwright E2E
- [x] Build `dashboard/app.py` (FastAPI + SSE live call feed + Screener/Honeypot persona toggle + GCS/local WAV streaming + demo call seeder)
- [x] Build 3 modern dashboard design concepts (`/design/1` Sentinel Obsidian, `/design/2` Swiss Clarity, `/design/3` Katana Studio)
- [x] Build Playwright E2E test suite (`e2e/tests/dashboard.spec.ts`)
- [x] Selected Design 2 (**Swiss Clarity**) locked in as default `/`
- [ ] Deploy `dashboard/` to Google Cloud Run (`asia-southeast1`) once Firestore instructions are confirmed and verify public HTTPS URL with Playwright

### Phase 4 (Time-Boxed, 40 min max): PSTN SIP Trunk + Singtel Mobile Forwarding
- [ ] Configure outbound SIP registration in `asterisk/pjsip.conf` (Telnyx / VoIP.ms US `+1` DID)
- [ ] Enable Singtel mobile call forwarding (`**21*+1<DID>#`) and verify live PSTN call to Gemini

### Phase 5: Demo Rehearsal & Recording
- [ ] Rehearse Scenario A (Screener mode vs. fake MAS/DBS officer)
- [ ] Rehearse Scenario B (Honeypot mode vs. fake SingPost parcel scammer — intel extraction)
- [ ] Record 2–3 min demo video
- [ ] Disable Singtel call forwarding (`##21#`) after recording

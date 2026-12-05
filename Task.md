# Scamurai — Hackathon Build Tracker (`Task.md`)

**Repo:** `https://github.com/mars69kk/Scamurai`
**GCP Project:** `scamurai-516806` (Project Scamurai, `asia-southeast1`)
**Firestore Database:** `scamurai` (Native mode, `asia-southeast1`)
**GCS Bucket:** `gs://scamurai-recordings-516806` (`asia-southeast1`)
**Live Cloud Run URL:** `https://scamurai-dashboard-747570630773.asia-southeast1.run.app`

---

## Live Progress

### Phase 1: GCP Infrastructure & WSL2 Asterisk
- [x] Verify local `gcloud` CLI (`594.0.1`) and WSL2 `Ubuntu-24.04` environment
- [x] Create Firestore database `scamurai` in `scamurai-516806` (`asia-southeast1`)
- [x] Create GCS recordings bucket `gs://scamurai-recordings-516806` (`asia-southeast1`)
- [x] Build & launch Asterisk 20.6.0 Docker container (`--network host`) with PJSIP ext `1000`, Echo test (`999`), `MixMonitor`, and `AudioSocket`
- [x] Connect workspace to `https://github.com/mars69kk/Scamurai.git` with GitHub Actions CI (`.github/workflows/ci.yml`), Issues `#1`–`#5`, PR `#6`, and `Task.md`

### Phase 2: WSL2 Python AudioSocket ↔ Gemini 3.8 Live Bridge
- [x] Create `bridge/` (`audiosocket.py`, `audio_utils.py`, `personas.py`, `gemini_session.py`, `gcp_sync.py`, `main.py`) targeting `scamurai-516806` + Firestore DB `scamurai`
- [x] Fix `v1beta` Live API routing and continuous multi-turn `session.receive()` loop
- [x] Install dependencies via `uv` and pass `bridge/smoke_test.py` (`SMOKE_TEST_OK`)
- [x] Configure Windows MicroSIP (`1000@127.0.0.1`) and verify live Asterisk PJSIP registration
- [x] Verify end-to-end live Gemini 3.8 Live calls (Take 1 Screener `100/100 SCAM` auto-hangup; Take 2 Honeypot `95/100` extracting `SP88412`, `singpost-clearance-sg.example.to`, PayNow `98765432`)

### Phase 3: Public Cloud Run Live Dashboard + Playwright E2E
- [x] Build `dashboard/app.py` (FastAPI + SSE live feed + Screener/Honeypot toggle + GCS WAV upload/streaming)
- [x] Lock in Design 2 (**Swiss Clarity**) as default `/`
- [x] Deploy `scamurai-dashboard` to Google Cloud Run (`asia-southeast1`)
- [x] Grant Cloud Run service account Firestore (`roles/datastore.user`) & GCS (`roles/storage.objectAdmin`) roles
- [x] Verify live Cloud Run + Firestore `scamurai` + GCS end-to-end with Playwright (`1 passed`, 2.0s)

### Phase 4 (Time-Boxed / Optional): PSTN SIP Trunk + Singtel Mobile Forwarding
- [ ] Configure outbound SIP registration in `asterisk/pjsip.conf` (Telnyx / VoIP.ms US `+1` DID)
- [ ] Enable Singtel mobile call forwarding (`**21*+1<DID>#`) and verify live PSTN call to Gemini

### Phase 5: Demo Rehearsal & Recording
- [x] Author 2.5m teleprompter script (`demo_script.md`) with Opening Hook, Take 1 (Screener), Take 2 (Honeypot), and Closing Architecture
- [x] Record real live Gemini 3.8 Live Take 1 & Take 2 calls + 1080p animated slides and master full `scamurai-demo.mp4` (`4m 05s`)
- [x] Trim dead-air pauses and tighten pacing into sub-3-minute submission cut `scamurai-demo-short.mp4` (`2m 42.9s`, `8.39 MB`, `1920x1080`)
- [x] Update `README.md`, pass CI, merge PR `#6` to `main`, and close completed GitHub Issues (`#1`, `#2`, `#3`, `#5`)

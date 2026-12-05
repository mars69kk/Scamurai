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
- [x] Install dependencies via `uv` and pass `bridge/smoke_test.py` (`SMOKE_TEST_OK`)
- [ ] **NEXT:** Populate `.env` with `GEMINI_API_KEY` and start `scripts/start_bridge.sh`
- [ ] Verify Stage 1 live voice call: Windows SIP Softphone (MicroSIP) → WSL2 Asterisk → Bridge → Gemini 3.8 Live → Firestore `scamurai` + GCS WAV → Live Cloud Run Dashboard

### Phase 3: Public Cloud Run Live Dashboard + Playwright E2E
- [x] Build `dashboard/app.py` (FastAPI + SSE live feed + Screener/Honeypot toggle + GCS WAV upload/streaming)
- [x] Lock in Design 2 (**Swiss Clarity**) as default `/`
- [x] Deploy `scamurai-dashboard` to Google Cloud Run (`asia-southeast1`)
- [x] Verify live Cloud Run + Firestore `scamurai` + GCS end-to-end with Playwright (`1 passed`, 2.7s)

### Phase 4 (Time-Boxed): PSTN SIP Trunk + Singtel Mobile Forwarding
- [ ] Configure outbound SIP registration in `asterisk/pjsip.conf` (Telnyx / VoIP.ms US `+1` DID)
- [ ] Enable Singtel mobile call forwarding (`**21*+1<DID>#`) and verify live PSTN call to Gemini

### Phase 5: Demo Rehearsal & Recording
- [ ] Rehearse Scenario A (Screener mode vs. fake MAS/DBS officer)
- [ ] Rehearse Scenario B (Honeypot mode vs. fake SingPost parcel scammer — intel extraction)
- [ ] Record 2–3 min demo video
- [ ] Disable Singtel call forwarding (`##21#`) after recording

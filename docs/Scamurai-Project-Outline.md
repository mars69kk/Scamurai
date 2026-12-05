# Scamurai — Project Outline & Architecture Specification

**Project:** Scamurai (Real-Time AI Scam Call Terminator & Honeypot Operations Console)  
**Event:** JustBuildLah with Gemini 4 Hackathon (Singapore)  
**Repository:** https://github.com/mars69kk/Scamurai  
**Live Console (Cloud Run · `asia-southeast1`):** https://scamurai-dashboard-747570630773.asia-southeast1.run.app  
**Demo Video (Release `v1.0.0`):** https://github.com/mars69kk/Scamurai/releases/download/v1.0.0/Scamurai-JustBuildLah-Demo.mp4  

---

## 1. Executive Overview

Every year, Singaporeans lose hundreds of millions of dollars to voice-based phone scams—impersonations of Monetary Authority of Singapore (MAS) or Singapore Police Force (SPF) officers, urgent bank fraud alerts (DBS/OCBC/UOB), and bogus SingPost customs fees. Static blocklists fail because scammers spoof fresh caller IDs every minute.

**Scamurai** addresses the problem at the live voice layer. Built by a solo novice developer partnering with **Antigravity and Gemini**, Scamurai routes suspicious calls into an **Asterisk 20 SIP** server, streams live bidirectional audio over **AudioSocket** to **Gemini 3.8 Live**, evaluates scam risk in real time using non-blocking background tool calls, records stereo call audio to **Google Cloud Storage**, and streams live transcripts, verdicts, and extracted threat intelligence to a hardened **Google Cloud Run** Fraud Console in Singapore (`asia-southeast1`).

---

## 2. Target Users

| User Segment | Core Pain Point | How Scamurai Helps |
| :--- | :--- | :--- |
| **Everyday Singapore Residents & Families** (especially elderly or non-technical mobile users) | High-pressure scam calls spoofing local government agencies and banks trigger panic before victims can verify legitimacy. | **Screener Mode** intercepts unanswered/unknown calls automatically, questions the caller calmly, flags scam tactics within seconds, and terminates confirmed scams with zero user stress. |
| **Anti-Scam & Fraud Intelligence Operators** (community watchdogs, bank fraud ops, cyber-defense teams) | Scammers rotate phone numbers constantly, making it difficult to collect actionable downstream artifacts (PayNow mule numbers, phishing URLs, scripts). | **Honeypot Operations Mode** engages scammers in a natural Singlish persona to waste their time while extracting and logging PayNow IDs, callback numbers, fake officer IDs, spoofed agencies, and phishing domains—backed by stereo audio recordings. |
| **Solo Builders & Telco Prototypers** | Integrating real PSTN/SIP telephony with multimodal live voice AI appears intimidating due to mobile OS restrictions, NAT/CGNAT, and audio framing complexity. | Provides an open-source, containerized, Playwright-tested blueprint bridging SIP/RTP telephony to Gemini 3.8 Live and Google Cloud. |

---

## 3. Project Objectives

1. **Real-Time Voice Defense:** Answer incoming SIP / carrier-forwarded calls with sub-second conversational voice latency using **Gemini 3.8 Live** (supporting natural caller barge-in and dual-sided live transcription).
2. **Non-Blocking Scam Scoring & Auto-Termination:** Continuously score scam probability (`0–100`), surface specific red flags, and automatically hang up confirmed scam calls via Asterisk AudioSocket without pausing conversation flow.
3. **Dual Operational Personas (One-Click Toggle):** Support instant live switching between **Scam Call Screener** (fast verification & drop) and **Honeypot Operations** (Singlish scambaiting & structured threat-intel extraction).
4. **Full Cloud Persistence & Live Observability:** Persist every call record, live transcript turn, verdict, and extracted artifact in **Cloud Firestore (`scamurai`)** and store time-aligned stereo WAV recordings (Caller left channel, AI right channel) in **Cloud Storage (`asia-southeast1`)**.
5. **Production-Ready Engineering Hygiene:** Enforce GitHub Actions CI (`bridge-tests` + Playwright E2E UI/security suite), secrets isolation (zero credentials in git), and Cloud Run operator hardening (`ALLOW_DEMO_SEED=false`, `OPERATOR_PIN` guard).

---

## 4. Assumptions & Verified Constraints

### Telephony & Mobile Platform Constraints
- **Android & iOS Sandboxing:** Consumer iOS and modern Android OS policies strictly block third-party apps from intercepting, injecting, or piping live cellular voice call audio streams directly on-device.
- **Consumer Singtel Mobile SIP Reality:** Consumer postpaid/prepaid Singtel mobile lines do **not** expose SIP credentials, SIP trunking, or direct forwarding to a raw SIP URI (`sip:user@ip`). However, Singtel supports standard GSM call forwarding (`**61*<number>#` conditional no-answer / `**21*<number>#` unconditional) to both local `+65` and international PSTN numbers.
- **Singapore IMDA Regulatory KYC:** Provisioning a local Singapore `+65` SIP DID (e.g., via Telnyx) requires identity verification and Singapore proof of address (<3 months old), introducing multi-day KYC lead time.

### Network, Cloud & AI Constraints
- **Double NAT / Residential CGNAT:** Singapore residential fiber plans (Singtel/StarHub/M1) plus Windows WSL2 NAT break naive inbound router port forwarding for SIP/RTP.
- **Cloud Run Protocol Limit:** Google Cloud Run only accepts HTTP/1.1, HTTP/2, WebSocket, and gRPC ingress—it **cannot** accept raw TCP AudioSocket connections (`port 9092`).
- **Audio Sample Rate Mismatch:** Asterisk AudioSocket streams `8 kHz` 16-bit signed linear mono PCM (`20ms` / 320-byte frames), whereas **Gemini 3.8 Live** expects `16 kHz` PCM input and outputs `24 kHz` PCM.
- **Gemini 3.8 Live SDK & Session Rules:** With `google-genai >= 3.5`, the Live WebSocket endpoint requires `http_options={"api_version": "v1beta"}`, `session.receive()` yields one turn per iteration (requiring an outer `while` loop for multi-turn calls), and background tools use `behavior="NON_BLOCKING"` with `scheduling="SILENT"`.
- **GCP Free-Tier Regional Scope:** Always Free `e2-micro` VMs are US-only (adding ~200ms+ RTT per hop from Singapore); all Scamurai cloud services (`Cloud Run`, `Firestore`, `GCS`) are instead co-located in **`asia-southeast1` (Singapore)** on Project Scamurai (`scamurai-516806`).

---

## 5. System Design & Architecture

### End-to-End Call & Data Flow

```text
Stage 1: Windows MicroSIP (1000@127.0.0.1:5060)
Stage 2: Caller Mobile -> Singtel (**61*) -> Telnyx +65 DID -> Outbound SIP Reg (:5062)
                                       │
                                       ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Laptop: WSL2 Ubuntu-24.04                                                    │
│                                                                              │
│  ┌──────────────────────────────┐     Loopback TCP :9092 (8 kHz s16le PCM)  │
│  │ Asterisk 20.6.0 (Docker)     │◄──────────────────────────────────────────┐│
│  │ • PJSIP (:5060 local /       │                                           ││
│  │          :5062 Telnyx NAT)   │     ┌──────────────────────────────────┐  ││
│  │ • FILE() Caller ID sidecar   │     │ Python Async Bridge (bridge/)    │◄─┘│
│  │ • MixMonitor backup WAV      │     │ • AudioSocket framing (0x00/01/10)│  │
│  │ • AudioSocket app            │     │ • 8k ↔ 16k/24k scipy resampling  │  │
│  └──────────────────────────────┘     │ • 20ms-clocked Stereo WAV writer │  │
│                                       │ • Gemini 3.8 Live (v1beta WSS)   │  │
│                                       └───────────┬─────────────┬────────┘  │
└───────────────────────────────────────────────────┼─────────────┼───────────┘
                                    TLS WebSocket   │             │ HTTPS (ADC)
                                                    ▼             ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│ Google Cloud — Project Scamurai (scamurai-516806 · asia-southeast1)          │
│                                                                              │
│  • Gemini Live API (gemini-3.8-live): Voice + dual transcripts + tools       │
│      - report_risk_update(risk_score, scam_category, red_flags, intel)       │
│      - finalize_verdict(verdict, risk_score, summary, should_hangup)         │
│  • Cloud Firestore (DB: scamurai): config/agent + calls/{call_id}            │
│  • Cloud Storage (gs://scamurai-recordings-516806): recordings/{id}.wav      │
│  • Cloud Run (scamurai-dashboard): FastAPI + SSE + Swiss Clarity Console     │
│      - Hardened: ALLOW_DEMO_SEED=false, OPERATOR_PIN header guard            │
└──────────────────────────────────────────────────────────────────────────────┘
```

### Component Breakdown

1. **Telephony Layer (`asterisk/`):**
   - Containerized Ubuntu 24.04 Asterisk 20.6.0 (`justbuildlah-asterisk`) with dual PJSIP transports: `[transport-udp]` (`:5060`, advertising `127.0.0.1` for local MicroSIP) and `[transport-udp-telnyx]` (`:5062`, NAT-safe outbound registration with 30s `qualify_frequency`, `rtp_symmetric=yes`, `force_rport=yes`, `rewrite_contact=yes`).
   - Runtime `.env` rendering (`scripts/start_asterisk.sh`) writes credentials into gitignored `asterisk/pjsip_telnyx.conf` included via `#tryinclude`.
   - Dialplan (`extensions.conf`) generates a per-call RFC 4122 UUID, safely records `${CALLERID(num)}` using Asterisk's native `FILE()` function (zero shell execution), starts `MixMonitor`, and connects `AudioSocket(${CALL_UUID},host.docker.internal:9092)`.

2. **Real-Time Audio & AI Bridge (`bridge/`):**
   - `audiosocket.py`: Binary wire protocol (`0x00` Hangup, `0x01` 16-byte UUID, `0x03` DTMF, `0x10` 8 kHz PCM).
   - `audio_utils.py`: High-quality `scipy.signal.resample_poly` conversion (`8 kHz → 16 kHz` input, `24 kHz → 8 kHz` output) and a 20ms-aligned `StereoWavRecorder` (Left = Caller, Right = AI) synchronized to Asterisk's inbound 50 Hz frame clock for zero drift.
   - `gemini_session.py` & `personas.py`: Manages multi-turn `gemini-3.8-live` sessions with Singapore scam-aware Screener & Honeypot prompts, immediate barge-in queue flushing (`interrupted == True`), silent non-blocking tool responses, and graceful audio drain before sending `KIND_HANGUP (0x00)` back to Asterisk.
   - `gcp_sync.py`: Reads live persona config (`config/agent`), streams transcript/risk/intel updates to Firestore `scamurai`, and uploads final stereo WAVs to GCS (with local JSON backup for resilience).

3. **Scamurai Fraud Console (`dashboard/`):**
   - FastAPI + Server-Sent Events (`/api/stream`) serving the **Swiss Clarity** high-contrast enterprise UI (`design2.html` + `dashboard.js`) on Google Cloud Run (`asia-southeast1`).
   - Displays live call inbox, Risk Score progress gauge, verdict badges, dual-speaker live transcript, red flags, extracted Threat Intel cards, and in-browser GCS WAV playback (`/api/recordings/{call_id}.wav`).
   - Hardened for live telephony with `ALLOW_DEMO_SEED=false` (`403` on `/api/demo/seed`) and `OPERATOR_PIN` enforcement (`401` without valid `X-Operator-Pin` header).

4. **Quality, CI/CD & Demo Automation (`e2e/`, `.github/workflows/ci.yml`, `demo_video/`):**
   - GitHub Actions runs `bridge/smoke_test.py` and the Playwright E2E test suite (`401` PIN rejection, PIN unlock, Screener/Honeypot toggling, WAV audio assertions) on every push and PR.

---

## 6. Implementation Plan & Current Status

| Phase | Scope & Deliverables | Status |
| :--- | :--- | :--- |
| **Phase 1: Infrastructure & Asterisk** | Update `gcloud` CLI, create Firestore DB `scamurai` and GCS bucket `scamurai-recordings-516806` in `scamurai-516806` (`asia-southeast1`), build & launch Asterisk 20 Docker container, configure GitHub CI/CD, Issues, and PRs. | **Completed** (Issues `#1`, `#3`) |
| **Phase 2: WSL2 Gemini 3.8 Live Bridge** | Build async AudioSocket server, resampler, stereo WAV recorder, `v1beta` multi-turn `gemini-3.8-live` session with `NON_BLOCKING` tools, configure Windows MicroSIP (`1000@127.0.0.1`), verify live registration and end-to-end voice calls. | **Completed** (Issue `#1`) |
| **Phase 3: Fraud Console & Cloud Run** | Design 3 interactive UI concepts, select **Design 2 (Swiss Clarity)**, grant scoped Cloud Run runtime IAM (`roles/datastore.user`, `roles/storage.objectAdmin`), deploy to Cloud Run (`asia-southeast1`), verify live Firestore + GCS sync via Playwright E2E. | **Completed** (Issues `#2`, `#3`) |
| **Phase 4: Stage 2 PSTN Trunk & Hardening** | **Part 1 (Completed):** Add Telnyx `:5062` outbound-registration transport, `FILE()` Caller ID passthrough, harden Cloud Run (`ALLOW_DEMO_SEED=false`, `OPERATOR_PIN`), verify live with Playwright & merge PR `#9`.<br>**Part 2 (Pending):** Complete Telnyx `+65` KYC/DID signup, populate `.env`, verify live mobile → Telnyx call & Singtel `**61*` conditional forwarding. | **Part 1 Done / Part 2 Pending** (Issue `#4`) |
| **Phase 5: Demo Production & Release** | Author teleprompter script (`demo_script.md`), record two real multi-turn Gemini 3.8 Live calls (Screener `100/100 SCAM` auto-hangup; Honeypot `95/100` extracting PayNow `98765432` & phishing URL), tighten pauses to `2m 42.9s`, publish `v1.0.0` GitHub Release. | **Completed** (Issue `#5`) |

---

## 7. Key Decisions That Drove the Project

| Decision Area | Initial Proposal / Alternative | Final Decision | Technical Rationale & Impact |
| :--- | :--- | :--- | :--- |
| **Mobile Call Interception** | Build an Android/iOS app to intercept cellular voice audio directly. | **Carrier GSM conditional forwarding (`**61*`) → SIP Trunk → Asterisk 20.** | Mobile OS sandboxing forbids raw cellular audio interception; Singtel consumer lines lack native SIP URI routing, so GSM forwarding to a SIP DID is the clean, universal path. |
| **NAT / CGNAT Traversal** | Expose local Asterisk via Playit.gg UDP tunnel or a Cloud VM WireGuard + iptables proxy. | **Outbound SIP Registration + Symmetric RTP** (`qualify_frequency=30`, `rtp_symmetric=yes`). | Playit.gg free tier only provides 4 randomized ports (breaking Asterisk SDP/RTP ranges); a WireGuard cloud proxy adds double-hop WAN latency and unnecessary infra. Outbound registration punches through CGNAT cleanly. |
| **AudioSocket Bridge Placement** | Point Asterisk AudioSocket TCP `:9092` directly to Google Cloud Run. | **Co-locate Python AudioSocket bridge beside Asterisk on WSL2**; connect upstream to Cloud Gemini, Firestore, and GCS over TLS. | Cloud Run does not support raw TCP ingress. Local loopback keeps unencrypted PCM off the public internet while preserving full cloud AI and cloud persistence. |
| **Phased Hackathon Gating** | Wait for Singapore `+65` IMDA KYC approval before testing end-to-end voice calls. | **Stage 1 (MicroSIP local SIP + real Gemini 3.8 Live) first; Stage 2 (Telnyx `+65` + Singtel) gated cleanly.** | Prevented multi-day carrier KYC from blocking the 3.5-hour hackathon sprint while exercising 100% of the real Asterisk, AudioSocket, Gemini, Firestore, GCS, and Cloud Run stack. |
| **UI Direction & E2E Testing** | Single ad-hoc dark UI tested manually. | **Built 3 live interactive prototypes, selected Swiss Clarity, and enforced Playwright E2E in GitHub Actions CI.** | Playwright caught a real persona-toggle race condition, verified `audio/wav` streaming, confirmed Cloud Run `403`/`401` hardening, and ensured zero regressions across PRs `#6`–`#9`. |
| **Live Call Reliability Fixes** | Assumed SDK defaults and container host networking worked out of the box. | **Pinned `api_version="v1beta"`, wrapped `session.receive()` in a continuous `while` loop, unloaded legacy `chan_sip.so`, and used explicit Docker Desktop port publishing (`5060`, `5062`, `10000–10020`).** | Resolved four real-world failure modes (HTTP 404 on Live WebSocket, single-turn cutoff after greeting, `chan_sip` port conflict, and Docker Desktop WSL2 VM network isolation). |
| **Security & Secrets Hygiene** | Open demo dashboard and static trunk config in repo. | **Gitignored `.env` + runtime-rendered `pjsip_telnyx.conf`; `FILE()` Caller ID passthrough; `ALLOW_DEMO_SEED=false` + `OPERATOR_PIN` on Cloud Run.** | Zero secrets in public git history, no dialplan shell injection surface, and safe protection before attaching a real personal mobile number. |

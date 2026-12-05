"""Scamurai Live SOC Dashboard — FastAPI backend for Cloud Run & local preview.

Reads live call state & verdicts from Cloud Firestore (with automatic local JSON fallback
when running locally or before Firestore is initialized), streams WAV audio from GCS
(or local recordings/), and toggles active AI persona (screener vs. honeypot).
"""

from __future__ import annotations

import asyncio
import hmac
import json
import logging
import os
import struct
import uuid
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

try:
    from google.cloud import firestore, storage
except Exception:
    firestore = None  # type: ignore[assignment]
    storage = None  # type: ignore[assignment]

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("scamurai.dashboard")

PROJECT_ID = os.getenv("GCP_PROJECT_ID", "scamurai-516806")
FIRESTORE_DATABASE = os.getenv("FIRESTORE_DATABASE", "scamurai")
GCS_BUCKET = os.getenv("GCS_BUCKET", "scamurai-recordings-516806")
ALLOW_DEMO_SEED = os.getenv("ALLOW_DEMO_SEED", "false").strip().lower() == "true"
OPERATOR_PIN = os.getenv("OPERATOR_PIN", "").strip()
LOCAL_RECORDINGS_DIR = Path(
    os.getenv("RECORDINGS_DIR", str(Path(__file__).resolve().parent.parent / "recordings"))
).resolve()
LOCAL_CONFIG_FILE = LOCAL_RECORDINGS_DIR / "_agent_config.json"

app = FastAPI(title="Scamurai — Live AI Scam Screener & Honeypot SOC")
STATIC_DIR = Path(__file__).resolve().parent / "static"
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


class DataStore:
    """Unified Firestore + GCS store with seamless local-file fallback."""

    def __init__(self) -> None:
        self._db = None
        self._storage = None
        self._firestore_ok = False
        self._gcs_ok = False
        self._init_gcp()

    def _init_gcp(self) -> None:
        if firestore is not None:
            try:
                self._db = firestore.Client(project=PROJECT_ID, database=FIRESTORE_DATABASE)
                self._firestore_ok = True
            except Exception as exc:
                logger.warning("Firestore init fallback to local: %s", exc)
        if storage is not None:
            try:
                self._storage = storage.Client(project=PROJECT_ID)
                self._gcs_ok = True
            except Exception as exc:
                logger.warning("GCS init fallback to local: %s", exc)

    def get_persona_mode(self) -> str:
        if self._db and self._firestore_ok:
            try:
                snap = self._db.collection("config").document("agent").get()
                if snap.exists:
                    mode = str((snap.to_dict() or {}).get("mode", "screener")).lower()
                    if mode in ("screener", "honeypot"):
                        return mode
                return "screener"
            except Exception as exc:
                logger.warning("Firestore read config failed (using local fallback): %s", exc)
                self._firestore_ok = False
        if LOCAL_CONFIG_FILE.exists():
            try:
                data = json.loads(LOCAL_CONFIG_FILE.read_text(encoding="utf-8"))
                mode = str(data.get("mode", "screener")).lower()
                if mode in ("screener", "honeypot"):
                    return mode
            except Exception:
                pass
        return os.getenv("DEFAULT_PERSONA", "screener")

    def set_persona_mode(self, mode: Literal["screener", "honeypot"]) -> dict[str, Any]:
        payload = {
            "mode": mode,
            "updated_at": datetime.now(timezone.utc).isoformat(),
        }
        persisted = "local"
        if self._db and self._firestore_ok:
            try:
                self._db.collection("config").document("agent").set(payload, merge=True)
                persisted = "firestore"
            except Exception as exc:
                logger.warning("Firestore write config failed (using local fallback): %s", exc)
                self._firestore_ok = False
        try:
            LOCAL_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
            LOCAL_CONFIG_FILE.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except Exception:
            pass
        return {**payload, "storage": persisted}

    def list_calls(self, limit: int = 30) -> list[dict[str, Any]]:
        calls: list[dict[str, Any]] = []
        if self._db and self._firestore_ok:
            try:
                query = (
                    self._db.collection("calls")
                    .order_by("started_at", direction=firestore.Query.DESCENDING)
                    .limit(limit)
                )
                for doc in query.stream():
                    data = doc.to_dict() or {}
                    data.setdefault("call_id", doc.id)
                    calls.append(data)
                return calls
            except Exception as exc:
                logger.warning("Firestore list_calls failed (using local fallback): %s", exc)
                self._firestore_ok = False

        if LOCAL_RECORDINGS_DIR.exists():
            for path in LOCAL_RECORDINGS_DIR.glob("*.json"):
                if path.name.startswith("_"):
                    continue
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    calls.append(data)
                except Exception:
                    continue
            calls.sort(key=lambda c: str(c.get("started_at", "")), reverse=True)
        return calls[:limit]

    def save_call(self, call_doc: dict[str, Any]) -> None:
        call_id = str(call_doc["call_id"])
        if self._db and self._firestore_ok:
            try:
                self._db.collection("calls").document(call_id).set(call_doc, merge=True)
            except Exception as exc:
                logger.warning("Firestore save_call failed: %s", exc)
                self._firestore_ok = False
        LOCAL_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
        (LOCAL_RECORDINGS_DIR / f"{call_id}.json").write_text(
            json.dumps(call_doc, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    def upload_recording_bytes(self, call_id: str, data: bytes) -> str | None:
        safe_id = "".join(c for c in call_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            return None
        if self._storage and self._gcs_ok:
            try:
                blob = self._storage.bucket(GCS_BUCKET).blob(f"recordings/{safe_id}.wav")
                blob.upload_from_string(data, content_type="audio/wav")
                return f"gs://{GCS_BUCKET}/recordings/{safe_id}.wav"
            except Exception as exc:
                logger.warning("GCS upload failed for %s: %s", safe_id, exc)
        return None

    def get_recording_bytes(self, call_id: str) -> bytes | None:
        # Sanitize call_id to prevent path traversal
        safe_id = "".join(c for c in call_id if c.isalnum() or c in ("-", "_"))
        if not safe_id:
            return None

        if self._storage and self._gcs_ok:
            try:
                blob = self._storage.bucket(GCS_BUCKET).blob(f"recordings/{safe_id}.wav")
                if blob.exists():
                    return blob.download_as_bytes()
            except Exception as exc:
                logger.warning("GCS fetch failed for %s: %s", safe_id, exc)

        local_wav = LOCAL_RECORDINGS_DIR / f"{safe_id}.wav"
        if local_wav.exists():
            return local_wav.read_bytes()
        return None


store = DataStore()


class PersonaRequest(BaseModel):
    mode: Literal["screener", "honeypot"]


@app.get("/", response_class=HTMLResponse)
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "design2.html")


@app.get("/design/{variant}", response_class=HTMLResponse)
async def design_variant(variant: int) -> FileResponse:
    if variant not in (1, 2, 3):
        raise HTTPException(status_code=404, detail="Design variant must be 1, 2, or 3")
    return FileResponse(STATIC_DIR / f"design{variant}.html")


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "project_id": PROJECT_ID,
        "gcs_bucket": GCS_BUCKET,
        "firestore_connected": store._firestore_ok,
        "gcs_connected": store._gcs_ok,
        "allow_demo_seed": ALLOW_DEMO_SEED,
        "pin_required": bool(OPERATOR_PIN),
    }


@app.get("/api/config")
async def get_config() -> dict[str, Any]:
    mode = await asyncio.to_thread(store.get_persona_mode)
    return {
        "mode": mode,
        "project_id": PROJECT_ID,
        "gcs_bucket": GCS_BUCKET,
        "firestore_connected": store._firestore_ok,
        "allow_demo_seed": ALLOW_DEMO_SEED,
        "pin_required": bool(OPERATOR_PIN),
    }


@app.post("/api/config/persona")
async def set_persona(
    req: PersonaRequest,
    x_operator_pin: str | None = Header(default=None),
) -> dict[str, Any]:
    if OPERATOR_PIN:
        provided = (x_operator_pin or "").strip()
        if not hmac.compare_digest(provided, OPERATOR_PIN):
            raise HTTPException(status_code=401, detail="Valid Operator PIN required to switch persona mode")
    return await asyncio.to_thread(store.set_persona_mode, req.mode)


@app.get("/api/calls")
async def get_calls(limit: int = 30) -> dict[str, Any]:
    calls = await asyncio.to_thread(store.list_calls, limit)
    mode = await asyncio.to_thread(store.get_persona_mode)
    return {
        "mode": mode,
        "calls": calls,
        "firestore_connected": store._firestore_ok,
        "allow_demo_seed": ALLOW_DEMO_SEED,
        "pin_required": bool(OPERATOR_PIN),
    }


@app.get("/api/recordings/{call_id}.wav")
async def stream_recording(call_id: str) -> Response:
    audio = await asyncio.to_thread(store.get_recording_bytes, call_id)
    if audio is None:
        raise HTTPException(status_code=404, detail="Recording not found")
    return Response(
        content=audio,
        media_type="audio/wav",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/stream")
async def sse_stream(request: Request) -> StreamingResponse:
    """Server-Sent Events stream pushing live call updates & persona changes."""

    async def event_generator():
        last_fingerprint = ""
        while True:
            if await request.is_disconnected():
                break
            calls = await asyncio.to_thread(store.list_calls, 25)
            mode = await asyncio.to_thread(store.get_persona_mode)
            payload = {
                "mode": mode,
                "calls": calls,
                "firestore_connected": store._firestore_ok,
                "allow_demo_seed": ALLOW_DEMO_SEED,
                "pin_required": bool(OPERATOR_PIN),
            }
            serialized = json.dumps(payload, ensure_ascii=False)
            if serialized != last_fingerprint:
                last_fingerprint = serialized
                yield f"data: {serialized}\n\n"
            else:
                yield ": keepalive\n\n"
            await asyncio.sleep(1.0)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@app.post("/api/demo/seed")
async def seed_demo_call() -> dict[str, Any]:
    """Create a realistic Singapore scam call + short playable WAV for E2E & UI verification."""
    if not ALLOW_DEMO_SEED:
        raise HTTPException(status_code=403, detail="Demo seeding is disabled in production")
    now = datetime.now(timezone.utc).isoformat()
    call_id = f"demo-{uuid.uuid4().hex[:8]}"
    mode = await asyncio.to_thread(store.get_persona_mode)

    # Synthesize a tiny 1-second 440Hz/880Hz stereo WAV so browser <audio> playback works cleanly
    LOCAL_RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    wav_path = LOCAL_RECORDINGS_DIR / f"{call_id}.wav"
    import math

    with wave.open(str(wav_path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(8000)
        frames = bytearray()
        for i in range(8000):
            left = int(4000 * math.sin(2 * math.pi * 440 * i / 8000))
            right = int(4000 * math.sin(2 * math.pi * 660 * i / 8000))
            frames.extend(struct.pack("<hh", left, right))
        wf.writeframes(bytes(frames))

    gcs_uri = await asyncio.to_thread(store.upload_recording_bytes, call_id, wav_path.read_bytes())

    if mode == "honeypot":
        doc = {
            "call_id": call_id,
            "mode": "honeypot",
            "caller": "+65 8123 4567 (Singtel Forwarded)",
            "status": "completed",
            "verdict": "SCAM",
            "risk_score": 96,
            "scam_category": "SingPost Parcel Customs Scam",
            "summary": "Caller impersonated SingPost customs officer demanding urgent PayNow transfer and phishing link submission. Honeypot extracted PayNow mobile and spoofed URL.",
            "red_flags": [
                "Demanded urgent SGD 480 customs clearance fee",
                "Provided unofficial non-gov phishing domain",
                "Requested PayNow to personal mobile number",
            ],
            "extracted_intel": {
                "spoofed_agency": "SingPost / ICA Customs",
                "caller_name": "Officer Jason Lim",
                "staff_id": "SP-88412",
                "paynow_or_bank": "+65 9876 5432 (Personal PayNow)",
                "phishing_url": "singpost-clearance-sg.example",
            },
            "transcript": [
                {"speaker": "ai", "text": "Hello? Yes, who is this?", "ts": now},
                {"speaker": "caller", "text": "This is Officer Jason Lim from SingPost Customs. Your parcel has illegal items and will be seized unless you pay $480 immediately.", "ts": now},
                {"speaker": "ai", "text": "Alamak! Wait ah, let me grab a pen. Which PayNow number and website must I use?", "ts": now},
                {"speaker": "caller", "text": "Go to singpost-clearance-sg.example and PayNow 9876 5432 right now, my staff ID is SP-88412.", "ts": now},
                {"speaker": "ai", "text": "Oh wait, someone knocking on my door, I call you back later bye!", "ts": now},
            ],
            "started_at": now,
            "updated_at": now,
            "ended_at": now,
            "duration_sec": 34.2,
            "recording_object": f"recordings/{call_id}.wav",
            "recording_gcs_uri": gcs_uri,
        }
    else:
        doc = {
            "call_id": call_id,
            "mode": "screener",
            "caller": "+65 6999 0123 (Spoofed MAS)",
            "status": "completed",
            "verdict": "SCAM",
            "risk_score": 94,
            "scam_category": "Gov Official Impersonation (MAS/SPF)",
            "summary": "Caller impersonated Monetary Authority of Singapore claiming bank accounts were linked to money laundering and demanded transfer to a safety account.",
            "red_flags": [
                "Impersonated MAS Anti-Money Laundering officer",
                "Threatened immediate arrest warrant",
                "Demanded transfer to a government 'safety account'",
            ],
            "extracted_intel": {
                "spoofed_agency": "Monetary Authority of Singapore (MAS)",
                "caller_name": "Inspector David Tan",
                "callback_number": "+65 6999 0123",
            },
            "transcript": [
                {"speaker": "ai", "text": "Hello, this is Scamurai call screening. May I know who is calling and the purpose of your call?", "ts": now},
                {"speaker": "caller", "text": "This is Inspector David Tan from MAS. Your DBS account is implicated in money laundering. Transfer funds to our safety account now or face arrest.", "ts": now},
                {"speaker": "ai", "text": "This call has been flagged as a suspected scam and logged. Goodbye.", "ts": now},
            ],
            "started_at": now,
            "updated_at": now,
            "ended_at": now,
            "duration_sec": 18.6,
            "recording_object": f"recordings/{call_id}.wav",
            "recording_gcs_uri": gcs_uri,
        }

    await asyncio.to_thread(store.save_call, doc)
    return doc

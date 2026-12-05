"""Google Cloud Firestore & Cloud Storage synchronization for live call state and recordings."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from google.cloud import firestore, storage

logger = logging.getLogger("justbuildlah.gcp_sync")


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class GcpSync:
    """Handles Firestore live state updates, persona config reads, and GCS WAV uploads.

    Degrades gracefully to local JSON persistence if Firestore/GCS is temporarily unavailable.
    """

    def __init__(self) -> None:
        self.project_id = os.getenv("GCP_PROJECT_ID", "scamurai-516806")
        self.firestore_db = os.getenv("FIRESTORE_DATABASE", "scamurai")
        self.bucket_name = os.getenv("GCS_BUCKET", "scamurai-recordings-516806")
        self.default_mode = os.getenv("DEFAULT_PERSONA", "screener")
        self.local_dir = Path(os.getenv("RECORDINGS_DIR", "../recordings")).resolve()
        self.local_dir.mkdir(parents=True, exist_ok=True)

        self._db: firestore.Client | None = None
        self._storage: storage.Client | None = None
        self._init_clients()

    def _init_clients(self) -> None:
        try:
            self._db = firestore.Client(project=self.project_id, database=self.firestore_db)
            logger.info("Firestore client ready (project=%s, db=%s)", self.project_id, self.firestore_db)
        except Exception as exc:
            logger.warning("Firestore unavailable (will retry/fallback locally): %s", exc)
            self._db = None

        try:
            self._storage = storage.Client(project=self.project_id)
            logger.info("GCS client ready (bucket=%s)", self.bucket_name)
        except Exception as exc:
            logger.warning("GCS unavailable (recordings stay local): %s", exc)
            self._storage = None

    def _get_persona_sync(self) -> str:
        if not self._db:
            return self.default_mode
        try:
            snap = self._db.collection("config").document("agent").get()
            if snap.exists:
                data = snap.to_dict() or {}
                mode = str(data.get("mode", self.default_mode)).lower()
                if mode in ("screener", "honeypot"):
                    return mode
        except Exception as exc:
            logger.warning("Failed reading config/agent from Firestore: %s", exc)
        return self.default_mode

    async def get_active_persona(self) -> str:
        return await asyncio.to_thread(self._get_persona_sync)

    def _set_call_doc_sync(self, call_id: str, payload: dict[str, Any], merge: bool = True) -> None:
        if self._db:
            try:
                self._db.collection("calls").document(call_id).set(payload, merge=merge)
            except Exception as exc:
                logger.warning("Firestore write failed for call %s: %s", call_id, exc)
        # Always mirror locally for hackathon resilience
        local_meta = self.local_dir / f"{call_id}.json"
        existing: dict[str, Any] = {}
        if merge and local_meta.exists():
            try:
                existing = json.loads(local_meta.read_text(encoding="utf-8"))
            except Exception:
                existing = {}
        existing.update(payload)
        local_meta.write_text(json.dumps(existing, indent=2, ensure_ascii=False), encoding="utf-8")

    async def start_call(self, call_id: str, mode: str, caller: str = "Unknown") -> None:
        doc = {
            "call_id": call_id,
            "mode": mode,
            "caller": caller,
            "status": "live",
            "verdict": "ANALYZING",
            "risk_score": 0,
            "scam_category": "Analyzing...",
            "red_flags": [],
            "extracted_intel": {},
            "summary": "",
            "transcript": [],
            "started_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
            "ended_at": None,
            "duration_sec": 0.0,
            "recording_object": None,
            "recording_gcs_uri": None,
        }
        await asyncio.to_thread(self._set_call_doc_sync, call_id, doc, False)

    async def update_call(self, call_id: str, fields: dict[str, Any]) -> None:
        fields = {**fields, "updated_at": utc_now_iso()}
        await asyncio.to_thread(self._set_call_doc_sync, call_id, fields, True)

    def _upload_wav_sync(self, call_id: str, wav_path: Path) -> tuple[str | None, str | None]:
        if not self._storage or not wav_path.exists():
            return None, None
        object_name = f"recordings/{call_id}.wav"
        try:
            bucket = self._storage.bucket(self.bucket_name)
            blob = bucket.blob(object_name)
            blob.upload_from_filename(str(wav_path), content_type="audio/wav")
            gcs_uri = f"gs://{self.bucket_name}/{object_name}"
            logger.info("Uploaded recording to %s", gcs_uri)
            return object_name, gcs_uri
        except Exception as exc:
            logger.warning("GCS upload failed for %s: %s", wav_path, exc)
            return None, None

    async def finish_call(
        self,
        call_id: str,
        wav_path: Path,
        duration_sec: float,
        final_fields: dict[str, Any],
    ) -> None:
        obj_name, gcs_uri = await asyncio.to_thread(self._upload_wav_sync, call_id, wav_path)
        payload = {
            **final_fields,
            "status": "completed",
            "ended_at": utc_now_iso(),
            "updated_at": utc_now_iso(),
            "duration_sec": duration_sec,
            "recording_object": obj_name,
            "recording_gcs_uri": gcs_uri,
        }
        await asyncio.to_thread(self._set_call_doc_sync, call_id, payload, True)

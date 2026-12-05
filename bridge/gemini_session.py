"""Gemini 3.8 Live bidirectional audio session with non-blocking scam analysis tools."""

from __future__ import annotations

import asyncio
import logging
import os
from dataclasses import dataclass, field
from typing import Any, Callable, Awaitable

from google import genai
from google.genai import types

from audio_utils import resample_24k_to_8k, resample_8k_to_16k
from gcp_sync import utc_now_iso
from personas import PERSONAS, PersonaMode

logger = logging.getLogger("justbuildlah.gemini")


def _build_tools() -> list[types.Tool]:
    report_risk = types.FunctionDeclaration(
        name="report_risk_update",
        description=(
            "Report live scam risk assessment, detected red flags, and extracted "
            "threat intelligence mid-call without interrupting the conversation."
        ),
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "risk_score": {
                    "type": "INTEGER",
                    "description": "Current scam probability score from 0 (safe) to 100 (confirmed scam).",
                },
                "scam_category": {
                    "type": "STRING",
                    "description": "Short label, e.g. 'Gov Official Impersonation (MAS/SPF)', 'Bank OTP Fraud', 'SingPost Parcel Scam', 'Legitimate Call', 'Unknown'.",
                },
                "red_flags": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"},
                    "description": "Concrete suspicious indicators heard so far.",
                },
                "extracted_intel": {
                    "type": "OBJECT",
                    "description": "Key-value pairs of extracted scammer details (e.g. spoofed_agency, officer_name, staff_id, callback_number, paynow_or_bank, phishing_url).",
                    "properties": {
                        "spoofed_agency": {"type": "STRING"},
                        "caller_name": {"type": "STRING"},
                        "staff_id": {"type": "STRING"},
                        "callback_number": {"type": "STRING"},
                        "paynow_or_bank": {"type": "STRING"},
                        "phishing_url": {"type": "STRING"},
                        "notes": {"type": "STRING"},
                    },
                },
            },
            "required": ["risk_score", "scam_category"],
        },
    )

    finalize_verdict = types.FunctionDeclaration(
        name="finalize_verdict",
        description=(
            "Record the final scam verdict and optionally signal the phone bridge "
            "to hang up after your current spoken closing line finishes."
        ),
        behavior="NON_BLOCKING",
        parameters={
            "type": "OBJECT",
            "properties": {
                "verdict": {
                    "type": "STRING",
                    "description": "One of: SCAM, SUSPICIOUS, LEGIT",
                },
                "risk_score": {
                    "type": "INTEGER",
                    "description": "Final risk score from 0 to 100.",
                },
                "scam_category": {"type": "STRING"},
                "summary": {
                    "type": "STRING",
                    "description": "Concise 1-2 sentence summary of why this verdict was reached.",
                },
                "red_flags": {
                    "type": "ARRAY",
                    "items": {"type": "STRING"},
                },
                "extracted_intel": {
                    "type": "OBJECT",
                    "properties": {
                        "spoofed_agency": {"type": "STRING"},
                        "caller_name": {"type": "STRING"},
                        "staff_id": {"type": "STRING"},
                        "callback_number": {"type": "STRING"},
                        "paynow_or_bank": {"type": "STRING"},
                        "phishing_url": {"type": "STRING"},
                        "notes": {"type": "STRING"},
                    },
                },
                "should_hangup": {
                    "type": "BOOLEAN",
                    "description": "True to hang up the call right after finishing your closing sentence.",
                },
            },
            "required": ["verdict", "risk_score", "summary"],
        },
    )

    return [types.Tool(function_declarations=[report_risk, finalize_verdict])]


@dataclass
class CallState:
    call_id: str
    mode: str
    risk_score: int = 0
    verdict: str = "ANALYZING"
    scam_category: str = "Analyzing..."
    summary: str = ""
    red_flags: list[str] = field(default_factory=list)
    extracted_intel: dict[str, str] = field(default_factory=dict)
    transcript: list[dict[str, str]] = field(default_factory=list)
    hangup_requested: bool = False

    def merge_red_flags(self, flags: list[str] | None) -> None:
        if not flags:
            return
        seen = set(self.red_flags)
        for item in flags:
            text = str(item).strip()
            if text and text not in seen:
                self.red_flags.append(text)
                seen.add(text)

    def merge_intel(self, intel: dict[str, Any] | None) -> None:
        if not isinstance(intel, dict):
            return
        for k, v in intel.items():
            if v is not None and str(v).strip():
                self.extracted_intel[str(k)] = str(v).strip()

    def append_transcript(self, speaker: str, text: str) -> bool:
        cleaned = text.strip()
        if not cleaned:
            return False
        # Coalesce streaming chunks from the same speaker into a single live turn
        if self.transcript and self.transcript[-1]["speaker"] == speaker:
            sep = "" if cleaned.startswith((".", ",", "?", "!", "'")) else " "
            self.transcript[-1]["text"] = (self.transcript[-1]["text"] + sep + cleaned).strip()
            self.transcript[-1]["ts"] = utc_now_iso()
        else:
            self.transcript.append(
                {"speaker": speaker, "text": cleaned, "ts": utc_now_iso()}
            )
        return True

    def to_firestore_fields(self) -> dict[str, Any]:
        return {
            "mode": self.mode,
            "risk_score": self.risk_score,
            "verdict": self.verdict,
            "scam_category": self.scam_category,
            "summary": self.summary,
            "red_flags": self.red_flags,
            "extracted_intel": self.extracted_intel,
            "transcript": self.transcript,
        }


class GeminiLiveCallSession:
    """Manages one live phone call session against Gemini 3.8 Live."""

    def __init__(
        self,
        call_id: str,
        mode: PersonaMode,
        on_ai_audio_8k: Callable[[bytes], None],
        on_barge_in: Callable[[], None],
        on_state_update: Callable[[dict[str, Any]], Awaitable[None]],
        on_request_hangup: Callable[[], None],
    ) -> None:
        self.call_id = call_id
        self.mode: PersonaMode = mode if mode in PERSONAS else "screener"
        self.state = CallState(call_id=call_id, mode=self.mode)
        self._on_ai_audio_8k = on_ai_audio_8k
        self._on_barge_in = on_barge_in
        self._on_state_update = on_state_update
        self._on_request_hangup = on_request_hangup

        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError("GEMINI_API_KEY is not set in environment or .env")
        self._client = genai.Client(
            api_key=api_key,
            http_options={"api_version": "v1beta"},
        )
        self._model = os.getenv("GEMINI_LIVE_MODEL", "gemini-3.8-live")
        self._input_queue: asyncio.Queue[bytes | None] = asyncio.Queue(maxsize=200)
        self._stop_event = asyncio.Event()

    def push_caller_audio_8k(self, pcm_8k: bytes) -> None:
        if self._stop_event.is_set():
            return
        try:
            self._input_queue.put_nowait(pcm_8k)
        except asyncio.QueueFull:
            try:
                self._input_queue.get_nowait()
                self._input_queue.put_nowait(pcm_8k)
            except asyncio.QueueEmpty:
                pass

    def stop(self) -> None:
        self._stop_event.set()
        try:
            self._input_queue.put_nowait(None)
        except asyncio.QueueFull:
            pass

    async def run(self) -> None:
        persona = PERSONAS[self.mode]
        config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            system_instruction=types.Content(
                parts=[types.Part(text=persona["system_instruction"])]
            ),
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name=persona["voice"]
                    )
                )
            ),
            input_audio_transcription=types.AudioTranscriptionConfig(),
            output_audio_transcription=types.AudioTranscriptionConfig(),
            tools=_build_tools(),
        )

        logger.info("[%s] Connecting to %s (mode=%s)", self.call_id, self._model, self.mode)
        async with self._client.aio.live.connect(model=self._model, config=config) as session:
            # Trigger natural phone-pickup greeting immediately
            await session.send_client_content(
                turns=types.Content(
                    role="user",
                    parts=[types.Part(text=persona["greeting_prompt"])],
                ),
                turn_complete=True,
            )

            sender_task = asyncio.create_task(self._send_loop(session))
            receiver_task = asyncio.create_task(self._receive_loop(session))
            try:
                done, pending = await asyncio.wait(
                    {sender_task, receiver_task},
                    return_when=asyncio.FIRST_COMPLETED,
                )
                for task in pending:
                    task.cancel()
                for task in done:
                    if not task.cancelled() and task.exception():
                        logger.error("[%s] Gemini task error: %s", self.call_id, task.exception())
            finally:
                self._stop_event.set()

    async def _send_loop(self, session: Any) -> None:
        # Buffer ~100ms (5 x 20ms frames = 1600 bytes @ 8kHz) before upsampling & sending
        buf = bytearray()
        while not self._stop_event.is_set():
            chunk = await self._input_queue.get()
            if chunk is None:
                break
            buf.extend(chunk)
            if len(buf) >= 1600:
                pcm_16k = resample_8k_to_16k(bytes(buf))
                buf.clear()
                await session.send_realtime_input(
                    audio=types.Blob(data=pcm_16k, mime_type="audio/pcm;rate=16000")
                )

    async def _receive_loop(self, session: Any) -> None:
        while not self._stop_event.is_set():
            async for message in session.receive():
                if self._stop_event.is_set():
                    return

                dirty = False
                content = getattr(message, "server_content", None)
                if content:
                    if getattr(content, "interrupted", False) is True:
                        logger.info("[%s] Caller barge-in detected; flushing playback queue", self.call_id)
                        self._on_barge_in()

                    model_turn = getattr(content, "model_turn", None)
                    if model_turn and getattr(model_turn, "parts", None):
                        for part in model_turn.parts:
                            inline_data = getattr(part, "inline_data", None)
                            if inline_data and inline_data.data:
                                pcm_8k = resample_24k_to_8k(inline_data.data)
                                if pcm_8k:
                                    self._on_ai_audio_8k(pcm_8k)

                    in_tx = getattr(content, "input_transcription", None)
                    if in_tx and getattr(in_tx, "text", None):
                        if self.state.append_transcript("caller", in_tx.text):
                            logger.info("[%s] CALLER: %s", self.call_id, in_tx.text.strip())
                            dirty = True

                    out_tx = getattr(content, "output_transcription", None)
                    if out_tx and getattr(out_tx, "text", None):
                        if self.state.append_transcript("ai", out_tx.text):
                            logger.info("[%s] AI: %s", self.call_id, out_tx.text.strip())
                            dirty = True

                    if getattr(content, "turn_complete", False) and self.state.hangup_requested:
                        logger.info("[%s] Closing turn finished after verdict -> requesting hangup", self.call_id)
                        self._on_request_hangup()

                tool_call = getattr(message, "tool_call", None)
                if tool_call and getattr(tool_call, "function_calls", None):
                    responses: list[types.FunctionResponse] = []
                    for call in tool_call.function_calls:
                        args = dict(call.args or {})
                        logger.info("[%s] Tool call %s(%s)", self.call_id, call.name, args)

                        if call.name == "report_risk_update":
                            if "risk_score" in args:
                                self.state.risk_score = max(0, min(100, int(args["risk_score"])))
                            if args.get("scam_category"):
                                self.state.scam_category = str(args["scam_category"])
                            self.state.merge_red_flags(args.get("red_flags"))
                            self.state.merge_intel(args.get("extracted_intel"))
                            if self.state.verdict == "ANALYZING" and self.state.risk_score >= 70:
                                self.state.verdict = "SUSPICIOUS"
                            dirty = True
                            responses.append(
                                types.FunctionResponse(
                                    id=call.id,
                                    name=call.name,
                                    response={"status": "logged"},
                                    scheduling="SILENT",
                                )
                            )

                        elif call.name == "finalize_verdict":
                            self.state.verdict = str(args.get("verdict", "SUSPICIOUS")).upper()
                            if "risk_score" in args:
                                self.state.risk_score = max(0, min(100, int(args["risk_score"])))
                            if args.get("scam_category"):
                                self.state.scam_category = str(args["scam_category"])
                            if args.get("summary"):
                                self.state.summary = str(args["summary"])
                            self.state.merge_red_flags(args.get("red_flags"))
                            self.state.merge_intel(args.get("extracted_intel"))
                            if args.get("should_hangup", True):
                                self.state.hangup_requested = True
                            dirty = True
                            responses.append(
                                types.FunctionResponse(
                                    id=call.id,
                                    name=call.name,
                                    response={"status": "verdict_recorded"},
                                    scheduling="SILENT",
                                )
                            )

                    if responses:
                        await session.send_tool_response(function_responses=responses)

                if dirty:
                    await self._on_state_update(self.state.to_firestore_fields())

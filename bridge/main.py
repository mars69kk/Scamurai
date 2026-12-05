"""JustBuildLah WSL2 AudioSocket <-> Gemini 3.8 Live Bridge Server.

Listens on TCP 0.0.0.0:9092 for incoming Asterisk AudioSocket connections,
bridges bidirectional audio to Gemini 3.8 Live, records time-aligned stereo WAVs,
and syncs live transcripts, risk scores, intel, and recordings to Firestore + GCS.
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from pathlib import Path

from dotenv import load_dotenv

from audio_utils import StereoWavRecorder
from audiosocket import (
    FRAME_BYTES_8K_20MS,
    KIND_AUDIO_8K,
    KIND_DTMF,
    KIND_ERROR,
    KIND_HANGUP,
    KIND_UUID,
    SILENCE_8K_20MS,
    pack_audio_8k,
    pack_hangup,
    read_frame,
)
from gcp_sync import GcpSync
from gemini_session import GeminiLiveCallSession
from personas import PersonaMode

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger("justbuildlah.bridge")


class AudioSocketCallHandler:
    def __init__(
        self,
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
        gcp: GcpSync,
    ) -> None:
        self.reader = reader
        self.writer = writer
        self.gcp = gcp
        self.outbound_pcm = bytearray()
        self.hangup_after_drain = False
        self.call_id = str(uuid.uuid4())
        self.peer = writer.get_extra_info("peername")

    def enqueue_ai_audio(self, pcm_8k: bytes) -> None:
        self.outbound_pcm.extend(pcm_8k)

    def flush_ai_audio(self) -> None:
        self.outbound_pcm.clear()

    def request_hangup(self) -> None:
        self.hangup_after_drain = True

    def _pop_20ms_ai_frame(self) -> bytes:
        if len(self.outbound_pcm) >= FRAME_BYTES_8K_20MS:
            frame = bytes(self.outbound_pcm[:FRAME_BYTES_8K_20MS])
            del self.outbound_pcm[:FRAME_BYTES_8K_20MS]
            return frame
        if self.outbound_pcm:
            rem = bytes(self.outbound_pcm)
            self.outbound_pcm.clear()
            return rem + b"\x00" * (FRAME_BYTES_8K_20MS - len(rem))
        return SILENCE_8K_20MS

    async def handle(self) -> None:
        logger.info("New AudioSocket connection from %s", self.peer)

        # First frame from Asterisk should be KIND_UUID (0x01)
        first = await read_frame(self.reader)
        if first is None:
            logger.warning("AudioSocket closed before UUID handshake")
            return

        initial_audio: bytes | None = None
        if first.kind == KIND_UUID:
            self.call_id = first.as_uuid()
        elif first.kind == KIND_AUDIO_8K:
            initial_audio = first.payload

        mode_str = await self.gcp.get_active_persona()
        mode: PersonaMode = "honeypot" if mode_str == "honeypot" else "screener"

        # Read real PSTN / SIP Caller ID written by Asterisk dialplan sidecar if available
        caller_id = "SIP Caller"
        caller_file = self.gcp.local_dir / f"{self.call_id}.caller"
        if caller_file.exists():
            try:
                raw_cid = caller_file.read_text(encoding="utf-8", errors="ignore").strip()
                if raw_cid:
                    caller_id = raw_cid
            finally:
                try:
                    caller_file.unlink()
                except Exception:
                    pass

        logger.info("[%s] Starting call (mode=%s, caller=%s)", self.call_id, mode, caller_id)

        wav_path = self.gcp.local_dir / f"{self.call_id}.wav"
        recorder = StereoWavRecorder(wav_path)
        await self.gcp.start_call(self.call_id, mode=mode, caller=caller_id)

        # Coalesce rapid Firestore writes cleanly
        sync_lock = asyncio.Lock()

        async def on_state_update(fields: dict) -> None:
            async with sync_lock:
                await self.gcp.update_call(self.call_id, fields)

        gemini = GeminiLiveCallSession(
            call_id=self.call_id,
            mode=mode,
            on_ai_audio_8k=self.enqueue_ai_audio,
            on_barge_in=self.flush_ai_audio,
            on_state_update=on_state_update,
            on_request_hangup=self.request_hangup,
        )

        def _log_gemini_done(task: asyncio.Task) -> None:
            if not task.cancelled() and task.exception():
                logger.error("[%s] Gemini session failed: %s", self.call_id, task.exception(), exc_info=task.exception())

        gemini_task = asyncio.create_task(gemini.run())
        gemini_task.add_done_callback(_log_gemini_done)
        drain_silence_ticks = 0

        try:
            if initial_audio:
                gemini.push_caller_audio_8k(initial_audio)
                ai_chunk = self._pop_20ms_ai_frame()
                recorder.write_pair(initial_audio, ai_chunk)
                self.writer.write(pack_audio_8k(ai_chunk))
                await self.writer.drain()

            while True:
                frame = await read_frame(self.reader)
                if frame is None:
                    logger.info("[%s] AudioSocket EOF (caller hung up)", self.call_id)
                    break

                if frame.kind == KIND_HANGUP:
                    logger.info("[%s] Received Asterisk HANGUP frame", self.call_id)
                    break

                if frame.kind == KIND_ERROR:
                    logger.error("[%s] AudioSocket error frame: %s", self.call_id, frame.payload.hex())
                    break

                if frame.kind == KIND_DTMF:
                    digit = frame.payload.decode("ascii", errors="ignore")
                    logger.info("[%s] Caller pressed DTMF: %s", self.call_id, digit)
                    continue

                if frame.kind == KIND_AUDIO_8K:
                    caller_pcm = frame.payload
                    gemini.push_caller_audio_8k(caller_pcm)

                    # Use Asterisk's steady 20ms inbound tick to pace outbound AI audio & stereo WAV
                    ai_frame = self._pop_20ms_ai_frame()
                    recorder.write_pair(caller_pcm, ai_frame)

                    if ai_frame != SILENCE_8K_20MS:
                        self.writer.write(pack_audio_8k(ai_frame))
                        await self.writer.drain()
                        drain_silence_ticks = 0
                    elif self.hangup_after_drain:
                        drain_silence_ticks += 1
                        # Wait ~0.6s of silence after closing sentence finishes before hanging up
                        if drain_silence_ticks >= 30:
                            logger.info("[%s] Outbound audio drained -> sending HANGUP to Asterisk", self.call_id)
                            self.writer.write(pack_hangup())
                            await self.writer.drain()
                            break
        except Exception as exc:
            logger.exception("[%s] Error during AudioSocket call: %s", self.call_id, exc)
        finally:
            gemini.stop()
            gemini_task.cancel()
            try:
                await gemini_task
            except (asyncio.CancelledError, Exception):
                pass

            recorder.close()
            try:
                self.writer.close()
                await self.writer.wait_closed()
            except Exception:
                pass

            final_fields = gemini.state.to_firestore_fields()
            if final_fields["verdict"] == "ANALYZING":
                final_fields["verdict"] = (
                    "SCAM" if final_fields["risk_score"] >= 70
                    else "SUSPICIOUS" if final_fields["risk_score"] >= 40
                    else "LEGIT"
                )
            await self.gcp.finish_call(
                call_id=self.call_id,
                wav_path=wav_path,
                duration_sec=recorder.duration_seconds,
                final_fields=final_fields,
            )
            logger.info(
                "[%s] Call finished | duration=%.1fs | verdict=%s | risk=%d | wav=%s",
                self.call_id,
                recorder.duration_seconds,
                final_fields["verdict"],
                final_fields["risk_score"],
                wav_path,
            )


async def main() -> None:
    env_path = Path(__file__).resolve().parent.parent / ".env"
    load_dotenv(env_path)

    host = os.getenv("AUDIOSOCKET_HOST", "0.0.0.0")
    port = int(os.getenv("AUDIOSOCKET_PORT", "9092"))
    gcp = GcpSync()

    async def handle_client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        handler = AudioSocketCallHandler(reader, writer, gcp)
        await handler.handle()

    server = await asyncio.start_server(handle_client, host, port)
    logger.info("JustBuildLah AudioSocket Bridge listening on %s:%d", host, port)
    async with server:
        await server.serve_forever()


if __name__ == "__main__":
    asyncio.run(main())

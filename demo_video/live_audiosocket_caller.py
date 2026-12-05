"""Real AudioSocket client that places a live voice call into our WSL2 Scamurai bridge.

Sends a valid RFC 4122 UUID frame (0x01) followed by steady 20ms 8 kHz s16le PCM frames (0x10)
to 127.0.0.1:9092, waits for Gemini 3.8 Live to speak and finish each turn, plays each
pre-recorded scammer turn at real-time 20ms pacing, and writes a JSON manifest containing
the real call_id, start/end offsets, and path to the bridge's stereo WAV recording.
"""

from __future__ import annotations

import asyncio
import json
import math
import struct
import sys
import time
import uuid
import wave
from pathlib import Path

import numpy as np
from scipy.signal import resample_poly

HEADER = struct.Struct("!BH")
KIND_HANGUP = 0x00
KIND_UUID = 0x01
KIND_AUDIO_8K = 0x10
FRAME_SAMPLES = 160
FRAME_BYTES = 320  # 20ms @ 8 kHz s16le mono
SILENCE = b"\x00" * FRAME_BYTES


def load_wav_as_8k_pcm(path: Path) -> bytes:
    with wave.open(str(path), "rb") as wf:
        sr = wf.getframerate()
        ch = wf.getnchannels()
        raw = wf.readframes(wf.getnframes())
    samples = np.frombuffer(raw, dtype=np.int16).astype(np.float32)
    if ch > 1:
        samples = samples.reshape(-1, ch).mean(axis=1)
    if sr != 8000:
        g = math.gcd(sr, 8000)
        samples = resample_poly(samples, up=8000 // g, down=sr // g)
    pcm = np.clip(samples, -32768, 32767).astype(np.int16).tobytes()
    # Pad to multiple of 320 bytes
    rem = len(pcm) % FRAME_BYTES
    if rem:
        pcm += b"\x00" * (FRAME_BYTES - rem)
    return pcm


def frame_rms(pcm: bytes) -> float:
    if len(pcm) < 2:
        return 0.0
    arr = np.frombuffer(pcm, dtype=np.int16).astype(np.float32)
    return float(np.sqrt(np.mean(arr * arr)))


async def run_live_call(scenario: str, turn_files: list[Path], out_manifest: Path) -> None:
    call_uuid = uuid.uuid4()
    turns_pcm = [load_wav_as_8k_pcm(p) for p in turn_files]

    reader, writer = await asyncio.open_connection("127.0.0.1", 9092)
    start_ts = time.monotonic()

    # 1. Send AudioSocket UUID handshake (0x01, len=16)
    writer.write(HEADER.pack(KIND_UUID, 16) + call_uuid.bytes)
    await writer.drain()
    print(f"[{scenario}] Connected to bridge 127.0.0.1:9092 as call_id={call_uuid}", flush=True)

    ai_speaking = False
    ai_ever_spoke = False
    last_ai_audio_ts = time.monotonic()
    remote_hangup = asyncio.Event()

    async def recv_loop() -> None:
        nonlocal ai_speaking, ai_ever_spoke, last_ai_audio_ts
        try:
            while True:
                hdr = await reader.readexactly(3)
                kind, length = HEADER.unpack(hdr)
                payload = await reader.readexactly(length) if length else b""
                if kind == KIND_HANGUP:
                    print(f"[{scenario}] Bridge sent HANGUP (0x00)!", flush=True)
                    remote_hangup.set()
                    break
                if kind == KIND_AUDIO_8K and frame_rms(payload) > 180.0:
                    ai_speaking = True
                    ai_ever_spoke = True
                    last_ai_audio_ts = time.monotonic()
        except (asyncio.IncompleteReadError, ConnectionResetError):
            remote_hangup.set()

    recv_task = asyncio.create_task(recv_loop())

    async def send_silence_until_ai_finishes(max_wait: float = 16.0, quiet_after: float = 1.15) -> bool:
        """Stream 20ms silence frames while waiting for Gemini to speak and finish its turn."""
        nonlocal ai_speaking, ai_ever_spoke
        turn_start = time.monotonic()
        ai_ever_spoke = False
        ai_speaking = False
        while not remote_hangup.is_set():
            now = time.monotonic()
            writer.write(HEADER.pack(KIND_AUDIO_8K, FRAME_BYTES) + SILENCE)
            await writer.drain()
            await asyncio.sleep(0.02)
            if ai_ever_spoke and (now - last_ai_audio_ts) >= quiet_after:
                return True
            if (now - turn_start) >= max_wait:
                return False
        return False

    async def stream_pcm(pcm: bytes) -> None:
        for offset in range(0, len(pcm), FRAME_BYTES):
            if remote_hangup.is_set():
                break
            chunk = pcm[offset : offset + FRAME_BYTES]
            writer.write(HEADER.pack(KIND_AUDIO_8K, len(chunk)) + chunk)
            await writer.drain()
            await asyncio.sleep(0.02)

    try:
        # Wait for Gemini's opening phone greeting
        print(f"[{scenario}] Waiting for Gemini opening greeting...", flush=True)
        await send_silence_until_ai_finishes(max_wait=12.0, quiet_after=1.0)

        for idx, pcm in enumerate(turns_pcm, start=1):
            if remote_hangup.is_set():
                break
            print(f"[{scenario}] Speaking scammer turn {idx}/{len(turns_pcm)} ({len(pcm)/16000:.1f}s)...", flush=True)
            await stream_pcm(pcm)
            print(f"[{scenario}] Listening to Gemini response to turn {idx}...", flush=True)
            await send_silence_until_ai_finishes(max_wait=16.0, quiet_after=1.2)

        # Give Gemini a moment for final verdict + auto-hangup
        if not remote_hangup.is_set():
            print(f"[{scenario}] Waiting briefly for final verdict / auto-hangup...", flush=True)
            await send_silence_until_ai_finishes(max_wait=5.0, quiet_after=1.2)
    finally:
        if not remote_hangup.is_set():
            try:
                writer.write(HEADER.pack(KIND_HANGUP, 0))
                await writer.drain()
            except Exception:
                pass
        try:
            writer.close()
            await writer.wait_closed()
        except Exception:
            pass
        recv_task.cancel()

    duration = round(time.monotonic() - start_ts, 2)
    wav_path = Path("/mnt/c/Projects/JustBuildLah/recordings") / f"{call_uuid}.wav"
    # Wait up to 4s for bridge to finish flushing WAV & GCS upload
    for _ in range(20):
        if wav_path.exists() and wav_path.stat().st_size > 1000:
            break
        await asyncio.sleep(0.2)

    manifest = {
        "scenario": scenario,
        "call_id": str(call_uuid),
        "duration_sec": duration,
        "wav_path": str(wav_path),
        "remote_hangup": remote_hangup.is_set(),
    }
    out_manifest.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[{scenario}] DONE: {json.dumps(manifest)}", flush=True)


def main() -> None:
    scenario = sys.argv[1]
    audio_dir = Path(__file__).resolve().parent / "audio"
    out_manifest = Path(__file__).resolve().parent / f"{scenario}_manifest.json"
    if scenario == "take1":
        turns = [audio_dir / "t1_turn1.wav", audio_dir / "t1_turn2.wav", audio_dir / "t1_turn3.wav"]
    elif scenario == "take2":
        turns = [audio_dir / "t2_turn1.wav", audio_dir / "t2_turn2.wav", audio_dir / "t2_turn3.wav"]
    else:
        raise ValueError(f"Unknown scenario: {scenario}")
    asyncio.run(run_live_call(scenario, turns, out_manifest))


if __name__ == "__main__":
    main()

"""Asterisk AudioSocket binary wire protocol helpers.

Protocol framing (per Asterisk official specification):
  [1 byte: kind][2 bytes: uint16 big-endian payload length][N bytes: payload]

Message kinds:
  0x00 - Hangup / Terminate (len=0)
  0x01 - UUID (len=16, raw binary RFC 4122 UUID)
  0x03 - DTMF (len=1, ASCII digit)
  0x10 - Signed linear 16-bit LE mono PCM @ 8 kHz
  0x12 - Signed linear 16-bit LE mono PCM @ 16 kHz
  0x13 - Signed linear 16-bit LE mono PCM @ 24 kHz
  0xFF - Error
"""

from __future__ import annotations

import asyncio
import struct
import uuid
from dataclasses import dataclass

KIND_HANGUP = 0x00
KIND_UUID = 0x01
KIND_DTMF = 0x03
KIND_AUDIO_8K = 0x10
KIND_AUDIO_16K = 0x12
KIND_AUDIO_24K = 0x13
KIND_ERROR = 0xFF

HEADER_STRUCT = struct.Struct("!BH")
FRAME_BYTES_8K_20MS = 320  # 160 samples * 2 bytes (int16 LE)
SILENCE_8K_20MS = b"\x00" * FRAME_BYTES_8K_20MS


@dataclass(slots=True)
class AudioSocketFrame:
    kind: int
    payload: bytes

    def as_uuid(self) -> str:
        if len(self.payload) == 16:
            return str(uuid.UUID(bytes=self.payload))
        return self.payload.decode("utf-8", errors="replace").strip() or str(uuid.uuid4())


async def read_frame(reader: asyncio.StreamReader) -> AudioSocketFrame | None:
    """Read one framed message from Asterisk AudioSocket. Returns None on EOF."""
    try:
        header = await reader.readexactly(3)
    except (asyncio.IncompleteReadError, ConnectionResetError):
        return None
    kind, length = HEADER_STRUCT.unpack(header)
    if length:
        try:
            payload = await reader.readexactly(length)
        except (asyncio.IncompleteReadError, ConnectionResetError):
            return None
    else:
        payload = b""
    return AudioSocketFrame(kind=kind, payload=payload)


def pack_audio_8k(pcm_8k: bytes) -> bytes:
    """Pack raw 8 kHz s16le mono PCM bytes into an AudioSocket 0x10 frame."""
    return HEADER_STRUCT.pack(KIND_AUDIO_8K, len(pcm_8k)) + pcm_8k


def pack_hangup() -> bytes:
    """Pack an AudioSocket hangup frame (0x00, len=0)."""
    return HEADER_STRUCT.pack(KIND_HANGUP, 0)

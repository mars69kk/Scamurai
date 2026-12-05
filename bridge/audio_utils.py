"""Real-time PCM resampling (8 kHz <-> 16 kHz / 24 kHz) and stereo WAV recording."""

from __future__ import annotations

import wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly


def resample_8k_to_16k(pcm_8k: bytes) -> bytes:
    """Upsample 8 kHz s16le mono PCM -> 16 kHz s16le mono PCM for Gemini Live input."""
    if not pcm_8k:
        return b""
    samples = np.frombuffer(pcm_8k, dtype=np.int16).astype(np.float32)
    up = resample_poly(samples, up=2, down=1)
    return np.clip(up, -32768, 32767).astype(np.int16).tobytes()


def resample_24k_to_8k(pcm_24k: bytes) -> bytes:
    """Downsample 24 kHz s16le mono PCM (Gemini Live output) -> 8 kHz s16le mono PCM."""
    if not pcm_24k:
        return b""
    # Ensure complete int16 samples
    usable = len(pcm_24k) - (len(pcm_24k) % 2)
    if usable <= 0:
        return b""
    samples = np.frombuffer(pcm_24k[:usable], dtype=np.int16).astype(np.float32)
    down = resample_poly(samples, up=1, down=3)
    return np.clip(down, -32768, 32767).astype(np.int16).tobytes()


class StereoWavRecorder:
    """Records aligned 8 kHz stereo WAV: Left = Caller, Right = Gemini AI."""

    def __init__(self, path: Path, sample_rate: int = 8000) -> None:
        self.path = path
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._wf = wave.open(str(self.path), "wb")
        self._wf.setnchannels(2)
        self._wf.setsampwidth(2)
        self._wf.setframerate(sample_rate)
        self._frames_written = 0
        self._closed = False

    def write_pair(self, caller_pcm: bytes, ai_pcm: bytes) -> None:
        """Write one time-aligned pair of equal-length 8 kHz mono s16le frames."""
        if self._closed:
            return
        n = min(len(caller_pcm), len(ai_pcm))
        n -= n % 2
        if n <= 0:
            return
        left = np.frombuffer(caller_pcm[:n], dtype=np.int16)
        right = np.frombuffer(ai_pcm[:n], dtype=np.int16)
        stereo = np.empty(left.size * 2, dtype=np.int16)
        stereo[0::2] = left
        stereo[1::2] = right
        self._wf.writeframes(stereo.tobytes())
        self._frames_written += left.size

    @property
    def duration_seconds(self) -> float:
        return round(self._frames_written / 8000.0, 2)

    def close(self) -> None:
        if not self._closed:
            self._wf.close()
            self._closed = True

"""Inspect durations and silence ranges (>0.6s) across the 4 assembled demo segments."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

WORK = Path("/mnt/c/Projects/JustBuildLah/demo_video/assembled")
SEGMENTS = ["01_hook.mp4", "02_take1.mp4", "03_take2.mp4", "04_closer.mp4"]


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def detect_silences(path: Path, noise_db: str = "-38dB", min_dur: float = 0.65) -> list[tuple[float, float]]:
    proc = subprocess.run(
        [
            "ffmpeg", "-i", str(path),
            "-af", f"silencedetect=noise={noise_db}:d={min_dur}",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
    )
    silences: list[tuple[float, float]] = []
    start: float | None = None
    for line in proc.stderr.splitlines():
        m_start = re.search(r"silence_start:\s*([0-9.]+)", line)
        if m_start:
            start = float(m_start.group(1))
        m_end = re.search(r"silence_end:\s*([0-9.]+)", line)
        if m_end and start is not None:
            silences.append((start, float(m_end.group(1))))
            start = None
    dur = probe_duration(path)
    if start is not None and start < dur:
        silences.append((start, dur))
    return silences


report = {}
total = 0.0
for name in SEGMENTS:
    p = WORK / name
    dur = probe_duration(p)
    total += dur
    sils = detect_silences(p)
    sil_total = sum(e - s for s, e in sils)
    report[name] = {
        "duration": round(dur, 2),
        "silence_count": len(sils),
        "silence_sec": round(sil_total, 2),
        "silences": [(round(s, 2), round(e, 2)) for s, e in sils],
    }

print(json.dumps({"total_sec": round(total, 2), "segments": report}, indent=2))

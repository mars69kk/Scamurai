"""Remove unnecessary dead-air pauses and quicken pacing into a sub-3-minute demo video."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

WORK = Path("/mnt/c/Projects/JustBuildLah/demo_video/assembled")
SHORT_WORK = Path("/mnt/c/Projects/JustBuildLah/demo_video/short_assembled")
SHORT_WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = Path("/mnt/c/Projects/JustBuildLah/scamurai-demo-short.mp4")

SEGMENTS = ["01_hook.mp4", "02_take1.mp4", "03_take2.mp4", "04_closer.mp4"]
SPEED = 1.08          # Crisp keynote pacing while preserving natural vocal pitch
KEEP_PAD = 0.16       # Keep 160ms padding on each side of silence -> ~0.32s natural beat
MIN_SILENCE = 0.55    # Any silence >= 0.55s gets compressed down to 2 * KEEP_PAD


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


def detect_silences(path: Path) -> list[tuple[float, float]]:
    proc = subprocess.run(
        [
            "ffmpeg", "-i", str(path),
            "-af", f"silencedetect=noise=-38dB:d={MIN_SILENCE}",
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


def compute_keep_ranges(dur: float, silences: list[tuple[float, float]]) -> list[tuple[float, float]]:
    cuts: list[tuple[float, float]] = []
    for s, e in silences:
        cut_s = s + KEEP_PAD
        cut_e = e - KEEP_PAD
        if cut_e - cut_s > 0.10:
            cuts.append((max(0.0, cut_s), min(dur, cut_e)))

    keeps: list[tuple[float, float]] = []
    cursor = 0.0
    for cs, ce in cuts:
        if cs > cursor + 0.05:
            keeps.append((cursor, cs))
        cursor = max(cursor, ce)
    if dur - cursor > 0.05:
        keeps.append((cursor, dur))
    return keeps or [(0.0, dur)]


def tighten_segment(src: Path, dst: Path) -> float:
    dur = probe_duration(src)
    silences = detect_silences(src)
    keeps = compute_keep_ranges(dur, silences)

    filter_parts: list[str] = []
    concat_inputs: list[str] = []
    for idx, (s, e) in enumerate(keeps):
        filter_parts.append(
            f"[0:v]trim=start={s:.3f}:end={e:.3f},setpts=PTS-STARTPTS[v{idx}];"
        )
        filter_parts.append(
            f"[0:a]atrim=start={s:.3f}:end={e:.3f},asetpts=PTS-STARTPTS[a{idx}];"
        )
        concat_inputs.append(f"[v{idx}][a{idx}]")

    n = len(keeps)
    filter_parts.append(
        f"{''.join(concat_inputs)}concat=n={n}:v=1:a=1[vc][ac];"
        f"[vc]setpts=PTS/{SPEED:.3f},fps=30,format=yuv420p[vout];"
        f"[ac]atempo={SPEED:.3f},aresample=48000,aformat=channel_layouts=stereo,"
        f"loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]"
    )
    filter_complex = "".join(filter_parts)

    cmd = [
        "ffmpeg", "-y",
        "-i", str(src),
        "-filter_complex", filter_complex,
        "-map", "[vout]",
        "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30",
        "-c:a", "aac", "-b:a", "192k",
        str(dst),
    ]
    subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
    new_dur = probe_duration(dst)
    print(f"[OK] {src.name}: {dur:.2f}s -> {new_dur:.2f}s (kept {n} active segments)", flush=True)
    return new_dur


def main() -> None:
    out_segs: list[Path] = []
    total = 0.0
    for name in SEGMENTS:
        dst = SHORT_WORK / name
        total += tighten_segment(WORK / name, dst)
        out_segs.append(dst)

    concat_list = SHORT_WORK / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in out_segs) + "\n",
        encoding="utf-8",
    )
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "concat", "-safe", "0",
            "-i", str(concat_list),
            "-c", "copy",
            "-movflags", "+faststart",
            str(OUT_MP4),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )
    final_dur = probe_duration(OUT_MP4)
    mins = int(final_dur // 60)
    secs = final_dur - mins * 60
    print(
        f"SHORT_VIDEO_READY: {OUT_MP4} | duration={mins}m {secs:04.1f}s ({final_dur:.2f}s) | "
        f"size={OUT_MP4.stat().st_size / (1024*1024):.2f} MB",
        flush=True,
    )


if __name__ == "__main__":
    main()

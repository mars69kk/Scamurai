"""Assemble the final 1080p Scamurai demo video (scamurai-demo.mp4) using ffmpeg."""

from __future__ import annotations

import json
import subprocess
import wave
from pathlib import Path

BASE = Path(__file__).resolve().parent
AUDIO = BASE / "audio"
CLIPS = BASE / "clips"
WORK = BASE / "assembled"
WORK.mkdir(parents=True, exist_ok=True)
OUT_MP4 = BASE.parent / "scamurai-demo.mp4"


def wav_duration(path: Path) -> float:
    with wave.open(str(path), "rb") as wf:
        return wf.getnframes() / float(wf.getframerate())


def run(cmd: list[str]) -> None:
    print("RUN:", " ".join(cmd), flush=True)
    subprocess.run(cmd, check=True)


def build_slide_segment(video_in: Path, audio_in: Path, out_mp4: Path) -> None:
    run([
        "ffmpeg", "-y",
        "-i", str(video_in),
        "-i", str(audio_in),
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30",
        "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p",
        "-af", "aresample=48000,aformat=channel_layouts=stereo,loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_mp4),
    ])


def build_live_take_segment(
    scenario: str,
    video_in: Path,
    intro_wav: Path,
    call_wav: Path,
    outro_wav: Path,
    call_start_sec: float,
    call_end_sec: float,
    out_mp4: Path,
) -> None:
    call_delay_ms = int(round(call_start_sec * 1000))
    outro_delay_ms = int(round(call_end_sec * 1000))

    # Mix intro narration (at 0s) + REAL live stereo Gemini call (at call_start_sec) + outro narration (at call_end_sec)
    filter_complex = (
        "[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.15[a_intro];"
        f"[2:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.45,adelay={call_delay_ms}|{call_delay_ms}[a_call];"
        f"[3:a]aresample=48000,aformat=channel_layouts=stereo,volume=1.15,adelay={outro_delay_ms}|{outro_delay_ms}[a_outro];"
        "[a_intro][a_call][a_outro]amix=inputs=3:duration=longest:dropout_transition=0:normalize=0,"
        "loudnorm=I=-16:TP=-1.5:LRA=11,aresample=48000[aout]"
    )
    run([
        "ffmpeg", "-y",
        "-i", str(video_in),
        "-i", str(intro_wav),
        "-i", str(call_wav),
        "-i", str(outro_wav),
        "-filter_complex", filter_complex,
        "-map", "0:v:0",
        "-map", "[aout]",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", "30",
        "-vf", "scale=1920:1080:flags=lanczos,format=yuv420p",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest",
        str(out_mp4),
    ])


def main() -> None:
    t1_manifest = json.loads((BASE / "take1_manifest.json").read_text(encoding="utf-8"))
    t1_timing = json.loads((BASE / "take1_timing.json").read_text(encoding="utf-8"))
    t2_manifest = json.loads((BASE / "take2_manifest.json").read_text(encoding="utf-8"))
    t2_timing = json.loads((BASE / "take2_timing.json").read_text(encoding="utf-8"))

    seg1 = WORK / "01_hook.mp4"
    seg2 = WORK / "02_take1.mp4"
    seg3 = WORK / "03_take2.mp4"
    seg4 = WORK / "04_closer.mp4"

    build_slide_segment(CLIPS / "hook.webm", AUDIO / "narration_hook.wav", seg1)
    build_live_take_segment(
        "take1",
        CLIPS / "take1.webm",
        AUDIO / "narration_take1_intro.wav",
        Path(t1_manifest["wav_path"]),
        AUDIO / "narration_take1_outro.wav",
        t1_timing["call_start_sec"],
        t1_timing["call_end_sec"],
        seg2,
    )
    build_live_take_segment(
        "take2",
        CLIPS / "take2.webm",
        AUDIO / "narration_take2_intro.wav",
        Path(t2_manifest["wav_path"]),
        AUDIO / "narration_take2_outro.wav",
        t2_timing["call_start_sec"],
        t2_timing["call_end_sec"],
        seg3,
    )
    build_slide_segment(CLIPS / "closer.webm", AUDIO / "narration_closer.wav", seg4)

    concat_list = WORK / "concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.as_posix()}'" for p in (seg1, seg2, seg3, seg4)) + "\n",
        encoding="utf-8",
    )
    run([
        "ffmpeg", "-y",
        "-f", "concat", "-safe", "0",
        "-i", str(concat_list),
        "-c", "copy",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ])
    print(f"FINAL_DEMO_VIDEO_READY: {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB)")


if __name__ == "__main__":
    main()

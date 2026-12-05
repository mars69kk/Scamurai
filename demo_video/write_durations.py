import json
import wave
from pathlib import Path

audio_dir = Path(__file__).resolve().parent / "audio"
durations = {}
for p in sorted(audio_dir.glob("*.wav")):
    with wave.open(str(p), "rb") as wf:
        durations[p.name] = round(wf.getnframes() / float(wf.getframerate()), 3)
out = Path(__file__).resolve().parent / "audio_durations.json"
out.write_text(json.dumps(durations, indent=2), encoding="utf-8")
print(json.dumps(durations, indent=2))

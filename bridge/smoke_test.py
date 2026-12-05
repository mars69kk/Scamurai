"""Quick smoke test for JustBuildLah / Scamurai AudioSocket bridge modules."""

import audiosocket
import audio_utils
import gcp_sync
import gemini_session
import personas

tools = gemini_session._build_tools()
assert len(tools[0].function_declarations) == 2

pcm_16k = audio_utils.resample_8k_to_16k(b"\x00" * 320)
pcm_8k = audio_utils.resample_24k_to_8k(b"\x00" * 960)
assert len(pcm_16k) == 640, f"expected 640, got {len(pcm_16k)}"
assert len(pcm_8k) == 320, f"expected 320, got {len(pcm_8k)}"

frame = audiosocket.pack_audio_8k(b"\x00" * 320)
assert len(frame) == 323 and frame[0] == audiosocket.KIND_AUDIO_8K

assert "screener" in personas.PERSONAS and "honeypot" in personas.PERSONAS
print("SMOKE_TEST_OK: tools=2, 8k->16k=640B, 24k->8k=320B, frame=323B")

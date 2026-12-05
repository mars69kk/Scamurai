"""Direct diagnostic test for Gemini 3.8 Live connection."""

import asyncio
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai
from google.genai import types
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "bridge"))
from gemini_session import _build_tools
from personas import PERSONAS

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

async def test_connect(api_version: str | None) -> None:
    kwargs = {"api_key": os.environ["GEMINI_API_KEY"]}
    if api_version:
        kwargs["http_options"] = {"api_version": api_version}
    client = genai.Client(**kwargs)
    persona = PERSONAS["screener"]
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],
        system_instruction=types.Content(parts=[types.Part(text=persona["system_instruction"])]),
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(voice_name=persona["voice"])
            )
        ),
        input_audio_transcription=types.AudioTranscriptionConfig(),
        output_audio_transcription=types.AudioTranscriptionConfig(),
        tools=_build_tools(),
    )
    print(f"Testing api_version={api_version} model=gemini-3.8-live ...", flush=True)
    try:
        async with client.aio.live.connect(model="gemini-3.8-live", config=config) as session:
            print(f"CONNECTED api_version={api_version}!", flush=True)
            await session.send_client_content(
                turns=types.Content(role="user", parts=[types.Part(text=persona["greeting_prompt"])]),
                turn_complete=True,
            )
            async for msg in session.receive():
                sc = getattr(msg, "server_content", None)
                if sc and getattr(sc, "output_transcription", None) and sc.output_transcription.text:
                    print("OUT_TX:", sc.output_transcription.text, flush=True)
                if sc and getattr(sc, "turn_complete", False):
                    print("TURN_COMPLETE!", flush=True)
                    break
    except Exception as exc:
        print(f"ERROR api_version={api_version}: {type(exc).__name__}: {exc}", flush=True)

async def main() -> None:
    await test_connect(None)
    await test_connect("v1beta")

asyncio.run(main())

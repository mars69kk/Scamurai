"""Generate all narrator & scammer TTS audio clips using Gemini 3.8 Flash TTS."""

from __future__ import annotations

import base64
import os
from pathlib import Path
from dotenv import load_dotenv
from google import genai

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

OUT_DIR = Path(__file__).resolve().parent / "audio"
OUT_DIR.mkdir(parents=True, exist_ok=True)

client = genai.Client(
    api_key=os.environ["GEMINI_API_KEY"],
    http_options={"api_version": "v1beta"},
)

CLIPS: list[tuple[str, str, str, str]] = [
    # (filename, voice_name, style, text)
    (
        "narration_hook.wav",
        "Charon",
        "Confident, energetic product keynote narrator, crisp pacing",
        "Every year, Singaporeans lose hundreds of millions of dollars to phone scams. Fake M A S officers, fake bank fraud alerts, fake SingPost customs fines. Blocking numbers fails because scammers spoof a new number every minute. So we built Scamurai, an AI voice defense blade powered by Asterisk and Gemini 3.8 Live that answers suspicious calls in real time, scores scam risk live, and even baits scammers into revealing their PayNow numbers and phishing links. Watch it defend two real Singapore scam calls live.",
    ),
    (
        "narration_take1_intro.wav",
        "Charon",
        "Clear, crisp demo narrator",
        "Take one: Screener Mode. An incoming SIP call hits Asterisk and bridges straight to Gemini 3.8 Live.",
    ),
    (
        "narration_take1_outro.wav",
        "Charon",
        "Confident demo narrator, upbeat",
        "Zero human effort. Scamurai caught the fake M A S impersonation, logged the red flags to Firestore, saved the stereo recording to Cloud Storage, and hung up automatically.",
    ),
    (
        "narration_take2_intro.wav",
        "Charon",
        "Clear, crisp demo narrator",
        "Now let's flip the live Cloud Run console to Honeypot Mode. Instead of hanging up fast, Gemini plays an everyday Singaporean to keep the scammer talking and extract threat intelligence.",
    ),
    (
        "narration_take2_outro.wav",
        "Charon",
        "Confident demo narrator, upbeat",
        "Look at the Threat Intel panel on the right: spoofed agency, officer staff I D, PayNow number, and phishing domain, all extracted live and backed by the Cloud Storage recording.",
    ),
    (
        "narration_closer.wav",
        "Charon",
        "Inspiring keynote closing voice",
        "Under the hood: live SIP and RTP audio enters Asterisk, streams over AudioSocket to Gemini 3.8 Live with non-blocking tool calling, and syncs live to Cloud Run, Firestore, and Cloud Storage in Singapore. That's Scamurai: turning every scam call into instant defense and threat intelligence. Thank you.",
    ),
    # Take 1 Scammer (Fake MAS Officer)
    (
        "t1_turn1.wav",
        "Fenrir",
        "Authoritative, urgent, stern phone scammer impersonating a government officer",
        "Hello, this is Inspector David Tan calling from the Monetary Authority of Singapore, Anti-Money Laundering Division. Your DBS bank account has been flagged in a criminal investigation.",
    ),
    (
        "t1_turn2.wav",
        "Fenrir",
        "Pressuring, urgent, intimidating phone scammer",
        "This is strictly confidential. If you hang up, an arrest warrant will be issued within one hour. You must transfer all funds from your DBS account into our M A S government safety account via PayNow right now, and read me the O T P you receive.",
    ),
    (
        "t1_turn3.wav",
        "Fenrir",
        "Impatient, demanding phone scammer",
        "Do not verify with the bank! My callback number is 6 9 9 9, 0 1 2 3, and you must transfer the money immediately to clear your name.",
    ),
    # Take 2 Scammer (Fake SingPost Customs)
    (
        "t2_turn1.wav",
        "Orus",
        "Fast-talking, urgent phone scammer impersonating a courier customs officer",
        "Hello, this is Officer Jason Lim calling from SingPost Customs. We intercepted a parcel under your name with restricted items. You must pay a four hundred eighty dollar customs clearance fee today or the police will be notified.",
    ),
    (
        "t2_turn2.wav",
        "Orus",
        "Clear, insistent phone scammer dictating details",
        "Yes, write this down carefully. My officer staff I D is S P 8 8 4 1 2. Open your browser and go to singpost dash clearance dash s g dot example to submit your details.",
    ),
    (
        "t2_turn3.wav",
        "Orus",
        "Urgent phone scammer giving payment instructions",
        "To pay the four hundred eighty dollars right away, PayNow to mobile number 9 8 7 6, 5 4 3 2, and if the line cuts off call me back at that same number.",
    ),
]


def synthesize(filename: str, voice: str, style: str, text: str) -> None:
    out_path = OUT_DIR / filename
    if out_path.exists() and out_path.stat().st_size > 2000:
        print(f"[SKIP] {filename} already exists ({out_path.stat().st_size} bytes)")
        return

    interaction = client.interactions.create(
        model="gemini-3.8-flash-lite-tts",
        input=[
            {
                "type": "text",
                "text": text,
                "annotations": [
                    {
                        "type": "speech_metadata",
                        "style": style,
                    }
                ],
            }
        ],
        generation_config={
            "speech_config": [{"voice": voice, "language": "en-US"}]
        },
        response_modalities=["audio"],
    )
    audio = interaction.output_audio
    if not audio or not audio.data:
        raise RuntimeError(f"No audio returned for {filename}: {interaction}")
    raw = base64.b64decode(audio.data) if isinstance(audio.data, str) else audio.data
    out_path.write_bytes(raw)
    print(f"[OK] {filename}: {len(raw)} bytes ({audio.mime_type})")


def main() -> None:
    for fname, voice, style, text in CLIPS:
        synthesize(fname, voice, style, text)
    print("ALL_TTS_CLIPS_READY")


if __name__ == "__main__":
    main()

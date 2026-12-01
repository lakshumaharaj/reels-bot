"""Gemini text-to-speech: very human, follows acting directions. Uses the same free GEMINI_API_KEY
(if Google gives this key TTS quota). The whole script is read in ONE request so it sounds like one
continuous, natural performance."""
import base64
import re
import time

import numpy as np
import requests

from . import config

API = "https://generativelanguage.googleapis.com/v1beta"
_models: list[str] | None = None

DIRECTION = """# AUDIO PROFILE: Synaptic
A charismatic, warm young male storyteller who hosts a viral 'dumb questions, real answers' science channel on Instagram Reels.
He enjoys how absurd each question is: a hint of a smile, playful deadpan on the funny lines, then genuinely fascinated by the real answer.

## THE SCENE
Recording an explainer Short. He talks to the listener like a friend explaining something fascinating, step by step.

### DIRECTOR'S NOTES
Style: real human warmth and emotion, natural breathing, varied pitch, clear and confident. Never robotic or monotone.
Pace: calm, clear and unhurried, like the best explainer channels. Let each idea land; brief natural pauses between sentences, a longer pause before a reveal.
Only speak the transcript, word for word. Do not add words. Do not speak any of these notes or headings.
"""
EMOTION_WORDS = {
    "calm": "warm and conversational", "excited": "excited and energetic", "funny": "amused, playful",
    "shocked": "shocked, disbelieving", "dramatic": "dramatic, building tension", "mysterious": "low, mysterious",
    "sad": "softly, with sadness",
}


def _hdr():
    return {"x-goog-api-key": config.GEMINI_API_KEY}


def models() -> list[str]:
    global _models
    if _models is None:
        r = requests.get(f"{API}/models?pageSize=200", headers=_hdr(), timeout=60)
        r.raise_for_status()
        found = [m["name"].removeprefix("models/") for m in r.json().get("models", [])
                 if "tts" in m["name"] and "generateContent" in m.get("supportedGenerationMethods", [])]
        ver = lambda n: float((re.findall(r"\d+(?:\.\d+)?", n) or ["0"])[0])  # noqa: E731
        # prefer flash (bigger free quota), newest first
        _models = sorted(found, key=lambda n: ("flash" not in n, -ver(n)))
        print(f"[gemini-tts] models: {_models}")
    return _models


def tagged_script(lines: list[tuple[str, str]]) -> str:
    """Per-line emotions go in the (silent) director's notes; the transcript is plain text."""
    notes = "\n".join(f"Line {i + 1}: {EMOTION_WORDS.get(e, e)}" for i, (_, e) in enumerate(lines))
    script = "\n".join(t for t, _ in lines)
    return f"Emotion for each transcript line:\n{notes}\n\n#### TRANSCRIPT\n{script}"


VOICE_STYLES = {
    "playful": "playful storyteller: bouncy energy, smiling through the lines, comic timing on the jokes",
    "dramatic": "dramatic movie-trailer narrator: big pauses, rising tension, then a punchy reveal",
    "excited": "excited friend sharing something wild: fast, amazed, genuinely thrilled",
    "deadpan": "deadpan comedian: calm, dry, understated delivery that makes the absurd parts funnier",
    "curious": "curious explorer: wonder in the voice, thoughtful, then delighted by the answer",
    "sarcastic": "sarcastic, witty narrator: dry eye-rolling tone, mock-serious emphasis, smug little pauses before the punchlines",
    "spooky": "spooky campfire storyteller: low, hushed, creepy suspense, slow build, then a playful jump on the reveal",
    "documentary": "over-serious nature-documentary narrator treating something ridiculous with total gravity",
    "conspiracy": "conspiracy-theory whisperer: urgent, paranoid, 'they don't want you to know this', but clearly joking",
    "sportscaster": "hyped sports commentator calling the action live, rising excitement, big call on the climax",
}
STYLE = ""  # set per video (script "voice_style")


def speak(text: str, voice: str | None = None, direction: str = DIRECTION) -> tuple[np.ndarray, int]:
    """Returns (float32 mono audio, sample_rate)."""
    if STYLE in VOICE_STYLES:
        direction = direction + f"\nOVERALL DELIVERY FOR THIS VIDEO: {VOICE_STYLES[STYLE]}.\n"
    if not config.GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY not set")
    voice = voice or config.GEMINI_VOICE
    body = {"contents": [{"parts": [{"text": f"{direction}{text}"}]}],
            "generationConfig": {"responseModalities": ["AUDIO"],
                                 "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
    last = "no tts model"
    for model in models()[:4]:
        for attempt in range(3):
            r = requests.post(f"{API}/models/{model}:generateContent", json=body, headers=_hdr(), timeout=240)
            if r.status_code == 200:
                try:
                    part = r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
                except (KeyError, IndexError) as e:
                    last = f"{model}: bad response {e}"
                    break
                rate = int((re.search(r"rate=(\d+)", part.get("mimeType", "")) or [None, 24000])[1])
                pcm = np.frombuffer(base64.b64decode(part["data"]), dtype="<i2").astype(np.float32) / 32768
                print(f"[gemini-tts] {model} / {voice}: {len(pcm) / rate:.1f}s")
                return pcm, rate
            last = f"{model}: HTTP {r.status_code} {r.text[:200]}"
            if r.status_code == 429 and "limit: 0" not in r.text and attempt < 2:
                time.sleep(25 * (attempt + 1))
                continue
            break
        print(f"[gemini-tts] {last}")
    raise RuntimeError(last)

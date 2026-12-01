"""Agent 5 - Pre-publish QA.

Catches broken renders before they reach the channel: the file exists and isn't tiny, it's 1080x1920 with an audio
track, the captions line up with the audio, then the full technical + motion + AI visual review (reelbot.qa).
A broken video is moved to output/quarantine/ instead of being posted.
"""
import shutil
from pathlib import Path

from .. import config


def basic(video: Path, spec: dict) -> list[str]:
    """Free checks that need no AI. Returns fatal problems."""
    from ..qa import _probe
    if not video.exists() or video.stat().st_size < 50_000:
        return ["file missing or empty"]
    info = _probe(video)
    streams = info.get("streams", [])
    fatal = []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        fatal.append("no video stream")
    elif (v.get("width"), v.get("height")) != (config.W, config.H):
        fatal.append(f"resolution {v.get('width')}x{v.get('height')}, expected {config.W}x{config.H}")
    if not any(s.get("codec_type") == "audio" for s in streams):
        fatal.append("no audio track")
    dur = float((info.get("format") or {}).get("duration") or 0)
    if dur <= 0:
        fatal.append("zero duration")
    words = spec.get("words") or []
    if words and dur > 0:
        starts = [w["start"] for w in words]
        if any(b < a - 0.05 for a, b in zip(starts, starts[1:])):
            fatal.append("caption timings go backwards")
        if words[-1]["end"] > dur + 0.5 or words[0]["start"] < 0:
            fatal.append("captions run past the end of the video")
    return fatal


def quarantine(video: Path, why: str) -> None:
    if video.exists():
        q = config.OUT_DIR / "quarantine"
        q.mkdir(parents=True, exist_ok=True)
        shutil.move(str(video), q / video.name)
        print(f"[qa] QUARANTINED {video.name}: {why}")


def check(video: Path, script: dict, spec: dict, report_path: Path) -> dict:
    """{"pass", "technical", "visual"} like reelbot.qa.check_video; raises QAError if the AI review can't run."""
    fatal = basic(video, spec)
    if fatal:
        print(f"[qa] FAILED basic checks: {fatal}")
        return {"pass": False, "technical": fatal, "visual": []}
    from ..qa import check_video
    return check_video(video, script, spec, report_path)

"""Agent 4 - Assembly & Captions.

Renders the finished 1080x1920 reel: cuts aligned to the lines (the shot plan), captions burned in word by word,
then balances loudness to the Reels standard (-14 LUFS) and writes manifest.json next to the video.
"""
import json
import subprocess
import time
from pathlib import Path

from .. import config
from ..spec import build_render_spec


def build(script: dict, words: list[dict], durations: list[float], audio: str, work: Path,
          name: str) -> tuple[Path, dict]:
    spec = build_render_spec(script, words, durations, audio)
    spec_path = work / f"{name}_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False))
    raw = work / f"{name}_raw.mp4"
    t = time.time()
    subprocess.run(["node", str(config.ROOT / "renderer" / "render.mjs"), str(spec_path), str(raw)], check=True)
    print(f"[assembly] rendered in {time.time() - t:.0f}s ({len(spec.get('shots') or [])} shots)")
    final = config.OUT_DIR / f"{name}.mp4"
    r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(raw), "-c:v", "copy",
                        "-af", "loudnorm=I=-14:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "2", "-c:a", "aac",
                        "-b:a", "192k", "-movflags", "+faststart", str(final)])
    if r.returncode != 0:  # keep the render rather than lose the video over a loudness pass
        print("[assembly] loudness pass failed; using the render as is")
        raw.replace(final)
    else:
        raw.unlink(missing_ok=True)
    manifest = {
        "file": final.name, "title": script.get("title"), "format": script.get("format"), "look": script.get("look"),
        "star": spec.get("star"), "music": spec.get("music"), "voice_style": script.get("voice_style"),
        "duration": spec["duration"], "resolution": "1080x1920", "fps": spec["fps"],
        "lines": [{"text": s["narration"], "start": s["start"], "end": s["end"], "light": s.get("light"),
                   "states": {p["name"]: p["state"] for p in s.get("props") or [] if p.get("state")}}
                  for s in spec["scenes"]],
        "shots": spec.get("shots", []), "words": len(spec.get("words", [])),
    }
    (work / f"{name}_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False))
    print(f"[assembly] {final.name} + manifest.json")
    return final, spec

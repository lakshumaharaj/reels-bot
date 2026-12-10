"""Step 1 of a 3D video: script (Gemini, with the bot's own audit), a 3D shot for every line, voice + music.

    python scripts/blender/plan3d.py OUT_DIR '{"title": ..., "topic": ..., "hook": ..., "angle": ...}'

Writes OUT_DIR/plan.json (fps, shots with frame counts that match the voice, captions, cards) and
OUT_DIR/audio.wav (voice + sound design + music). Uses only the key in GEMINI_API_KEY (the TEST key in workflows).
"""
import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from reelbot import config  # noqa: E402
from reelbot.agents import assets, audit, ideation  # noqa: E402
from reelbot.script_gen import _gemini  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))

FPS = 24
from director3d import DIRECTOR, SHOTS  # noqa: E402,F401  (the director's brief)


def _fallback(line: str) -> dict:
    t = line.lower()
    if "diamond" in t:
        return {"template": "diamond_rain", "params": {"heat": 0.5}}
    if "metal" in t or "liquid" in t:
        return {"template": "metal_sea", "params": {}}
    if "core" in t or "sun" in t:
        return {"template": "core_glow", "params": {}}
    if "float" in t or "water" in t or "bath" in t:
        return {"template": "float_tub", "params": {}}
    if "ship" in t or "slip" in t:
        return {"template": "ship_slip", "params": {}}
    if any(w in t for w in ("car", "ceiling", "tunnel", "downforce", "race", "drive", "speed")):
        return {"template": "world", "params": {"place": "tunnel", "camera": "chase",
                "actors": [{"name": "f1_car", "size": 5.6, "action": "climb_ceiling" if "ceiling" in t else "race"}],
                "host": {"where": "ride", "poses": ["cheer"]}, "effects": [{"kind": "speed_lines"}]}}
    if "saturn" not in t and "fall" not in t and "air" not in t:
        return {"template": "scene", "params": {"set": "studio", "poses": ["stand", "present"], "camera": "wide"}}
    thick = any(w in t for w in ("thick", "dense", "pressure", "crush", "hot", "heat"))
    return {"template": "freefall", "params": {"density": 0.8 if thick else 0.2, "heat": 0.6 if thick else 0.1,
                                               "wind": 0.8 if "wind" in t else 0.3}}


def main() -> int:
    audit.THREE_D = True   # pictures come from the 3D director, not the 2D fields the audit checks
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    req = json.loads(sys.argv[2])
    if req.get("slot"):   # a daily slot: never make a reel for a slot that already has one
        from reelbot.main import _latest_remote_history, slot_has_video, slot_start
        from datetime import datetime, timedelta, timezone
        target = slot_start(datetime.now(timezone.utc) + timedelta(minutes=70))   # 3D starts 1 h before the slot
        req["_slot"] = target.isoformat()
        if slot_has_video(_latest_remote_history(), target):
            print("[plan3d] this slot already has its reel; nothing to do")
            (out / "skip").write_text("slot already has its reel")
            return 0
    if req.get("next_idea"):   # exactly what a daily slot would make: the bot's own next planned idea
        hist = json.loads(config.HISTORY_FILE.read_text())
        prev = [h["title"] for h in hist if h.get("title")]
        kept = out / "idea.json"      # a retry (Google busy) makes the SAME idea, not the next one
        if kept.exists():
            idea = json.loads(kept.read_text())
        else:
            idea = ideation.next_idea(prev)
            if req.get("retry"):    # second try after a failed 3D run: the next idea instead
                idea = ideation.next_idea(prev + [idea.get("title") or idea.get("topic")])
        kept.write_text(json.dumps(idea, ensure_ascii=False))
        print(f"[plan3d] the bot's next idea: {idea.get('title') or idea['topic']}")
    else:
        idea = {"format": "classic", **req}
    brief_extra = ["VISUALS: this video is fully 3D animation. Every line must name concrete, visible things (objects, "
                   "animals, places, actions) that a 3D scene can SHOW literally; avoid abstract lines nothing can show."]
    fixed_shots: dict = {}
    if idea.get("script_file"):   # pipeline test with a fixed script (no AI writing)
        from reelbot.spec import normalize_script
        raw = json.loads((config.ROOT / idea["script_file"]).read_text())
        # read the hand-planned shots first: normalize_script drops keys it does not know
        fixed_shots = {i: sc["shot3d"] for i, sc in enumerate(raw.get("scenes", [])) if sc.get("shot3d")}
        script, problems = normalize_script(raw), []
    else:
        fmt = idea.get("format") if idea.get("format") in config.FORMATS else "classic"
        script = ideation.write(idea, [], brief_extra, [], config.FORMATS[fmt].format(best="our best video"), "")
        script, problems = audit.audit(script)
        # 10 Dec 2026: the fact-check rejected 'a tornado made of popcorn' and the reel was still made. A rejected
        # premise now moves on to the bot's next idea (up to 3 ideas); never a video the fact-check turned down.
        for _ in range(2):
            if not (req.get("next_idea") and any("fact-check rejected" in str(x) for x in problems)):
                break
            prev.append(idea.get("title") or idea.get("topic"))
            idea = ideation.next_idea(prev)
            kept.write_text(json.dumps(idea, ensure_ascii=False))
            print(f"[plan3d] fact-check rejected the premise; next idea: {idea.get('title') or idea.get('topic')}")
            fmt = idea.get("format") if idea.get("format") in config.FORMATS else "classic"
            script = ideation.write(idea, [], brief_extra, [], config.FORMATS[fmt].format(best="our best video"), "")
            script, problems = audit.audit(script)
        if any("fact-check rejected" in str(x) for x in problems):
            raise SystemExit("[plan3d] the fact-check rejected the premise of every idea tried; no video")
    print(f"[plan3d] script: {script['title']} ({len(script['scenes'])} lines); audit notes: {problems[:3]}")
    lines = [sc["narration"] for sc in script["scenes"]]
    picked = {}
    if len(fixed_shots) < len(lines):
        # no keyword guesses any more (9 Dec 2026): without the director's plan there is no 3D video
        res = _gemini(DIRECTOR.format(shots=SHOTS, lines="\n".join(f"{i}: {t}" for i, t in enumerate(lines))),
                      0.4, tag="director")
        picked = {int(s.get("line", i)): s for i, s in enumerate(res.get("shots") or []) if isinstance(s, dict)}
    bad = [i for i in range(len(lines)) if not (fixed_shots.get(i) or picked.get(i) or {}).get("template")]
    if bad:
        raise SystemExit(f"[plan3d] the director planned no shot for line(s) {bad}; no 3D video")
    work = out / "work"
    work.mkdir(exist_ok=True)
    words, durations, audio = assets.audio(script, work)
    shutil.copy(audio, out / "audio.wav")
    shots, t = [], 0.0
    for i, (sc, d) in enumerate(zip(script["scenes"], durations)):
        s = fixed_shots.get(i) or picked.get(i) or {}
        if s.get("template") not in ("ship_slip", "planet_view", "freefall", "diamond_rain", "metal_sea",
                                     "core_glow", "float_tub", "world"):
            raise SystemExit(f"[plan3d] line {i}: unknown shot {s.get('template')!r}; no 3D video")
        if s["template"] == "world" and not (s.get("params") or {}).get("actors"):
            raise SystemExit(f"[plan3d] line {i}: a 3D shot with nothing in it; no 3D video")
        s.setdefault("params", {})["_index"] = i
        frames = max(24, round((d + (0.6 if i == len(durations) - 1 else 0)) * FPS))
        card = sc.get("card") or {}
        nums = " ".join(str(x) for x in [card.get("subtitle"), card.get("left"), card.get("right")] +   # the title is shown above it
                        [f"{it.get('label', '')} {it.get('value', '')}" for it in card.get("items") or []] if x)
        shots.append({"line": i, "text": sc["narration"], "template": s["template"], "params": s.get("params") or {},
                      "frames": frames, "start": round(t, 3), "end": round(t + d, 3),
                      # owner: captions always, a card only when the line carries a number
                      "card": {"title": card.get("title", ""), "value": nums} if re.search(r"\d", nums) else None})
        t += d
    plan = {"fps": FPS, "title": script["title"], "shots": shots, "words": words, "duration": round(t + 0.6, 3),
            "idea": {k: idea.get(k) for k in ("topic", "title", "format") if idea.get(k)},
            **({"slot": req["_slot"]} if req.get("_slot") else {})}
    (out / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    (out / "script.json").write_text(json.dumps(script, indent=1, ensure_ascii=False, default=str))
    for s in shots:
        print(f"[plan3d] {s['start']:6.2f}s {s['template']:13s} {json.dumps(s['params'])}  {s['text']}")
    print(f"MATRIX={json.dumps(list(range(len(shots))))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

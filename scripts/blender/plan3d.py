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

FPS = 24
SHOTS = """3D shots that can be rendered (each line gets ONE; pick the one that SHOWS what the line says):
- ship_slip: Synaptic stands on a spaceship above Saturn, slips and falls off
- planet_view: Saturn seen from space, Synaptic a tiny speck falling towards it [wind 0-1]
- freefall: falling through Saturn's sky; clouds and gas specks rush past [density 0-1: 0 = thin air, a few lone
  specks; 1 = thick air, a crowded swarm], [heat 0-1: 0 = pale gold, 1 = glowing orange], [wind 0-1: streaks,
  flapping], [pose flail|skydive|scared|arms_up]
- diamond_rain: falling while sparkling diamonds rain all around him [heat 0-1]
- metal_sea: he splashes into a shining silver sea of liquid metal
- core_glow: sinking towards a blinding white-orange core, glowing sparks everywhere
- float_tub: Saturn floating in a giant bathtub of water while Synaptic sinks"""

DIRECTOR = """You are the director of a 3D animated explainer. For EVERY line below pick the 3D shot that literally
shows what the line says, and set its parameters so the picture changes WITH the words (thin air -> density 0.1,
air getting thicker -> 0.6-1.0, hotter -> heat up, windy -> wind up). Consecutive lines should not repeat the
exact same shot and parameters.

{shots}

Lines:
{lines}

Return ONLY JSON: {{"shots": [{{"line": 0, "template": "...", "params": {{...}}}}]}} (one per line, in order)."""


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
    thick = any(w in t for w in ("thick", "dense", "pressure", "crush", "hot", "heat"))
    return {"template": "freefall", "params": {"density": 0.8 if thick else 0.2, "heat": 0.6 if thick else 0.1,
                                               "wind": 0.8 if "wind" in t else 0.3}}


def main() -> int:
    out = Path(sys.argv[1])
    out.mkdir(parents=True, exist_ok=True)
    idea = {"format": "classic", **json.loads(sys.argv[2])}
    brief_extra = ["VISUALS: this video is fully 3D. Every line must be something one of these shots can SHOW:\n" + SHOTS]
    if idea.get("script_file"):   # pipeline test with a fixed script (no AI writing)
        from reelbot.spec import normalize_script
        script, problems = normalize_script(json.loads((config.ROOT / idea["script_file"]).read_text())), []
    else:
        script = ideation.write(idea, [], brief_extra, [], config.FORMATS["classic"].format(best="our best video"), "")
        script, problems = audit.audit(script)
    print(f"[plan3d] script: {script['title']} ({len(script['scenes'])} lines); audit notes: {problems[:3]}")
    lines = [sc["narration"] for sc in script["scenes"]]
    try:
        res = _gemini(DIRECTOR.format(shots=SHOTS, lines="\n".join(f"{i}: {t}" for i, t in enumerate(lines))),
                      0.4, tag="director")
        picked = {int(s.get("line", i)): s for i, s in enumerate(res.get("shots") or []) if isinstance(s, dict)}
    except Exception as e:  # noqa: BLE001
        print(f"[plan3d] director AI unavailable ({e}); using the keyword fallback")
        picked = {}
    work = out / "work"
    work.mkdir(exist_ok=True)
    words, durations, audio = assets.audio(script, work)
    shutil.copy(audio, out / "audio.wav")
    shots, t = [], 0.0
    for i, (sc, d) in enumerate(zip(script["scenes"], durations)):
        s = picked.get(i) or {}
        if s.get("template") not in ("ship_slip", "planet_view", "freefall", "diamond_rain", "metal_sea",
                                     "core_glow", "float_tub"):
            s = _fallback(sc["narration"])
        frames = max(24, round((d + (0.6 if i == len(durations) - 1 else 0)) * FPS))
        card = sc.get("card") or {}
        nums = " ".join(str(x) for x in [card.get("title"), card.get("subtitle"), card.get("left"), card.get("right")] +
                        [f"{it.get('label', '')} {it.get('value', '')}" for it in card.get("items") or []] if x)
        shots.append({"line": i, "text": sc["narration"], "template": s["template"], "params": s.get("params") or {},
                      "frames": frames, "start": round(t, 3), "end": round(t + d, 3),
                      # owner: captions always, a card only when the line carries a number
                      "card": {"title": card.get("title", ""), "value": nums} if re.search(r"\d", nums) else None})
        t += d
    plan = {"fps": FPS, "title": script["title"], "shots": shots, "words": words, "duration": round(t + 0.6, 3)}
    (out / "plan.json").write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    (out / "script.json").write_text(json.dumps(script, indent=1, ensure_ascii=False, default=str))
    for s in shots:
        print(f"[plan3d] {s['start']:6.2f}s {s['template']:13s} {json.dumps(s['params'])}  {s['text']}")
    print(f"MATRIX={json.dumps(list(range(len(shots))))}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

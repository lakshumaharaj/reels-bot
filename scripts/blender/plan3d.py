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
from catalog3d import CATALOG  # noqa: E402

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
- float_tub: Saturn floating in a giant bathtub of water while Synaptic sinks
- world: the REALISTIC 3D maker. USE IT FOR EVERY LINE. Real-photo places + reliable 3D objects + a moving camera.
  params: {"place": "studio|city|city_night|beach|forest|desert|snow|mountain|park|farm|lake|sky|stadium|factory|
                     room|office|hospital|bathroom|garage|museum|school|paris|kitchen|road|track|tunnel|space|underwater",
           "actors": [1-3 of {"kind": one of the CATALOG below, "name": "snake_case", "params": {...},
                              "scale": 0.5-2.5 (1 = normal), "action": ACTION}],
           "host": {"where": "side|ride|none", "poses": [1-2 poses]},   (Synaptic, our presenter; "none" when the
                    subject should fill the frame)
           "effects": [{"kind": "forces", "actor": 0, "forces": [{"label": "GRAVITY", "dir": "down|up|back|forward",
                        "size": 0.5-2, "color": "red|cyan|yellow|green|orange|purple"}]}, {"kind": "speed_lines"},
                       {"kind": "waves", "from": 0, "wave": "radio|sound|light|heat|wifi|signal|magnetic"},
                       {"kind": "beam", "from": 0, "to": 1, "wave": "...", "blocked_by": 2 (optional: it stops there),
                        "style": "wave|ray"},
                       {"kind": "glow", "actor": 0, "wave": "heat|radio|magnetic"}],
           (actor indexes: 0 = first actor. INVISIBLE things - radio, wifi, sound, light, heat, magnetism, a
            signal - MUST be shown with these effects; e.g. radio through a brick wall: actors [antenna, wall(brick),
            phone], effect beam from 0 to 2 (it passes the wall); light stopped by the wall: beam from a sun_disc to
            the phone with blocked_by the wall)
           "camera": CAMERA}
  CATALOG (reliable builders; use these first: "kind" + "params"):
{catalog}
  LIBRARY (real objects already built and picture-checked; use one with NO kind, just its "name"):
{library}
  NEW: a thing in neither list -> NO kind, a new snake_case "name" and "desc" (what the REAL thing looks like:
  shape, parts, colours). It is built and picture-checked before rendering and kept for every future video.
  Use NEW only when nothing above fits (a sandwich is food/sandwich; a boat is ship/boat; a black man is person/dark).
  ACTION: still|spin|grow|shrink|appear|appear_late (pops in half way: the 'after' of a before/after)|vanish (shrinks
          away half way: the 'before')|drop_in|fall|float|sink|drive|race|climb_ceiling|ceiling_fall|crash|fly|walk|
          orbit|explode
  CAMERA (every shot MOVES; never repeat the previous shot's camera): push_in|pull_out|orbit|drone_rise|flyover|
          low_hero|side_dolly|close_up|reveal|top_down
  Rules: a person the line names (e.g. Jeff Bezos) -> kind "person" with a matching look and "label": their name.
  Money -> cash_stack / coin_pile / money_bag / gold_bar. A before/after (dollars turned into pennies) -> the
  'before' actor with "vanish" and the 'after' with "appear_late", both "x": 0. Numbers go on the card, not in sizes.
  The FIRST line must show the main subject big and clear (no dark space shot to open).
  PICTURE RULES (a strict picture editor scores every shot; below 7/10 the video is thrown away):
  - Show the line's own nouns literally: "brick wall" -> wall(brick); "music in a room" -> place room + speaker or
    phone + sound waves; "sunlight blocked by the wall" -> sun_disc + wall + beam(light) blocked_by the wall.
  - Never use an atom, a house or a planet as a stand-in for something else. Atoms only when the line is about atoms.
  - Invisible things (radio, wifi, sound, light, heat, signals, magnetism) ALWAYS get waves / beam / glow effects.
  - A comparison ("longer than a bus") shows BOTH things side by side.
  - 1-3 actors, each clearly visible; the host only when he adds something (not in every shot).
- scene: ANY other line, on any topic. A 3D set + Synaptic acting + up to 3 REAL 3D objects doing what the line says.
  params: {"set": "space|city|lab|ocean|desert|kitchen|studio|forest|sky|body",
           "poses": [1-3 of stand, point, present, think, shrug, scared, cheer, facepalm, arms_up, wave, hold, eat],
           "camera": "wide|close|low|top|orbit",
           "objects": [{"name": "snake_case noun", "desc": "what it looks like, colours", "size": metres (its real
                        size; giant things up to 6), "place": "left|right|center|behind|above",
                        "action": "appear|grow|shrink|fall|float|approach|spin|hold|eat|stack|none"}]}
  hold = in Synaptic's hand; eat = he eats it (bites); stack = layers drop onto a pile (bread, lettuce, cheese...)
  Every concrete thing the line names gets an object (a line about a drum -> a 3D drum; a volcano -> a volcano;
  a car on the ceiling -> a car placed "above"). Numbers and abstract words do not need objects."""
SHOTS = SHOTS.replace("{catalog}", "\n".join(f"    - {k}: {v}" for k, v in CATALOG.items()))


def _library_list() -> str:
    try:
        lib = json.loads((config.ROOT / "data" / "library3d" / "models.json").read_text())
    except (OSError, ValueError):
        return "    (none yet)"
    ok = [f"{k} ({str(v.get('desc', ''))[:50]})" for k, v in lib.items() if v.get("score", 0) >= 8 and v.get("spec")]
    return "    " + (", ".join(ok[:120]) or "(none yet)")


SHOTS = SHOTS.replace("{library}", _library_list())

DIRECTOR = """You are the director of a 3D animated explainer. For EVERY line below pick the 3D shot that literally
shows what the line says, and set its parameters so the picture changes WITH the words (thin air -> density 0.1,
air getting thicker -> 0.6-1.0, hotter -> heat up, windy -> wind up). Consecutive lines should not repeat the
exact same shot and parameters.

{shots}

Lines:
{lines}

The Saturn-fall shots only fit lines about falling into a gas planet. Use "world" for every line (the older "scene"
template is only a last resort). Keep the same object name for the same thing across lines.
Use the same object name every time the same thing comes back, so it looks the same across lines.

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
        idea = ideation.next_idea(prev)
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
                                     "core_glow", "float_tub", "scene", "world"):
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

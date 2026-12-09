"""The AI director's brief (shared by plan3d.py and preview3d.py; no Blender, no voice packages needed)."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from catalog3d import CATALOG  # noqa: E402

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
  - Waves, beams, rays, glows, signals and forces are EFFECTS, never actors or NEW objects.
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
        lib = json.loads((Path(__file__).resolve().parents[2] / "data" / "library3d" / "models.json").read_text())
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




REPLAN = """You are fixing a 3D explainer's shot plan. A strict picture editor looked at a preview frame of these shots and
rejected them. Re-plan ONLY these shots so each one clearly SHOWS its line, following every rule below.

{shots}

Rejected shots (line number, the line, the editor's note, the old plan):
{bad}

Return ONLY JSON: {{"shots": [{{"line": 0, "template": "world", "params": {{...}}}}]}} (only the rejected lines)."""

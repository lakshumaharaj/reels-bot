"""Drawing library (the Reels bot's 250 of the shared 500, agreed with the Shorts bot; owner's option A, 3 Dec).

Runs on the TEST key only, and only with what is left after the day's spare reels: it always keeps
KEEP_REELS reels' worth of requests on the test key (spares and the slots' last backup come first).
Same format and quality bar as the Shorts library, so the drawings drop straight into it:
  data/library/drawings.json = {name: {"svg", "cat", "desc", "score", "tries", "note"}}
- 4 drawings per request (best model), then one picture check of the batch on a contact sheet (score 1-10, 8+ passes);
- a drawing with no moving part (part-move / part-spin) is capped at 7;
- below 8: redrawn with the last note ("FIX THE LAST ATTEMPT'S PROBLEM"), 3 tries in total, the better one is kept;
- progress is saved after every batch, so a run can stop at any time and the next one continues.

    python -m reelbot.library            (one run: draws until the budget or the time is used)
"""
import base64
import json
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from . import budget, config
from .draw import _sanitize

DIR = config.DATA_DIR / "library"
WANTED = DIR / "wanted.txt"
OUT = DIR / "drawings.json"
BATCH = 3   # 3 drawings per request: with 4 the long answer sometimes came back as broken JSON
MAX_TRIES = 3
PASS = 8
KEEP_REELS = 1          # requests kept on the test key for 1 reel (spare / slot backup), never spent on drawing
# (7 Dec 2026: with 2 kept, the library never got a single request in 9 runs)
BATCH_COST = 2          # one drawing request + one picture check
RUN_MINUTES = 50

PROMPT = """You are the lead illustrator of a hit animated explainer channel (dark, cinematic, glowing 2D style).
Draw each object below as a RICH, believable 2D illustration in SVG - not a generic icon. It must look like the real
thing at a glance (a stomach is a real stomach shape with folds, a tooth has roots, an engine has parts):
- 15-40 shapes: a base shape, shading (a darker shape on one side), highlights (light shapes/arcs), and details.
- Gradients are encouraged (define them in <defs>, give them ids). Colours that glow on a dark navy background.
- No text, no letters, outlines at most 6 wide. Objects get no faces; ANIMALS get their real eyes (dark eye + white
  highlight), never cartoon smiles.
- ANIMALS are the EXACT species named, side view facing right, semi-realistic (believable proportions, fur/scale/feather
  texture strokes, shading) with the features that make it recognisable at a glance, e.g. goldfish: round orange-gold
  body with scales, big flowing double tail and fins, large eyes; lion: tawny body, thick dark-brown mane framing the
  face, tufted tail tip; shark: grey torpedo body, tall dorsal fin, gill slits, white belly. Put the tail/fins/wings
  in class="move" so they swim/flap.
- ANIMATED LAYERS: wrap the parts that should move in <g class="..."> so they come alive:
    class="liquid"  - fluids/contents that slosh (acid in a stomach, water in a glass, lava). Clip them inside the
                      container with a <clipPath> so they move INSIDE it. Add a lighter surface line on top.
    class="bubbles" - a few small circles that rise (in liquids, fizz, gas)
    class="glow"    - the part that matters most, which pulses with light (hot core, acid, energy, a key organ)
    class="move"    - parts that bob or wiggle (tentacles, flames, a heart beating, gears' arm)
    class="spin"    - parts that rotate (fans, wheels, gears, planets' rings)
    class="pulse"   - things that throb/scale (heart, warning light)
  Every object should have at least one animated layer, and its most important part in class="glow".
Coordinate system: the object sits on the ground at (0,0) (bottom centre), extends upward into negative y,
and fits inside x -200..200, y -400..0 (about 300 units tall for tall objects, smaller for small ones).

Objects:
{objects}

Return ONLY JSON: {{"name": "<svg elements only (defs, g, path, rect, circle, ellipse, polygon, line, clipPath), no <svg> wrapper>", ...}}

QUALITY BAR (this drawing goes into a permanent library and is reused in many videos):
- 40-90 shapes. Build bodies from smooth curved <path>s (cubic beziers), NEVER rectangles, trapezoids or boxes.
- Four-legged animals: a curved torso (chest deeper than the hips), a neck, a head with muzzle/snout, ears, an eye
  with highlight, four legs with visible joints (thigh, knee, lower leg, paw/hoof) - the far legs a shade darker -
  and the tail. Get the proportions of THAT species right (cheetah slim and long-legged, bear heavy, lion with a mane
  that frames the whole face and neck).
- Fish/sea animals: correct fin positions, gill line, scales or skin pattern. Birds: beak shape, wing feathers, legs.
- People: a natural figure with clothes of their era; simple face (eyes, nose, mouth). Buildings and machines:
  real structure (windows, columns, wheels, rivets).
- Use colours you write as attributes (fill="#E8A040", stop-color="#..."), never style="...".
- IT MUST MOVE (required, or the drawing is rejected): put the part that naturally moves in class="move" or "spin":
  animals: tail (dog's tail wags, cat's tail sways), fins, wings, trunk, ears; fish: tail fin and fins;
  vehicles: wheels/propellers/rotors in class="spin" (cars and trains also get exhaust/steam puffs in class="move");
  machines: gears and fans in class="spin"; people: an arm or the head; fire/flags/water: flames, cloth, waves in
  class="move"; buildings/landmarks: a flag, smoke, birds, lit windows (class="glow") or clouds drifting (class="move")."""

CHECK = """This contact sheet shows {n} drawings on a dark navy background, each labelled with its name:
{names}
Score each 1-10: would a viewer instantly recognise it as exactly that thing (shape, proportions, colours, key
features), and does it look polished rather than blocky (no boxes for bodies, no all-black blobs)? Be strict.
Return ONLY JSON: {{"scores": [{{"name": "...", "score": 7, "note": "what is wrong, in one short line"}}]}}"""


def wanted() -> list[dict]:
    out = []
    for line in WANTED.read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            cat, name, desc = (x.strip() for x in line.split("|", 2))
            out.append({"cat": cat, "name": name, "desc": desc})
    return out


def load() -> dict:
    try:
        return json.loads(OUT.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save(lib: dict) -> None:
    DIR.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(lib, indent=1, ensure_ascii=False) + "\n")


def _styles(markup: str) -> str:
    """style="fill:#x;stroke:#y" -> fill="#x" stroke="#y" (otherwise the sanitiser drops them and fills turn black)."""
    def rep(m):
        parts = [p.split(":", 1) for p in m.group(1).split(";") if ":" in p]
        return " ".join(f'{k.strip()}="{v.strip()}"' for k, v in parts if re.fullmatch(r"[a-z-]+", k.strip()))
    return re.sub(r'style="([^"]*)"', rep, markup or "")


def moves(svg: str) -> bool:
    return "part-move" in svg or "part-spin" in svg


def _shared() -> set[str]:
    """Names the Shorts bot's library already has (finished): reused by draw.library(), so never drawn here."""
    try:
        from .draw import library as _all
        return set(_all())
    except Exception:  # noqa: BLE001
        return set()


def pending(lib: dict) -> list[dict]:
    have = _shared()
    return [w for w in wanted() if w["name"] not in have
            and not (lib.get(w["name"], {}).get("score", 0) >= PASS and moves(lib[w["name"]]["svg"]))
            and (lib.get(w["name"], {}).get("tries", 0) < MAX_TRIES or lib.get(w["name"], {}).get("unchecked"))]


def _sheet(items: list[tuple[str, str]], png: Path) -> None:
    cells = "".join(
        f'<div class="c"><svg viewBox="-220 -420 440 440" width="440" height="440">{svg}</svg><p>{name}</p></div>'
        for name, svg in items)
    html = png.with_suffix(".html")
    html.write_text(f"""<html><body style="margin:0;background:#0B1430;width:{440 * len(items)}px">
<style>.c{{display:inline-block;width:440px;text-align:center}}p{{color:#fff;font:28px sans-serif;margin:4px}}</style>
{cells}</body></html>""")
    subprocess.run(["node", str(config.ROOT / "scripts" / "sheet.mjs"), str(html), str(png), str(440 * len(items))],
                   check=True, timeout=180)


def run(minutes: float = RUN_MINUTES) -> int:
    from .script_gen import ScriptError, call_gemini
    lib, t0, done = load(), time.time(), 0
    keep = KEEP_REELS * budget.REEL_COST
    while (time.time() - t0) / 60 < minutes:
        todo = pending(lib)
        if not todo:
            print(f"[library] all {len(wanted())} drawings are done")
            break
        if budget.left("test") < keep + BATCH_COST:
            print(f"[library] test key: {budget.left('test')} requests left; {keep} are kept for spares and backups")
            break
        unchecked = [w for w in todo if (lib.get(w["name"]) or {}).get("unchecked") and lib[w["name"]].get("svg")]
        if unchecked:   # drawn earlier but Google was too busy to score them: score them now (1 request, no redraw)
            drawn = [(w, lib[w["name"]]["svg"], int(lib[w["name"]].get("tries", 1)), {}) for w in unchecked[:BATCH]]
            batch = []
        else:
            batch = todo[:BATCH]
        lines = []
        for w in batch:
            note = (lib.get(w["name"]) or {}).get("note")
            lines.append(f"- {w['name']}: {w['desc']}" + (f"  FIX THE LAST ATTEMPT'S PROBLEM: {note}" if note else ""))
        if batch:
            try:
                res = call_gemini([{"text": PROMPT.format(objects="\n".join(lines))}], 0.4, tag="library")
            except ScriptError as e:
                print(f"[library] drawing failed ({e}); stopping for now")
                break
            drawn = []
            for w in batch:
                old = lib.get(w["name"]) or {}
                svg = _sanitize(_styles(res.get(w["name"], "") if isinstance(res, dict) else ""), prefix=w["name"])
                tries = int(old.get("tries", 0)) + 1
                if not svg:
                    lib[w["name"]] = {**old, "cat": w["cat"], "desc": w["desc"], "tries": tries,
                                      "note": old.get("note") or "the drawing was missing or broken"}
                    lib[w["name"]].setdefault("score", 0)
                    lib[w["name"]].setdefault("svg", "")
                    continue
                drawn.append((w, svg, tries, old))
        if drawn:
            with tempfile.TemporaryDirectory() as t:
                png = Path(t) / "sheet.png"
                try:
                    _sheet([(w["name"], svg) for w, svg, _, _ in drawn], png)
                    img = base64.b64encode(png.read_bytes()).decode()
                    res = call_gemini([{"text": CHECK.format(n=len(drawn), names=", ".join(w["name"] for w, *_ in drawn))},
                                       {"inline_data": {"mime_type": "image/png", "data": img}}], 0.1, tag="library-check")
                    scores = {str(s.get("name")): s for s in (res.get("scores") or res.get("items") or [])
                              if isinstance(s, dict)}
                except (ScriptError, subprocess.SubprocessError, OSError) as e:
                    print(f"[library] picture check failed ({e}); the drawings are kept and checked next time")
                    for w, svg, tries, old in drawn:   # keep the drawing: next run only scores it (no redraw)
                        lib[w["name"]] = {**old, "svg": svg, "cat": w["cat"], "desc": w["desc"], "tries": tries,
                                          "score": old.get("score", 0), "unchecked": True}
                    save(lib)
                    break
            for w, svg, tries, old in drawn:
                s = scores.get(w["name"]) or {}
                try:
                    score = float(s.get("score", 0))
                except (TypeError, ValueError):
                    score = 0.0
                note = str(s.get("note") or "")[:200]
                if not moves(svg):
                    score, note = min(score, 7), (note + "; nothing moves: put a natural moving part in class=move/spin").strip("; ")
                if score >= float(old.get("score", 0)) or (lib.get(w["name"]) or {}).get("unchecked"):  # the better one
                    lib[w["name"]] = {"svg": svg, "cat": w["cat"], "desc": w["desc"], "score": score, "tries": tries,
                                      "note": "" if score >= PASS else note}
                else:
                    lib[w["name"]] = {**old, "tries": tries, "note": note or old.get("note", "")}
                done += 1
                print(f"[library] {w['name']}: {score:g}/10 (try {tries})" + (f" - {note}" if score < PASS else ""))
        save(lib)
    good = sum(1 for v in lib.values() if v.get("score", 0) >= PASS and moves(v.get("svg", "")))
    print(f"[library] {good}/{len(wanted())} own drawings pass (8+ and moving), {len(pending(lib))} still to draw, "
          f"{len(_shared())} ready drawings in all (with the Shorts bot's); {done} drawn this run")
    return 0


if __name__ == "__main__":
    sys.exit(run())

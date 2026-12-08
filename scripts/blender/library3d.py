"""3D object library: the AI designs objects as safe JSON parts (model3d.py), Blender builds and photographs them,
the AI scores the photo; only objects that score 8+/10 are kept (data/library3d/models.json, shared by both bots).

    python scripts/blender/library3d.py build [minutes]     -> grow the library (TEST key; daily workflow)
    python scripts/blender/library3d.py ensure plan.json     -> build every object a 3D video needs that the
                                                                library lacks (up to 2 tries), into plan.json
Runs with Python 3.13 + bpy (Blender as a module) + requests.
"""
import base64
import json
import math
import sys
import tempfile
import time
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import model3d as M  # noqa: E402

LIB = ROOT / "data" / "library3d" / "models.json"
PASS, BATCH, MAX_TRIES = 8, 3, 3

DESIGN = """You are a 3D modeller for a premium animated explainer channel (stylised, colourful, Pixar-like toys).
Build each object below out of simple 3D parts so it is INSTANTLY recognisable as exactly that thing.

Each part: {{"shape": "cube|sphere|cylinder|cone|torus|capsule|plane", "size": [width, depth, height] in metres,
"at": [x, y, z] of the part's centre, "rot": [x, y, z] degrees, "color": "#rrggbb",
"finish": "matte|gloss|metal|glass|glow|rubber|fur|water|lava", "glow": 0-30 (light it gives off),
"bevel": 0-0.2 (rounded edges), "bumpy": 0-1 (rock, bark, fur texture),
"anim": "none|spin|bob|pulse|flicker|wobble|flap|sway|drip" (parts that move by themselves)}}
Rules:
- The object stands on the ground at z=0, its front faces -Y. Real proportions; typical size of the real thing.
- 12-60 parts: the main body, then every feature that makes it recognisable (a drum: shell, skin, metal rims,
  tension rods, sticks; a volcano: rocky cone, glowing crater, lava streams down the sides, smoke puffs above;
  a car: body, cabin, windows, 4 wheels with rims, lights; an animal: body, head, eyes with highlights, ears,
  legs, tail in the right colours).
- Toruses are flat rings lying in the XY plane: size [outer width, outer depth, tube thickness].
- At least one part has an anim (wheels spin, flames flicker, wings flap, tails sway, lava drips, smoke bobs).
- Rich colour: at least 3 colours, glow only where the real thing glows.

Objects:
{objects}

Return ONLY JSON: {{"<name>": {{"parts": [ ... ]}}, ...}} with exactly these names."""

CHECK = """This picture shows {n} 3D objects on a dark stage, left to right: {names}.
Score each 1-10: would a viewer instantly recognise it as exactly that thing (shape, proportions, colours, key
parts)? Broken, floating or messy parts score low. Be strict.
Return ONLY JSON: {{"scores": [{{"name": "...", "score": 7, "note": "what to fix, one short line"}}]}}"""


def load() -> dict:
    try:
        return json.loads(LIB.read_text())
    except (FileNotFoundError, ValueError):
        return {}


def save(lib: dict) -> None:
    LIB.parent.mkdir(parents=True, exist_ok=True)
    LIB.write_text(json.dumps(lib, indent=1, ensure_ascii=False) + "\n")


def good(lib: dict) -> dict:
    return {k: v["spec"] for k, v in lib.items() if v.get("score", 0) >= PASS and v.get("spec")}


def design(items: list[tuple[str, str, str]]) -> dict:
    """items: [(name, description, note from the last try)] -> {name: spec}"""
    from reelbot.script_gen import _gemini
    lines = "\n".join(f"- {n}: {d}" + (f"  FIX THE LAST ATTEMPT'S PROBLEM: {note}" if note else "") for n, d, note in items)
    res = _gemini(DESIGN.format(objects=lines), 0.5, tag="model3d")
    return {n: res[n] for n, _, _ in items if isinstance(res, dict) and isinstance(res.get(n), dict)}


def photo(specs: dict, path: str) -> None:
    """Photographs the objects side by side (a 3/4 view, studio light) for the picture check."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device, sc.cycles.samples, sc.cycles.use_denoising = "CPU", 16, True
    sc.view_settings.view_transform, sc.view_settings.look = "AgX", "AgX - Punchy"
    w = bpy.data.worlds.new("w")
    sc.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.03, 0.04, 0.09, 1)
    x = 0.0
    for name, sp in specs.items():
        r = M.build(sp, name)
        k = 1.8 / M.extent(sp)   # every object fits a 1.8 m box, whatever its shape
        r.scale = (k, k, k)
        r.location = (x, 0, 0)
        r.rotation_euler = (0, 0, math.radians(-25))
        x += 2.8
    bpy.ops.mesh.primitive_plane_add(size=60)
    stage = bpy.context.active_object
    m = bpy.data.materials.new("stage")
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.08, 0.09, 0.14, 1)
    stage.data.materials.append(m)
    for loc, rot, e, col in (((x / 2, -5, 5), (45, 0, 15), 1500, (1, 0.97, 0.92)), ((-3, 4, 4), (-55, 0, -140), 600, (0.5, 0.7, 1))):
        bpy.ops.object.light_add(type="AREA", location=loc)
        lt = bpy.context.active_object
        lt.data.energy, lt.data.size, lt.data.color = e, 5, col
        lt.rotation_euler = tuple(math.radians(a) for a in rot)
    bpy.ops.object.camera_add(location=(x / 2 - 1.4, -(4.0 + 1.9 * len(specs)), 2.6 + 0.3 * len(specs)))
    cam = bpy.context.active_object
    sc.camera = cam
    cam.rotation_euler = (math.radians(76), 0, 0)
    cam.data.lens = 32
    sc.render.resolution_x, sc.render.resolution_y = int(520 * max(1, len(specs))), 620
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)


def check(specs: dict) -> dict:
    from reelbot.script_gen import call_gemini
    with tempfile.TemporaryDirectory() as t:
        png = str(Path(t) / "sheet.png")
        photo(specs, png)
        img = base64.b64encode(Path(png).read_bytes()).decode()
    res = call_gemini([{"text": CHECK.format(n=len(specs), names=", ".join(specs))},
                       {"inline_data": {"mime_type": "image/png", "data": img}}], 0.1, tag="model3d-check")
    return {str(s.get("name")): s for s in (res.get("scores") or res.get("items") or []) if isinstance(s, dict)}


def improve(lib: dict, items: list[tuple[str, str]]) -> None:
    """One round for up to BATCH objects: design -> photo -> score; keeps the better of old and new."""
    todo = [(n, d, (lib.get(n) or {}).get("note", "")) for n, d in items]
    specs = design(todo)
    if not specs:
        return
    scores = check(specs)
    for n, d in items:
        old = lib.get(n) or {}
        tries = int(old.get("tries", 0)) + 1
        if n not in specs:
            lib[n] = {**old, "desc": d, "tries": tries, "note": old.get("note") or "missing or broken"}
            continue
        s = scores.get(n) or {}
        try:
            score = float(s.get("score", 0))
        except (TypeError, ValueError):
            score = 0.0
        if score >= float(old.get("score", 0)):
            lib[n] = {"spec": specs[n], "desc": d, "score": score, "tries": tries,
                      "note": "" if score >= PASS else str(s.get("note", ""))[:200]}
        else:
            lib[n] = {**old, "tries": tries, "note": str(s.get("note", ""))[:200]}
        print(f"[library3d] {n}: {score:g}/10 (try {tries})")


def ensure(plan_path: str) -> int:
    """Every object a 3D video names gets a 3D model (library first, else designed now, up to 2 rounds)."""
    plan = json.loads(Path(plan_path).read_text())
    lib = load()
    want = {}
    for s in plan["shots"]:
        for ob in (s.get("params") or {}).get("objects") or []:
            if ob.get("name"):
                want[ob["name"]] = ob.get("desc") or ob["name"].replace("_", " ")
    missing = [(n, d) for n, d in want.items() if n not in good(lib)]
    print(f"[library3d] this video needs {len(want)} object(s); {len(missing)} not in the library yet: {[n for n, _ in missing]}")
    for _ in range(2):
        missing = [(n, d) for n, d in missing if n not in good(lib)]
        for i in range(0, len(missing), BATCH):
            try:
                improve(lib, missing[i:i + BATCH])
            except Exception as e:  # noqa: BLE001 - AI busy: the shot falls back to a cut-out
                print(f"[library3d] couldn't design {missing[i:i + BATCH]}: {str(e)[:150]}")
        save(lib)
    plan["models"] = {n: lib[n]["spec"] for n in want if n in lib and lib[n].get("spec") and lib[n].get("score", 0) >= 6}
    Path(plan_path).write_text(json.dumps(plan, indent=1, ensure_ascii=False))
    print(f"[library3d] 3D models ready for {len(plan['models'])}/{len(want)} object(s)")
    return 0


def build(minutes: float = 40) -> int:
    lib, t0 = load(), time.time()
    wanted = []
    for line in (ROOT / "data" / "library" / "wanted.txt").read_text().splitlines():
        if line.strip() and not line.startswith("#"):
            _, name, desc = (x.strip() for x in line.split("|", 2))
            wanted.append((name, desc))
    while (time.time() - t0) / 60 < minutes:
        todo = [(n, d) for n, d in wanted if n not in good(lib) and int((lib.get(n) or {}).get("tries", 0)) < MAX_TRIES]
        if not todo:
            break
        try:
            improve(lib, todo[:BATCH])
        except Exception as e:  # noqa: BLE001
            print(f"[library3d] stopping for now: {str(e)[:150]}")
            break
        save(lib)
    print(f"[library3d] {len(good(lib))} 3D objects pass (8+)")
    return 0


if __name__ == "__main__":
    if sys.argv[1] == "ensure":
        sys.exit(ensure(sys.argv[2]))
    sys.exit(build(float(sys.argv[2]) if len(sys.argv) > 2 else 40))

"""Catch problems early and repair them, so the final quality gate passes first time.

preview(): renders ONE still per scene (seconds, not minutes) plus a layout audit from the browser
           (text cut off / off-screen / overlapping / broken), then an AI visual review of the stills.
fix_scenes(): sends the exact problems back to Gemini, which rewrites ONLY the broken parts of those scenes
           (shorter card text, different prop, simpler shot...). Narration is never changed here, so the
           recorded voice still matches. Broken drawn objects are dropped and replaced by library props.
The checks themselves are never relaxed: the video is fixed, not the checker.
"""
import json
import subprocess
from pathlib import Path

from . import config
from .spec import build_render_spec, normalize_script, prompt_catalog, prune_undrawn

FIX_PROMPT = """You fix scenes of an animated vertical video so they pass a strict visual quality check.
Change ONLY what is needed to fix each listed problem. Never change "narration" or "emotion".
Typical fixes: shorten card/label/popup text (headline max ~16 chars, label max ~14), remove a popup that
overlaps a card, use a library prop instead of a broken drawn object, use fewer props, pick a simpler card type,
or switch a cluttered shot to a close-up. If the picture doesn't show what the line says, SHOW IT: add the right
props/people, an action or state (e.g. swimming in honey -> effect {{"type": "flood", "color": "#D9961E"}} and
character action "swim"), or a fitting background. Only use values from the catalog. Never use emoji.

Problems found:
{problems}

Scenes with problems (index: JSON):
{scenes}

Drawn objects that may be removed if they look broken: {objects}

Catalog:
{catalog}

Return ONLY JSON:
{{"scenes": [{{"index": 0, "scene": {{...the full fixed scene, same keys as given...}}}}],
  "remove_objects": ["names of drawn objects that look broken"]}}"""


def _est_durations(script: dict) -> list[float]:
    return [max(1.6, len(sc["narration"].split()) / 2.6 + 0.35) for sc in script["scenes"]]


def preview(script: dict, workdir: Path, durations: list[float] | None = None,
            ai_scenes: list[int] | None = None) -> list[dict]:
    """Returns problems [{"scene": i, "issue": str, "by": "code"|"ai"}] (empty = looks clean).
    The free code check runs on every scene. The AI image check (one request) looks at every scene, or only at
    ai_scenes when given ([] = skip the AI check)."""
    spec = build_render_spec(script, [], durations or _est_durations(script), "")
    spec["shots"] = []  # judge each scene's own layout (the hero/reaction cut-ins are checked in the final video)
    # mid-scene stills, plus one just before the end (wordmark)
    times = [round((sc["start"] + sc["end"]) / 2, 3) for sc in spec["scenes"]]
    spec["preview_times"] = times
    out = workdir / "preview"
    spec_path = workdir / "preview_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False))
    subprocess.run(["node", str(config.ROOT / "renderer" / "render.mjs"), str(spec_path), str(out), "--preview"],
                   check=True, timeout=600)
    audit = json.loads((out / "audit.json").read_text())
    problems = [{"scene": i, "issue": msg, "by": "code"} for i, msgs in enumerate(audit) for msg in msgs]
    # free check: the main subject (e.g. the cat) must be on screen in most wide shots
    from .spec import ANIMAL_NAMES, CINE_PEOPLE, FURNITURE_NAMES, OBJECT_NAMES, PROPS
    raw = str(script.get("subject") or "").strip().lower().replace(" ", "_")
    known = set(PROPS) | set(CINE_PEOPLE) | set(ANIMAL_NAMES) | set(FURNITURE_NAMES) | set(OBJECT_NAMES) | set(script.get("drawn", {}))
    subj = raw if raw in known else None  # exact names only (never guess "soup" -> "vat")
    if subj:
        wide = [i for i, sc in enumerate(script["scenes"])
                if sc.get("shot") != "closeup" and sc["card"].get("type") in ("none", "headline")]
        has = [i for i in wide if any(p["name"] == subj for p in script["scenes"][i].get("props", []))]
        if wide and len(has) < max(1, round(len(wide) * 0.6)):
            for i in [i for i in wide if i not in has][:5]:
                problems.append({"scene": i, "by": "code", "issue": f"the main subject '{subj}' is not on screen: show "
                                 f"the {subj} doing what this line says (action, jump_onto, grow_big, walk_in...)"})
    # free check: a wide shot needs a real environment (at least 2 props/people, or a data card)
    for i, sc in enumerate(script["scenes"]):
        if sc.get("shot") == "closeup" or sc["card"].get("type") not in ("none", "headline"):
            continue
        n = sum(max(1, int(p.get("count") or 1)) for p in sc.get("props", [])) + len(sc.get("symbols", []))
        if n < 2:
            problems.append({"scene": i, "by": "code", "issue": "the scene looks empty: build an environment with 2-4 "
                             "props/people in different slots, reacting or doing an action that fits the line"})
    idx = list(range(len(times))) if ai_scenes is None else [i for i in ai_scenes if 0 <= i < len(times)]
    if idx:
        from .qa import review_images
        stills = [(out / f"still-{i:02d}.jpg").read_bytes() for i in idx]
        for p in review_images(stills, script, final=False, lines=[script["scenes"][i]["narration"] for i in idx]):
            f = p["frame"]
            problems.append({"scene": idx[f] if 0 <= f < len(idx) else -1, "issue": p["issue"], "by": "ai"})
    print(f"[preview] {len(problems)} problem(s): {json.dumps(problems, ensure_ascii=False)[:500]}")
    return problems


def autofill(script: dict, problems: list[dict]) -> list[dict]:
    """Free, no-AI repairs for the code checks: put the missing subject into the scene, fill empty scenes.
    Returns the problems that still need the AI."""
    subj_raw = str(script.get("subject") or "").strip().lower().replace(" ", "_")
    from .spec import ANIMAL_NAMES, CINE_PEOPLE, FURNITURE_NAMES, OBJECT_NAMES, PROPS
    known = set(PROPS) | set(CINE_PEOPLE) | set(ANIMAL_NAMES) | set(FURNITURE_NAMES) | set(OBJECT_NAMES) | \
        set(script.get("drawn") or {})
    if subj_raw not in known:  # never add a name the renderer can't draw (it would be dropped or drawn as nothing)
        subj_raw = ""
    left = []
    for p in problems:
        i = p.get("scene", -1)
        if p.get("by") != "code" or not (0 <= i < len(script["scenes"])):
            left.append(p)
            continue
        sc = script["scenes"][i]
        props = sc.setdefault("props", [])
        used = {q.get("slot") for q in props}
        free = [s for s in ("back_right", "back_left", "front_right", "front_left", "back_center") if s not in used]
        if "main subject" in p["issue"] and subj_raw and free and len(props) < 4:
            props.append({"name": subj_raw, "slot": free[0], "count": 1, "anim": "pop"})
        elif "looks empty" in p["issue"] and free:
            if subj_raw and all(q["name"] != subj_raw for q in props) and len(props) < 4:
                props.append({"name": subj_raw, "slot": free.pop(0), "count": 1, "anim": "pop"})
            if free and len(props) < 4:
                props.append({"name": "person", "slot": free[0], "count": 2, "anim": "pop", "expression": "shocked"})
        else:
            left.append(p)
    return left


def fix_scenes(script: dict, problems: list[dict]) -> bool:
    """Patches the script in place. Returns True if anything was changed."""
    from .script_gen import _gemini
    idx = sorted({p["scene"] for p in problems if 0 <= p.get("scene", -1) < len(script["scenes"])})
    if not idx:  # problem not tied to a scene: let the AI look at all of them
        idx = list(range(len(script["scenes"])))
    scenes = "\n".join(f"{i}: {json.dumps(script['scenes'][i], ensure_ascii=False)}" for i in idx)
    plist = "\n".join(f"- scene {p.get('scene', '?')}: {p['issue']}" for p in problems)
    res = _gemini(FIX_PROMPT.format(problems=plist, scenes=scenes, catalog=prompt_catalog(),
                                    objects=", ".join(script.get("drawn", {})) or "(none)"), 0.3,
                  tag="autofix", quick=True)
    changed = False
    for item in res.get("scenes") or []:
        try:
            i, new = int(item["index"]), dict(item["scene"])
        except (KeyError, TypeError, ValueError):
            continue
        if 0 <= i < len(script["scenes"]):
            old = script["scenes"][i]
            new["narration"], new["emotion"] = old["narration"], old.get("emotion", "calm")
            script["scenes"][i] = new
            changed = True
    drop = [o for o in (res.get("remove_objects") or []) if o in script.get("drawn", {})]
    for o in drop:
        script["drawn"].pop(o, None)
        changed = True
    # re-validate everything against the catalog (same rules as a fresh script)
    drawn = script.get("drawn", {})
    script.pop("visuals", None)
    normalize_script(script)
    script["drawn"] = drawn
    prune_undrawn(script, drawn)
    print(f"[autofix] fixed scenes {idx}, dropped objects {drop}" if changed else "[autofix] nothing changed")
    return changed

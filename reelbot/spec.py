"""Bridges the script (from Gemini) and the 2D renderer.

The allowed backgrounds / props / poses / expressions / costumes are read from
the renderer's JS files, so there is one source of truth.
"""
import json
import re
import unicodedata

from . import config

R = config.ROOT / "renderer"


def _keys(file: str, pattern: str) -> list[str]:
    return re.findall(pattern, (R / file).read_text(encoding="utf-8"), flags=re.M)


def _array(file: str, var: str) -> list[str]:
    src = (R / file).read_text(encoding="utf-8")
    m = re.search(rf"{var}\s*=\s*\[([^\]]*)\]", src)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []


CINE_BACKGROUNDS = _keys("cine.js", r"^    (\w+)\(r\) \{")
BACKGROUNDS = CINE_BACKGROUNDS + _keys("backgrounds.js", r"^    (\w+)\(r\) \{")
PROPS = _keys("props.js", r"^    (\w+): \(\) =>")
POSES = _keys("character.js", r"^    (\w+):\s*\{ L:")
EXPRESSIONS = _array("character.js", "SYNAPTIC_EXPRESSIONS")
COSTUMES = _array("character.js", "SYNAPTIC_COSTUMES")
_cine = (R / "cine.js").read_text(encoding="utf-8")
def _cine_list(var):
    m = re.search(rf"const {var} = \[([^\]]*)\]", _cine)
    return re.findall(r'"([^"]+)"', m.group(1)) if m else []
HEADWEAR, OUTFITS, ITEMS = _cine_list("HEADWEAR"), _cine_list("OUTFITS"), _cine_list("ITEMS")
_pm = re.search(r"const PEOPLE = \{(.*?)\n  \};", _cine, re.S)
CINE_PEOPLE = re.findall(r"(\w+): \{", _pm.group(1)) if _pm else []
HAIR = ["none", "tuft", "ponytail", "curly", "bun"]
ACTIONS, STATES = _cine_list("ACTIONS"), _cine_list("STATES")
_animals_js = (R / "animals.js").read_text(encoding="utf-8")
def _obj_keys(var):
    m = re.search(rf"const {var} = \{{(.*?)\n  \}};", _animals_js, re.S)
    return re.findall(r"^\s{4}(\w+):", m.group(1), re.M) if m else []
ANIMAL_NAMES, FURNITURE_NAMES = _obj_keys("ANIMALS"), _obj_keys("FURNITURE")
_objects_js = (R / "objects.js").read_text(encoding="utf-8")
_om = re.search(r"const O = \{(.*?)\n  \};", _objects_js, re.S)
OBJECT_NAMES = re.findall(r"^\s{4}(\w+):", _om.group(1), re.M) if _om else []
_EXTRA_NAMES: set[str] = set()

SLOTS = ["back_left", "back_center", "back_right", "front_left", "front_right", "center",
         "sky_left", "sky_center", "sky_right"]
ANIMS = ["pop", "rise", "fall", "float", "shake", "spin", "grow", "pulse", "march", "flash", "fly_in", "orbit", "zoom_in",
         "jump_onto", "walk_in", "hop", "grow_big", "none"]
EFFECTS = ["flood", "rain", "snow", "explosion", "fire_glow", "spotlight", "sparkles", "shake", "shockwave", "impact",
           "speed_lines", "dust", "light_rays", "stars"]
SHOTS = ["wide", "closeup", "low_angle", "high_angle", "dutch", "tracking", "crash_zoom"]
TRANSITIONS = ["cut", "whip", "zoom", "flash", "dip", "slide"]
PEOPLE = ["person", "man", "woman", "child", "scientist", "elder", "worker", "soldier", "farmer", "king"]
CARDS = ["headline", "stat", "quote", "big_text", "pair", "pie", "calendar", "timeline", "bars", "icon_grid", "equation",
         "gauge", "clock", "thermometer", "none"]
POSITIONS = ["center", "left", "right", "corner", "hidden"]
MOODS = ["day", "dusk", "night"]
POPUP_COLORS = ["red", "yellow", "white", "dark"]
EMOTIONS = ["calm", "excited", "dramatic", "sad", "funny", "mysterious", "shocked"]

SYNONYMS = {
    "man": "person", "woman": "person", "people": "person", "crowd": "person", "kid": "child",
    "army": "soldier", "troops": "soldier", "emu": "big_bird", "ostrich": "big_bird",
    "money": "coins", "cash": "coins", "dollar": "coins", "flame": "fire", "boom": "explosion",
    "beer": "barrel", "drink": "cup", "coffee": "cup", "medicine": "pill", "cell": "bacteria",
    "germ": "bacteria", "bug": "virus", "earth": "planet", "boat": "ship", "storm": "lightning",
    "water": "water_drop", "ice": "snowflake", "computer_screen": "computer", "laptop": "computer",
}


def _is_emoji(s: str) -> bool:
    s = s.strip()
    return 0 < len(s) <= 8 and not re.search(r"[A-Za-z0-9]", s) and any(
        unicodedata.category(c) in ("So", "Sk") for c in s)


def _pick(value, allowed, default):
    v = str(value or "").strip().lower().replace(" ", "_").replace("-", "_")
    return v if v in allowed else default


def _prop_name(name) -> str | None:
    raw = str(name or "").strip()
    if _is_emoji(raw):
        return None  # no emoji: objects are drawn (library, characters, or newly drawn "objects")
    key = raw.lower().replace(" ", "_").replace("-", "_")
    if key in PROPS or key in CINE_PEOPLE or key in ANIMAL_NAMES or key in FURNITURE_NAMES or key in OBJECT_NAMES \
            or key in _EXTRA_NAMES:
        return key
    if key in SYNONYMS:
        return SYNONYMS[key]
    for p in PROPS:  # "old_barrel" -> barrel
        if p in key:
            return p
    return None


def _text(v, n=80) -> str:
    """Clean text, shortened at a whole word (never mid-word like 'CONDUCTIVIT')."""
    s = re.sub(r"\s+", " ", str(v or "")).strip()
    if len(s) <= n * 1.3:  # slightly long is fine: the renderer shrinks the font to fit
        return s
    cut = s[:n + 1].rsplit(" ", 1)[0]
    return cut if " " in s[:n + 1] else s[:n]


def normalize_scene(s: dict, idx: int) -> dict:
    card = s.get("card") or {}
    ctype = _pick(card.get("type"), CARDS, "headline" if card.get("title") else "none")
    clean_card = {"type": ctype}
    if ctype == "headline":
        clean_card.update(title=_text(card.get("title"), 40).upper(), subtitle=_text(card.get("subtitle"), 50))
        if not clean_card["title"]:
            clean_card = {"type": "none"}
    elif ctype == "stat":
        items = [{"label": _text(i.get("label"), 30), "value": _text(i.get("value"), 14),
                  "color": _pick(i.get("color"), ["yellow", "orange", "red"], "yellow")}
                 for i in (card.get("items") or []) if isinstance(i, dict) and i.get("value")][:3]
        clean_card.update(title=_text(card.get("title"), 30).upper(), items=items)
        if not items:
            clean_card = {"type": "none"}
    elif ctype == "quote":
        clean_card.update(text=_text(card.get("text") or card.get("title"), 160), author=_text(card.get("author"), 50))
    elif ctype == "big_text":
        clean_card.update(title=_text(card.get("title"), 40).upper(),
                          lines=[_text(x, 40) for x in (card.get("lines") or [])][:3])
    elif ctype == "gauge":
        try:
            v = float(re.sub(r"[^0-9.]", "", str(card.get("value", ""))) or 0)
        except ValueError:
            v = 0
        clean_card.update(value=max(0, min(100, v)), display=_text(card.get("display") or f"{v:g}%", 12),
                          label=_text(card.get("label"), 22))
    elif ctype == "clock":
        clean_card.update(title=_text(card.get("title"), 22).upper(),
                          speed=max(1, min(60, int(re.sub(r"[^0-9]", "", str(card.get("speed", "8"))) or 8))))
    elif ctype == "thermometer":
        try:
            v = float(re.sub(r"[^0-9.]", "", str(card.get("value", ""))) or 50)
        except ValueError:
            v = 50
        clean_card.update(value=max(0, min(100, v)), title=_text(card.get("title"), 16))
    elif ctype == "equation":
        left, right = _prop_name(card.get("left")), _prop_name(card.get("right"))
        clean_card.update(title=_text(card.get("title"), 26).upper(), left=left, right=right,
                          op=_text(card.get("op") or "=", 2), left_label=_text(card.get("left_label"), 18).upper(),
                          right_label=_text(card.get("right_label"), 18).upper())
        if not (left and right):
            clean_card = {"type": "none"}
    elif ctype == "pie":
        try:
            val = float(re.sub(r"[^0-9.]", "", str(card.get("value", ""))) or 0)
        except ValueError:
            val = 0
        clean_card.update(value=max(0.5, min(100, val or 1)), title=_text(card.get("title"), 20).upper(),
                          subtitle=_text(card.get("subtitle"), 40))
    elif ctype == "calendar":
        clean_card.update(title=_text(card.get("title"), 24).upper(), value=_text(card.get("value"), 8).upper(),
                          unit=_text(card.get("unit"), 12).upper())
        if not clean_card["value"]:
            clean_card = {"type": "none"}
    elif ctype == "timeline":
        items = [{"year": _text(i.get("year"), 10), "label": _text(i.get("label"), 22)}
                 for i in (card.get("items") or []) if isinstance(i, dict) and i.get("year")][:5]
        clean_card.update(title=_text(card.get("title"), 26).upper(), items=items)
        if len(items) < 2:
            clean_card = {"type": "none"}
    elif ctype == "bars":
        items = [{"label": _text(i.get("label"), 16), "value": _text(i.get("value"), 14),
                  "display": _text(i.get("display") or i.get("value"), 10)}
                 for i in (card.get("items") or []) if isinstance(i, dict) and i.get("value")][:4]
        clean_card.update(title=_text(card.get("title"), 26).upper(), items=items)
        if len(items) < 2:
            clean_card = {"type": "none"}
    elif ctype == "icon_grid":
        clean_card.update(title=_text(card.get("title"), 26).upper(), subtitle=_text(card.get("subtitle"), 40),
                          icon=_prop_name(card.get("icon")) or "person",
                          total=max(4, min(100, int(re.sub(r"[^0-9]", "", str(card.get("total", "10"))) or 10))),
                          highlight=max(0, min(100, int(re.sub(r"[^0-9]", "", str(card.get("highlight", "1"))) or 1))))
    elif ctype == "pair":
        clean_card.update(title=_text(card.get("title"), 30).upper(),
                          left=_text(card.get("left"), 24).upper(), right=_text(card.get("right"), 24).upper())

    props = []
    for p in (s.get("props") or [])[:4]:
        if not isinstance(p, dict):
            continue
        name = _prop_name(p.get("name"))
        if not name:
            continue
        item = {"name": name, "slot": _pick(p.get("slot"), SLOTS, "back_right"),
                **({"action": p["action"]} if p.get("action") in ACTIONS else {}),
                **({"state": p["state"]} if p.get("state") in STATES else {}),
                **({"expression": p["expression"]} if p.get("expression") in EXPRESSIONS else {}),
                "count": max(1, min(12, int(p.get("count") or 1))) if str(p.get("count") or "1").isdigit() else 1,
                "anim": _pick(p.get("anim"), ANIMS, "pop")}
        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(p.get("cover", ""))):
            item["cover"] = p["cover"]  # slowly coats the object in this colour (e.g. Earth covered in soup)
        try:
            size = float(p.get("size") or 1)
            if abs(size - 1) > 0.05:
                item["size"] = max(0.3, min(6.0, size))
        except (TypeError, ValueError):
            pass
        if _text(p.get("label"), 26):
            item["label"] = _text(p.get("label"), 26)
        props.append(item)

    ch = s.get("character") or {}
    eff = s.get("effect")
    effect = None
    if isinstance(eff, dict) and _pick(eff.get("type"), EFFECTS, None):
        effect = {"type": _pick(eff.get("type"), EFFECTS, None)}
        if re.fullmatch(r"#[0-9a-fA-F]{6}", str(eff.get("color", ""))):
            effect["color"] = eff["color"]
    elif _pick(eff, EFFECTS, None):
        effect = _pick(eff, EFFECTS, None)
    if effect is None:  # always some gentle motion in the air, so no shot is ever completely still
        bg = str(s.get("background") or "")
        effect = "stars" if any(k in bg for k in ("glow", "space", "planet", "orbit", "alien", "night")) else "dust"

    pop = s.get("popup") or {}
    popup = None
    if isinstance(pop, dict) and _text(pop.get("text"), 24):
        popup = {"text": _text(pop.get("text"), 24), "color": _pick(pop.get("color"), POPUP_COLORS, "red")}

    symbols = [n for n in (_prop_name(x) for x in (s.get("symbols") or [])[:5]) if n]
    return {
        "narration": _text(s.get("narration"), 400),
        "symbols": symbols,
        "emotion": _pick(s.get("emotion"), EMOTIONS, "calm"),
        "background": _pick(s.get("background"), BACKGROUNDS, "night_city"),
        "shot": _pick(s.get("shot"), SHOTS, "wide"),
        "transition": _pick(s.get("transition"), TRANSITIONS, None),
        "mood": _pick(s.get("mood"), MOODS, "day"),
        "label": _text(s.get("label"), 24).upper(),
        "card": clean_card,
        "props": props,
        "character": {"who": _prop_name(ch.get("who")) if ch.get("who") and str(ch.get("who")).lower() != "synaptic" else None,
                      "expression": _pick(ch.get("expression"), EXPRESSIONS, "neutral"),
                      "action": ch.get("action") if ch.get("action") in ACTIONS else None,
                      "state": ch.get("state") if ch.get("state") in STATES else None,
                      "hold": _prop_name(ch.get("hold")) if ch.get("hold") else None,
                      "pose": _pick(ch.get("pose"), POSES, "idle"),
                      "position": _pick(ch.get("position"), POSITIONS, "center")},
        "popup": popup,
        "effect": effect,
        "highlight": [_text(h, 20) for h in (s.get("highlight") or [])][:4],
    }


VISUAL_KEYS = ("background", "mood", "label", "card", "props", "effect", "symbols", "shot", "transition")


def _flatten_visuals(visuals: list) -> list[dict]:
    """visuals[{background, card, ..., lines:[{narration, emotion, character, popup}]}] -> one scene per line."""
    out = []
    for v in visuals:
        if not isinstance(v, dict):
            continue
        lines = [ln for ln in (v.get("lines") or []) if isinstance(ln, dict)] or [{"narration": v.get("narration", "")}]
        for k, ln in enumerate(lines):
            sc = {key: v.get(key) for key in VISUAL_KEYS}
            sc.update({key: ln.get(key) for key in ("narration", "emotion", "character", "popup", "highlight")})
            if ln.get("shot"):
                sc["shot"] = ln["shot"]
            sc["continue"] = k > 0
            out.append(sc)
    return out


_COLOR = re.compile(r"#[0-9a-fA-F]{6}")


def normalize_cast(cast) -> dict:
    """Characters the script invents for this story, built from the shared parts (same minimal style)."""
    out = {}
    if not isinstance(cast, dict):
        return out
    for name, d in list(cast.items())[:8]:
        key = re.sub(r"[^a-z_]", "", str(name).lower().replace(" ", "_"))[:24]
        if not key or key == "synaptic" or not isinstance(d, dict):
            continue
        c = {}
        for k in ("color", "legs", "cape", "head_color", "glow"):
            if _COLOR.fullmatch(str(d.get(k, ""))):
                c[k] = d[k]
        if d.get("beard") is True or _COLOR.fullmatch(str(d.get("beard", ""))):
            c["beard"] = d["beard"]
        if d.get("head") in HEADWEAR:
            c["head"] = d["head"]
        if d.get("body") in OUTFITS:
            c["body"] = d["body"]
        if d.get("hold") in ITEMS:
            c["hold"] = d["hold"]
        if d.get("hair") in HAIR:
            c["hair"] = d["hair"]
        if d.get("eyes") == "glow":
            c["eyes"] = "glow"
        if d.get("glasses") is True:
            c["glasses"] = True
        if d.get("child") is True:
            c["scale"] = 0.72
        out[key] = c
    return out


def _obj_key(k) -> str:
    return re.sub(r"[^a-z0-9_]", "", str(k).lower().replace(" ", "_"))[:30]


def normalize_script(script: dict) -> dict:
    script["cast"] = normalize_cast(script.get("cast"))
    objs = script.get("objects") if isinstance(script.get("objects"), dict) else {}
    script["objects"] = {_obj_key(k): str(v)[:200] for k, v in list(objs.items())[:10] if _obj_key(k) and _obj_key(k) not in PROPS}
    _EXTRA_NAMES.clear()
    _EXTRA_NAMES.update(script["cast"].keys())
    _EXTRA_NAMES.update(script["objects"].keys())
    if script.get("visuals"):
        script["scenes"] = _flatten_visuals(script["visuals"])
    raw = [s for s in (script.get("scenes") or []) if isinstance(s, dict)]
    scenes = []
    for i, s in enumerate(raw):
        sc = normalize_scene(s, i)
        if s.get("continue") and scenes:  # keep the previous visual on screen; only the line + reaction change
            for k in VISUAL_KEYS:
                sc[k] = scenes[-1][k]
        scenes.append(sc)
    scenes = [s for s in scenes if s["narration"]]
    # Synaptic is in every video: he always opens and closes it, and is never missing from the whole video
    if scenes:
        for sc in (scenes[0], scenes[-1]):
            if sc["character"]["position"] == "hidden":
                sc["character"]["position"] = "corner"
    # AT MOST ONE data card per video: later charts become a big glowing headline of their key number/title,
    # so the story is acted out instead of shown as charts
    DATA = ("stat", "bars", "gauge", "thermometer", "clock", "pie", "calendar", "icon_grid", "timeline", "equation", "pair")
    first_data = None
    for sc in scenes:
        c = sc["card"]
        if c.get("type") in DATA:
            key = json.dumps(c, sort_keys=True)
            if first_data is None:
                first_data = key
            elif key != first_data:
                label = c.get("title") or c.get("display") or c.get("value")
                sc["card"] = {"type": "headline", "title": _text(label, 22).upper()} if label else {"type": "none"}
    # PACE: never more than 2 lines on the same picture. Lines 3, 5, ... of a long visual (or of the same card shown
    # across several visuals) become close-up reactions, so the screen changes at least every ~2 lines.
    run_key, run_len = None, 0
    for n, sc in enumerate(scenes):
        key = json.dumps([sc.get("background"), sc.get("card")], sort_keys=True)
        run_len = run_len + 1 if key == run_key else 1
        run_key = key
        last = n == len(scenes) - 1  # the ending stays wide (it carries the brand wordmark)
        if run_len >= 3 and run_len % 2 == 1 and not last:
            if sc.get("shot") != "closeup":  # wide -> close-up reaction
                sc["shot"] = "closeup"
                if sc["card"].get("type") not in ("none", "headline"):
                    sc["card"] = {"type": "none"}
            else:  # close-up -> back to the wide scene, with SYNAPTIC acting it out
                sc["shot"] = "wide"
                sc["character"] = {**sc["character"], "position": "center"}
    # never more than 2 close-up lines in a row (whatever their text), and the ending is never 2 close-ups in a row
    streak = 0
    for n, sc in enumerate(scenes):
        streak = streak + 1 if sc.get("shot") == "closeup" else 0
        last2 = n == len(scenes) - 1 and n > 0 and scenes[n - 1].get("shot") == "closeup"
        if (streak >= 3 or last2) and sc.get("shot") == "closeup":
            sc["shot"] = "wide"
            sc["character"] = {**sc["character"], "position": "center"}
            streak = 0
    # close-ups are pure reaction shots: only a short glowing headline may sit above the face
    for sc in scenes:
        if sc.get("shot") == "closeup" and sc["card"].get("type") not in ("none", "headline"):
            sc["shot"] = "wide"
    script["scenes"] = scenes
    script["costume"] = _pick(script.get("costume"), COSTUMES, "none")
    return script


def prune_undrawn(script: dict, drawn: dict) -> dict:
    """Drop references to objects that could not be drawn, so nothing renders as a blank or an emoji."""
    missing = set(script.get("objects", {})) - set(drawn)
    if not missing:
        return script
    for sc in script["scenes"]:
        sc["props"] = [p for p in sc["props"] if p["name"] not in missing]
        sc["symbols"] = [x for x in sc.get("symbols", []) if x not in missing]
        c = sc["card"]
        if c.get("type") == "equation" and (c.get("left") in missing or c.get("right") in missing):
            sc["card"] = {"type": "none"}
        if c.get("type") == "icon_grid" and c.get("icon") in missing:
            c["icon"] = "person"
    return script


def build_render_spec(script: dict, words: list[dict], durations: list[float], audio: str) -> dict:
    t, scenes = 0.0, []
    for sc, d in zip(script["scenes"], durations):
        scenes.append({**sc, "start": round(t, 3), "end": round(t + d, 3)})
        t += d
    return {"fps": config.FPS, "duration": round(t + 0.6, 3), "costume": script.get("costume", "none"),
            "style": config.STYLE, "captions": config.CAPTIONS, "cast": script.get("cast", {}),
            "objects": script.get("drawn", {}), "brand": config.BRAND_NAME,
            "music": script.get("music"), "look": script.get("look", "classic"),
            "scenes": scenes, "words": words, "audio": audio}


def prompt_catalog() -> str:
    return (f"backgrounds: {', '.join(BACKGROUNDS)}\n"
            f"props (library): {', '.join(PROPS)} (anything else: add it to \"objects\" and it will be drawn; never emoji)\n"
            f"prop slots: {', '.join(SLOTS)}\n"
            f"prop anims: {', '.join(ANIMS)}\n"
            f"character expressions: {', '.join(EXPRESSIONS)}\n"
            f"character poses: {', '.join(POSES)}\n"
            f"character positions: {', '.join(POSITIONS)}\n"
            f"costumes (one per video): {', '.join(COSTUMES)}\n"
            f"ready-made characters: {', '.join(CINE_PEOPLE)}\n"
            f"ANIMATED ANIMALS (use as props; they walk/run/jump/sit/sleep/fall via \"action\", any \"size\" 0.3-6): {', '.join(ANIMAL_NAMES)}\n"
            f"furniture & home props: {', '.join(FURNITURE_NAMES)}\n"
            f"READY-MADE OBJECTS (sky & space, buildings, vehicles, nature, food, everyday; animated; any \"size\"; "
            f"\"cover\": \"#hex\" coats it in that colour over time): {', '.join(OBJECT_NAMES)}\n"
            f"character parts (for new cast members): head: {', '.join(HEADWEAR)}; body: {', '.join(OUTFITS)}; "
            f"hold: {', '.join(ITEMS)}; hair: {', '.join(HAIR)}; also color/legs/cape/head_color as #hex, beard, eyes:\"glow\", glasses, child\n"
            f"character actions: {', '.join(ACTIONS)}\n"
            f"body states (animated): {', '.join(STATES)}\n"
            f"effects: {', '.join(EFFECTS)}\n"
            f"moods: {', '.join(MOODS)}\n"            f"camera shots: {', '.join(SHOTS)}\n"
            f"transitions into a new visual: {', '.join(TRANSITIONS)}\n"
            f"popup colors: {', '.join(POPUP_COLORS)}\n"
            f"emotions (voice delivery): {', '.join(EMOTIONS)}")

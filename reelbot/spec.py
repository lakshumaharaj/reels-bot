"""Bridges the script (from Gemini) and the 2D renderer.

The allowed backgrounds / props / poses / expressions / costumes are read from
the renderer's JS files, so there is one source of truth.
"""
import json
import math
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


def _bg3d() -> dict:
    """3D backgrounds rendered ahead of time in Blender (renderer/bg3d/<name>/f_0000.jpg ...): {name: frame count}."""
    d = R / "bg3d"
    return {p.name: len(list(p.glob("f_*.jpg"))) for p in sorted(d.iterdir()) if p.is_dir() and any(p.glob("f_*.jpg"))} \
        if d.exists() else {}


BG3D = _bg3d()
BACKGROUNDS = list(BG3D) + CINE_BACKGROUNDS + _keys("backgrounds.js", r"^    (\w+)\(r\) \{")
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
           "speed_lines", "dust", "light_rays", "stars", "smell", "steam", "motes", "sound_waves"]
# atmospheric effects only appear on lines that are actually about them (no random sand storms or hiss)
EFFECT_NEEDS = {"dust": r"sand|dust|desert|storm|wind|dirt|dry", "rain": r"rain|storm|flood|wet|monsoon|downpour",
                "snow": r"snow|cold|ice|freez|winter|frost|blizzard", "flood": r"flood|water|ocean|sea|wave|drown|rain|swim|pool|soup|honey",
                "fire_glow": r"fire|burn|hot|heat|flame|lava|boil|cook|sun", "speed_lines": r"fast|speed|race|rush|fly|zoom|travel|light|launch",
                "smell": r"smell|stink|stench|odou?r|rott|reek|fumes|fart", "steam": r"steam|boil|hot|cook|vapou?r|sweat",
                "motes": r"dust|air|float|breath|particle|pollen|space|smell|sneez|germ"}
SMELL_RX = r"\b(smell\w*|stink\w*|stench|odou?rs?|reek\w*|fumes)\b"
STEAM_RX = r"\b(boil\w*|steam\w*|simmer\w*)\b"
SHOTS = ["wide", "closeup", "low_angle", "high_angle", "dutch", "tracking", "crash_zoom"]
TRANSITIONS = ["cut", "whip", "zoom", "flash", "dip", "slide"]
PEOPLE = ["person", "man", "woman", "child", "scientist", "elder", "worker", "soldier", "farmer", "king"]
CARDS = ["headline", "stat", "quote", "big_text", "pair", "pie", "calendar", "timeline", "bars", "icon_grid", "equation",
         "gauge", "clock", "thermometer", "list", "none"]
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


def clean_line(text: str) -> str:
    """Spoken lines must split into real words for the subtitles: a dash or '...' glued between two words
    ('blowing—high-pitched') would show as one long run-together word. Dashes become a comma pause."""
    t = re.sub(r"\s*[—–]+\s*|\s+-{1,2}\s+|(?<=\w)--(?=\w)", ", ", str(text or ""))
    t = re.sub(r"(\.\.\.|…)(?=\w)", r"\1 ", t)
    t = re.sub(r",\s*,", ",", t)
    return re.sub(r"\s+", " ", t).strip(" ,")


def _word(w) -> str:
    """A spoken trigger word, normalised for matching ('Mutes.' -> 'mutes')."""
    return re.sub(r"[^a-z0-9%']", "", str(w or "").split()[0].lower()) if str(w or "").strip() else ""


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
    elif ctype == "list":   # words that appear one by one as they're spoken, and get struck through on a word
        items = [{"label": _text(i.get("label"), 20).upper(), "on": _word(i.get("on") or i.get("label")),
                  "strike_on": _word(i.get("strike_on"))}
                 for i in (card.get("items") or []) if isinstance(i, dict) and i.get("label")][:5]
        clean_card.update(title=_text(card.get("title"), 26).upper(), items=items)
        if not items:
            clean_card = {"type": "none"}
    if clean_card.get("type") == "gauge":  # no decimals on screen ("68.0" read as a wrong number)
        clean_card["display"] = re.sub(r"(\d+)\.0\b", r"\1", clean_card.get("display") or "")
    if clean_card.get("type") != "none" and _word(card.get("on")):
        clean_card["on"] = _word(card.get("on"))   # the card slams in on this spoken word

    props = []
    for p in (s.get("props") or [])[:4]:
        if not isinstance(p, dict):
            continue
        name = _prop_name(p.get("name"))
        if not name:
            continue
        item = {"name": name, "slot": _pick(p.get("slot"), SLOTS, "back_right"),
                **({"action": p["action"]} if p.get("action") in ACTIONS else {}),
                **({"state": p["state"]} if p.get("state") in STATES or p.get("state") in OBJECT_STATES else {}),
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
        if _word(p.get("on")):
            item["on"] = _word(p.get("on"))              # appears exactly when this word is spoken
        if _word(p.get("state_on")):
            item["state_on"] = _word(p.get("state_on"))  # its state change starts on this word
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
    if effect is None:  # no effect unless the line or the place calls for one (owner, 3 Dec: no default dust);
        bg = str(s.get("background") or "")  # movement comes from the shots and the animated objects instead
        effect = "stars" if any(k in bg for k in ("space", "planet", "orbit", "alien")) else None

    pop = s.get("popup") or {}
    popup = None
    if isinstance(pop, dict) and _text(pop.get("text"), 24):
        popup = {"text": _text(pop.get("text"), 24), "color": _pick(pop.get("color"), POPUP_COLORS, "red")}
        if _word(pop.get("on")):
            popup["on"] = _word(pop.get("on"))

    symbols = [n for n in (_prop_name(x) for x in (s.get("symbols") or [])[:5]) if n]
    return {
        "narration": _text(clean_line(s.get("narration")), 400),
        "symbols": symbols,
        "emotion": _pick(s.get("emotion"), EMOTIONS, "calm"),
        "background": _pick(s.get("background"), BACKGROUNDS, "night_city"),
        "shot": _pick(s.get("shot"), SHOTS, "wide"),
        "transition": _pick(s.get("transition"), TRANSITIONS, None),
        "mood": _pick(s.get("mood"), MOODS, "day"),
        "light": _pick(s.get("light"), LIGHTS, None),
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


VISUAL_KEYS = ("background", "mood", "light", "label", "card", "props", "effect", "symbols", "shot", "transition")


# --- what the line SAYS must show on screen: light and object states follow the narration ---
OBJECT_STATES = ["glow", "off", "dying", "wilted", "broken", "frozen", "burning", "grow", "shrink", "stretch", "shake", "spin",
                 "flip", "muted", "checked"]
LIGHTS = ["sunny", "normal", "dim", "dark"]
PLANTS = {"crops", "corn_plant", "grass", "tree", "palm_tree", "pine_tree", "flower", "bush", "cactus"}
MENTION = {"crops": r"crops?|wheat|harvests?|farms?|fields?|plants?|food", "corn_plant": r"corn|crops?|plants?",
           "grass": r"grass|lawns?|plants?", "boat": r"boats?|ships?", "ship": r"ships?|boats?", "sun": r"sun|sunlight",
           "tree": r"trees?|forests?", "earth": r"earth|planet|world", "planet": r"planet|earth|world"}
_RX = {
    "sun_off": r"\bsun\b[^.?!]*\b(dies|died|dead|goes out|went out|burns? out|disappear\w*|vanish\w*|gone|stops?|stopped|switch\w* off|turns? off|explod\w*|broke|breaks)|(without|no) (the )?sun|\b(darkness|pitch black|goes dark|went dark|total dark)",
    "sunny": r"\b(sunlight|sunshine|sunny|sun shines|sun is shining|bright sun|warm sun|daylight)\b",
    "dim": r"\b(dim\w*|fading|fades|getting darker|growing darker|dusk|twilight|colder and darker)\b",
    "broken": r"\b(break|breaks|broke|broken|shatter\w*|crack\w*|smash\w*|collaps\w*|crumbl\w*|split\w*|snap\w*|destroy\w*|crush\w*|sinks?|sank|sunk|wreck\w*|explod\w*)\b",
    "wilted": r"\b(die|dies|died|dying|dead|wilt\w*|wither\w*|rot\w*|fail\w*|starv\w*|shrivel\w*)\b",
    "frozen": r"\b(freez\w*|froze|frozen|ice over|iced over|turns? to ice)\b",
    "burning": r"\b(burn\w*|on fire|flames?|melt\w*|boil\w*|scorch\w*)\b",
    "stretch": r"\b(stretch\w*|spaghetti\w*|taffy|pulled? apart|elongat\w*)\b",
    "grow": r"\b(grows?|growing|grew|expand\w*|gets? bigger|getting bigger|swell\w*|inflat\w*|balloon\w*)\b",
    "shrink": r"\b(shrink\w*|shrank|gets? smaller|getting smaller|compress\w*|deflat\w*)\b",
    "shake": r"\b(shak\w*|trembl\w*|quake\w*|rumbl\w*|vibrat\w*|wobbl\w*|jiggl\w*)\b",
    "spin": r"\b(spin\w*|rotat\w*|twirl\w*|whirl\w*|tumbl\w*)\b",
    "flip": r"\b(flip\w*|lands? on (its|their|his|her) feet|somersault\w*|backflip\w*)\b",
}
MOTION_STATES = ("flip", "stretch", "shake", "spin", "grow", "shrink")
# "break the law", "break a record", "crack the code"... are figures of speech: nothing physically breaks
IDIOMS = r"\b(break|breaks|broke|broken|breaking|crack\w*|smash\w*|shatter\w*|split\w*|snap\w*|destroy\w*|crush\w*|burn\w*|freez\w*)\s+(a |an |the |every |all |its |their |your |his |her |this |that |these |those |some |any |no )?(\w+ ){0,2}?(laws?|rules?|records?|habits?|silence|news|promises?|hearts?|ice|codes?|cases?|myths?|barriers?|limits?|expectations?|stereotypes?|traditions?|deals?|bank|spell|mould|mold|calories|time)\b"


def _physical(t: str) -> str:
    return re.sub(IDIOMS, " ", t)


def _mentioned(name: str, text: str) -> bool:
    pat = MENTION.get(name) or "|".join(re.escape(w) + "s?" for w in name.split("_") if len(w) > 2)
    return bool(pat) and re.search(rf"\b({pat})\b", text) is not None


_CAST_NAMES: set[str] = set()


def _living(name: str) -> bool:
    return name in CINE_PEOPLE or name in ANIMAL_NAMES or name in _CAST_NAMES


def infer_states(scenes: list[dict]) -> None:
    """Make the picture follow the words: sunlight is golden and the sun glows; when the sun goes out the light goes
    dull; things that break are shown breaking, plants that die wilt, frozen things freeze, things that grow grow.
    States carry on to the next lines while the same object stays on screen; the light carries on until it changes."""
    light, carried = None, {}
    for sc in scenes:
        t = (sc.get("narration") or "").lower()
        sun = next((p for p in sc.get("props") or [] if p.get("name") == "sun"), None)
        if sc.get("light"):
            light = sc["light"]
        elif sun and sun.get("state") == "glow":
            light = "sunny"
        elif re.search(_RX["sun_off"], t):
            light = "dark"
        elif re.search(_RX["dim"], t):
            light = "dim"
        elif re.search(_RX["sunny"], t):
            light = "sunny"
        sc["light"] = light or "normal"
        sc["props"] = [dict(p) for p in sc.get("props") or []]  # lines sharing a visual must not share states
        objs = [p for p in sc["props"] if not _living(p["name"])]
        clauses = [c for c in re.split(r"[,;.!?]|\band\b|\bbut\b|\bwhile\b|\bthen\b", t) if c.strip()] or [t]
        for p in objs:
            if p.get("state"):
                continue
            # the state word must be in the same clause as the thing ("the crops die and the boat breaks")
            own = " ".join(c for c in clauses if _mentioned(p["name"], c))
            hit = bool(own)
            t_all, t = t, own or t
            if p["name"] == "sun":
                p["state"] = {"dark": "off", "dim": "dying", "sunny": "glow"}.get(sc["light"]) or carried.get("sun")
            elif hit and re.search(_RX["broken"], _physical(t)):
                p["state"] = "broken"
            elif hit and p["name"] in PLANTS and re.search(_RX["wilted"], t):
                p["state"] = "wilted"
            elif hit and re.search(_RX["frozen"], t):
                p["state"] = "frozen"
            elif hit and re.search(_RX["burning"], _physical(t)):
                p["state"] = "burning"
            elif (hit or p is objs[0]) and any(re.search(_RX[k], _physical(t)) for k in MOTION_STATES):
                p["state"] = next(k for k in MOTION_STATES if re.search(_RX[k], _physical(t)))
            else:
                p["state"] = carried.get(p["name"])
                if not p["state"] and p["name"] in PLANTS and sc["light"] == "dark":
                    p["state"] = "dying"
            if not p.get("state"):
                p.pop("state", None)
            t = t_all
        # one-shot motions (grow, shake...) don't carry on; lasting changes (broken, frozen, off...) do
        carried = {p["name"]: p.get("state") for p in objs if p.get("state") and p["state"] not in MOTION_STATES}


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
    _CAST_NAMES.clear()
    _CAST_NAMES.update(script["cast"].keys())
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
    DATA = ("stat", "bars", "gauge", "thermometer", "clock", "pie", "calendar", "icon_grid", "timeline", "pair")  # (side-by-side equations and lists are not charts: always allowed)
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
    for sc in scenes:   # effects follow the words of each line (no random sand, rain or hiss)
        t = (sc.get("narration") or "").lower()
        e = sc.get("effect")
        et = e.get("type") if isinstance(e, dict) else e
        if et in EFFECT_NEEDS and not re.search(EFFECT_NEEDS[et], t):
            sc["effect"] = None
        if re.search(SMELL_RX, t):
            sc["effect"] = "smell"
            # "smelled like rotting fish": the fish is a comparison, not something on screen
            m = re.search(r"\b(like|as)\b(.*)", t)
            if m:
                sc["props"] = [p for p in sc.get("props") or [] if not _mentioned(p["name"], m.group(2))]
        elif re.search(STEAM_RX, t) and sc.get("effect") in (None, "motes", "stars"):
            sc["effect"] = "steam"
    infer_states(scenes)
    star = _prop_name(script.get("star") or script.get("subject")) if (script.get("star") or script.get("subject")) else None
    # the star must really be in the video; otherwise the most-used object becomes the star
    # (an animal can star, e.g. the giant cat; people and the cast can't: SYNAPTIC is the host)
    used = [p["name"] for sc in scenes for p in sc["props"] if p["name"] not in CINE_PEOPLE and p["name"] not in _CAST_NAMES]
    if star not in used:
        star = max(set(used), key=used.count) if used else None
    script["star"] = star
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


MAX_SHOT = 2.4  # seconds: a new picture at least this often (viewers swipe if the screen sits still)


def _visual_key(sc: dict) -> str:
    return json.dumps([sc.get("background"), sc.get("card"), [p.get("name") for p in sc.get("props") or []],
                       sc.get("shot")], sort_keys=True, default=str)


STRONG_EMOTIONS = {"shocked", "scared", "excited", "sad", "worried", "angry", "laugh", "disgusted", "surprised", "panic",
                   "terrified", "crying", "dramatic"}


def plan_shots(scenes: list[dict], star: str | None = None) -> list[dict]:
    """Split the timeline into shots of at most MAX_SHOT seconds. Each shot is one of:
    base  - the scene as written (place, host, props, card); the camera re-frames it every ~2.2 s
    hero  - the line's own subject huge in the centre, glowing, with light and particles
    react - a close-up of SYNAPTIC (or the story character) reacting (only on strong emotions, about 1 in 3 lines)
    tight - (close-up lines only) an extreme close-up of the same face
    Rules (from the owner's reviews): a line that EXPLAINS with a gauge/list/chart, or has a change keyed to a word,
    stays on its scene (cutting away would hide the thing being said); the close-up shows the line's own subject;
    the same subject gets close-ups in at most 2 visuals; a thing that changes on this line gets its close-up."""
    shots, prev_kind, prev_key, used_at = [], None, None, {}
    hero_runs: dict = {}   # subject -> visuals it already had a close-up in
    last_react = -9
    for i, sc in enumerate(scenes):
        d = sc["end"] - sc["start"]
        n = max(1, math.ceil(d / MAX_SHOT - 0.15))
        key = _visual_key(sc)
        closeup = sc.get("shot") == "closeup"
        props = sc.get("props") or []
        changed = next((p["name"] for p in props if p.get("state") in OBJECT_STATES
                        and p.get("state_t0") == sc["start"] and p.get("state") not in ("glow", "off", "dying")
                        and not p.get("state_on")), None)
        subj = changed or (props[0]["name"] if props else None) or ((sc.get("symbols") or [None])[0]) or star
        seen = hero_runs.setdefault(subj, set())
        has_subject = bool(subj) and (key in seen or len(seen) < 2)
        card = sc.get("card") or {}
        explains = card.get("type") not in (None, "none", "headline") or bool(card.get("on")) or \
            any(p.get("on") or p.get("state_on") for p in props) or \
            any(isinstance(it, dict) and it.get("strike_on") for it in card.get("items") or [])
        ch = sc.get("character") or {}
        can_react = (ch.get("expression") in STRONG_EMOTIONS or sc.get("emotion") in ("shocked", "dramatic")) \
            and i - last_react >= 3
        starred = bool(star) and star == subj and any(p.get("name") == star for p in props)
        last = i == len(scenes) - 1
        new_visual = key != prev_key or i == 0
        change_at = 1 if (new_visual and not closeup and n > 1) else 0
        shown = False
        for j in range(n):
            a, b = sc["start"] + d * j / n, sc["start"] + d * (j + 1) / n
            if explains and not closeup:
                kind = "base"
            elif changed and has_subject and not shown and j >= change_at and prev_kind != "hero" and not (last and j == n - 1):
                kind, shown = "hero", True
            elif last and j == n - 1:
                kind = "base"  # the ending is the scene itself: it carries the brand wordmark
            elif j == 0 and new_visual:
                kind = "hero" if starred and has_subject and 0 < i and not last and prev_kind != "hero" and not closeup else "base"
                if last and n > 1:
                    kind = "tight" if closeup else "hero" if has_subject and prev_kind != "hero" else "base"
            else:
                order = (["hero"] if has_subject else []) + ["base"] + (["react"] if can_react else [])
                if closeup:  # a close-up's own shot already is a reaction: cut to the subject or an extreme close-up
                    order = (["hero"] if has_subject else []) + ["tight", "base"]
                cands = [k for k in order if k != prev_kind and not (last and j == n - 2 and k == "base")] or ["base"]
                kind = min(cands, key=lambda k: (used_at.get(k, -1), order.index(k)))
            if kind == "react":
                last_react, can_react = i, False
            if kind == "hero":
                seen.add(key)
            used_at[kind] = len(shots)
            shot = {"scene": i, "start": round(a, 3), "end": round(b, 3), "kind": kind}
            if kind == "hero" and subj:
                shot["subject"] = subj
            shots.append(shot)
            prev_kind = kind
        prev_key = key
    return shots


def build_render_spec(script: dict, words: list[dict], durations: list[float], audio: str) -> dict:
    import json as _json
    import os as _os
    _demo_bg = (_json.loads(_os.environ.get("DEMO") or "{}") or {}).get("bg3d")   # test runs only
    if _demo_bg in BG3D:
        for sc in script["scenes"]:
            sc["background"] = _demo_bg
    t, scenes = 0.0, []
    for sc, d in zip(script["scenes"], durations):
        scenes.append({**sc, "start": round(t, 3), "end": round(t + d, 3)})
        t += d

    def when(word: str | None, a: float, b: float) -> float | None:
        """Time the trigger word is spoken inside [a, b] (prefix match: 'absorb' matches 'absorbed')."""
        if not word:
            return None
        for w in words:
            if a - 0.05 <= w["start"] <= b:
                ww = re.sub(r"[^a-z0-9%']", "", w["word"].lower())
                if ww and (ww.startswith(word[:6]) or word.startswith(ww[:6])) and min(len(ww), len(word)) >= 2:
                    return round(w["start"], 3)
        return None
    for sc in scenes:   # everything keyed to a spoken word happens exactly on that word
        a, b = sc["start"], sc["end"]
        sc["props"] = [dict(p) for p in sc.get("props") or []]
        for p in sc["props"]:
            if p.get("on") and (tw := when(p["on"], a, b)) is not None:
                p["appear_t"] = tw
        card = dict(sc.get("card") or {})
        if card.get("on") and (tw := when(card["on"], a, b)) is not None:
            card["at"] = tw
        if card.get("items"):
            card["items"] = [dict(it) for it in card["items"]]
            for it in card["items"]:
                if isinstance(it, dict) and it.get("on") is not None:
                    it["at"] = when(it.get("on"), a, b)
                    it["strike_at"] = when(it.get("strike_on"), a, b)
        sc["card"] = card
        pop = sc.get("popup") or {}
        if pop.get("on") and (tw := when(pop["on"], a, b)) is not None:
            sc["popup"] = {**pop, "delay": round(tw - a, 3)}
    since: dict = {}  # when each object's current state began, so animations (breaking, wilting) play once
    for sc in scenes:
        for p in sc["props"]:
            if p.get("state") in OBJECT_STATES:
                trig = when(p.get("state_on"), sc["start"], sc["end"]) if p.get("state_on") else None
                if p["state"] in MOTION_STATES:  # a motion plays again on each line that says it
                    p["state_t0"] = trig if trig is not None else sc["start"]
                    continue
                k = (p["name"], p["state"])
                since.setdefault(k, trig if trig is not None else sc["start"])
                p["state_t0"] = since[k]
    star = script.get("star")
    if star:  # the star leads a visual only when its line is about it; otherwise the line's own subject leads
        for sc in scenes:
            ps = sc.get("props") or []
            k = next((n for n, p in enumerate(ps) if p.get("name") == star), None)
            if k and _mentioned(star, (sc.get("narration") or "").lower()):
                ps.insert(0, ps.pop(k))
    return {"shots": plan_shots(scenes, star), "star": star, "fps": config.FPS, "duration": round(t + 0.6, 3), "costume": script.get("costume", "none"),
            "style": config.STYLE, "captions": config.CAPTIONS, "cast": script.get("cast", {}),
            "objects": script.get("drawn", {}), "brand": config.BRAND_NAME,
            "music": script.get("music"), "look": script.get("look", "classic"),
            "scenes": scenes, "words": words, "audio": audio,
            "bg3d": {sc["background"]: BG3D[sc["background"]] for sc in scenes if sc.get("background") in BG3D}}


def prompt_catalog() -> str:
    return ((f"3D CINEMATIC BACKGROUNDS (moving, real depth; use one whenever it fits the line): {', '.join(BG3D)}\n"
             if BG3D else "") +
            f"backgrounds: {', '.join(BACKGROUNDS)}\n"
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
            f"emotions (voice delivery): {', '.join(EMOTIONS)}"
            + _library_line())


def _library_line() -> str:
    try:
        from .draw import library
        names = sorted(library())
    except Exception:  # noqa: BLE001
        names = []
    if not names:
        return ""
    return ("\nREADY REALISTIC DRAWINGS (already drawn and checked; to use one, put it in \"objects\" under EXACTLY this "
            f"name, then use that name as a prop): {', '.join(names)}")

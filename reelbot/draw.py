"""Draws objects the library doesn't have, as flat vector art in the house style (via Gemini),
so videos never fall back to emoji. Output is sanitized SVG markup."""
import re
import xml.etree.ElementTree as ET

from . import script_gen

ALLOWED = {"g", "path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "defs", "linearGradient",
           "radialGradient", "stop", "clipPath"}
PARTS = ("liquid", "glow", "move", "spin", "bubbles", "pulse")  # animated layers the renderer brings to life
ATTRS = {"d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "points", "x1", "y1", "x2", "y2", "fill",
         "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity",
         "transform", "id", "offset", "stop-color", "stop-opacity", "gradientUnits", "fx", "fy", "class", "clip-path"}

PROMPT = """You are the lead illustrator of a hit funny animated Reels channel (bold, colourful 2D cartoon style on
dark backgrounds). Draw each object below as a RICH, believable cartoon illustration in SVG - not a generic icon. It
must look like the real thing at a glance (a stomach is a real stomach shape with folds, a toaster has slots and a
lever, a jelly wobbles with a shine):
- 15-40 shapes: a base shape, shading (a darker shape on one side), highlights (light shapes/arcs), and details.
- Gradients are welcome (define them in <defs>, give them ids). Bright colours that pop on a dark navy background.
- No text, no letters, no faces, outlines at most 6 wide.
- ANIMATED LAYERS: wrap the parts that should move in <g class="..."> so they come alive:
    class="liquid"  - fluids/contents that slosh (soup in a bowl, water in a glass, lava). Clip them inside the
                      container with a <clipPath> so they move INSIDE it. Add a lighter surface line on top.
    class="bubbles" - a few small circles that rise (in liquids, fizz, gas)
    class="glow"    - the part that matters most, which pulses with light
    class="move"    - parts that bob or wiggle (tentacles, flames, a tail)
    class="spin"    - parts that rotate (fans, wheels, gears, propellers)
    class="pulse"   - things that throb (a heart, a warning light)
  Every object should have at least one animated layer.
Coordinate system: the object sits on the ground at (0,0) (bottom centre), extends upward into negative y,
and fits inside x -200..200, y -400..0 (about 300 units tall for tall objects, smaller for small ones).

Objects:
{objects}

Return ONLY JSON: {{"name": "<svg elements only (defs, g, path, rect, circle, ellipse, polygon, line, clipPath), no <svg> wrapper>", ...}}"""


def _sanitize(markup: str, prefix: str = "o") -> str | None:
    markup = re.sub(r"<\?xml.*?\?>|<!--.*?-->", "", markup or "", flags=re.S).strip()
    markup = re.sub(r"^<svg[^>]*>|</svg>$", "", markup.strip()).strip()
    if not markup or len(markup) > 30000:
        return None
    try:
        root = ET.fromstring(f"<g>{markup}</g>")
    except ET.ParseError:
        return None
    for el in root.iter():
        tag = el.tag.split("}")[-1]
        if tag not in ALLOWED:
            return None
        for a in list(el.attrib):
            if a.split("}")[-1] not in ATTRS or "url(" in el.attrib[a] and not re.fullmatch(r"url\(#[\w-]+\)", el.attrib[a]):
                del el.attrib[a]
        if "class" in el.attrib:  # only our animation layers
            cls = [c for c in el.attrib["class"].split() if c in PARTS]
            if cls:
                el.attrib["class"] = "part-" + cls[0]
            else:
                del el.attrib["class"]
    out = ET.tostring(root, encoding="unicode")
    # ids must be unique on the page: prefix them with the object name
    out = re.sub(r'id="([\w-]+)"', lambda m: f'id="{prefix}-{m.group(1)}"', out)
    out = re.sub(r'url\(#([\w-]+)\)', lambda m: f'url(#{prefix}-{m.group(1)})', out)
    return out if out.count("<") >= 2 else None


_LIB: dict | None = None


def _good(v) -> bool:
    svg = (v or {}).get("svg") or "" if isinstance(v, dict) else ""
    return bool(svg) and float(v.get("score", 0) or 0) >= 8 and ("part-move" in svg or "part-spin" in svg)


def library() -> dict:
    """Ready drawings that passed the picture check (8+/10) and move: this bot's own library plus the Shorts bot's
    (same format, drawn on the test keys). {name: svg}. Never raises."""
    global _LIB
    if _LIB is not None:
        return _LIB
    import json
    lib = {}
    try:
        import requests
        from . import config
        r = requests.get(config.SISTER_LIBRARY_URL, timeout=30)
        r.raise_for_status()
        lib.update({k: v["svg"] for k, v in r.json().items() if _good(v)})
    except Exception as e:  # noqa: BLE001 - offline / GitHub down: our own library still works
        print(f"[draw] couldn't read the Shorts bot's drawing library: {str(e)[:120]}")
    try:
        from . import config
        own = json.loads((config.DATA_DIR / "library" / "drawings.json").read_text(encoding="utf-8"))
        lib.update({k: v["svg"] for k, v in own.items() if _good(v)})
    except (FileNotFoundError, ValueError, OSError):
        pass
    _LIB = lib
    return lib


def _lib_match(name: str, lib: dict) -> str | None:
    """'ants' -> 'ant', 'giant_spider' -> 'spider' is NOT done (it must be the same thing): exact or plural only."""
    cands = [name, name.rstrip("s"), name[:-2] if name.endswith("es") else name, name + "s"]
    if name.endswith("ies"):
        cands.append(name[:-3] + "y")
    return next((c for c in cands if c in lib), None)


def draw_objects(objects: dict) -> dict:
    """objects: {name: description} -> {name: safe svg markup}. Never raises.
    Objects the drawing library already has (picture-checked, animated) are taken from it, not drawn again."""
    objects = {re.sub(r"[^a-z0-9_]", "", k.lower().replace(" ", "_"))[:30]: str(v)[:200]
               for k, v in list((objects or {}).items())[:10] if k}
    if not objects:
        return {}
    out = {}
    lib = library()
    for k in list(objects):
        m = _lib_match(k, lib)
        if m:
            out[k] = lib[m]
            objects.pop(k)
    if out:
        print(f"[draw] from the drawing library: {list(out)}")
    if not objects:
        return out
    try:
        res = script_gen._gemini(PROMPT.format(objects="\n".join(f"- {k}: {v}" for k, v in objects.items())), 0.4,
                                 tag="draw", quick=True, light=True)
    except Exception as e:  # noqa: BLE001
        print(f"[draw] failed: {e}")
        return out
    for k in objects:
        svg = _sanitize(res.get(k, "") if isinstance(res, dict) else "", prefix=k)
        if svg:
            out[k] = svg
    print(f"[draw] drew {len(out)}/{len(objects)} objects: {list(out)}")
    return out

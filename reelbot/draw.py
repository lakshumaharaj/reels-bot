"""Draws objects the library doesn't have, as flat vector art in the house style (via Gemini),
so videos never fall back to emoji. Output is sanitized SVG markup."""
import re
import xml.etree.ElementTree as ET

from . import script_gen

ALLOWED = {"g", "path", "rect", "circle", "ellipse", "polygon", "polyline", "line", "defs", "linearGradient",
           "radialGradient", "stop"}
ATTRS = {"d", "x", "y", "width", "height", "rx", "ry", "cx", "cy", "r", "points", "x1", "y1", "x2", "y2", "fill",
         "stroke", "stroke-width", "stroke-linecap", "stroke-linejoin", "opacity", "fill-opacity", "stroke-opacity",
         "transform", "id", "offset", "stop-color", "stop-opacity", "gradientUnits", "fx", "fy"}

PROMPT = """You are an illustrator for a cinematic animated explainer channel. Draw each object below as a clean,
minimal flat vector icon in SVG, in this style: simple geometric shapes, 3-12 shapes, soft muted colors that read
well on a dark navy background (warm golds, creams, desaturated reds/blues, metallic greys), subtle highlights,
no outlines thicker than 6, no text, no letters, no gradients unless essential, no faces.
Coordinate system: the object sits on the ground at (0,0) (bottom centre), extends upward into negative y,
and fits inside x -200..200, y -400..0 (about 300 units tall for tall objects, smaller for small ones).

Objects:
{objects}

Return ONLY JSON: {{"name": "<svg elements only: path/rect/circle/ellipse/polygon/line/g, no <svg> wrapper>", ...}}"""


def _sanitize(markup: str) -> str | None:
    markup = re.sub(r"<\?xml.*?\?>|<!--.*?-->", "", markup or "", flags=re.S).strip()
    markup = re.sub(r"^<svg[^>]*>|</svg>$", "", markup.strip()).strip()
    if not markup or len(markup) > 12000:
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
    out = ET.tostring(root, encoding="unicode")
    return out if out.count("<") >= 2 else None


def draw_objects(objects: dict) -> dict:
    """objects: {name: description} -> {name: safe svg markup}. Never raises."""
    objects = {re.sub(r"[^a-z0-9_]", "", k.lower().replace(" ", "_"))[:30]: str(v)[:200]
               for k, v in list((objects or {}).items())[:10] if k}
    if not objects:
        return {}
    try:
        res = script_gen._gemini(PROMPT.format(objects="\n".join(f"- {k}: {v}" for k, v in objects.items())), 0.4,
                                 tag="draw", quick=True)
    except Exception as e:  # noqa: BLE001
        print(f"[draw] failed: {e}")
        return {}
    out = {}
    for k in objects:
        svg = _sanitize(res.get(k, "") if isinstance(res, dict) else "")
        if svg:
            out[k] = svg
    print(f"[draw] drew {len(out)}/{len(objects)} objects: {list(out)}")
    return out

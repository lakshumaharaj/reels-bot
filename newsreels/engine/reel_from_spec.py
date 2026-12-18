"""Render a news Reel from a short JSON spec (English, Indian-accent voice, collage style).

python3 reel_from_spec.py SPEC.json OUT_DIR   ->  OUT_DIR/<name>.mp4

Spec:
{"name": "slug", "voice": {"speed": 1.0},           # optional
 "lines": [{"say": "spoken text, numbers in words", "caption": "optional on-screen text (defaults to say)",
            "source": "Sources: The Hindu · NDTV",
            "shots": [{"bg": "black|grid|map|teal|red", "type": "...", ...}, ...]}, ...]}
Shot types (colours: white, yellow, red, green, ink, saffron, blue, brown):
 big      {"lines": [["TEXT", "white"], ["MORE", "yellow"]]}
 list     {"hl": 3, "mark": "tick|cross|none", "label": "VOTER LIST", "label_color": "ink"}
 flow     {"nodes": [["STEP ONE", "white"], ["STEP TWO", "yellow"], ["RESULT", "green"]]}
 map      {"state": "Bihar", "lon": 85.3, "lat": 25.6, "label": "BIHAR"}
 doc      {"org": "SUPREME COURT OF INDIA", "title": "...", "body": "line\\nline\\nline", "accent": "brown"}
 date     {"top": "27 MAY", "bottom": "2026", "sub": "SUPREME COURT VERDICT"}
 bars     {"title": "...", "rows": [["LABEL", 0.9, "yellow"], ...], "crown": 0, "note": "small note"}
 type     {"text": "LINE ONE\\nLINE TWO"}
 verdict  {"lines": [["POWER: REAL.", "white"], ["UNLIMITED: NO.", "yellow"]]}
 end      {"lines": ["Check your name", "today."], "note": "AI-generated voice · summary of news reports"}
"""
import json
import sys
from pathlib import Path

import make_nota
import make_nota_v2 as N
import make_sir as S

COL = {"white": N.WHITE, "yellow": N.YEL, "red": N.RED, "green": (60, 170, 90), "ink": N.INK, "saffron": N.SAF,
       "blue": (30, 70, 140), "brown": (90, 60, 30)}
F, FB, FSI, FM, W = N.F, N.FB, N.FSI, N.FM, N.W


def c(name):
    return COL.get(str(name).lower(), N.WHITE)


def tcol(name):
    return N.WHITE if str(name).lower() in ("red", "green", "blue", "brown", "ink") else N.INK


def h_date(top, bottom, sub):
    def fn(fr, d, t, T):
        d.text((W / 2, 760), top, font=F(FSI, 250 if len(top) <= 7 else 170), fill=N.INK, anchor="mm")
        d.text((W / 2, 1000), bottom, font=F(FSI, 250 if len(bottom) <= 7 else 170), fill=N.RED, anchor="mm")
        d.text((W / 2, 1200), sub, font=F(FB, 54), fill=(90, 60, 30), anchor="mm")
        d.line((W / 2 - 330, 1260, W / 2 - 330 + 660 * N.ease(t / 0.5), 1260), fill=N.RED, width=8)
    return fn


def h_map(state, lon, lat, label):
    base, hl, pin = N.india_map(hl=state, pin=(lon, lat))

    def fn(fr, d, t, T):
        box = N.paste_c(fr, base, W / 2, 880)
        mp = hl.copy()
        mp.putalpha(mp.getchannel("A").point(lambda a: int(a * N.ease((t - 0.1) / 0.4))))
        fr.paste(mp, (box[0], box[1]), mp)
        d.text((W / 2, 280), label, font=F(FB, 64), fill=N.SAF, anchor="mm")
        if t > 0.45:
            x, y = box[0] + pin[0], box[1] + pin[1]
            d.ellipse((x - 18, y - 56, x + 18, y - 20), fill=N.RED, outline=N.INK, width=4)
            d.polygon([(x - 13, y - 30), (x + 13, y - 30), (x, y)], fill=N.RED)
    return fn


def h_bars(title, rows, crown, note):
    rows = [(r[0], float(r[1]), c(r[2] if len(r) > 2 else "white")) for r in rows]

    def fn(fr, d, t, T):
        N.bars(d, rows, t, crown, (t - 0.5) / 0.3 if crown is not None else 0)
        d.text((W / 2, 300), title, font=F(FB, 56), fill=N.WHITE, anchor="mm")
        if note:
            d.text((90, 520 + len(rows) * 230), note, font=F(N.FR, 28), fill=(200, 205, 215))
    return fn


def h_verdict(lines):
    def fn(fr, d, t, T):
        size = 120 if max(len(x[0]) for x in lines) <= 13 else 90
        for i, (ln, col) in enumerate(lines):
            y = 600 + i * (size + 70)
            d.text((100, y), ln, font=F(FM, size), fill=c(col))
            rv = N.ease((t - 0.08 - i * 0.14) / 0.18)
            wd = F(FM, size).getlength(ln) + 30
            if rv < 1:
                d.rectangle((100 + wd * rv, y + 8, 100 + wd, y + size + 20), fill=N.INK)
    return fn


def h_end(lines, note):
    def fn(fr, d, t, T):
        for i, ln in enumerate(lines):
            if t >= i * 0.2:
                N.glow_text(fr, ln, (W / 2, 720 + i * 130), F(FB, 84 if len(ln) < 20 else 64),
                            N.WHITE if i < len(lines) - 1 else N.YEL, 255)
        if t > 0.7 and note:
            d.text((W / 2, 1230), note, font=F(N.FL, 28), fill=(160, 160, 160), anchor="mm")
    return fn


def shot(s):
    k = s["type"]
    if k == "big":
        return S.h_big([(x[0], c(x[1])) for x in s["lines"]])
    if k == "list":
        mark = s.get("mark")
        return S.h_list(s.get("hl", 3), None if mark in (None, "none") else mark, s.get("label", ""),
                        c(s.get("label_color", "ink")))
    if k == "flow":
        return S.h_flowv([(x[0], c(x[1]), tcol(x[1])) for x in s["nodes"]])
    if k == "map":
        return h_map(s["state"], s["lon"], s["lat"], s.get("label", s["state"].upper()))
    if k == "doc":
        dark = s.get("bg", "teal") in ("grid",)
        return N.h_doc(N.doc_img(s["org"], s["title"], s["body"], c(s.get("accent", "brown"))), 290,
                       "dark" if dark else "light")
    if k == "date":
        return h_date(s["top"], s["bottom"], s.get("sub", ""))
    if k == "bars":
        return h_bars(s.get("title", ""), s["rows"], s.get("crown"), s.get("note", ""))
    if k == "type":
        return N.h_typewriter(s["text"], 96)
    if k == "verdict":
        return h_verdict([(x[0], x[1]) for x in s["lines"]])
    if k == "end":
        return h_end(s["lines"], s.get("note", "AI-generated voice · summary of news reports"))
    raise SystemExit(f"unknown shot type {k}")


def main(spec_path, out):
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    lines = spec["lines"]
    make_nota.LINES = [(ln["say"], ln.get("caption") or ln["say"]) for ln in lines]
    N.SHOTS = {i: [(s.get("bg", "black"), shot(s)) for s in ln["shots"]] for i, ln in enumerate(lines)}
    N.FOOTER = {i: ln["source"] for i, ln in enumerate(lines) if ln.get("source")}
    N.NO_CAPTION = set()
    N.EXPORT = False
    N.VOICE = dict(speed=1.0, voice="hm_omega", lang="en-us") | spec.get("voice", {})
    N.SFX_DB, N.MUS_DB = -40, -38
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    N.main(out)
    final = out / f"{spec['name']}.mp4"
    (out / "nota_reel_v2.mp4").replace(final)
    print("VIDEO:", final)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])

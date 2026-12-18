"""NOTA Reel v2: documentary-collage style (fast hits, section colours, flowchart, India map, highlighter docs,
typewriter + redaction verdict, glowing end text, glitch transitions, word-by-word Hinglish captions). 9:16."""
import json
import math

import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import art_nota
import make_nota
import make_video as MV
from art import citation

W, H, FPS, SR = 1080, 1920, 30, 24000
VOICE = dict(speed=1.12, voice="hm_omega", lang="hi")
SFX_DB, MUS_DB = -24, -35
FOOTER = {}
EXPORT = False   # True: also write stems + timeline.json for a CapCut project; video has no captions/footer
FB = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FR = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
FL = "/usr/share/fonts/opentype/inter/Inter-Regular.otf"
FSI = "/usr/share/fonts/opentype/inter/InterDisplay-BlackItalic.otf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
GEO = Path(__file__).resolve().parents[1] / "geo" / "geojson_states.geojson"
RED, YEL, SAF, WHITE, INK = (225, 38, 38), (250, 214, 60), (240, 140, 40), (245, 245, 240), (16, 16, 18)
_fc = {}


def F(path, size):
    k = (path, size)
    if k not in _fc:
        _fc[k] = ImageFont.truetype(path, size)
    return _fc[k]


def ease(t):
    t = min(max(t, 0.0), 1.0)
    return 1 - (1 - t) ** 3


# ---------------------------------------------------------------- backgrounds (one colour per section)
def _noise(seed, amp):
    return np.random.default_rng(seed).normal(0, amp, (H, W, 1)).astype(np.float32)


def bg_black():
    yy = np.linspace(0, 1, H)[:, None, None]
    base = np.array([10, 11, 13], np.float32) + yy * np.array([4, 18, 10], np.float32)   # faint green floor glow
    return Image.fromarray((np.broadcast_to(base, (H, W, 3)) + _noise(1, 3)).clip(0, 255).astype(np.uint8))


def bg_grid():
    im = Image.new("RGB", (W, H), (238, 236, 230))
    d = ImageDraw.Draw(im)
    for x in range(0, W, 60):
        d.line((x, 0, x, H), fill=(222, 220, 214), width=2)
    for y in range(0, H, 60):
        d.line((0, y, W, y), fill=(222, 220, 214), width=2)
    return im


def bg_flat(col, dots=True):
    im = Image.new("RGB", (W, H), col)
    if dots:
        d = ImageDraw.Draw(im)
        lite = tuple(min(255, c + 26) for c in col)
        for y in range(30, H, 56):
            for x in range(30, W, 56):
                d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=lite)
    return Image.fromarray((np.asarray(im, np.float32) + _noise(2, 4)).clip(0, 255).astype(np.uint8))


BG = {}


def bg(kind):
    if kind not in BG:
        BG[kind] = {"black": bg_black, "grid": bg_grid, "map": lambda: bg_flat((24, 27, 33), False),
                    "teal": lambda: bg_flat((44, 118, 132)), "red": lambda: bg_flat((168, 34, 38))}[kind]()
    return BG[kind].copy()


# ---------------------------------------------------------------- design pieces
def select_box(d, box, col=WHITE):
    x0, y0, x1, y1 = box
    d.rectangle(box, outline=col, width=3)
    for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1), ((x0 + x1) // 2, y0), ((x0 + x1) // 2, y1)):
        d.rectangle((x - 9, y - 9, x + 9, y + 9), fill=WHITE, outline=INK, width=2)


def track_square(d, box, t):
    x0, y0, x1, y1 = box
    L = 34
    for (x, y, sx, sy) in ((x0, y0, 1, 1), (x1, y0, -1, 1), (x0, y1, 1, -1), (x1, y1, -1, -1)):
        d.line((x, y, x + sx * L, y), fill=RED, width=6)
        d.line((x, y, x, y + sy * L), fill=RED, width=6)
    if t > 0.5 and int(t * 12) % 2 == 0:
        d.text((x0, y0 - 40), "TARGET LOCKED", font=F(FM, 26), fill=RED)


def paste_c(frame, im, cx, cy, scale=1.0, rot=0.0):
    if scale != 1.0:
        im = im.resize((max(1, int(im.width * scale)), max(1, int(im.height * scale))), Image.BILINEAR)
    if rot:
        im = im.rotate(rot, expand=True, resample=Image.BILINEAR)
    frame.paste(im, (int(cx - im.width / 2), int(cy - im.height / 2)), im)
    return (int(cx - im.width / 2), int(cy - im.height / 2), int(cx + im.width / 2), int(cy + im.height / 2))


def glow_text(frame, text, xy, font, col=WHITE, alpha=255, anchor="mm"):
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(lay).text(xy, text, font=font, fill=(*col, alpha), anchor=anchor)
    blur = lay.filter(ImageFilter.GaussianBlur(9))
    frame.alpha_composite(blur)
    frame.alpha_composite(blur)
    frame.alpha_composite(lay)


def pixel_text(d_frame, text, cx, cy, scale=6, col=WHITE):
    small = Image.new("RGBA", (len(text) * 9 + 6, 16), (0, 0, 0, 0))
    ImageDraw.Draw(small).text((3, 1), text, font=F(FM, 12), fill=(*col, 255))
    big = small.resize((small.width * scale, small.height * scale), Image.NEAREST)
    d_frame.paste(big, (int(cx - big.width / 2), int(cy - big.height / 2)), big)


def evm_img():
    im = Image.new("RGBA", (600, 720), (0, 0, 0, 0))
    art_nota.evm(ImageDraw.Draw(im), 10, 10, 580, 700)
    return im


def ballot_img():
    im = Image.new("RGBA", (460, 560), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((10, 10, 450, 550), fill=WHITE, outline=INK, width=8)
    for k in range(7):
        d.line((50, 80 + k * 62, 410, 80 + k * 62), fill=(200, 196, 188), width=7)
    d.line((30, 30, 430, 530), fill=INK, width=40)
    d.line((430, 30, 30, 530), fill=INK, width=40)
    return im


def doc_img(org, l2, l3, accent):
    c = citation(org, l2, l3, accent).convert("RGBA")
    sh = Image.new("RGBA", (c.width + 40, c.height + 40), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle((26, 30, c.width + 26, c.height + 30), fill=(0, 0, 0, 110))
    sh = sh.filter(ImageFilter.GaussianBlur(12))
    sh.paste(c, (10, 10))
    return sh


def india_map(size=900, hl="Madhya Pradesh", pin=(75.86, 22.72)):
    g = json.loads(GEO.read_text())
    polys = []
    for ft in g["features"]:
        geom = ft["geometry"]
        rings = [p[0] for p in geom["coordinates"]] if geom["type"] == "MultiPolygon" else [geom["coordinates"][0]]
        for r in rings:
            polys.append((ft["properties"]["ST_NM"], r))
    lon0, lon1, lat0, lat1 = 68.0, 97.5, 6.5, 37.2
    k = size / max((lon1 - lon0) * math.cos(math.radians(22)), lat1 - lat0)

    def P(lon, lat):
        return ((lon - lon0) * math.cos(math.radians(22)) * k + 20, (lat1 - lat) * k + 20)

    w = int((lon1 - lon0) * math.cos(math.radians(22)) * k) + 40
    h = int((lat1 - lat0) * k) + 40
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    mp = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    db, dm = ImageDraw.Draw(base), ImageDraw.Draw(mp)
    for name, ring in polys:
        pts = [P(x, y) for x, y in ring[::3]] or [P(*ring[0])]
        if len(pts) < 3:
            continue
        db.polygon(pts, fill=(120, 126, 138, 255), outline=(24, 27, 33, 255))
        if name == hl:
            dm.polygon(pts, fill=(*SAF, 255), outline=(24, 27, 33, 255))
    return base, mp, P(*pin)


# ---------------------------------------------------------------- shot list: (background, draw fn, caption?)
EVM, BALLOT = evm_img(), ballot_img()
DOC_SC = doc_img("SUPREME COURT OF INDIA", "PUCL v. Union of India",
                 "Judgment, 27 September 2013:\nvoters get the right to reject\nall candidates (NOTA)", (90, 60, 30))
DOC_ECI_RES = doc_img("ELECTION COMMISSION OF INDIA", "General Election 2024",
                      "Constituency result: Indore (MP)\nNOTA finished second", (30, 70, 140))
DOC_ECI_RULE = doc_img("ELECTION COMMISSION OF INDIA", "How NOTA votes count",
                       "NOTA votes are counted and shown,\nbut the candidate with the most\nvotes is declared elected",
                       (30, 70, 140))
MAP, MAP_MP, INDORE = india_map()


def h_evm(fr, d, t, T):
    box = paste_c(fr, EVM, W / 2, 850, 1.2 + 0.08 * t)
    pixel_text(fr, "INDORE - 2024", W / 2, 300, 7)
    if t > 0.25:
        x0, y0, x1, y1 = box
        ny = y0 + (y1 - y0) * 0.86
        track_square(d, (x0 + 10, ny - 50, x1 - 10, ny + 50), (t - 0.25) / 0.75)


def h_counter(fr, d, t, T):
    v = int(200000 * ease(t / 0.7))
    s = f"{v:,}".replace(",", "|")
    # Indian grouping 2,00,000
    n = str(v)
    head, tail = n[:-3], n[-3:]
    grp = ",".join([head[max(0, i - 2):i] for i in range(len(head), 0, -2)][::-1]) if head else ""
    s = (grp + "," + tail) if grp else tail
    d.text((W / 2, 820), s + ("+" if t > 0.7 else ""), font=F(FSI, 170), fill=WHITE, anchor="mm")
    pixel_text(fr, "NOTA VOTES", W / 2, 1010, 8, YEL)


def h_question(fr, d, t, T):
    a = int(255 * ease(t / 0.3))
    glow_text(fr, "KUCH", (W / 2, 720), F(FB, 150), WHITE, a)
    glow_text(fr, "BADLA?", (W / 2, 900), F(FB, 170), YEL, a)


def h_ballot(fr, d, t, T):
    box = paste_c(fr, BALLOT, W / 2, 840, 0.9 + 0.1 * ease(t / 0.4), -4 + 4 * ease(t / 0.4))
    select_box(d, (box[0] - 20, box[1] - 20, box[2] + 20, box[3] + 20), INK)


def h_typewriter(text, size=96, col=INK, y=820):
    def fn(fr, d, t, T):
        n = int(len(text) * min(1, t / 0.6))
        lines = text[:n].split("\n")
        for i, ln in enumerate(lines):
            d.text((90, y + i * (size + 26)), ln, font=F(FM, size), fill=col)
        if int(t * T * 4) % 2 == 0:
            last = lines[-1]
            x = 90 + F(FM, size).getlength(last)
            d.rectangle((x + 6, y + (len(lines) - 1) * (size + 26), x + size * 0.55, y + (len(lines) - 1) * (size + 26) + size), fill=RED)
    return fn


def h_year(fr, d, t, T):
    d.text((W / 2, 800), "2013", font=F(FSI, 300), fill=INK, anchor="mm")
    d.text((W / 2, 1010), "SUPREME COURT OF INDIA", font=F(FB, 52), fill=(90, 60, 30), anchor="mm")
    d.line((W / 2 - 330, 1060, W / 2 - 330 + 660 * ease(t / 0.5), 1060), fill=RED, width=8)


def h_doc(doc, hl_row, label):
    def fn(fr, d, t, T):
        box = paste_c(fr, doc, W / 2, 860, 1.02 + 0.08 * t, 2)
        x0, y0, x1, y1 = box
        sc = (x1 - x0) / doc.width
        hy = y0 + (10 + hl_row) * sc
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rectangle((x0 + 40 * sc, hy - 6, x0 + 40 * sc + (x1 - x0 - 120 * sc) * ease((t - 0.2) / 0.4),
                                       hy + 52 * sc), fill=(*YEL, 120))
        fr.alpha_composite(lay)
        select_box(d, (x0 - 10, y0 - 10, x1 + 10, y1 + 10), INK if label == "dark" else WHITE)
    return fn


def node(d, cx, cy, text, col, tcol=INK, w=330):
    d.rounded_rectangle((cx - w / 2, cy - 62, cx + w / 2, cy + 62), 18, fill=col, outline=INK, width=5)
    d.text((cx, cy), text, font=F(FB, 46), fill=tcol, anchor="mm")


def arrow(d, a, b, p, col=INK):
    (x0, y0), (x1, y1) = a, b
    x, y = x0 + (x1 - x0) * p, y0 + (y1 - y0) * p
    d.line((x0, y0, x, y), fill=col, width=8)
    if p > 0.95:
        ang = math.atan2(y1 - y0, x1 - x0)
        d.polygon([(x1, y1), (x1 - 30 * math.cos(ang - 0.45), y1 - 30 * math.sin(ang - 0.45)),
                   (x1 - 30 * math.cos(ang + 0.45), y1 - 30 * math.sin(ang + 0.45))], fill=col)


def h_flow1(fr, d, t, T):
    node(d, W / 2, 520, "VOTER", WHITE)
    arrow(d, (W / 2, 590), (W / 2, 800), ease(t / 0.4))
    if t > 0.4:
        node(d, W / 2, 870, "EVM", YEL)


def h_flow2(fr, d, t, T):
    node(d, W / 2, 520, "VOTER", WHITE)
    arrow(d, (W / 2, 590), (W / 2, 800), 1)
    node(d, W / 2, 870, "EVM", YEL)
    outs = [(220, 1200, "Candidate A", WHITE, INK), (540, 1260, "Candidate B", WHITE, INK), (860, 1200, "NOTA", RED, WHITE)]
    for i, (x, y, tx, c, tc) in enumerate(outs):
        p = ease((t - i * 0.15) / 0.35)
        arrow(d, (W / 2, 935), (x, y - 70), p)
        if p > 0.95:
            node(d, x, y, tx, c, tc, w=290)
    if t > 0.7:
        d.text((860, 1340), "SECRET", font=F(FM, 40), fill=RED, anchor="mm")


def h_map(fr, d, t, T):
    cx, cy = W / 2, 860
    box = paste_c(fr, MAP, cx, cy)
    mp = MAP_MP.copy()
    mp.putalpha(mp.getchannel("A").point(lambda a: int(a * ease((t - 0.1) / 0.4))))
    fr.paste(mp, (box[0], box[1]), mp)
    ix, iy = box[0] + INDORE[0], box[1] + INDORE[1]
    if t > 0.45:
        drop = (1 - ease((t - 0.45) / 0.2)) * 120
        d.ellipse((ix - 22, iy - 70 - drop, ix + 22, iy - 26 - drop), fill=RED, outline=INK, width=4)
        d.polygon([(ix - 16, iy - 40 - drop), (ix + 16, iy - 40 - drop), (ix, iy - drop)], fill=RED)
        d.text((ix + 40, iy - 50), "INDORE", font=F(FB, 44), fill=WHITE, anchor="lm")
    d.text((W / 2, 260), "MADHYA PRADESH", font=F(FB, 56), fill=SAF, anchor="mm")


def h_record(fr, d, t, T):
    h_map(fr, d, 1.0, T)
    sc = 0.6 + 0.4 * ease(t / 0.25)
    card = Image.new("RGBA", (680, 300), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rectangle((0, 0, 679, 299), fill=WHITE)
    cd.text((340, 70), "NOTA", font=F(FB, 64), fill=RED, anchor="mm")
    cd.text((340, 165), "No. 2", font=F(FSI, 110), fill=INK, anchor="mm")
    cd.text((340, 255), "RECORD  ·  ECI RESULTS 2024", font=F(FR, 30), fill=(90, 90, 90), anchor="mm")
    box = paste_c(fr, card, W / 2, 1180, sc)
    select_box(d, (box[0] - 12, box[1] - 12, box[2] + 12, box[3] + 12))


def bars(d, rows, t, crown_on=None, crown_t=0.0, top=520):
    maxw = 640
    for i, (lab, v, col) in enumerate(rows):
        y = top + i * 230
        d.text((90, y - 20), lab, font=F(FB, 50), fill=WHITE, anchor="ls")
        d.rectangle((90, y, 90 + max(8, int(maxw * v * ease((t - i * 0.12) / 0.45))), y + 120), fill=col, outline=INK,
                    width=5)
    if crown_on is not None and crown_t > 0:
        y = top + crown_on * 230
        cx = 90 + maxw * rows[crown_on][1] + 80
        cy = y + 60 - (1 - ease(crown_t)) * 500
        d.polygon([(cx - 60, cy + 30), (cx - 40, cy - 30), (cx - 20, cy + 10), (cx, cy - 45), (cx + 20, cy + 10),
                   (cx + 40, cy - 30), (cx + 60, cy + 30)], fill=YEL, outline=INK)


def h_bars_indore(fr, d, t, T):
    bars(d, [("WINNER", 1.0, YEL), ("NOTA", 0.18, RED), ("ALL OTHERS", 0.05, (150, 155, 170))], t)
    d.text((90, 1170), "lakhs of votes ahead", font=F(FSI, 64), fill=YEL)
    d.text((90, 1260), "bar lengths approximate · ECI results", font=F(FR, 28), fill=(170, 175, 185))


def h_counted(fr, d, t, T):
    d.text((W / 2, 600), "NOTA votes", font=F(FB, 90), fill=WHITE, anchor="mm")
    d.text((W / 2, 740), "COUNTED", font=F(FSI, 150), fill=YEL, anchor="mm")
    if t > 0.4:
        p = ease((t - 0.4) / 0.3)
        d.line((W / 2 - 120, 930, W / 2 - 120 + 60 * min(1, p * 2), 930 + 60 * min(1, p * 2)), fill=WHITE, width=24)
        if p > 0.5:
            d.line((W / 2 - 60, 990, W / 2 - 60 + 200 * (p - 0.5) * 2, 990 - 200 * (p - 0.5) * 2), fill=WHITE, width=24)


def h_most(fr, d, t, T):
    bars(d, [("CANDIDATE A", 0.9, YEL), ("CANDIDATE B", 0.6, WHITE), ("NOTA", 0.4, RED)], t, 0, (t - 0.5) / 0.3)
    d.text((W / 2, 300), "MOST VOTES = ELECTED", font=F(FB, 60), fill=WHITE, anchor="mm")


def h_hypo(fr, d, t, T):
    bars(d, [("NOTA", 0.95, RED), ("CANDIDATE A", 0.7, YEL), ("CANDIDATE B", 0.5, WHITE)], t, 1, (t - 0.5) / 0.3)
    d.text((W / 2, 300), "HYPOTHETICAL", font=F(FM, 56), fill=(200, 230, 235), anchor="mm")
    if t > 0.75:
        glow_text(fr, "NO VETO", (W / 2, 1330), F(FB, 130), WHITE)


def h_verdict(fr, d, t, T):
    lines = [("NOTA =", WHITE), ("PROTEST.", YEL), ("NOT", WHITE), ("VETO.", WHITE)]
    for i, (ln, col) in enumerate(lines):
        y = 560 + i * 170
        d.text((110, y), ln, font=F(FM, 140), fill=col)
        reveal = ease((t - 0.08 - i * 0.14) / 0.18)
        wdt = F(FM, 140).getlength(ln) + 30
        x0 = 100 + wdt * reveal
        if reveal < 1:
            d.rectangle((x0, y + 10, 100 + wdt, y + 160), fill=INK)     # redaction bar slides off
    if t > 0.75:
        d.line((100, 1080 + 170, 100 + 700 * ease((t - 0.75) / 0.2), 1080 + 170), fill=WHITE, width=10)


def h_end(fr, d, t, T):
    lines = ["Asli badlaav chahiye?", "Parties se", "behtar candidates", "maangiye."]
    for i, ln in enumerate(lines):
        start = i * 0.18
        if t < start:
            break
        cur = t < start + 0.18 or i == len(lines) - 1
        glow_text(fr, ln, (W / 2, 640 + i * 120), F(FB, 80), WHITE, 255 if cur else 90)
    if t > 0.8:
        a = int(255 * ease((t - 0.8) / 0.15))
        d.text((W / 2, 1300), "Sources: ECI results 2024 · Supreme Court, PUCL v. UoI (2013)", font=F(FL, 30),
               fill=(180, 180, 180, a), anchor="mm")
        d.text((W / 2, 1350), "AI-generated voice", font=F(FL, 26), fill=(140, 140, 140, a), anchor="mm")


# line index -> [(bg, fn), ...]   (each line's time is split evenly between its hits)
SHOTS = {
    0: [("black", h_evm), ("black", h_counter)],
    1: [("black", h_question)],
    2: [("grid", h_ballot), ("grid", h_typewriter("NONE OF\nTHE ABOVE", 110))],
    3: [("grid", h_year), ("grid", h_doc(DOC_SC, 290, "dark"))],
    4: [("grid", h_flow1), ("grid", h_flow2)],
    5: [("map", h_map), ("map", h_record)],
    6: [("map", h_bars_indore)],
    7: [("teal", h_doc(DOC_ECI_RULE, 290, "light"))],
    8: [("teal", h_counted), ("teal", h_most)],
    9: [("teal", h_hypo)],
    10: [("red", h_verdict)],
    11: [("black", h_end)],
}
NO_CAPTION = {1, 10, 11}


# ---------------------------------------------------------------- glitch + captions
def glitch(fr, k):
    """k: 1.0 = strongest (first frame of a cut) -> 0."""
    rgb = fr.convert("RGB")
    bs = max(2, int(40 * k))
    small = rgb.resize((W // bs, H // bs), Image.NEAREST).resize((W, H), Image.NEAREST)
    a = np.asarray(small).copy()
    rng = np.random.default_rng(int(k * 1000))
    for _ in range(int(14 * k)):
        y = rng.integers(0, H - 80)
        h = rng.integers(10, 80)
        a[y:y + h] = np.roll(a[y:y + h], rng.integers(-120, 120), axis=1)
    a[..., 0] = np.roll(a[..., 0], int(10 * k), axis=1)                # RGB split
    return Image.fromarray(a).convert("RGBA")


def caption_layer(words, k):
    """Word-by-word: words[0..k] shown, current word yellow; wraps; bottom safe area."""
    f = F(FB, 66)
    lines, cur = [], []
    for i, w_ in enumerate(words[:k + 1]):
        test = " ".join(x for x, _ in cur + [(w_, i)])
        if cur and f.getlength(test) > 900:
            lines.append(cur)
            cur = []
        cur.append((w_, i))
    lines.append(cur)
    lines = lines[-2:]
    lay = Image.new("RGBA", (W, 260), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for li, ln in enumerate(lines):
        txt = " ".join(x for x, _ in ln)
        x = (W - f.getlength(txt)) / 2
        d.rounded_rectangle((x - 24, 32 + li * 96, x + f.getlength(txt) + 24, 122 + li * 96), 18, fill=(0, 0, 0, 150))
        for w_, i in ln:
            d.text((x, 40 + li * 96), w_, font=f, fill=(YEL if i == k else WHITE), stroke_width=7, stroke_fill=INK)
            x += f.getlength(w_ + " ")
    return lay


# ---------------------------------------------------------------- audio
def blip(seed):
    L = int(0.18 * SR)
    t = np.arange(L) / SR
    rng = np.random.default_rng(seed)
    f0 = rng.choice([700, 1100, 1500])
    sq = np.sign(np.sin(2 * np.pi * (f0 - 2500 * t) * t))
    crush = np.round(sq * 4) / 4
    return (crush * 0.5 + 0.5 * rng.normal(0, 1, L)) * np.exp(-t * 22)


def click():
    L = int(0.03 * SR)
    t = np.arange(L) / SR
    return np.random.default_rng(5).normal(0, 1, L) * np.exp(-t * 300)


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    LINES = make_nota.LINES
    clips = MV.voice(VOICE["speed"], dict(tts=[x[0] for x in LINES], voice=VOICE["voice"], lang=VOICE["lang"]))
    starts, t = [], 0.35
    for c in clips:
        starts.append(t)
        t += len(c) / SR + 0.1
    LEN = math.ceil(t + 2.2)
    ends = starts[1:] + [float(LEN)]
    n = LEN * SR
    vo = np.zeros(n)
    for s, c in zip(starts, clips):
        i = int(s * SR)
        vo[i:i + len(c)] += c
    vo = MV.db(vo, -18)
    hits = []   # (start, end, bg, fn, line)
    for li, (s, e) in enumerate(zip(starts, ends)):
        sh = SHOTS[li]
        s0 = 0.0 if li == 0 else s
        step = (e - s0) / len(sh)
        for k, (b, fn) in enumerate(sh):
            hits.append((s0 + k * step, s0 + (k + 1) * step, b, fn, li))
    sfx = np.zeros(n)
    for k, (s, e, b, fn, li) in enumerate(hits):
        snd = MV.db(blip(k), SFX_DB)
        i = int(s * SR)
        sfx[i:i + len(snd)] += snd[: n - i]
        if fn.__name__ == "fn" and li in (2,):                      # typewriter clicks
            for c in range(10):
                j = int((s + 0.08 * c) * SR)
                ck = MV.db(click(), SFX_DB - 6)
                sfx[j:j + len(ck)] += ck[: n - j]
        if li in (10,):
            for c in range(4):
                j = int((s + (e - s) * (0.08 + c * 0.14)) * SR)
                th = MV.db(MV.sfx_hit(), SFX_DB + 2)
                sfx[j:j + len(th)] += th[: n - j]
    mus = MV.db(MV.synth_music(n), MUS_DB)
    env = np.convolve((np.abs(vo) > 0.01).astype(float), np.ones(SR // 5) / (SR // 5), mode="same")
    mix = vo + mus * (1 - 0.44 * np.clip(env * 3, 0, 1)) + sfx
    mix[-SR:] *= np.linspace(1, 0, SR)
    sf.write(out / "nota_v2_mix.wav", (mix / np.abs(mix).max() * 0.9).astype(np.float32), SR)

    # word timing per line (weighted by word length)
    caps = []
    for li, (s, c) in enumerate(zip(starts, clips)):
        words = LINES[li][1].split()
        wts = np.array([len(w_) + 2 for w_ in words], float)
        edges = s + np.concatenate([[0], np.cumsum(wts) / wts.sum()]) * (len(c) / SR)
        caps.append((words, edges))
    if EXPORT:
        peak = np.abs(mix).max() / 0.9
        for i, c in enumerate(clips):
            sf.write(out / f"voice_{i:02d}.wav", (MV.db(c, -18) / peak).astype(np.float32), SR)
        sf.write(out / "music.wav", (mus * (1 - 0.44 * np.clip(env * 3, 0, 1)) / peak).astype(np.float32), SR)
        sf.write(out / "sfx.wav", (sfx / peak).astype(np.float32), SR)
        json.dump(dict(length=LEN, starts=starts, voice=[len(c) / SR for c in clips],
                       hits=[(a, b) for a, b, *_ in hits], footer={str(k): v for k, v in FOOTER.items()},
                       captions=[dict(words=w, edges=[float(x) for x in e]) for w, e in caps]),
                  open(out / "timeline.json", "w"), ensure_ascii=False, indent=1)

    name = out / "nota_reel_v2.mp4"
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r",
                           str(FPS), "-i", "-", "-i", str(out / "nota_v2_mix.wav"), "-af", "loudnorm=I=-14:TP=-1:LRA=9",
                           "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac",
                           "-b:a", "256k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", "-shortest", str(name)],
                          stdin=subprocess.PIPE)
    grain = [Image.fromarray(np.random.default_rng(s).normal(128, 18, (H // 2, W // 2)).clip(0, 255).astype(np.uint8))
             .resize((W, H)) for s in range(4)]
    for f in range(LEN * FPS):
        tt = f / FPS
        hs, he, b, fn, li = next((h for h in hits if h[0] <= tt < h[1]), hits[-1])
        T = he - hs
        lt = (tt - hs) / T
        fr = bg(b).convert("RGBA")
        d = ImageDraw.Draw(fr)
        fn(fr, d, lt, T)
        if li not in NO_CAPTION and not EXPORT:
            words, edges = caps[li]
            if edges[0] <= tt <= edges[-1] + 0.35:
                k = int(np.searchsorted(edges, tt, side="right") - 1)
                k = min(max(k, 0), len(words) - 1)
                cl = caption_layer(words, k)
                fr.alpha_composite(cl, (0, 1380))
        if FOOTER.get(li) and not EXPORT:
            ft = F(FR, 28)
            tw = ft.getlength(FOOTER[li])
            dd = ImageDraw.Draw(fr)
            dd.rounded_rectangle((W / 2 - tw / 2 - 22, 1693, W / 2 + tw / 2 + 22, 1739), 14, fill=(0, 0, 0, 170))
            dd.text((W / 2, 1716), FOOTER[li], font=ft, fill=(235, 235, 235, 255), anchor="mm")
        fr = Image.blend(fr.convert("RGB"), Image.merge("RGB", [grain[f % 4]] * 3), 0.05).convert("RGBA")
        since = tt - hs
        if since < 4 / FPS and hs > 0:
            fr = glitch(fr, 1 - since * FPS / 4)
        ff.stdin.write(np.asarray(fr.convert("RGB")).tobytes())
    ff.stdin.close()
    ff.wait()
    print("done", name, LEN, "s")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

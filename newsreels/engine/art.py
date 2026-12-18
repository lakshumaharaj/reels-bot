"""Drawn 2D collage art for the 13 V2 slots (no brands, no fake screenshots: illustrations + citation cards)."""
import math

from PIL import Image, ImageDraw, ImageFilter, ImageFont

F_BOLD = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
F_REG = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
F_SERIF = "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf"
F_SERIF_B = "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf"
RED, INK, PAPER = (226, 35, 35), (20, 18, 16), (250, 248, 242)
DUO_A, DUO_B = (32, 54, 92), (240, 196, 72)          # duotone: navy + mustard
W, H = 880, 720


def f(size, path=F_BOLD):
    return ImageFont.truetype(path, size)


def frame(inner, seed=0):
    """Mount an art panel as a torn-paper cut-out with a drop shadow."""
    import random
    rng = random.Random(seed)
    pad = 40
    im = Image.new("RGBA", (W + pad * 2, H + pad * 2), (0, 0, 0, 0))
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).rectangle((pad + 14, pad + 18, pad + W + 14, pad + H + 18), fill=120)
    im.putalpha(sh.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    edge = [(pad + x, pad + rng.randint(0, 9)) for x in range(0, W + 1, 40)] + \
           [(pad + W - rng.randint(0, 9), pad + y) for y in range(0, H + 1, 40)] + \
           [(pad + x, pad + H - rng.randint(0, 9)) for x in range(W, -1, -40)] + \
           [(pad + rng.randint(0, 9), pad + y) for y in range(H, -1, -40)]
    d.polygon(edge, fill=(*PAPER, 255))
    im.paste(inner.resize((W - 44, H - 44)), (pad + 22, pad + 22))
    return im


def halftone_fill(d, box, col, step=12, rmax=4.5):
    x0, y0, x1, y1 = box
    for y in range(y0, y1, step):
        for x in range(x0 + (y // step % 2) * step // 2, x1, step):
            r = rmax * (0.4 + 0.6 * (y - y0) / max(1, y1 - y0))
            d.ellipse((x - r, y - r, x + r, y + r), fill=col)


def panel(bg=DUO_A):
    im = Image.new("RGB", (W, H), bg)
    d = ImageDraw.Draw(im)
    halftone_fill(d, (0, 0, W, H), tuple(min(255, c + 22) for c in bg), 16, 5)
    return im, d


def bag(d, cx, cy, w, h, fill_level=1.0, label="CRISPS", weight="200 g", open_top=False):
    """A generic, unbranded crisp packet."""
    x0, y0, x1, y1 = cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2
    d.polygon([(x0 + 10, y0), (x1 - 10, y0), (x1, y0 + 40), (x1 - 6, y1 - 30), (x1 - 16, y1), (x0 + 16, y1),
               (x0 + 6, y1 - 30), (x0, y0 + 40)], fill=DUO_B, outline=INK, width=6)
    for k in range(8):                                     # crimped top
        xx = x0 + 14 + k * (w - 28) / 8
        d.line((xx, y0 + 4, xx + 14, y0 + 30), fill=INK, width=3)
    d.rounded_rectangle((x0 + 40, cy - 70, x1 - 40, cy + 40), 18, fill=RED, outline=INK, width=5)
    d.text((cx, cy - 15), label, font=f(int(w / 6.2)), fill="white", anchor="mm")
    d.text((cx, y1 - 50), weight, font=f(34, F_REG), fill=INK, anchor="mm")
    if open_top:
        d.rectangle((x0 + 20, y0 - 8, x1 - 20, y0 + 36), fill=PAPER, outline=INK, width=4)


def art_same_price():
    im, d = panel()
    bag(d, W // 2 - 10, H // 2 + 20, 330, 470)
    tag = [(600, 120), (800, 120), (840, 200), (800, 280), (600, 280)]
    d.polygon(tag, fill=PAPER, outline=INK)
    d.ellipse((790, 190, 810, 210), fill=DUO_A)
    d.text((700, 175), "PRICE", font=f(30, F_REG), fill=INK, anchor="mm")
    d.text((700, 228), "SAME", font=f(52), fill=RED, anchor="mm")
    return im


def art_less_inside():
    im, d = panel((24, 40, 70))
    cx, cy, w, h = W // 2, H // 2 + 10, 420, 560
    x0, y0, x1, y1 = cx - w // 2, cy - h // 2, cx + w // 2, cy + h // 2
    d.rectangle((x0, y0, x1, y1), outline=PAPER, width=6)                   # "x-ray" outline of the bag
    air = y0 + int(h * 0.55)
    d.rectangle((x0 + 6, air, x1 - 6, y1 - 6), fill=DUO_B)
    for k in range(40):                                                     # crisps
        a = k * 2.4
        x = cx + int(math.cos(a) * (w / 2 - 40) * ((k % 7) / 7))
        y = air + 30 + (k * 37) % (y1 - air - 50)
        d.ellipse((x - 24, y - 14, x + 24, y + 14), fill=(250, 220, 120), outline=INK, width=2)
    d.text((cx, (y0 + air) // 2), "AIR", font=f(110), fill=(255, 255, 255), anchor="mm")
    d.line((x1 + 30, y0 + 10, x1 + 30, air - 10), fill=RED, width=8)
    d.polygon([(x1 + 14, air - 30), (x1 + 46, air - 30), (x1 + 30, air - 4)], fill=RED)
    return im


def art_complaints():
    im, d = panel((60, 64, 72))
    d.rounded_rectangle((230, 30, 650, 700), 46, fill=INK)
    d.rounded_rectangle((250, 70, 630, 680), 24, fill=(236, 238, 242))
    msgs = ["Same price, half the bag?!", "This used to be bigger.", "Is it just me??", "Paying more for air."]
    for i, m in enumerate(msgs):
        y = 110 + i * 140
        right = i % 2 == 1
        x0 = 300 if right else 268
        d.rounded_rectangle((x0, y, x0 + 310, y + 100), 22, fill=(DUO_A if right else (255, 255, 255)),
                            outline=(200, 200, 205), width=2)
        d.ellipse((x0 + 16, y + 28, x0 + 56, y + 68), fill=(170, 175, 185))     # anonymous avatar
        wrapped = m if len(m) <= 16 else m[:m.rfind(" ", 0, 17)] + "\n" + m[m.rfind(" ", 0, 17) + 1:]
        d.multiline_text((x0 + 70, y + 50), wrapped, font=f(24, F_REG),
                         fill=("white" if right else INK), anchor="lm", spacing=4)
    d.text((W // 2, 712), "illustration", font=f(20, F_REG), fill=(200, 200, 205), anchor="ms")
    return im


def art_definition():
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    for y in range(80, H, 48):
        d.line((40, y, W - 40, y), fill=(220, 214, 200), width=2)
    d.text((60, 120), "shrink·fla·tion", font=f(78, F_SERIF_B), fill=INK)
    d.text((64, 225), "noun", font=f(36, F_SERIF), fill=(120, 110, 100))
    d.multiline_text((64, 300), "when a product gets smaller\nbut its price stays the same\n(or goes up).",
                     font=f(46, F_SERIF), fill=INK, spacing=16)
    d.rectangle((52, 112, 640, 212), outline=RED, width=6)
    return im


def art_weights():
    im, d = panel()
    bag(d, 245, H // 2 + 20, 300, 470, weight="200 g")
    bag(d, 640, H // 2 + 40, 270, 420, weight="180 g")
    d.text((245, 60), "BEFORE", font=f(46), fill=PAPER, anchor="mm")
    d.text((640, 60), "NOW", font=f(46), fill=DUO_B, anchor="mm")
    d.text((W // 2, H - 18), "illustrative example", font=f(22, F_REG), fill=(200, 205, 215), anchor="ms")
    return im


def art_small_print():
    im, d = panel(DUO_B)
    d.rectangle((90, 120, 790, 600), fill=PAPER, outline=INK, width=5)
    for i, row in enumerate(["INGREDIENTS: potatoes, oil, salt", "Store in a cool, dry place.",
                             "Best before: see top of pack"]):
        d.text((120, 160 + i * 50), row, font=f(28, F_REG), fill=(90, 85, 80))
    d.text((440, 470), "Net wt  180 g", font=f(44), fill=INK, anchor="mm")
    d.ellipse((260, 360, 620, 580), outline=INK, width=14)                   # magnifier
    d.line((590, 560, 720, 690), fill=INK, width=30)
    return im


def citation(org, line2, line3, accent):
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 130), fill=accent)
    d.text((40, 65), org, font=f(40), fill="white", anchor="lm")
    d.text((40, 190), line2, font=f(46, F_SERIF_B), fill=INK)
    d.multiline_text((40, 290), line3, font=f(34, F_SERIF), fill=(60, 55, 50), spacing=14)
    for k in range(6):
        d.rectangle((40, 470 + k * 34, 40 + (760 if k % 3 else 520), 486 + k * 34), fill=(210, 205, 195))
    d.text((W - 30, H - 24), "summary card · sources below", font=f(22, F_REG), fill=(120, 115, 108), anchor="rs")
    return im


def art_proof_a():
    return citation("OFFICE FOR NATIONAL STATISTICS · UK", "Shrinkflation:",
                    "how many of our products\nare getting smaller?", DUO_A)


def art_proof_a_count():
    im, d = panel()
    d.text((W // 2, 90), "PRODUCTS TRACKED BY THE ONS", font=f(34), fill=PAPER, anchor="mm")
    for i in range(10):                                                       # icon array: many shrunk, few grew
        for j in range(5):
            x, y = 120 + i * 68, 170 + j * 88
            shrunk = (i + j * 10) < 40
            s = 22 if shrunk else 32
            d.rectangle((x - s, y - s, x + s, y + s), fill=(DUO_B if shrunk else PAPER), outline=INK, width=3)
    d.text((W // 2, 640), "THOUSANDS GOT SMALLER", font=f(52), fill=DUO_B, anchor="mm")
    return im


def art_proof_b():
    return citation("U.S. BUREAU OF LABOR STATISTICS", "Consumer Price Index:",
                    "how product downsizing\nshows up in prices", (120, 30, 30))


def art_chart():
    im, d = panel((24, 40, 70))
    d.line((90, 620, 820, 620), fill=PAPER, width=4)
    d.line((90, 620, 90, 90), fill=PAPER, width=4)
    pts = [(90 + i * 73, 560 - int(380 * (0 if i < 2 else min(1, ((i - 2) / 6) ** 1.3)) + 10 * math.sin(i))) for i in range(11)]
    d.line(pts, fill=DUO_B, width=12, joint="curve")
    d.text((110, 650), "2020", font=f(30, F_REG), fill=PAPER)
    d.text((780, 650), "NOW", font=f(30, F_REG), fill=PAPER, anchor="ra")
    d.text((120, 110), "FOOD PRICES", font=f(46), fill=PAPER)
    d.text((W - 24, H - 14), "illustration · real data: BLS CPI", font=f(20, F_REG), fill=(180, 185, 200), anchor="rs")
    return im


def art_scale():
    im, d = panel()
    cx = W // 2
    d.polygon([(cx - 60, 650), (cx + 60, 650), (cx, 560)], fill=PAPER, outline=INK)
    d.line((cx, 560, cx, 250), fill=PAPER, width=14)
    a = math.radians(14)                                                      # tilted beam: price side heavier
    lx, ly = cx - 300 * math.cos(a), 250 + 300 * math.sin(a)
    rx, ry = cx + 300 * math.cos(a), 250 - 300 * math.sin(a)
    d.line((lx, ly, rx, ry), fill=PAPER, width=14)
    d.rectangle((lx - 140, ly + 20, lx + 140, ly + 230), fill=RED, outline=INK, width=5)
    d.text((lx, ly + 125), "PRICE\nHIKES", font=f(50), fill="white", anchor="mm", align="center")
    d.rectangle((rx - 80, ry + 20, rx + 80, ry + 110), fill=DUO_B, outline=INK, width=5)
    d.text((rx, ry + 65), "SMALLER\nPACKS", font=f(24), fill=INK, anchor="mm", align="center")
    return im


def art_verdict():
    im, d = panel((50, 50, 56))
    a = art_proof_a().resize((400, 330))
    b = art_proof_b().resize((400, 330))
    im.paste(a.rotate(-4, expand=True, fillcolor=(50, 50, 56)), (20, 150))
    im.paste(b.rotate(3, expand=True, fillcolor=(50, 50, 56)), (450, 210))
    d.text((W // 2, 80), "A  +  B", font=f(70), fill=DUO_B, anchor="mm")
    return im


def art_unit_price():
    im, d = panel((24, 40, 70))
    d.rectangle((110, 170, 770, 560), fill=PAPER, outline=INK, width=6)
    d.rectangle((110, 170, 770, 250), fill=DUO_B)
    d.text((140, 210), "CRISPS  180 g", font=f(40), fill=INK, anchor="lm")
    d.text((140, 360), "2.40", font=f(140), fill=INK, anchor="lm")
    d.text((140, 500), "1.33 per 100 g", font=f(56), fill=RED, anchor="lm")
    d.text((W // 2, H - 18), "illustrative shelf tag", font=f(22, F_REG), fill=(180, 185, 200), anchor="ms")
    return im


ARTS = [art_same_price, art_less_inside, art_complaints, art_definition, art_weights, art_small_print, art_proof_a,
        art_proof_a_count, art_proof_b, art_chart, art_scale, art_verdict, art_unit_price]


def cards():
    return [frame(fn(), seed=i) for i, fn in enumerate(ARTS)]

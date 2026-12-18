"""Shrinkflation Reel: locked 2D-collage skeleton + placeholder animatic (30 s, 1080x1920, 30 fps).

python3 animatic.py OUT_DIR   ->  OUT_DIR/animatic.mp4, OUT_DIR/template/*.png (locked layers + stamp presets)
Grey "SWAP" cards mark every V2 slot; replace them with the real photos/screenshots in Resolve.
"""
import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS = 1080, 1920, 30
FONT = "/usr/share/fonts/opentype/inter/Inter-ExtraBold.otf"
FONT_REG = "/usr/share/fonts/opentype/inter/Inter-Bold.otf"
RED, INK, PAPER = (226, 35, 35), (20, 18, 16), (236, 226, 205)
BOX = (170, 560, 910, 1160)          # the LOCKED red-box position (x0, y0, x1, y1): align proofs to it

# start, end, spoken, V2 placeholder label, V3 stamp, effect, red box on?
BEATS = [
    (0.0, 1.5, "Same price.", "YOUR PHOTO: snack pack (front)", "SAME PRICE", "hit", False),
    (1.5, 3.0, "Same packet. Less inside.", "YOUR PHOTO: pack opened, air gap", "LESS INSIDE", "whoosh", True),
    (3.0, 4.5, "Real, or just internet anger?", "SCREENSHOT: public complaint posts (names blurred)", "REAL?", "slide", False),
    (4.5, 6.5, "It's called shrinkflation:", "SCREENSHOT: dictionary entry 'shrinkflation'", "SHRINKFLATION", "zoom", False),
    (6.5, 8.5, "cut the weight, keep the price,", "YOUR PHOTOS: old pack | new pack", "200 g -> 180 g [VERIFY]", "slide", False),
    (8.5, 10.0, "hide the new number in small print.", "YOUR PHOTO: net-weight label (macro)", "SMALL PRINT", "zoombox", True),
    (10.0, 12.0, "Proof A: Britain's statistics office", "SCREENSHOT: ONS article header + date", "PROOF A - ONS (UK)", "slide", False),
    (12.0, 15.0, "counted thousands of products that shrank in under two years.", "SCREENSHOT: ONS table with the count",
     "2,529 SHRANK [VERIFY]", "hit", True),
    (15.0, 17.0, "Proof B: US price data", "SCREENSHOT: BLS page header + date", "PROOF B - BLS (US)", "slide", False),
    (17.0, 20.0, "shows most of your bigger grocery bill is plain price hikes,", "CHART: BLS 'food at home' CPI 2020-now",
     "FOOD +__% [VERIFY]", "zoom", False),
    (20.0, 22.0, "not smaller packs.", "SCREENSHOT: BLS sentence on downsizing share", "SMALL SHARE [VERIFY]", "hit", True),
    (22.0, 26.0, "Verdict: shrinkflation is real, but it's the sneaky extra, not the main cause.",
     "COLLAGE: Proof A | Proof B", "VERDICT: REAL - NOT THE MAIN CAUSE", "hit", False),
    (26.0, 30.0, "Check the unit price.", "YOUR PHOTO: shelf tag with price / 100 g", "CHECK PRICE / 100 g", "zoombox", True),
]


def font(size, path=FONT):
    return ImageFont.truetype(path, size)


def paper_bg(seed=3):
    rng = np.random.default_rng(seed)
    base = np.ones((H, W, 3), np.float32) * np.array(PAPER, np.float32)
    fibres = rng.normal(0, 1, (H // 4, W // 4)).astype(np.float32)
    fibres = np.array(Image.fromarray(((fibres * 30) + 128).clip(0, 255).astype(np.uint8)).resize((W, H), Image.BICUBIC),
                      np.float32) - 128
    grain = rng.normal(0, 7, (H, W)).astype(np.float32)
    img = base + (fibres * 0.35 + grain)[..., None]
    yy, xx = np.mgrid[0:H, 0:W]
    v = 1 - 0.28 * (((xx - W / 2) / (W / 2)) ** 2 + ((yy - H / 2) / (H / 2)) ** 2)
    return Image.fromarray((img * v[..., None]).clip(0, 255).astype(np.uint8))


def halftone_overlay():
    """V4 look: fine halftone dots + vignette (RGBA, multiplied by its alpha)."""
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov)
    for y in range(0, H, 14):
        for x in range((y // 14) % 2 * 7, W, 14):
            r = 1.4 + 1.6 * (abs(y - H / 2) / (H / 2))
            d.ellipse((x - r, y - r, x + r, y + r), fill=(0, 0, 0, 34))
    return ov


def card(label, w=880, h=720, seed=0):
    """A grey SWAP placeholder cut-out: white paper border, slight tear, drop shadow."""
    rng = random.Random(seed)
    pad = 40
    im = Image.new("RGBA", (w + pad * 2, h + pad * 2), (0, 0, 0, 0))
    shadow = Image.new("L", im.size, 0)
    ImageDraw.Draw(shadow).rectangle((pad + 14, pad + 18, pad + w + 14, pad + h + 18), fill=120)
    im.putalpha(shadow.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(im)
    edge = [(pad + x, pad + rng.randint(0, 9)) for x in range(0, w + 1, 40)] + \
           [(pad + w - rng.randint(0, 9), pad + y) for y in range(0, h + 1, 40)] + \
           [(pad + x, pad + h - rng.randint(0, 9)) for x in range(w, -1, -40)] + \
           [(pad + rng.randint(0, 9), pad + y) for y in range(h, -1, -40)]
    d.polygon(edge, fill=(250, 248, 242, 255))
    d.rectangle((pad + 22, pad + 22, pad + w - 22, pad + h - 22), fill=(120, 124, 128, 255))
    for k in range(-h, w, 46):                              # diagonal hatching = "swap me"
        d.line((pad + 22 + k, pad + 22, pad + 22 + k + h, pad + h - 22), fill=(132, 136, 140, 255), width=10)
    d.text((pad + w / 2, pad + 90), "V2 SWAP", font=font(54), fill=(255, 255, 255, 230), anchor="mm")
    words, lines, cur = label.split(), [], ""
    for wd in words:
        if len(cur + " " + wd) > 24:
            lines.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    lines.append(cur)
    for i, ln in enumerate(lines):
        d.text((pad + w / 2, pad + h / 2 - 40 * (len(lines) - 1) + i * 80), ln, font=font(48, FONT_REG),
               fill=(255, 255, 255, 255), anchor="mm")
    return im


def stamp(text, red=True):
    size = 76
    while font(size).getlength(text) > 900 and size > 30:
        size -= 4
    f = font(size)
    tw = int(f.getlength(text)) + 70
    im = Image.new("RGBA", (tw + 20, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = RED if red else INK
    d.rectangle((10, 10, tw + 10, 130), fill=(*col, 255))
    d.rectangle((22, 22, tw - 2, 118), outline=(255, 255, 255, 255), width=4)
    d.text((tw / 2 + 10, 70), text, font=f, fill=(255, 255, 255, 255), anchor="mm")
    return im


def caption(words):
    size = 84
    while font(size).getlength(words) > 960 and size > 44:
        size -= 4
    f = font(size)
    tw = int(f.getlength(words)) + 60
    im = Image.new("RGBA", (max(tw, 10), 130), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.text((tw / 2, 65), words, font=f, fill=(255, 255, 255, 255), anchor="mm", stroke_width=7,
           stroke_fill=(0, 0, 0, 255))
    return im


def red_box(progress):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x0, y0, x1, y1 = BOX
    per = 2 * (x1 - x0) + 2 * (y1 - y0)
    n = per * min(1.0, progress)                             # the box "draws on"
    pts = [(x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)]
    for (a, b), (c, e) in zip(pts, pts[1:]):
        seg = abs(c - a) + abs(e - b)
        if n <= 0:
            break
        t = min(1.0, n / seg)
        d.line((a, b, a + (c - a) * t, b + (e - b) * t), fill=(*RED, 255), width=12)
        n -= seg
    return im


def ease(t):
    return 1 - (1 - min(max(t, 0), 1)) ** 3


def main(out):
    out.mkdir(parents=True, exist_ok=True)
    tpl = out / "template"
    tpl.mkdir(exist_ok=True)
    bg = paper_bg()
    ov = halftone_overlay()
    bg.save(tpl / "V1_paper_background.png")
    ov.save(tpl / "V4_halftone_overlay.png")
    red_box(1).save(tpl / "V4_red_box_locked.png")
    stamp("STAMP RED").save(tpl / "V3_stamp_red.png")
    stamp("TAG BLACK", red=False).save(tpl / "V3_tag_black.png")

    beats = []
    for i, (s, e, spoken, label, st, fx, box) in enumerate(BEATS):
        words = spoken.split()
        n = max(1, math.ceil(len(words) / 3))
        chunks = [" ".join(words[k * 3:(k + 1) * 3]) for k in range(n)]
        beats.append(dict(s=s, e=e, card=card(label, seed=i), stamp=stamp(st, red=i % 3 != 2), fx=fx, box=box,
                          caps=[caption(c) for c in chunks], ang=(-3, 2.5, -1.5, 3)[i % 4]))

    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
                           "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-crf", "20", "-pix_fmt", "yuv420p",
                           str(out / "animatic.mp4")], stdin=subprocess.PIPE)
    for f in range(int(30 * FPS)):
        t = f / FPS
        b = next(x for x in beats if x["s"] <= t < x["e"] or x is beats[-1])
        lt = t - b["s"]
        dur = b["e"] - b["s"]
        frame = bg.copy()
        # V2 card: effect-specific entrance
        c = b["card"]
        sc = 1.0
        dx = 0
        if b["fx"] == "hit":
            sc = 1.12 - 0.12 * ease(lt / 0.18)
        elif b["fx"] in ("slide", "whoosh"):
            dx = int((1 - ease(lt / 0.3)) * (W if b["fx"] == "slide" else -W))
        elif b["fx"] in ("zoom", "zoombox"):
            sc = 1.0 + (0.18 if b["fx"] == "zoom" else 0.35) * ease(lt / dur)
        sc *= 1 + 0.02 * lt / dur                            # locked slow drift on every card
        cw, ch = int(c.width * sc), int(c.height * sc)
        cc = c.resize((cw, ch), Image.BILINEAR).rotate(b["ang"], resample=Image.BILINEAR, expand=True)
        frame.paste(cc, ((W - cc.width) // 2 + dx, 860 - cc.height // 2), cc)
        # V3 stamp: slams in 0.15 s after the cut
        st = b["stamp"]
        if lt > 0.15:
            k = 1.35 - 0.35 * ease((lt - 0.15) / 0.12)
            s2 = st.resize((int(st.width * k), int(st.height * k)), Image.BILINEAR).rotate(-4, expand=True,
                                                                                        resample=Image.BILINEAR)
            frame.paste(s2, ((W - s2.width) // 2, 330 - s2.height // 2), s2)
        # V4 locked layers
        if b["box"] and lt > 0.25:
            rb = red_box((lt - 0.25) / 0.35)
            frame.paste(rb, (0, 0), rb)
        frame.paste(ov, (0, 0), ov)
        # captions (subtitle track): 1-3 words per card at ~70 % height, above Instagram's bottom UI
        caps = b["caps"]
        cap = caps[min(len(caps) - 1, int(lt / dur * len(caps)))]
        frame.paste(cap, ((W - cap.width) // 2, 1360 - 65), cap)
        # source tag slot (V3), bottom-left inside the safe area
        ImageDraw.Draw(frame).text((70, 1460), "SOURCE: [V3 swap]", font=font(30, FONT_REG), fill=(60, 55, 50))
        ff.stdin.write(np.asarray(frame.convert("RGB")).tobytes())
    ff.stdin.close()
    ff.wait()
    print("animatic ->", out / "animatic.mp4")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

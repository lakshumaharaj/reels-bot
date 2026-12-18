"""Collage art for the NOTA Reel (no party names, symbols or politicians; generic EVM and ballot drawings)."""
from PIL import Image, ImageDraw

from art import DUO_A, DUO_B, F_REG, H, INK, PAPER, RED, W, citation, f, frame, panel

SAFFRON = (236, 140, 40)


def evm(d, x0, y0, w, h, highlight_nota=True, rows=6):
    d.rounded_rectangle((x0, y0, x0 + w, y0 + h), 20, fill=(236, 236, 232), outline=INK, width=6)
    d.text((x0 + w // 2, y0 + 36), "BALLOT UNIT", font=f(28, F_REG), fill=(90, 90, 90), anchor="mm")
    rh = (h - 90) // rows
    for r in range(rows):
        y = y0 + 70 + r * rh
        last = r == rows - 1
        d.rectangle((x0 + 30, y + 8, x0 + w - 150, y + rh - 8), fill=(255, 255, 255), outline=(170, 170, 170), width=2)
        d.text((x0 + 50, y + rh // 2), "NOTA" if last else f"Candidate {r + 1}", font=f(30 if last else 26),
               fill=(RED if last else (110, 110, 110)), anchor="lm")
        d.ellipse((x0 + w - 130, y + rh // 2 - 10, x0 + w - 110, y + rh // 2 + 10), fill=(200, 40, 40))   # lamp
        bx = x0 + w - 90
        d.rounded_rectangle((bx, y + 12, bx + 60, y + rh - 12), 12, fill=(30, 70, 160), outline=INK, width=3)
        if last and highlight_nota:
            d.rectangle((x0 + 20, y, x0 + w - 20, y + rh), outline=DUO_B, width=8)


def art_hook():
    im, d = panel()
    evm(d, 60, 60, 520, 600)
    d.rounded_rectangle((610, 150, 840, 330), 20, fill=DUO_B, outline=INK, width=5)
    d.text((725, 210), "2 LAKH+", font=f(46), fill=INK, anchor="mm")
    d.text((725, 270), "NOTA votes", font=f(30, F_REG), fill=INK, anchor="mm")
    d.ellipse((690, 420, 760, 490), fill=RED, outline=INK, width=4)                   # map pin
    d.polygon([(700, 475), (750, 475), (725, 540)], fill=RED)
    d.text((725, 580), "INDORE, MP", font=f(34), fill=PAPER, anchor="mm")
    d.text((725, 620), "2024", font=f(30, F_REG), fill=PAPER, anchor="mm")
    return im


def art_question():
    im, d = panel((24, 40, 70))
    evm(d, 200, 70, 480, 560, highlight_nota=False)
    d.text((W // 2, H // 2), "?", font=f(420), fill=(*DUO_B, ), anchor="mm", stroke_width=10, stroke_fill=INK)
    return im


def art_symbol():
    im, d = panel(DUO_B)
    d.rectangle((250, 90, 630, 560), fill=PAPER, outline=INK, width=6)                # ballot paper
    for k in range(6):
        d.line((290, 150 + k * 60, 590, 150 + k * 60), fill=(190, 185, 175), width=6)
    d.line((270, 110, 610, 540), fill=INK, width=34)                                 # the cross
    d.line((610, 110, 270, 540), fill=INK, width=34)
    d.text((W // 2, 640), "NONE OF THE ABOVE", font=f(54), fill=INK, anchor="mm")
    return im


def art_sc():
    return citation("SUPREME COURT OF INDIA", "PUCL v. Union of India",
                    "Judgment, 27 September 2013:\nvoters get the right to reject\nall candidates (NOTA)", (90, 60, 30))


def art_secret():
    im, d = panel((24, 40, 70))
    d.rectangle((140, 120, 740, 640), fill=(70, 80, 100), outline=PAPER, width=6)     # voting compartment
    d.rectangle((140, 120, 740, 190), fill=SAFFRON)
    d.text((440, 155), "VOTING COMPARTMENT", font=f(34), fill=INK, anchor="mm")
    d.ellipse((380, 260, 500, 380), fill=(20, 24, 34))                               # voter silhouette
    d.rounded_rectangle((330, 380, 550, 640), 60, fill=(20, 24, 34))
    d.rounded_rectangle((600, 400, 720, 520), 14, fill=DUO_B, outline=INK, width=4)   # padlock
    d.arc((620, 340, 700, 430), 180, 360, fill=DUO_B, width=16)
    d.text((660, 470), "SECRET", font=f(20), fill=INK, anchor="mm")
    return im


def art_eci_results():
    return citation("ELECTION COMMISSION OF INDIA", "General Election 2024",
                    "Constituency result: Indore (MP)\nNOTA finished second", (30, 70, 140))


def art_bars():
    im, d = panel()
    d.text((60, 70), "INDORE 2024 · VOTES", font=f(40), fill=PAPER)
    rows = [("WINNER", 1.0, DUO_B), ("NOTA", 0.18, RED), ("ALL OTHERS", 0.05, (150, 155, 170))]
    for i, (lab, v, col) in enumerate(rows):
        y = 190 + i * 150
        d.text((60, y + 45), lab, font=f(34), fill=PAPER, anchor="lm")
        d.rectangle((330, y, 330 + int(480 * v) + 8, y + 90), fill=col, outline=INK, width=4)
    d.text((W - 24, H - 18), "bar lengths approximate · source: ECI results", font=f(20, F_REG),
           fill=(190, 195, 210), anchor="rs")
    return im


def art_eci_rules():
    return citation("ELECTION COMMISSION OF INDIA", "How NOTA votes count",
                    "NOTA votes are counted and shown,\nbut the candidate with the most\nvotes is declared elected", (30, 70, 140))


def art_most_votes():
    im, d = panel()
    for i, (lab, v) in enumerate([("A", 0.9), ("B", 0.6), ("NOTA", 0.4)]):
        x = 140 + i * 220
        top = 620 - int(420 * v)
        d.rectangle((x, top, x + 150, 620), fill=(DUO_B if i == 0 else (RED if lab == "NOTA" else PAPER)),
                    outline=INK, width=5)
        d.text((x + 75, 660), lab, font=f(40), fill=PAPER, anchor="mm")
    d.polygon([(155, 150), (185, 90), (215, 140), (245, 70), (275, 140), (305, 90), (335, 150)], fill=DUO_B,
              outline=INK)                                                         # crown on the top candidate
    d.text((W // 2, 40), "MOST VOTES = ELECTED", font=f(40), fill=PAPER, anchor="mt")
    return im


def art_nota_tops():
    im, d = panel((24, 40, 70))
    for i, (lab, v) in enumerate([("NOTA", 0.95), ("A", 0.7), ("B", 0.5)]):
        x = 140 + i * 220
        top = 620 - int(420 * v)
        d.rectangle((x, top, x + 150, 620), fill=(RED if lab == "NOTA" else PAPER), outline=INK, width=5)
        d.text((x + 75, 660), lab, font=f(40), fill=PAPER, anchor="mm")
    cx = 360 + 75
    d.polygon([(cx - 90, 160), (cx - 60, 100), (cx - 30, 150), (cx, 80), (cx + 30, 150), (cx + 60, 100),
               (cx + 90, 160)], fill=DUO_B, outline=INK)                            # crown still goes to A
    d.text((W // 2, 40), "HYPOTHETICAL", font=f(34), fill=(190, 195, 210), anchor="mt")
    return im


def art_verdict():
    im, d = panel((50, 50, 56))
    d.polygon([(110, 300), (260, 220), (260, 480), (110, 400)], fill=DUO_B, outline=INK, width=5)   # megaphone
    d.rectangle((60, 300, 110, 400), fill=DUO_B, outline=INK, width=5)
    for k in range(3):
        d.arc((240 + k * 40, 230 - k * 20, 360 + k * 40, 470 + k * 20), -40, 40, fill=PAPER, width=8)
    d.text((220, 560), "PROTEST", font=f(52), fill=DUO_B, anchor="mm")
    d.rectangle((560, 260, 760, 330), fill=(160, 110, 60), outline=INK, width=5)                   # gavel
    d.rectangle((640, 330, 680, 520), fill=(160, 110, 60), outline=INK, width=5)
    d.text((660, 560), "VETO", font=f(52), fill=PAPER, anchor="mm")
    d.line((540, 220, 790, 600), fill=RED, width=20)
    d.line((790, 220, 540, 600), fill=RED, width=20)
    return im


def art_better():
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.text((60, 50), "WHAT VOTERS CAN DEMAND", font=f(42), fill=INK)
    items = ["Clean records", "Local work done", "Clear plans", "Answerable to voters"]
    for i, t in enumerate(items):
        y = 170 + i * 120
        d.rectangle((70, y, 140, y + 70), outline=INK, width=6)
        d.line((84, y + 36, 104, y + 58), fill=(30, 140, 60), width=10)
        d.line((104, y + 58, 134, y + 8), fill=(30, 140, 60), width=10)
        d.text((180, y + 35), t, font=f(48, F_REG), fill=INK, anchor="lm")
    return im


ARTS = [art_hook, art_question, art_symbol, art_sc, art_secret, art_eci_results, art_bars, art_eci_rules,
        art_most_votes, art_nota_tops, art_verdict, art_better]


def cards():
    return [frame(fn(), seed=i + 20) for i, fn in enumerate(ARTS)]

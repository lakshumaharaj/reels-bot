"""News Reel #2 (English, Indian-accent voice): Supreme Court upholds the Election Commission's SIR (27 May 2026).
Facts come from news reports found via web search (names shown small at the bottom). Light sound effects."""
import sys
from pathlib import Path

from PIL import Image, ImageDraw

import make_nota
import make_nota_v2 as N

W, F, FB, FSI, FM = N.W, N.F, N.FB, N.FSI, N.FM
WHITE, YEL, RED, INK, GREEN = N.WHITE, N.YEL, N.RED, N.INK, (60, 170, 90)
BROWN = (90, 60, 30)

# (spoken text, caption text, ...)  -- N only reads [0] and [1]
LINES = [
    ("Your vote only counts if your name is on the voter list.", "Your vote only counts if your name is on the voter list."),
    ("So in twenty twenty five, the Election Commission began a deep check of voter lists, called S I R.",
     "So in 2025, the Election Commission began a deep check of voter lists, called SIR."),
    ("Petitions against it reached the Supreme Court.", "Petitions against it reached the Supreme Court."),
    ("On twenty seventh May, twenty twenty six, the court gave its verdict.", "On 27 May 2026, the court gave its verdict."),
    ("Proof A: the court upheld S I R. It said the Commission can do this under Article three twenty four.",
     "Proof A: the court upheld SIR. It said the Commission can do this under Article 324."),
    ("It said this supports free and fair elections.", "It said this supports free and fair elections."),
    ("Critics say it can wrongly exclude real voters.", "Critics say it can wrongly exclude real voters."),
    ("Proof B: but the court also set a limit.", "Proof B: but the court also set a limit."),
    ("The Commission can check citizenship, only to prepare voter lists. It is not a final ruling.",
     "The Commission can check citizenship, only to prepare voter lists. It is not a final ruling."),
    ("Doubtful cases go to the Union government. If citizenship is confirmed, the name must be restored at once.",
     "Doubtful cases go to the Union government. If citizenship is confirmed, the name must be restored at once."),
    ("Verdict: the power is real, but it is not unlimited. Check your name on the voter list today.",
     "Verdict: the power is real, but it is not unlimited. Check your name on the voter list today."),
]
FOOT = {0: "Sources: Outlook India · The Quint", 1: "Sources: Outlook India · The Quint", 2: "Sources: News on AIR · SC Observer",
        3: "Sources: News on AIR · SC Observer", 4: "Sources: Outlook India · Bar & Bench", 5: "Sources: Scroll · The Quint",
        6: "Source: Deccan Herald (editorial)", 7: "Sources: The News Minute · Bar & Bench",
        8: "Sources: The News Minute · Bar & Bench", 9: "Sources: Outlook India · Business Today",
        10: "Sources: Outlook India · Scroll · The Quint · Deccan Herald"}

LISTS = {}


def list_img(hl, mark):
    k = (hl, mark)
    if k in LISTS:
        return LISTS[k]
    im = Image.new("RGBA", (680, 820), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, 679, 819), fill=(250, 248, 242))
    d.rectangle((0, 0, 679, 90), fill=(30, 70, 140))
    d.text((40, 45), "VOTER LIST", font=F(FB, 44), fill=WHITE, anchor="lm")
    for i in range(7):
        y = 130 + i * 92
        if i == hl:
            d.rectangle((14, y - 28, 665, y + 50), fill=(*YEL, 255))
        d.ellipse((40, y - 10, 80, y + 30), fill=(170, 175, 185))
        d.rounded_rectangle((105, y, 105 + 300 + (i * 37) % 150, y + 20), 8, fill=(200, 196, 188))
        if i == hl and mark == "tick":
            d.line((545, y + 10, 575, y + 40), fill=GREEN, width=16)
            d.line((575, y + 40, 635, y - 22), fill=GREEN, width=16)
        if i == hl and mark == "cross":
            d.line((550, y - 22, 625, y + 44), fill=RED, width=16)
            d.line((625, y - 22, 550, y + 44), fill=RED, width=16)
            d.line((100, y + 10, 520, y + 10), fill=RED, width=8)
    LISTS[k] = im
    return im


def h_list(hl, mark, label, lcol=INK):
    def fn(fr, d, t, T):
        box = N.paste_c(fr, list_img(hl, mark if t > 0.35 else None), W / 2, 880, 1.0 + 0.05 * t)
        N.select_box(d, (box[0] - 14, box[1] - 14, box[2] + 14, box[3] + 14), lcol)
        d.text((W / 2, 340), label, font=F(FB, 62), fill=lcol, anchor="mm")
    return fn


def h_big(lines):
    def fn(fr, d, t, T):
        for i, (txt, col) in enumerate(lines):
            a = int(255 * N.ease((t - i * 0.15) / 0.25))
            N.glow_text(fr, txt, (W / 2, 700 + i * 170), F(FB, 110 if len(txt) < 12 else 84), col, a)
    return fn


def h_date(fr, d, t, T):
    d.text((W / 2, 760), "27 MAY", font=F(FSI, 250), fill=INK, anchor="mm")
    d.text((W / 2, 1000), "2026", font=F(FSI, 250), fill=RED, anchor="mm")
    d.text((W / 2, 1200), "SUPREME COURT VERDICT", font=F(FB, 54), fill=BROWN, anchor="mm")
    d.line((W / 2 - 330, 1260, W / 2 - 330 + 660 * N.ease(t / 0.5), 1260), fill=RED, width=8)


def h_flowv(items):
    def fn(fr, d, t, T):
        ys = [560 + i * 270 for i in range(len(items))]
        for i, (txt, col, tc) in enumerate(items):
            p = N.ease((t - i * 0.22) / 0.28)
            if i:
                N.arrow(d, (W / 2, ys[i - 1] + 62), (W / 2, ys[i] - 70), p)
            if i == 0 or p > 0.95:
                N.node(d, W / 2, ys[i], txt, col, tc, w=860)
    return fn


MAP2, MAP2_HL, PIN = N.india_map(hl="Bihar", pin=(85.3, 25.6))


def h_bihar(fr, d, t, T):
    box = N.paste_c(fr, MAP2, W / 2, 880)
    mp = MAP2_HL.copy()
    mp.putalpha(mp.getchannel("A").point(lambda a: int(a * N.ease((t - 0.1) / 0.4))))
    fr.paste(mp, (box[0], box[1]), mp)
    d.text((W / 2, 280), "BIHAR · 2025", font=F(FB, 64), fill=N.SAF, anchor="mm")
    if t > 0.45:
        x, y = box[0] + PIN[0], box[1] + PIN[1]
        d.ellipse((x - 18, y - 56, x + 18, y - 20), fill=RED, outline=INK, width=4)
        d.polygon([(x - 13, y - 30), (x + 13, y - 30), (x, y)], fill=RED)


def h_verdict(fr, d, t, T):
    for i, (ln, col) in enumerate([("POWER: REAL.", WHITE), ("UNLIMITED:", YEL), ("NO.", YEL)]):
        y = 620 + i * 190
        d.text((100, y), ln, font=F(FM, 120), fill=col)
        rv = N.ease((t - 0.08 - i * 0.14) / 0.18)
        wd = F(FM, 120).getlength(ln) + 30
        if rv < 1:
            d.rectangle((100 + wd * rv, y + 8, 100 + wd, y + 140), fill=INK)


def h_end(fr, d, t, T):
    for i, ln in enumerate(["Is your name", "on the list?", "Check it today."]):
        if t >= i * 0.2:
            N.glow_text(fr, ln, (W / 2, 720 + i * 130), F(FB, 88), WHITE if i < 2 else YEL, 255)
    if t > 0.7:
        d.text((W / 2, 1230), "AI-generated voice · summary of news reports", font=F(N.FL, 28), fill=(160, 160, 160), anchor="mm")


DP = N.doc_img("SUPREME COURT OF INDIA", "Petitions against SIR", "Challenge to the Election\nCommission's June 2025 order\nfor Bihar", BROWN)
DV = N.doc_img("SUPREME COURT OF INDIA", "SIR upheld · 27 May 2026", "Commission can conduct SIR\nunder Article 324 and the\nRepresentation of the People Act", BROWN)
DL = N.doc_img("SUPREME COURT OF INDIA", "The limit", "Citizenship findings are only\nfor electoral rolls, not a\nfinal ruling on citizenship", BROWN)

N.SHOTS = {
    0: [("black", h_big([("IS YOUR NAME", WHITE), ("ON THE LIST?", YEL)])), ("grid", h_list(3, "tick", "VOTER LIST"))],
    1: [("grid", h_flowv([("ELECTION COMMISSION", WHITE, INK), ("SIR: DEEP CHECK", YEL, INK), ("VOTER LIST", WHITE, INK)])),
        ("map", h_bihar)],
    2: [("teal", N.h_doc(DP, 290, "light"))],
    3: [("grid", h_date)],
    4: [("map", N.h_doc(DV, 290, "light")), ("map", h_big([("ARTICLE", WHITE), ("324", YEL)]))],
    5: [("teal", h_big([("FREE &", WHITE), ("FAIR ELECTIONS", YEL)]))],
    6: [("red", h_list(4, "cross", "CRITICS: WRONG EXCLUSION", WHITE))],
    7: [("teal", N.h_doc(DL, 290, "light"))],
    8: [("grid", h_flowv([("ECI CHECKS CITIZENSHIP", WHITE, INK), ("ONLY FOR VOTER LISTS", YEL, INK),
                          ("NOT A FINAL RULING", RED, WHITE)]))],
    9: [("grid", h_flowv([("DOUBTFUL CASE", WHITE, INK), ("UNION GOVERNMENT DECIDES", YEL, INK),
                          ("CONFIRMED: NAME RESTORED", GREEN, WHITE)])), ("grid", h_list(3, "tick", "NAME RESTORED"))],
    10: [("red", h_verdict), ("black", h_end)],
}
N.NO_CAPTION = set()
N.FOOTER = FOOT
N.VOICE = dict(speed=1.0, voice="hm_omega", lang="en-us")
N.SFX_DB, N.MUS_DB = -40, -38
make_nota.LINES = LINES

if __name__ == "__main__":
    N.main(Path(sys.argv[1]))

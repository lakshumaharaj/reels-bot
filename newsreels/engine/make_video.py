"""Full Shrinkflation Reel: drawn collage art + Kokoro voice + synthesized music/SFX -> 1080x1920 MP4."""
import math
import subprocess
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw

import animatic as A
import art

TTS = Path(__file__).resolve().parents[1] / "tts"
SR = 24000
# spoken line, V3 stamp, effect, red box in ART coords (x0, y0, x1, y1) or None, stamp colour red?
BEATS = [
    ("Same price.", "SAME PRICE", "hit", None, True),
    ("Same packet. Less inside.", "LESS INSIDE", "whoosh", (215, 80, 665, 400), True),
    ("Real, or just internet anger?", "REAL?", "slide", None, False),
    ("It's called shrinkflation:", "SHRINKFLATION", "zoom", None, True),
    ("cut the weight, keep the price,", "200 g  >  180 g", "slide", (500, 330, 790, 640), True),
    ("and hide the new number in small print.", "SMALL PRINT", "zoombox", (250, 410, 630, 530), False),
    ("Proof A: Britain's official statistics office", "PROOF A · ONS (UK)", "slide", None, True),
    ("counted thousands of products that shrank in under two years.", "THOUSANDS SHRANK", "hit",
     (40, 600, 840, 690), True),
    ("Proof B: US price data", "PROOF B · BLS (US)", "slide", None, False),
    ("shows most of your bigger grocery bill is plain price hikes,", "PRICE HIKES", "zoom", None, True),
    ("not smaller packs.", "NOT SMALLER PACKS", "hit", (0, 330, 300, 570), True),
    ("Verdict: shrinkflation is real. But it's the sneaky extra, not the main cause.",
     "VERDICT: REAL, NOT THE MAIN CAUSE", "hit", None, True),
    ("Check the unit price.", "CHECK PRICE / 100 g", "zoombox", (130, 455, 760, 550), True),
]
SOURCES = ["", "", "", "", "", "", "SOURCE: ONS, Shrinkflation analysis (2023)", "SOURCE: ONS (2023)", "SOURCE: US BLS, CPI",
           "SOURCE: US BLS, CPI food at home", "SOURCE: US BLS, CPI downsizing", "SOURCES: ONS · US BLS", ""]


def voice(speed, cfg=None):
    from kokoro_onnx import Kokoro
    k = Kokoro(str(TTS / "kokoro-v1.0.onnx"), str(TTS / "voices-v1.0.bin"))
    clips = []
    cfg = cfg or {}
    for line in cfg.get("tts") or [b[0] for b in BEATS]:
        s, sr = k.create(line, voice=cfg.get("voice", "am_michael"), speed=speed, lang=cfg.get("lang", "en-us"))
        nz = np.where(np.abs(s) > 0.01)[0]
        clips.append(s[max(0, nz[0] - 400): nz[-1] + 1200] if len(nz) else s)
    return clips


def synth_music(n):
    t = np.arange(n) / SR
    pad = 0.18 * (np.sin(2 * np.pi * 55 * t) + 0.5 * np.sin(2 * np.pi * 82.4 * t) + 0.3 * np.sin(2 * np.pi * 110 * t))
    pad *= 0.6 + 0.4 * np.sin(2 * np.pi * 0.1 * t)
    pulse = np.zeros(n)
    for b in np.arange(0, n / SR, 0.5):                        # 120 bpm soft kick pulse
        i = int(b * SR)
        L = min(int(0.25 * SR), n - i)
        tt = np.arange(L) / SR
        pulse[i:i + L] += 0.5 * np.sin(2 * np.pi * (60 - 30 * tt) * tt) * np.exp(-tt * 18)
    tick = np.zeros(n)
    rng = np.random.default_rng(1)
    for b in np.arange(0.25, n / SR, 0.5):
        i = int(b * SR)
        L = min(int(0.04 * SR), n - i)
        tick[i:i + L] += 0.08 * rng.normal(0, 1, L) * np.exp(-np.arange(L) / SR * 90)
    return pad + pulse + tick


def sfx_hit():
    L = int(0.45 * SR)
    t = np.arange(L) / SR
    rng = np.random.default_rng(2)
    return (np.sin(2 * np.pi * (90 - 60 * t) * t) * np.exp(-t * 9) + 0.35 * rng.normal(0, 1, L) * np.exp(-t * 40))


def sfx_whoosh():
    L = int(0.4 * SR)
    rng = np.random.default_rng(3)
    nz = rng.normal(0, 1, L)
    sm = np.convolve(nz, np.ones(12) / 12, mode="same")
    env = np.sin(np.pi * np.arange(L) / L) ** 2
    return sm * env * 0.9


def db(x, target):
    rms = np.sqrt(np.mean(x ** 2)) + 1e-9
    return x * (10 ** (target / 20) / rms)


def main(out: Path, cfg=None):
    global BEATS, SOURCES
    cfg = cfg or {}
    BEATS = cfg.get("beats", BEATS)
    SOURCES = cfg.get("sources", SOURCES)
    name = cfg.get("name", "shrinkflation_reel_30s.mp4")
    out.mkdir(parents=True, exist_ok=True)
    LEN = cfg.get("length", 30)
    speed = cfg.get("speed", 1.0)
    for _ in range(4):
        clips = voice(speed, cfg)
        total = sum(len(c) for c in clips) / SR + 0.12 * len(clips) + 0.8
        print(f"[voice] speed {speed:.2f}: {total:.1f}s")
        if total <= LEN:
            break
        speed *= total / (LEN - 0.4)
    starts, t = [], 0.25
    for c in clips:
        starts.append(t)
        t += len(c) / SR + 0.12
    ends = starts[1:] + [float(LEN)]
    n = LEN * SR
    vo = np.zeros(n)
    for s, c in zip(starts, clips):
        i = int(s * SR)
        vo[i:i + len(c)] += c[: n - i]
    vo = db(vo, -18)
    mus = db(synth_music(n), -36)
    sfx = np.zeros(n)
    for k, (s, (_, _, fx, box, _)) in enumerate(zip(starts, BEATS)):
        snd = db(sfx_whoosh(), -26) if fx in ("slide", "whoosh") else db(sfx_hit(), -22)
        i = max(0, int((s - 0.05) * SR))
        sfx[i:i + len(snd)] += snd[: n - i]
        st = db(sfx_hit()[: int(0.15 * SR)], -30)                 # small stamp tap
        j = int((s + 0.15) * SR)
        sfx[j:j + len(st)] += st[: n - j]
    duck = np.ones(n)                                            # music ducks 5 dB under speech
    env = np.convolve((np.abs(vo) > 0.01).astype(float), np.ones(SR // 5) / (SR // 5), mode="same")
    duck -= 0.44 * np.clip(env * 3, 0, 1)
    mix = vo + mus * duck + sfx
    fade = np.ones(n)
    fade[-SR:] = np.linspace(1, 0, SR)
    mix *= fade
    sf.write(out / "mix_raw.wav", (mix / max(1e-9, np.abs(mix).max()) * 0.9).astype(np.float32), SR)
    sf.write(out / "A1_voiceover.wav", vo.astype(np.float32), SR)
    sf.write(out / "A2_music.wav", mus.astype(np.float32), SR)
    sf.write(out / "A3_sfx.wav", sfx.astype(np.float32), SR)

    # ----- video
    bg, ov = A.paper_bg(), A.halftone_overlay()
    cards = cfg["cards"]() if "cards" in cfg else art.cards()
    beats = []
    for i, ((line, st, fx, box, red), s, e) in enumerate(zip(BEATS, starts, ends)):
        words = (cfg.get("captions") or [b[0] for b in BEATS])[i].split()
        dur_v = len(clips[i]) / SR
        chunks = [" ".join(words[k:k + 3]) for k in range(0, len(words), 3)]
        beats.append(dict(s=s if i else 0.0, e=e, vs=s, vd=dur_v, card=cards[i], stamp=A.stamp(st, red=red), fx=fx,
                          box=box, caps=[A.caption(c) for c in chunks], ang=(-3, 2.5, -1.5, 3)[i % 4], src=SOURCES[i]))
    ff = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "1080x1920",
                           "-r", "30", "-i", "-", "-i", str(out / "mix_raw.wav"),
                           "-af", "loudnorm=I=-14:TP=-1:LRA=9", "-c:v", "libx264", "-preset", "slow", "-crf", "18",
                           "-pix_fmt", "yuv420p", "-profile:v", "high", "-c:a", "aac", "-b:a", "320k", "-ar", "48000",
                           "-ac", "2", "-movflags", "+faststart", "-shortest", str(out / name)],
                          stdin=subprocess.PIPE)
    srcfont = A.font(30, A.FONT_REG)
    for fr in range(LEN * 30):
        t = fr / 30
        b = next((x for x in beats if x["s"] <= t < x["e"]), beats[-1])
        lt, dur = t - b["s"], b["e"] - b["s"]
        frame = bg.copy()
        c = b["card"]
        sc, dx = 1.0, 0
        if b["fx"] == "hit":
            sc = 1.12 - 0.12 * A.ease(lt / 0.18)
        elif b["fx"] in ("slide", "whoosh"):
            dx = int((1 - A.ease(lt / 0.3)) * (1080 if b["fx"] == "slide" else -1080))
        elif b["fx"] in ("zoom", "zoombox"):
            sc = 1.0 + (0.12 if b["fx"] == "zoom" else 0.22) * A.ease(lt / dur)
        sc *= 1 + 0.02 * lt / max(dur, 0.1)
        cw, ch = int(c.width * sc), int(c.height * sc)
        cc = c.resize((cw, ch), Image.BILINEAR).rotate(b["ang"], resample=Image.BILINEAR, expand=True)
        frame.paste(cc, ((1080 - cc.width) // 2 + dx, 860 - cc.height // 2), cc)
        if b["box"] and lt > 0.35:
            x0, y0, x1, y1 = b["box"]
            def m(ax, ay):
                px, py = 62 + ax * 836 / 880, 62 + ay * 676 / 720
                return 540 + dx + (px - 480) * sc, 860 + (py - 400) * sc
            (X0, Y0), (X1, Y1) = m(x0, y0), m(x1, y1)
            A.BOX = (int(X0) - 10, int(Y0) - 10, int(X1) + 10, int(Y1) + 10)
            rb = A.red_box((lt - 0.35) / 0.35)
            frame.paste(rb, (0, 0), rb)
        st = b["stamp"]
        if lt > 0.15:
            k = 1.35 - 0.35 * A.ease((lt - 0.15) / 0.12)
            s2 = st.resize((int(st.width * k), int(st.height * k)), Image.BILINEAR).rotate(-4, expand=True,
                                                                                        resample=Image.BILINEAR)
            frame.paste(s2, ((1080 - s2.width) // 2, 330 - s2.height // 2), s2)
        frame.paste(ov, (0, 0), ov)
        vt = t - b["vs"]
        if 0 <= vt <= b["vd"] + 0.1:
            caps = b["caps"]
            cap = caps[min(len(caps) - 1, int(max(0, vt) / b["vd"] * len(caps)))]
            frame.paste(cap, ((1080 - cap.width) // 2, 1360 - 65), cap)
        d = ImageDraw.Draw(frame)
        if b["src"]:
            d.text((70, 1460), b["src"], font=srcfont, fill=(60, 55, 50))
        ff.stdin.write(np.asarray(frame.convert("RGB")).tobytes())
    ff.stdin.close()
    ff.wait()
    print("done", out / name)


if __name__ == "__main__":
    main(Path(sys.argv[1]))

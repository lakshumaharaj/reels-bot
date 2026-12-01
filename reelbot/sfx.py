"""Subtle sound design, synthesized from scratch (no downloads, no copyright):
ambience per scene (rain, wind, city, space, fire, lab hum), whooshes on scene changes,
an intro riser + hit, booms for impacts, clock ticks, soft popup hits, a quiet atmospheric
music pad, and an ending swell + chime. Everything is ducked under the voice when mixed."""
import json
import subprocess
from pathlib import Path

import numpy as np

SR = 44100
rng = np.random.default_rng(7)


def _band(x: np.ndarray, lo: float, hi: float) -> np.ndarray:
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X[(f < lo) | (f > hi)] = 0
    return np.fft.irfft(X, len(x)).astype(np.float32)


def _norm(x: np.ndarray, peak: float = 1.0) -> np.ndarray:
    m = np.max(np.abs(x)) or 1
    return (x / m * peak).astype(np.float32)


def _env(n: int, attack: float, release: float) -> np.ndarray:
    e = np.ones(n, dtype=np.float32)
    a, r = min(n, int(SR * attack)), min(n, int(SR * release))
    if a:
        e[:a] = np.linspace(0, 1, a)
    if r:
        e[-r:] *= np.linspace(1, 0, r)
    return e


def _t(d: float) -> np.ndarray:
    return np.arange(int(SR * d)) / SR


# ---------------------------------------------------------------- sounds
def rain(d):
    n = int(SR * d)
    x = _band(rng.standard_normal(n).astype(np.float32), 900, 9000) * 0.6
    drops = np.zeros(n, np.float32)
    for i in rng.integers(0, n - 200, int(d * 40)):
        drops[i:i + 120] += np.exp(-np.arange(120) / 18) * rng.uniform(0.2, 0.8)
    return _norm(x + _band(drops, 1500, 8000) * 0.8)


def wind(d):
    n = int(SR * d)
    x = _band(rng.standard_normal(n).astype(np.float32), 120, 900)
    am = 0.55 + 0.45 * np.sin(2 * np.pi * 0.17 * _t(d) + 1) * np.sin(2 * np.pi * 0.07 * _t(d))
    return _norm(x * am)


def city(d):
    n = int(SR * d)
    hum = _band(rng.standard_normal(n).astype(np.float32), 50, 350)
    swish = _band(rng.standard_normal(n).astype(np.float32), 400, 1600) * (0.3 + 0.3 * np.sin(2 * np.pi * 0.11 * _t(d)) ** 2)
    return _norm(hum + swish * 0.5)


def space(d):
    t = _t(d)
    x = sum(np.sin(2 * np.pi * f * t + 0.3 * np.sin(2 * np.pi * 0.1 * t * (k + 1))) / (k + 1)
            for k, f in enumerate([55, 82.4, 110, 164.8]))
    air = _band(rng.standard_normal(len(t)).astype(np.float32), 300, 1200) * 0.15
    return _norm(x * (0.7 + 0.3 * np.sin(2 * np.pi * 0.05 * t)) + air)


def lab_hum(d):
    t = _t(d)
    return _norm(np.sin(2 * np.pi * 60 * t) + 0.4 * np.sin(2 * np.pi * 120 * t) + 0.2 * np.sin(2 * np.pi * 180 * t)
                 + _band(rng.standard_normal(len(t)).astype(np.float32), 2000, 6000) * 0.05)


def crackle(d):
    n = int(SR * d)
    x = np.zeros(n, np.float32)
    for i in rng.integers(0, n - 400, int(d * 25)):
        L = int(rng.integers(40, 300))
        x[i:i + L] += rng.standard_normal(L) * np.exp(-np.arange(L) / (L / 4))
    base = _band(rng.standard_normal(n).astype(np.float32), 80, 500) * 0.25
    return _norm(_band(x, 600, 7000) + base)


def ticking(d, rate=1.0):
    n = int(SR * d)
    x = np.zeros(n, np.float32)
    k = 0
    for i in range(0, n, int(SR / rate)):
        f = 2400 if k % 2 == 0 else 1900
        L = min(n - i, int(SR * 0.03))
        x[i:i + L] += np.sin(2 * np.pi * f * np.arange(L) / SR) * np.exp(-np.arange(L) / (SR * 0.004))
        k += 1
    return _norm(x)


def whoosh(d=0.7):
    t = _t(d)
    n = len(t)
    x = rng.standard_normal(n).astype(np.float32)
    # sweep: blend a low band into a high band
    lo, hi = _band(x, 200, 1200), _band(x, 1200, 6000)
    k = np.linspace(0, 1, n)
    env = np.sin(np.pi * np.clip(k, 0, 1)) ** 2
    return _norm((lo * (1 - k) + hi * k) * env)


def riser(d=1.6):
    t = _t(d)
    f = 180 * (4 ** (t / d))
    tone = np.sin(2 * np.pi * np.cumsum(f) / SR) * 0.5
    nz = _band(rng.standard_normal(len(t)).astype(np.float32), 1000, 8000) * 0.5
    return _norm((tone + nz) * (t / d) ** 2)


def boom(d=2.2):
    t = _t(d)
    f = 55 * np.exp(-t * 0.6) + 32
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 2.2)
    crack = _band(rng.standard_normal(len(t)).astype(np.float32), 60, 600) * np.exp(-t * 6)
    return _norm(body + crack * 0.6)


def hit(d=0.6):
    t = _t(d)
    return _norm(np.sin(2 * np.pi * 90 * t) * np.exp(-t * 9) + _band(rng.standard_normal(len(t)).astype(np.float32), 2000, 8000) * np.exp(-t * 40) * 0.4)


def blip(d=0.18):
    t = _t(d)
    f = 900 - 300 * t / d
    return _norm(np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 25))


def chime(d=3.0):
    t = _t(d)
    return _norm(sum(np.sin(2 * np.pi * f * t) * np.exp(-t * k) / (i + 1)
                     for i, (f, k) in enumerate([(880, 1.4), (1318.5, 1.8), (1760, 2.4), (2637, 3.2)])))


def shimmer(d):
    t = _t(d)
    return _norm(sum(np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sin(2 * np.pi * r * t)) for f, r in [(1760, 0.3), (2217, 0.23), (2637, 0.37)]))


def pad(d, mood="mysterious"):
    """Quiet evolving chords (A minor -> F -> C -> G), soft and dark."""
    t = _t(d)
    progressions = {
        "mysterious": [[110, 130.8, 164.8], [87.3, 110, 130.8], [65.4, 82.4, 98.0], [98.0, 123.5, 146.8]],
        "epic": [[73.4, 110, 146.8], [87.3, 130.8, 174.6], [65.4, 98.0, 130.8], [98.0, 146.8, 196.0]],
        "warm": [[65.4, 82.4, 98.0], [87.3, 110, 130.8], [98.0, 123.5, 146.8], [110, 138.6, 164.8]],
        "tense": [[110, 130.8, 155.6], [103.8, 123.5, 146.8], [110, 130.8, 164.8], [98.0, 116.5, 146.8]],
    }
    chords = progressions.get(mood, progressions["mysterious"])
    seg = 8.0
    out = np.zeros(len(t), np.float32)
    for c in range(int(d / seg) + 2):
        st = c * seg - 2
        mask = (t >= st) & (t < st + seg + 4)
        if not mask.any():
            continue
        tt = t[mask] - st
        env = np.clip(tt / 2, 0, 1) * np.clip((seg + 4 - tt) / 2, 0, 1)
        notes = chords[c % len(chords)]
        sig = sum(np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.003 * tt) + 0.25 * np.sin(2 * np.pi * f * 2 * tt)
                  for f in notes)
        out[mask] += (sig * env).astype(np.float32)
    return _norm(out)


# ---------------------------------------------------------------- background music (made here: no copyright issues)
MUSIC_STYLES = ["quirky", "upbeat", "lofi", "suspense", "epic", "playful"]
_NOTE = lambda n: 440.0 * 2 ** ((n - 69) / 12)  # noqa: E731  MIDI note -> Hz


def _tone(f, d, kind="pluck"):
    t = _t(d)
    if kind == "pluck":     # pizzicato / plucked synth
        return (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 9)
    if kind == "marimba":
        return (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * f * 4 * t) * np.exp(-t * 30)) * np.exp(-t * 7)
    if kind == "keys":      # soft electric-piano-ish chord tone
        return (np.sin(2 * np.pi * f * t) + 0.3 * np.sin(4 * np.pi * f * t)) * np.exp(-t * 2.2) * (1 + 0.15 * np.sin(2 * np.pi * 5 * t))
    if kind == "bass":
        return np.sin(2 * np.pi * f * t) * np.exp(-t * 4) + 0.3 * np.sin(4 * np.pi * f * t) * np.exp(-t * 8)
    return np.sin(2 * np.pi * f * t) * np.exp(-t * 3)


def _kick(d=0.35):
    t = _t(d)
    return np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 30)) * t) * np.exp(-t * 9)


def _snare(d=0.25):
    t = _t(d)
    return (np.random.default_rng(3).standard_normal(len(t)) * 0.6 + np.sin(2 * np.pi * 190 * t)) * np.exp(-t * 18)


def _hat(d=0.06):
    t = _t(d)
    return _band(np.random.default_rng(5).standard_normal(len(t)), 6000, 12000) * np.exp(-t * 60)


def _track_from_files(style: str, d: float, seed: int = 0):
    """Real music: drop royalty-free tracks into assets/music/ named by style (e.g. quirky_1.mp3, lofi_chill.mp3).
    If one exists for this style it's used (looped/cut to length) instead of the music made in code."""
    from . import config
    files = sorted(p for p in config.MUSIC_DIR.glob("*") if p.suffix.lower() in (".mp3", ".wav", ".m4a", ".ogg")
                   and p.stem.lower().startswith(style)) if config.MUSIC_DIR.exists() else []
    if not files:
        return None
    f = files[seed % len(files)]
    raw = subprocess.run(["ffmpeg", "-v", "error", "-stream_loop", "-1", "-i", str(f), "-t", f"{d:.2f}", "-ac", "1",
                          "-ar", str(SR), "-f", "f32le", "-"], capture_output=True).stdout
    x = np.frombuffer(raw, np.float32).copy()
    if len(x) < SR:
        return None
    print(f"[sfx] music file: {f.name}")
    return _norm(np.pad(x, (0, max(0, int(SR * d) - len(x))))[: int(SR * d)], 0.9)


def music(d: float, style: str = "quirky", seed: int = 0) -> np.ndarray:
    """A looping instrumental bed in one of MUSIC_STYLES (drums + bass + chords/melody), quiet enough for voice."""
    import random as _r
    rnd = _r.Random(seed)
    cfg = {  # bpm, chord roots (MIDI), scale for melody, melody instrument, drum pattern
        "quirky": (118, [60, 65, 67, 60], [60, 62, 64, 67, 69, 72], "pluck", "bounce"),
        "upbeat": (122, [57, 53, 60, 55], [57, 60, 62, 64, 67, 69], "pluck", "four"),
        "lofi": (82, [57, 50, 55, 48], [57, 60, 62, 64, 67], "keys", "lofi"),
        "suspense": (100, [57, 56, 57, 55], [57, 59, 60, 63, 64], "pluck", "pulse"),
        "epic": (92, [50, 46, 53, 48], [50, 53, 55, 57, 60, 62], "keys", "toms"),
        "playful": (112, [60, 67, 69, 65], [60, 62, 64, 67, 69, 72, 74], "marimba", "bounce"),
    }[style if style in MUSIC_STYLES else "quirky"]
    bpm, roots, scale, inst, drums = cfg
    beat = 60.0 / bpm
    n = int(SR * d)
    out = np.zeros(n + SR * 2, np.float32)

    def put(sig, at, g):
        i = int(at * SR)
        if 0 <= i < n:
            seg = (sig * g).astype(np.float32)[: len(out) - i]
            out[i:i + len(seg)] += seg

    bar = beat * 4
    for b in range(int(d / bar) + 1):
        root = roots[b % len(roots)]
        t0 = b * bar
        # chords (minor/major triad from root), bass on 1 and 3
        triad = [root, root + (3 if style in ("suspense", "lofi", "epic") else 4), root + 7]
        for f in triad:
            put(_tone(_NOTE(f), bar, "keys" if inst != "pluck" else "pad"), t0, 0.10)
        put(_tone(_NOTE(root - 24), beat * 1.6, "bass"), t0, 0.5)
        put(_tone(_NOTE(root - 24), beat * 1.6, "bass"), t0 + 2 * beat, 0.4)
        # melody: 8th notes with rests, from the scale
        for k in range(8):
            if rnd.random() < (0.55 if style != "suspense" else 0.35):
                put(_tone(_NOTE(rnd.choice(scale) + 12), beat * 0.9, inst), t0 + k * beat / 2, 0.16)
        # drums
        for k in range(4):
            tb = t0 + k * beat
            if drums in ("four", "bounce"):
                if drums == "four" or k in (0, 2):
                    put(_kick(), tb, 0.55)
                if k in (1, 3):
                    put(_snare(), tb, 0.22)
                put(_hat(), tb + beat / 2, 0.25)
            elif drums == "lofi":
                if k in (0, 2):
                    put(_kick(), tb + (0.03 if k else 0), 0.45)
                if k in (1, 3):
                    put(_snare(), tb, 0.16)
                put(_hat(), tb + beat / 2 + 0.02, 0.12)
            elif drums == "pulse":
                put(_tone(_NOTE(root - 12), beat * 0.4, "bass"), tb, 0.25)
                put(_tone(_NOTE(root - 12), beat * 0.4, "bass"), tb + beat / 2, 0.18)
                put(_hat(), tb, 0.12)
            elif drums == "toms":
                put(_kick(0.5), tb, 0.5 if k in (0, 2) else 0.25)
    if style == "lofi":
        out[:n] += crackle(d)[:n] * 0.04
    return _norm(out[:n], 0.9)


# ---------------------------------------------------------------- timeline
AMBIENCE_BY_EFFECT = {"rain": (rain, -27), "flood": (rain, -28), "snow": (wind, -29), "dust": (wind, -33),
                      "fire_glow": (crackle, -29), "light_rays": (shimmer, -40), "speed_lines": (wind, -27)}
AMBIENCE_BY_BG = {"night_city": city, "rain_city": city, "rooftop": city, "city": city, "old_town": city, "night": city,
                  "interior_window": city, "space_warp": space, "planet_view": space, "earth_orbit": space,
                  "space": space, "deep_space": space, "alien_lights": space, "glow_dark": space,
                  "lab_dark": lab_hum, "lab": lab_hum, "hospital": lab_hum, "volcano": crackle}
# (quiet room tone only; no wind/hiss beds: wind comes only from dust/snow effects, which appear only when the line
# is about them)


def _place(track: np.ndarray, snd: np.ndarray, at: float, db: float) -> None:
    i = int(at * SR)
    if i >= len(track) or i < 0:
        return
    seg = snd[: len(track) - i] * (10 ** (db / 20))
    track[i:i + len(seg)] += seg


def build(spec: dict, out: Path) -> Path:
    total = spec["duration"]
    n = int(SR * total) + SR
    track = np.zeros(n, np.float32)
    scenes = spec["scenes"]
    key = lambda s: json.dumps([s.get("background"), s.get("card"), s.get("props"), s.get("effect"), s.get("shot")], sort_keys=True)  # noqa: E731

    # visual runs
    runs, cur = [], None
    for s in scenes:
        if cur and key(s) == key(cur["scene"]):
            cur["end"] = s["end"]
        else:
            cur = {"scene": s, "start": s["start"], "end": s["end"]}
            runs.append(cur)

    for k, r in enumerate(runs):
        s, st, en = r["scene"], r["start"], r["end"]
        d = max(0.5, en - st)
        eff = s.get("effect")
        eff = eff.get("type") if isinstance(eff, dict) else eff
        fade = _env(int(SR * (d + 0.6)), 0.5, 0.8)
        if eff in AMBIENCE_BY_EFFECT:
            fn, db = AMBIENCE_BY_EFFECT[eff]
            _place(track, fn(d + 0.6) * fade, st, db)
        bg = AMBIENCE_BY_BG.get(s.get("background"))
        if bg and s.get("shot") != "closeup":
            _place(track, bg(d + 0.6) * fade, st, -40)
        if eff in ("shockwave", "impact", "explosion"):
            _place(track, boom(), st + 0.05, -20)
        if eff == "speed_lines":
            _place(track, whoosh(1.2), st, -24)
        card = (s.get("card") or {}).get("type")
        if card == "clock":
            rate = 1.0 + min(6, (s["card"].get("speed") or 1) / 4)
            _place(track, ticking(d, rate) * _env(int(SR * d), 0.1, 0.4), st, -30)
        elif card in ("gauge", "bars", "stat", "timeline", "calendar", "pie", "icon_grid", "equation", "thermometer"):
            _place(track, blip(), st + 0.15, -30)
        elif card == "headline" and k > 0:
            _place(track, blip(), st + 0.1, -34)
        if s.get("shot") == "closeup":
            _place(track, hit(0.8), st, -30)
        if k > 0:
            _place(track, whoosh(0.6), st - 0.3, -31)

    # popups: soft hit
    for s in scenes:
        if s.get("popup") and (s["popup"] or {}).get("text"):
            _place(track, hit(), s["start"] + 0.5, -27)

    # every cut inside a line gets a quick, quiet whoosh (hero cuts a soft hit too), so new shots feel alive
    scene_starts = {round(s["start"], 2) for s in scenes}
    for sh in spec.get("shots") or []:
        if round(sh["start"], 2) in scene_starts:
            continue
        if sh["kind"] == "hero":
            _place(track, whoosh(0.5), max(0, sh["start"] - 0.2), -30)
            _place(track, hit(0.5), sh["start"], -33)
        else:
            _place(track, whoosh(0.4), max(0, sh["start"] - 0.15), -33)

    # intro: an impact on the very first frame (the hook lands at 0 s, no build-up); outro: chime
    _place(track, hit(0.7), 0.0, -22)
    _place(track, boom(1.6), 0.02, -24)
    pad_d = total + 1
    import random as _r
    rnd = _r.Random(len(scenes) * 7 + int(total))
    style = spec.get("music") if spec.get("music") in MUSIC_STYLES else rnd.choice(MUSIC_STYLES)
    m = _track_from_files(style, pad_d, seed=len(scenes))
    if m is None:
        m = music(pad_d, style, seed=len(scenes))
    m = m * _env(int(SR * pad_d), 0.4, 2.0)
    _place(track, m, 0, -21)  # a real music bed (ducked under the voice in mix())
    print(f"[sfx] music: {style}")
    _place(track, chime(), max(0, total - 2.6), -28)

    track = np.clip(track * 2.0, -1, 1)  # +6 dB bus gain: present but still under the voice
    stereo = np.stack([track, np.roll(track, 220)], axis=1)  # tiny delay = width
    data = (stereo * 32767).astype("<i2").tobytes()
    import wave
    with wave.open(str(out), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(SR)
        wf.writeframes(data)
    return out


def mix(voice: Path, sfx: Path, out: Path) -> Path:
    """Voice on top; sound design ducked whenever the voice speaks; final loudness for Shorts."""
    subprocess.run([
        "ffmpeg", "-y", "-loglevel", "error", "-i", str(voice), "-i", str(sfx), "-filter_complex",
        "[0:a]aformat=sample_rates=44100:channel_layouts=stereo,asplit=2[v][sc];"
        "[1:a]aformat=sample_rates=44100:channel_layouts=stereo[s];"
        "[s][sc]sidechaincompress=threshold=0.03:ratio=6:attack=20:release=350[duck];"
        "[v][duck]amix=inputs=2:duration=longest:normalize=0,loudnorm=I=-14:TP=-1.5:LRA=11[a]",
        "-map", "[a]", "-ar", "44100", str(out)], check=True)
    return out

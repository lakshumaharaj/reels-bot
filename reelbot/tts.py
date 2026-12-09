"""Expressive voiceover.

How it works:
1. Lines that belong to one sentence are spoken in ONE take (so a half-sentence never
   ends with a "finished" falling tone), then cut into scenes at the right words.
2. Each scene is pitch-shifted / louder / softer to match its emotion
   (excited and shocked go up, sad and dramatic go down), keeping the voice natural.
3. Pauses depend on punctuation and mood, with short fades so there are no clicks,
   then the whole track is compressed and loudness-normalised.

Engines: Kokoro (free neural voice, default) -> Piper (backup) -> offline test tone.
"""
import time
import os
import re
import subprocess
import tempfile
import wave
from pathlib import Path

import numpy as np

from . import config

SR = 24000

EMOTION_SPEED = {"calm": 1.0, "excited": 1.08, "funny": 1.05, "shocked": 1.03,
                 "dramatic": 0.94, "mysterious": 0.93, "sad": 0.9}
EMOTION_PITCH = {"calm": 0.0, "excited": 1.5, "funny": 1.0, "shocked": 2.0,
                 "dramatic": -1.2, "mysterious": -1.5, "sad": -2.0}   # semitones
EMOTION_GAIN = {"calm": 0.0, "excited": 1.5, "funny": 0.8, "shocked": 2.0,
                "dramatic": 0.5, "mysterious": -1.5, "sad": -2.0}     # dB
END_PAUSE = {".": 0.28, "!": 0.26, "?": 0.34, "…": 0.42, ",": 0.12, ":": 0.2, ";": 0.2}
MOOD_PAUSE = {"dramatic": 0.18, "sad": 0.18, "mysterious": 0.2, "shocked": 0.1}


def duration(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                          "-of", "csv=p=0", str(path)], capture_output=True, text=True, check=True)
    return float(out.stdout.strip())


# ---------------------------------------------------------------- wav helpers
def _write_wav(path: Path, audio: np.ndarray, sr: int = SR) -> None:
    data = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        wf.writeframes(data)


def _read_wav(path: Path) -> np.ndarray:
    with wave.open(str(path), "rb") as wf:
        x = np.frombuffer(wf.readframes(wf.getnframes()), dtype="<i2").astype(np.float32) / 32768
        if wf.getnchannels() == 2:
            x = x.reshape(-1, 2).mean(axis=1)
    return x


def _resample(x: np.ndarray, sr_in: int) -> np.ndarray:
    if sr_in == SR or len(x) == 0:
        return x.astype(np.float32)
    n = int(round(len(x) * SR / sr_in))
    return np.interp(np.linspace(0, len(x) - 1, n), np.arange(len(x)), x).astype(np.float32)


def _fade(x: np.ndarray, fin: float = 0.012, fout: float = 0.03) -> np.ndarray:
    x = x.copy()
    a, b = min(len(x), int(SR * fin)), min(len(x), int(SR * fout))
    if a:
        x[:a] *= np.linspace(0, 1, a)
    if b:
        x[-b:] *= np.linspace(1, 0, b)
    return x


def _trim(x: np.ndarray, words: list[dict], thr: float = 0.012) -> tuple[np.ndarray, list[dict]]:
    """Cut leading/trailing silence (keeping a few ms of breath) and shift word times."""
    env = np.convolve(np.abs(x), np.ones(240) / 240, mode="same")
    idx = np.where(env > thr)[0]
    if len(idx) == 0:
        return x, words
    s = max(0, idx[0] - int(SR * 0.02))
    e = min(len(x), idx[-1] + int(SR * 0.06))
    off = s / SR
    words = [{**w, "start": max(0.0, w["start"] - off), "end": max(0.0, w["end"] - off)} for w in words]
    return x[s:e], words


_rubberband: bool | None = None


def _shift(x: np.ndarray, semitones: float, gain_db: float) -> np.ndarray:
    """Pitch shift without changing length (formants preserved so it still sounds like the same man)."""
    global _rubberband
    if abs(semitones) < 0.05 and abs(gain_db) < 0.05:
        return x
    if _rubberband is None:
        out = subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout
        _rubberband = " rubberband " in out
        print(f"[tts] pitch engine: {'rubberband' if _rubberband else 'resample'}")
    ratio = 2 ** (semitones / 12)
    if _rubberband:
        af = f"rubberband=pitch={ratio:.4f}:formant=preserved:pitchq=quality,volume={gain_db:.1f}dB"
    else:
        af = f"asetrate={int(SR * ratio)},aresample={SR},atempo={1 / ratio:.4f},volume={gain_db:.1f}dB"
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "a.wav", Path(d) / "b.wav"
        _write_wav(a, x)
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-af", af, "-ar", str(SR), "-ac", "1", str(b)],
                       check=True)
        y = _read_wav(b)
    if len(y) >= len(x):
        return y[:len(x)]
    return np.pad(y, (0, len(x) - len(y)))


# ---------------------------------------------------------------- engines
_kokoro = {}


def _kokoro_raw(text: str, emotion: str) -> tuple[np.ndarray, list[dict]]:
    """Kokoro: free open-source neural voice with word timestamps (runs on the GitHub machine)."""
    from kokoro import KPipeline

    voice = config.KOKORO_VOICE
    lang = voice[0] if voice[0] in "ab" else "a"
    if lang not in _kokoro:
        print(f"[tts] loading kokoro ({voice})")
        _kokoro[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    speed = config.KOKORO_SPEED * EMOTION_SPEED.get(emotion, 1.0)
    pcm, words, t = [], [], 0.0
    for res in _kokoro[lang](text, voice=voice, speed=speed, split_pattern=r"\n+"):
        audio = getattr(res, "audio", None)
        if audio is None:
            continue
        audio = audio.detach().cpu().numpy() if hasattr(audio, "detach") else np.asarray(audio)
        dur = len(audio) / SR
        chunk = []
        for tok in getattr(res, "tokens", None) or []:
            txt = (getattr(tok, "text", "") or "").strip()
            if not txt:
                continue
            if chunk and re.fullmatch(r"[^\w]+", txt):  # punctuation joins the previous word
                chunk[-1]["word"] += txt
                continue
            chunk.append({"word": txt, "start": getattr(tok, "start_ts", None), "end": getattr(tok, "end_ts", None)})
        if chunk and all(w["start"] is not None and w["end"] is not None for w in chunk):
            words += [{"word": w["word"], "start": t + float(w["start"]), "end": t + float(w["end"])} for w in chunk]
        else:
            words += _spread((getattr(res, "graphemes", None) or text).split(), t, dur)
        pcm.append(audio.astype(np.float32))
        t += dur
    if not pcm:
        raise RuntimeError("kokoro produced no audio")
    return np.concatenate(pcm), words


_piper_voice = None
PIPER_DIR = Path(os.environ.get("PIPER_DIR", Path.home() / ".cache" / "piper-voices"))


def _piper_raw(text: str, emotion: str) -> tuple[np.ndarray, list[dict]]:
    global _piper_voice
    from piper import PiperVoice, SynthesisConfig
    from piper.download_voices import download_voice

    if _piper_voice is None:
        model = PIPER_DIR / f"{config.PIPER_VOICE}.onnx"
        if not model.exists():
            PIPER_DIR.mkdir(parents=True, exist_ok=True)
            download_voice(config.PIPER_VOICE, PIPER_DIR)
        _piper_voice = PiperVoice.load(str(model))
    syn = SynthesisConfig(length_scale=config.PIPER_LENGTH_SCALE / EMOTION_SPEED.get(emotion, 1.0))
    audio = np.concatenate([c.audio_float_array for c in _piper_voice.synthesize(text, syn)])
    audio = _resample(audio, _piper_voice.config.sample_rate)
    return audio, _spread(text.split(), 0.0, len(audio) / SR)


def _offline_raw(text: str, emotion: str) -> tuple[np.ndarray, list[dict]]:
    """No network: a quiet tone with fake timings, just to test the pipeline."""
    toks = text.split()
    dur = max(1.0, 0.3 * len(toks))
    tt = np.arange(int(SR * dur)) / SR
    audio = (0.05 * np.sin(2 * np.pi * 180 * tt)).astype(np.float32)
    return audio, _spread(toks, 0.0, dur)


def _spread(toks: list[str], t0: float, dur: float) -> list[dict]:
    weights = [len(re.sub(r"\W", "", w)) + 2 for w in toks]
    total, acc, out = sum(weights) or 1, 0.0, []
    for w, wt in zip(toks, weights):
        st = t0 + dur * acc / total
        acc += wt
        out.append({"word": w, "start": st, "end": t0 + dur * acc / total - 0.02})
    return out


_failed: set[str] = set()


def _speak(text: str, emotion: str, offline: bool) -> tuple[np.ndarray, list[dict]]:
    if offline:
        return _offline_raw(text, emotion)
    order = ["kokoro", "piper"]
    last = None
    for eng in order:
        if eng in _failed or eng not in ("kokoro", "piper"):
            continue
        try:
            return (_kokoro_raw if eng == "kokoro" else _piper_raw)(text, emotion)
        except Exception as e:  # noqa: BLE001
            last = e
            _failed.add(eng)
            print(f"[tts] {eng} failed ({type(e).__name__}: {str(e)[:200]}); trying next engine")
    raise RuntimeError(f"all voice engines failed: {last}")


# ---------------------------------------------------------------- main entry
def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def _group(scenes: list[dict]) -> list[list[int]]:
    """Consecutive lines that form one sentence are spoken together (max 4 lines)."""
    groups, cur = [], []
    for i, sc in enumerate(scenes):
        cur.append(i)
        if re.search(r"[.!?…]['\"”’)]*\s*$", sc["narration"].strip()) or len(cur) >= 4:
            groups.append(cur)
            cur = []
    if cur:
        groups.append(cur)
    return groups


def _split_points(scene_texts: list[str], words: list[dict], total: float) -> list[float]:
    """Where to cut a take between scenes: in the gap before the first word of each next scene."""
    targets, acc = [], 0
    for txt in scene_texts[:-1]:
        acc += len(_norm(txt))
        targets.append(acc)
    cuts, cum, wi = [], 0, 0
    lens = [len(_norm(w["word"])) for w in words]
    for tgt in targets:
        while wi < len(words) and cum + lens[wi] <= tgt + 1:
            cum += lens[wi]
            wi += 1
        if 0 < wi < len(words):
            cuts.append((words[wi - 1]["end"] + words[wi]["start"]) / 2)
        else:
            cuts.append(total * tgt / max(1, targets[-1] if targets else 1))
    return cuts


def _fit_length(pieces: list[np.ndarray], words: list[dict], durations: list[float]):
    """Keep the video inside MIN..MAX seconds by a gentle, natural-sounding tempo change (max ±12%)."""
    total = sum(durations)
    target = None
    if total > config.MAX_SECONDS:
        target = config.MAX_SECONDS - 2
    elif total < config.MIN_SECONDS:
        target = config.MIN_SECONDS + 2
    if not target:
        return pieces, words, durations
    tempo = max(0.92, min(1.12, total / target))
    print(f"[tts] length {total:.1f}s outside {config.MIN_SECONDS:.0f}-{config.MAX_SECONDS:.0f}s: tempo x{tempo:.3f}")
    with tempfile.TemporaryDirectory() as d:
        a, b = Path(d) / "a.wav", Path(d) / "b.wav"
        _write_wav(a, np.concatenate(pieces))
        af = f"rubberband=tempo={tempo:.4f}" if (_rubberband or _rubberband is None) else f"atempo={tempo:.4f}"
        r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-af", af, "-ar", str(SR), "-ac", "1", str(b)])
        if r.returncode != 0:
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(a), "-af", f"atempo={tempo:.4f}",
                            "-ar", str(SR), "-ac", "1", str(b)], check=True)
        y = _read_wav(b)
    words = [{**w, "start": w["start"] / tempo, "end": w["end"] / tempo} for w in words]
    durations = [d / tempo for d in durations]
    return [y], words, durations


def _finish(pieces: list[np.ndarray], workdir: Path) -> Path:
    raw = workdir / "voice_raw.wav"
    _write_wav(raw, np.concatenate(pieces))
    out = workdir / "voice.wav"
    # gentle clean-up: rumble filter, light compression, broadcast loudness for Shorts
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af",
                    "highpass=f=70,afftdn=nr=10:nf=-50:tn=1,acompressor=threshold=-20dB:ratio=2.5:attack=8:release=120:makeup=2,"
                    "loudnorm=I=-15:TP=-1.5:LRA=9", "-ar", "44100", "-ac", "2", str(out)], check=True)
    return out


def _cap_pauses(x: np.ndarray, max_gap: float = 0.75, keep: float = 0.55, thr_db: float = -42) -> np.ndarray:
    """Shortens any silence longer than max_gap to `keep` seconds (Shorts need tight pacing)."""
    fr = int(SR * 0.01)
    n = len(x) // fr
    if n == 0:
        return x
    rms = np.sqrt((x[: n * fr].reshape(n, fr) ** 2).mean(axis=1))
    silent = 20 * np.log10(rms + 1e-9) < thr_db
    out, i = [], 0
    while i < n:
        j = i
        while j < n and silent[j] == silent[i]:
            j += 1
        seg = x[i * fr: j * fr]
        if silent[i] and (j - i) * 0.01 > max_gap:
            k = int(SR * keep / 2)
            seg = np.concatenate([seg[:k], seg[-k:]])
        out.append(seg)
        i = j
    out.append(x[n * fr:])
    return np.concatenate(out)


def _narrate_gemini(scenes: list[dict], workdir: Path):
    """One continuous, directed performance by Gemini TTS, cut into scenes using Whisper word timings."""
    from . import align, gemini_tts

    texts = [sc["narration"].strip() for sc in scenes]
    audio, rate = gemini_tts.speak(gemini_tts.tagged_script([(t, sc.get("emotion", "calm")) for t, sc in zip(texts, scenes)]))
    audio = _resample(audio, rate)
    audio, _ = _trim(audio, [])
    before = len(audio) / SR
    audio = _cap_pauses(audio)
    print(f"[tts] tightened pauses: {before:.1f}s -> {len(audio) / SR:.1f}s")
    a16 = np.interp(np.linspace(0, len(audio) - 1, int(len(audio) * 16000 / SR)), np.arange(len(audio)), audio)
    heard = align.words(a16.astype(np.float32))
    n_script = sum(len(t.split()) for t in texts)
    vocab = {_norm(w) for t in texts for w in t.split()}
    extra = [w["word"] for w in heard if _norm(w["word"]) and not _norm(w["word"]).isdigit() and _norm(w["word"]) not in vocab]
    if not (0.6 * n_script <= len(heard) <= 1.3 * n_script) or len(extra) > max(3, 0.08 * len(heard)):
        raise RuntimeError(f"voice didn't match the script ({len(heard)} heard / {n_script} written, extra: {extra[:8]})")
    total = len(audio) / SR
    cuts = [0.0] + _split_points(texts, heard, total) + [total + 0.45]
    audio = np.concatenate([audio, np.zeros(int(SR * 0.45), dtype=np.float32)])
    pieces, all_words, durations = [], [], []
    for k, txt in enumerate(texts):
        a, b = int(cuts[k] * SR), int(cuts[k + 1] * SR)
        pieces.append(_fade(audio[a:b], fin=0.004, fout=0.004))
        inside = [w for w in heard if cuts[k] <= w["start"] < cuts[k + 1]]
        s0 = inside[0]["start"] if inside else cuts[k]
        s1 = inside[-1]["end"] if inside else cuts[k + 1] - 0.1
        all_words += _spread(txt.split(), s0, max(0.2, s1 - s0))
        durations.append(cuts[k + 1] - cuts[k])
    # 9 Dec 2026: Gemini's voice once stopped before the last line and nothing noticed. Every line must really be
    # spoken: its own words heard, and enough time to say them; otherwise this take is thrown away and redone.
    tail = [_norm(w) for w in " ".join(texts).split()[-3:]]
    heard_tail = {_norm(w["word"]) for w in heard[-8:]}
    short = [k for k, (t, d) in enumerate(zip(texts, durations)) if d < 0.18 * len(t.split()) + 0.3]
    if sum(w in heard_tail for w in tail) < 2 or short:
        raise RuntimeError(f"voice is missing part of the script (line(s) {short or [len(texts) - 1]} not spoken)")
    pieces, all_words, durations = _fit_length(pieces, all_words, durations)
    return _finish(pieces, workdir), all_words, durations


last_engine = ""  # which voice the last narration used ("gemini" or "kokoro"): spares must use the Gemini voice


def narrate(scenes: list[dict], workdir: Path, offline: bool = False):
    """Returns (audio_path, all_words, scene_durations)."""
    global last_engine
    if not offline and config.VOICE_ENGINE == "gemini" and "gemini" not in _failed:
        keys = [config.GEMINI_API_KEY]
        keys += [k for _, k in config.backup_chain() if k not in keys]
        own, err = config.GEMINI_API_KEY, None
        for rnd in range(2):
            for k, key in enumerate(keys):
                config.GEMINI_API_KEY = key  # only for the voice request: the text steps keep their own key
                try:
                    out = _narrate_gemini(scenes, workdir)
                    last_engine = "gemini"
                    return out
                except Exception as e:  # noqa: BLE001
                    err = e
                    print(f"[tts] gemini voice failed{' on the backup key' if k else ''}: {str(e)[:160]}")
                finally:
                    config.GEMINI_API_KEY = own
            if rnd == 0 and "PerDay" not in str(err):  # busy or a bad take: one 2-minute break, then once more
                print("[tts] trying the gemini voice once more in 2 min")
                time.sleep(120)
                continue
            break
        _failed.add("gemini")
        print(f"[tts] gemini voice failed ({type(err).__name__}: {str(err)[:200]}); using kokoro")
    last_engine = "kokoro" if not offline else "offline"
    pieces, all_words, durations, t = [], [], [], 0.0
    for g in _group(scenes):
        texts = [scenes[i]["narration"].strip() for i in g]
        lead = scenes[g[0]].get("emotion", "calm")
        audio, words = _speak(" ".join(texts), lead, offline)
        audio, words = _trim(audio, words)
        total = len(audio) / SR
        cuts = [0.0] + _split_points(texts, words, total) + [total]
        for k, i in enumerate(g):
            a, b = int(cuts[k] * SR), int(cuts[k + 1] * SR)
            seg = audio[a:b]
            emo = scenes[i].get("emotion", "calm")
            pitch, gain = EMOTION_PITCH.get(emo, 0.0), EMOTION_GAIN.get(emo, 0.0)
            if len(g) > 1:  # inside one sentence, glide between moods instead of jumping
                pitch = 0.5 * (pitch + EMOTION_PITCH.get(lead, 0.0))
                gain = 0.5 * (gain + EMOTION_GAIN.get(lead, 0.0))
            if not config.PITCH_SHIFT:  # pitch shifting adds artifacts; keep the natural voice by default
                pitch = 0.0
            seg = _shift(seg, pitch, gain * 0.6)
            last = k == len(g) - 1
            seg = _fade(seg, fin=0.006 if k else 0.012, fout=0.03 if last else 0.006)
            end = texts[k][-1:] if texts[k] else "."
            if texts[k].endswith("..."):
                end = "…"
            pause = (END_PAUSE.get(end, 0.25) + MOOD_PAUSE.get(emo, 0.0)) if last else 0.0
            seg_words = [w for w in words if cuts[k] - 0.01 <= w["start"] < cuts[k + 1]]
            all_words += [{**w, "start": w["start"] - cuts[k] + t, "end": min(w["end"], cuts[k + 1]) - cuts[k] + t}
                          for w in seg_words]
            pieces += [seg, np.zeros(int(SR * pause), dtype=np.float32)]
            d = (len(seg) / SR) + pause
            durations.append(d)
            t += d
    if not offline:
        pieces, all_words, durations = _fit_length(pieces, all_words, durations)
    return _finish(pieces, workdir), all_words, durations

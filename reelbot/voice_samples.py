"""Makes short MP3 samples of every free voice option so you can pick by ear:
    python -m reelbot.voice_samples"""
import subprocess

from . import config, gemini_tts, tts

LINES = [("In 1932, Australia sent its army to fight... birds.", "excited"),
         ("Twenty thousand emus were destroying the wheat farms.", "shocked"),
         ("The soldiers had machine guns. Ten thousand bullets.", "dramatic"),
         ("And the emus? They won.", "funny")]
TEXT = " ".join(t for t, _ in LINES)
GEMINI_VOICES = ["Puck", "Fenrir", "Charon", "Orus", "Algenib", "Sadaltager", "Zubenelgenubi", "Iapetus"]


def _mp3(audio, sr, name, out):
    wav = out / f"{name}.wav"
    tts._write_wav(wav, tts._resample(audio, sr))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav), "-af", "loudnorm=I=-15:TP=-1.5",
                    "-b:a", "128k", str(out / f"voice-{name}.mp3")], check=True)
    wav.unlink()


def main() -> None:
    out = config.OUT_DIR / "voice-samples"
    out.mkdir(parents=True, exist_ok=True)
    for v in GEMINI_VOICES:
        try:
            audio, sr = gemini_tts.speak(gemini_tts.tagged_script(LINES), voice=v)
            from . import align
            a16 = tts._resample(audio, sr)
            a16 = tts.np.interp(tts.np.linspace(0, len(a16) - 1, int(len(a16) * 16000 / tts.SR)), tts.np.arange(len(a16)), a16)
            heard = " ".join(w["word"] for w in align.words(a16.astype(tts.np.float32)))
            print(f"[samples] gemini {v} said: {heard[:300]}")
            _mp3(audio, sr, f"gemini-{v}", out)
        except Exception as e:  # noqa: BLE001
            print(f"[samples] gemini {v} failed: {str(e)[:300]}")
    for v in ["am_fenrir", "am_puck"]:
        try:
            config.KOKORO_VOICE = v
            audio, _ = tts._kokoro_raw(TEXT, "excited")
            _mp3(audio, tts.SR, f"kokoro-{v}", out)
            print(f"[samples] kokoro {v} ok")
        except Exception as e:  # noqa: BLE001
            print(f"[samples] kokoro {v} failed: {e}")


if __name__ == "__main__":
    main()

"""Chatterbox (free open-source, emotion-controllable) samples. Runs in its own virtualenv in CI."""
import subprocess
import sys
from pathlib import Path

import perth
import torchaudio as ta

if getattr(perth, "PerthImplicitWatermarker", None) is None:  # optional native add-on missing on CI
    perth.PerthImplicitWatermarker = perth.DummyWatermarker
from chatterbox.tts import ChatterboxTTS  # noqa: E402

out = Path(sys.argv[1] if len(sys.argv) > 1 else "output/voice-samples")
out.mkdir(parents=True, exist_ok=True)
TEXT = ("In 1932, Australia sent its army to fight... birds! Twenty thousand emus were destroying the wheat farms. "
        "The soldiers had machine guns. Ten thousand bullets. And the emus? They won.")
model = ChatterboxTTS.from_pretrained(device="cpu")
for name, exag, cfg in [("chatterbox-expressive", 0.8, 0.3), ("chatterbox-balanced", 0.55, 0.45)]:
    wav = model.generate(TEXT, exaggeration=exag, cfg_weight=cfg)
    p = out / f"{name}.wav"
    ta.save(str(p), wav, model.sr)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(p), "-af", "loudnorm=I=-15:TP=-1.5",
                    "-b:a", "128k", str(out / f"voice-{name}.mp3")], check=True)
    p.unlink()
    print(f"[samples] {name} ok")

"""Word timestamps for any voice audio, using a tiny Whisper model on the CPU (free, offline after download)."""
import numpy as np

_model = None


def words(audio: np.ndarray, sr: int = 16000) -> list[dict]:
    """audio: float32 mono at 16 kHz. Returns [{word, start, end}]."""
    global _model
    from faster_whisper import WhisperModel

    if _model is None:
        _model = WhisperModel("base.en", device="cpu", compute_type="int8")
    segs, _ = _model.transcribe(audio.astype(np.float32), language="en", word_timestamps=True,
                                vad_filter=False, beam_size=1)
    out = []
    for s in segs:
        for w in s.words or []:
            out.append({"word": w.word.strip(), "start": float(w.start), "end": float(w.end)})
    return out

"""Agent 3 - Asset & Voice.

Turns the approved lines into raw media:
- visuals(): draws objects the library lacks, then the preview-and-repair loop (stills of every scene, a free layout
  and subject check, free repairs first, AI repairs only if needed);
- audio(): the voice-over with exact word timings, then the sound design (whoosh on every cut, impact on frame 1)
  and the music bed. Logs every line's exact timestamps.
"""
import time
from pathlib import Path

from .. import config, tts
from ..spec import build_render_spec, prune_undrawn


def visuals(script: dict, work: Path) -> list[dict]:
    """Returns the visual problems that are still left after repairs (empty = ready)."""
    if script.get("objects"):
        from ..draw import draw_objects
        t = time.time()
        script["drawn"] = draw_objects(script["objects"])
        prune_undrawn(script, script["drawn"])
        print(f"[assets] drew objects ({time.time() - t:.0f}s)")
    if not config.QA_ENABLED:
        return []
    from ..autofix import autofill, fix_scenes, preview
    problems = preview(script, work)  # code check + one AI look at every scene
    for _ in range(config.PREVIEW_FIXES):
        if not problems:
            break
        ai_needed = autofill(script, problems)  # free repairs first (missing subject, empty scene)
        if ai_needed:
            fix_scenes(script, ai_needed)
            # the AI's fix may itself leave a scene empty or without its subject: repair that for free right away
            code_left = [p for p in preview(script, work, ai_scenes=[]) if p.get("by") == "code"]
            if code_left:
                autofill(script, code_left)
        # re-check: code check on everything (free); AI only re-looks at scenes the AI had flagged
        flagged = sorted({p["scene"] for p in problems if p.get("by") == "ai"})
        if any(p.get("by") == "ai" and p["scene"] < 0 for p in problems):
            flagged = None  # a whole-video AI complaint: look at everything again
        problems = preview(script, work, ai_scenes=flagged)
    for _ in range(2):  # whatever the free code check still finds is repaired for free (no AI, no requests)
        if not problems or any(p.get("by") != "code" for p in problems):
            break
        autofill(script, problems)
        problems = preview(script, work, ai_scenes=[])
    return problems


def audio(script: dict, work: Path, offline: bool = False) -> tuple[list[dict], list[float], str]:
    from .. import gemini_tts
    from ..spec import clean_line
    for sc in script["scenes"]:  # the review's fixes and punch-ups come in after normalising: clean them too
        sc["narration"] = clean_line(sc["narration"])
    gemini_tts.STYLE = str(script.get("voice_style") or "")
    t = time.time()
    voice, words, durations = tts.narrate(script["scenes"], work, offline=offline)
    print(f"[assets] voice ({time.time() - t:.0f}s): {sum(durations):.1f}s, {len(words)} words")
    script["_voice"] = str(voice)  # kept so the visual review can rebuild the sound for redrawn pictures
    out = remix(script, words, durations, work, str(voice))
    t0 = 0.0
    for sc, d in zip(script["scenes"], durations):
        print(f"[assets] {t0:6.2f}-{t0 + d:6.2f}  {sc['narration']}")
        t0 += d
    return words, durations, out


def remix(script: dict, words: list[dict], durations: list[float], work: Path, voice: str) -> str:
    """Sound design + music for these pictures (whooshes follow the shot plan), mixed under the voice."""
    out = str(voice)
    if config.SOUND_DESIGN:
        try:
            from .. import sfx
            t = time.time()
            sfx_path = sfx.build(build_render_spec(script, words, durations, out), work / "sfx.wav")
            out = str(sfx.mix(Path(voice), sfx_path, work / "mix.wav"))
            print(f"[assets] sound design + music ({time.time() - t:.0f}s)")
        except Exception as e:  # noqa: BLE001 - never lose a video over background sound
            print(f"[assets] sound design skipped: {type(e).__name__}: {e}")
    return out

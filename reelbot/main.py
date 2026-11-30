"""Make one reel end-to-end:  python -m reelbot.main [--no-upload] [--offline]"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone

from . import config, tts
from .spec import build_render_spec, normalize_script

SAMPLE_SCRIPT = {
    "title": "Australia Lost a War to Emus",
    "topic": "The Great Emu War", "category": "strange history", "costume": "bush_hat",
    "scenes": [
        {"narration": "In 1932, Australia sent its army to fight birds.", "emotion": "excited", "background": "desert",
         "label": "The Great Emu War", "card": {"type": "headline", "title": "NOVEMBER 1932", "subtitle": "Western Australia"},
         "props": [{"name": "soldier", "slot": "back_left", "count": 3, "anim": "march"}],
         "character": {"expression": "excited", "pose": "present"}, "highlight": ["army"]},
        {"narration": "About twenty thousand emus were eating the wheat.", "emotion": "shocked", "background": "farm",
         "label": "The Problem", "card": {"type": "headline", "title": "≈ 20,000 EMUS"},
         "props": [{"name": "big_bird", "slot": "back_center", "count": 8, "anim": "pop"}],
         "character": {"expression": "shocked", "pose": "arms_up", "position": "right"},
         "popup": {"text": "Wait, what?!", "color": "yellow"}},
        {"narration": "Then one machine gun jammed.", "emotion": "funny", "background": "desert",
         "label": "Battle", "card": {"type": "headline", "title": "IT DID NOT GO WELL"},
         "character": {"expression": "sad", "pose": "facepalm"}, "popup": {"text": "Jammed", "color": "red"}},
        {"narration": "The emus basically won.", "emotion": "funny", "background": "dark",
         "label": "The Result", "card": {"type": "stat", "title": "THE RESULT", "items": [{"label": "Winner", "value": "EMUS"}]},
         "character": {"expression": "laugh", "pose": "shrug"}},
    ],
    "description": "The Great Emu War of 1932.", "tags": ["history", "australia", "emu war"],
}


def load_history() -> list[dict]:
    try:
        return json.loads(config.HISTORY_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_history(items: list[dict]) -> None:
    config.DATA_DIR.mkdir(exist_ok=True)
    config.HISTORY_FILE.write_text(json.dumps(items, indent=2, ensure_ascii=False) + "\n")


def render(spec_path, out_path) -> None:
    t0 = time.time()
    subprocess.run(["node", str(config.ROOT / "renderer" / "render.mjs"), str(spec_path), str(out_path)], check=True)
    print(f"[main] rendered in {time.time() - t0:.0f}s")


def _minutes_since_last_post(history: list[dict]) -> float | None:
    for h in reversed(history):
        if h.get("media_id"):
            try:
                t = datetime.strptime(h["date"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
                return (datetime.now(timezone.utc) - t).total_seconds() / 60
            except (KeyError, ValueError):
                return None
    return None


def _latest_remote_history() -> list[dict]:
    """History as it is on GitHub right now (another run may have posted since this one started)."""
    try:
        subprocess.run(["git", "fetch", "-q", "origin", "main"], cwd=config.ROOT, check=True, timeout=60)
        out = subprocess.run(["git", "show", "origin/main:data/history.json"], cwd=config.ROOT,
                             capture_output=True, text=True, check=True, timeout=30).stdout
        return json.loads(out)
    except Exception as e:  # noqa: BLE001
        print(f"[main] couldn't refresh history: {e}")
        return load_history()


def _too_soon(history: list[dict]) -> float | None:
    mins = _minutes_since_last_post(history)
    return mins if mins is not None and mins < config.POST_GAP_MINUTES else None


def run(upload: bool, offline: bool) -> int:
    import os
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    scheduled = os.environ.get("EVENT") == "schedule"
    if scheduled and not (config.IG_USER_ID and config.IG_ACCESS_TOKEN and config.GEMINI_API_KEY):
        print("[main] Instagram/Gemini secrets aren't set up yet; scheduled run does nothing until they are")
        return 0
    if scheduled and upload and not offline and (m := _too_soon(load_history())) is not None:
        print(f"[main] a reel was posted {m:.0f} min ago; skipping this late run")
        return 0
    work = config.OUT_DIR / stamp
    work.mkdir(parents=True, exist_ok=True)
    history = load_history()

    t0 = time.time()
    if offline:
        script = normalize_script(json.loads(json.dumps(SAMPLE_SCRIPT)))
    else:
        from .script_gen import write_script  # includes fact-check + safety review
        script = write_script([h["title"] for h in history],
                              previous_categories=[h.get("category", "") for h in history])
    if not offline and script.get("objects"):
        from .draw import draw_objects
        from .spec import prune_undrawn
        t1 = time.time()
        script["drawn"] = draw_objects(script["objects"])
        prune_undrawn(script, script["drawn"])
        print(f"[main] drew objects ({time.time() - t1:.0f}s)")
    (work / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))
    print(f"[main] script ({time.time() - t0:.0f}s): {script['title']} ({len(script['scenes'])} scenes)")

    t0 = time.time()
    voice, words, durations = tts.narrate(script["scenes"], work, offline=offline)
    print(f"[main] voice ({time.time() - t0:.0f}s): {sum(durations):.1f}s, {len(words)} words")

    spec = build_render_spec(script, words, durations, str(voice))
    if config.SOUND_DESIGN:
        try:
            from . import sfx
            t0 = time.time()
            sfx_path = sfx.build(spec, work / "sfx.wav")
            spec["audio"] = str(sfx.mix(voice, sfx_path, work / "mix.wav"))
            print(f"[main] sound design ({time.time() - t0:.0f}s)")
        except Exception as e:  # noqa: BLE001 - never lose a video over background sound
            print(f"[main] sound design skipped: {type(e).__name__}: {e}")
    spec_path = work / "render_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False))
    final = config.OUT_DIR / f"reel-{stamp}.mp4"
    render(spec_path, final)
    print(f"[main] video: {final}")

    entry = {"date": stamp, "title": script["title"], "category": script.get("category", ""), "media_id": None}

    # Quality gate: technical + AI visual review. A reel that fails is never posted.
    if config.QA_ENABLED:
        from .qa import QAError, check_video, technical_checks
        try:
            report = check_video(final, script, work / "qa_report.json") if not offline \
                else {"pass": not technical_checks(final, check_length=False)}  # offline sample is short
        except QAError as e:
            report = {"pass": False, "error": str(e)}
            print(f"[qa] couldn't run the visual review, so not posting: {e}")
        entry["qa"] = "pass" if report["pass"] else "fail"
        if not report["pass"]:
            if not offline:
                save_history(history + [entry])
            print("[main] quality gate FAILED: reel kept as a run artifact, not posted")
            return 1

    if upload and not offline and scheduled and (m := _too_soon(_latest_remote_history())) is not None:
        print(f"[main] another run posted {m:.0f} min ago; not posting this late duplicate")
        upload = False
        entry["skipped_duplicate"] = True
    if upload and not offline:
        from .instagram import upload as ig_upload
        res = ig_upload(final, script)
        entry["media_id"], entry["permalink"] = res["media_id"], res.get("permalink", "")
        print(f"[main] posted to Instagram: {entry['permalink'] or entry['media_id']}")
    if not offline:
        save_history(history + [entry])
    return 0


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-upload", action="store_true", help="make the video but don't post it")
    ap.add_argument("--offline", action="store_true", help="test the pipeline without any network")
    a = ap.parse_args()
    sys.exit(run(upload=not a.no_upload, offline=a.offline))


if __name__ == "__main__":
    main()

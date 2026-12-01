"""Make one reel end-to-end:  python -m reelbot.main [--no-upload] [--offline]"""
import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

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


def slot_start(now: datetime | None = None) -> datetime:
    """Start time of the slot this run belongs to (the latest slot time at or before now, UTC)."""
    from datetime import timedelta
    now = now or datetime.now(timezone.utc)
    cands = []
    for day in (now.date(), (now - timedelta(days=1)).date()):
        for s in config.SLOTS_UTC:
            h, m = (int(x) for x in s.split(":"))
            dt = datetime(day.year, day.month, day.day, h, m, tzinfo=timezone.utc)
            if dt <= now:
                cands.append(dt)
    return max(cands)


def slot_has_video(history: list[dict], start: datetime) -> bool:
    for h in history:
        if not h.get("media_id"):
            continue
        try:
            t = datetime.strptime(h["date"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if t >= start:
            return True
    return False


def _too_soon(history: list[dict]) -> float | None:
    mins = _minutes_since_last_post(history)
    return mins if mins is not None and mins < config.POST_GAP_MINUTES else None


def _sister_titles() -> list[str]:
    try:
        import requests
        r = requests.get(config.SISTER_HISTORY_URL, timeout=30)
        r.raise_for_status()
        return [h["title"] for h in r.json() if h.get("title")]
    except Exception as e:  # noqa: BLE001
        print(f"[main] couldn't read the sister channel's topics: {e}")
        return []


def _make_audio_and_spec(script: dict, work: Path, offline: bool):
    from . import gemini_tts
    gemini_tts.STYLE = str(script.get("voice_style") or "")
    t0 = time.time()
    voice, words, durations = tts.narrate(script["scenes"], work, offline=offline)
    print(f"[main] voice ({time.time() - t0:.0f}s): {sum(durations):.1f}s, {len(words)} words")
    audio = str(voice)
    if config.SOUND_DESIGN:
        try:
            from . import sfx
            sfx_path = sfx.build(build_render_spec(script, words, durations, audio), work / "sfx.wav")
            audio = str(sfx.mix(voice, sfx_path, work / "mix.wav"))
        except Exception as e:  # noqa: BLE001 - never lose a video over background sound
            print(f"[main] sound design skipped: {type(e).__name__}: {e}")
    return words, durations, audio


def _render_final(script, words, durations, audio, work: Path, name: str) -> tuple[Path, dict]:
    spec = build_render_spec(script, words, durations, audio)
    spec_path = work / f"{name}_spec.json"
    spec_path.write_text(json.dumps(spec, ensure_ascii=False))
    final = config.OUT_DIR / f"{name}.mp4"
    render(spec_path, final)
    return final, spec


def _preview_and_fix(script, work, preview, fix_scenes) -> list[dict]:
    from .autofix import autofill
    problems = preview(script, work)  # code check + one AI look at every scene
    for _ in range(config.PREVIEW_FIXES):
        if not problems:
            break
        ai_needed = autofill(script, problems)  # free repairs first (missing subject, empty scene)
        if ai_needed:
            fix_scenes(script, ai_needed)
        # re-check: code check on everything (free); AI only re-looks at scenes the AI had flagged
        flagged = sorted({p["scene"] for p in problems if p.get("by") == "ai"})
        if any(p.get("by") == "ai" and p["scene"] < 0 for p in problems):
            flagged = None  # a whole-video AI complaint: look at everything again
        problems = preview(script, work, ai_scenes=flagged)
    return problems


def _pick_style(history: list[dict], offline: bool) -> dict:
    """Format (series), look (colour grade) and stats notes for this video, avoiding what we used recently."""
    import random
    rnd = random.Random(len(history) * 31 + datetime.now(timezone.utc).hour)
    notes, best = "", ""
    if not offline:
        try:
            from . import performance
            notes, best = performance.summary(performance.update(history))
        except Exception as e:  # noqa: BLE001
            print(f"[main] stats unavailable: {e}")
    recent_f = [h.get("format") for h in history[-2:]]
    fmts = [f for f in config.FORMATS if f not in recent_f and (f != "part2" or (best and "part2" not in
            [h.get("format") for h in history[-6:]]))]
    fmt = rnd.choices(fmts, weights=[3 if f == "classic" else 1 for f in fmts])[0] if fmts else "classic"
    recent_l = [h.get("look") for h in history[-3:]]
    look = rnd.choice([lk for lk in config.LOOKS if lk not in recent_l] or config.LOOKS)
    print(f"[main] format: {fmt} | look: {look}" + (f" | best so far: {best}" if best else ""))
    return {"format": fmt, "fmt_text": config.FORMATS[fmt].format(best=best or "our best video"), "look": look,
            "performance": notes}


def make_checked_reel(stamp: str, history: list[dict], offline: bool) -> tuple[Path | None, dict | None, list[str]]:
    """Writes, previews, repairs, renders and checks a reel. Returns (video, script, problems).
    video is None if no attempt passed the quality gate."""
    t_start = time.time()
    left = lambda: config.TIME_BUDGET_MIN - (time.time() - t_start) / 60  # noqa: E731
    feedback: list[str] = []
    previous = [h["title"] for h in history] + ([] if offline else _sister_titles())
    style = _pick_style(history, offline)
    for attempt in range(1, (1 if offline else config.MAX_ATTEMPTS) + 1):
        if attempt > 1 and left() < 40:
            feedback.append("ran out of time for another attempt")
            break
        work = config.OUT_DIR / f"{stamp}-try{attempt}"
        work.mkdir(parents=True, exist_ok=True)
        print(f"\n[main] ===== attempt {attempt}/{config.MAX_ATTEMPTS} ({left():.0f} min left) =====")

        # 1. script (fact-check + safety review inside, with earlier failures as feedback)
        if offline:
            script = normalize_script(json.loads(json.dumps(SAMPLE_SCRIPT)))
        else:
            from .script_gen import write_script
            try:
                script = write_script(previous, previous_categories=[h.get("category", "") for h in history],
                                      feedback=feedback, endings=[h["ending"] for h in history if h.get("ending")],
                                      fmt=style["fmt_text"], performance=style["performance"])
                script["format"], script["look"] = style["format"], style["look"]
            except Exception as e:  # noqa: BLE001 - e.g. 3 drafts failed fact/safety checks, Gemini down
                print(f"[main] script writing failed: {e}")
                feedback.append(f"script writing failed: {str(e)[:150]}")
                continue
            if script.get("objects"):
                from .draw import draw_objects
                from .spec import prune_undrawn
                script["drawn"] = draw_objects(script["objects"])
                prune_undrawn(script, script["drawn"])
        print(f"[main] script: {script['title']} ({len(script['scenes'])} scenes)")

        # 2. preview stills + repair loop (cheap: seconds per round)
        if config.QA_ENABLED and not offline:
            from .autofix import fix_scenes, preview
            try:
                problems = _preview_and_fix(script, work, preview, fix_scenes)
            except Exception as e:  # noqa: BLE001 - AI busy / out of quota: never crash, never post unchecked
                print(f"[main] preview check couldn't run: {e}")
                feedback.append("the AI check was unavailable (free quota used up)")
                break  # every model is out of quota: more attempts would fail the same way
            if problems:
                feedback += [f"visual: {p['issue']}" for p in problems][:6]
                print("[main] preview still has problems after repairs; starting a fresh video")
                continue
        (work / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))

        # 3. voice + full render + final gate (one repair-and-re-render allowed)
        words, durations, audio = _make_audio_and_spec(script, work, offline)
        for rnd in range(2):
            final, spec = _render_final(script, words, durations, audio, work, f"reel-{stamp}-{attempt}{'abc'[rnd]}")
            if not config.QA_ENABLED:
                return final, script, []
            from .qa import QAError, check_video, technical_checks
            if offline:
                bad = technical_checks(final, check_length=False)
                return (final if not bad else None), script, bad
            report = None
            for tries in range(2):  # a busy AI shouldn't throw away a finished video: wait and ask again once
                try:
                    report = check_video(final, script, spec, work / f"qa_report_{rnd}.json")
                    break
                except QAError as e:
                    print(f"[qa] the visual review couldn't run ({e}); {'retrying in 60s' if tries == 0 else 'giving up'}")
                    if tries == 0:
                        time.sleep(60)
            if report is None:
                feedback.append("the AI review was unavailable")
                break
            if report["pass"]:
                return final, script, []
            print(f"[main] final check failed: {report}")
            if report["technical"]:
                if rnd == 0 and left() > 25:  # sound/length problems: re-record the voice once
                    words, durations, audio = _make_audio_and_spec(script, work, offline)
                    continue
                feedback += [f"technical: {p}" for p in report["technical"]]
                break
            if rnd == 0 and left() > 25:
                try:
                    from .autofix import fix_scenes
                    if fix_scenes(script, report["visual"]):
                        continue  # narration unchanged, so the same voice still fits
                except Exception as e:  # noqa: BLE001 - AI busy: fall through to a fresh attempt / skip
                    print(f"[main] couldn't repair the video: {e}")
            feedback += [f"visual: {p['issue']}" for p in report["visual"]][:6]
            break
    return None, None, feedback


def run(upload: bool, offline: bool) -> int:
    import os
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    scheduled = os.environ.get("EVENT") == "schedule"
    if scheduled and not (config.IG_USER_ID and config.IG_ACCESS_TOKEN and config.GEMINI_API_KEY):
        print("[main] Instagram/Gemini secrets aren't set up yet; scheduled run does nothing until they are")
        return 0
    slot_run = scheduled or os.environ.get("SLOT_RUN") == "true"
    if slot_run and upload and not offline and slot_has_video(_latest_remote_history(), slot_start()):
        print(f"[main] the {slot_start():%H:%M} UTC slot already has a reel; nothing to do")
        return 0
    config.OUT_DIR.mkdir(parents=True, exist_ok=True)
    history = load_history()
    if upload and not offline and config.IG_ACCESS_TOKEN:  # fail fast (before using any Gemini quota) if the token died
        import requests
        try:
            r = requests.get(f"https://{config.IG_API}/{config.IG_API_VERSION}/{config.IG_USER_ID}",
                             params={"fields": "username", "access_token": config.IG_ACCESS_TOKEN}, timeout=30)
            if r.status_code != 200:
                raise RuntimeError(r.text[:200])
        except Exception as e:  # noqa: BLE001
            print(f"[main] Instagram token problem, not making a video: {e}")
            save_history(history + [{"date": stamp, "title": "(skipped)", "media_id": None, "qa": "fail",
                                     "problems": [f"instagram token invalid: {str(e)[:150]}"]}])
            return 0

    final, script, problems = make_checked_reel(stamp, history, offline)
    if offline:
        print(f"[main] offline test: {'ok' if final else 'FAILED ' + str(problems)}")
        return 0 if final else 1
    if not final:
        # Skipped slot: recorded in history (the owner is told by Claude's check-in), no failed run / email.
        save_history(history + [{"date": stamp, "title": "(skipped)", "media_id": None, "qa": "fail",
                                 "problems": problems[-10:]}])
        print(f"[main] no attempt passed the quality gate; skipping this slot. Problems: {problems}")
        return 0

    print(f"[main] video passed every check: {final}")
    entry = {"date": stamp, "title": script["title"], "category": script.get("category", ""),
             "media_id": None, "qa": "pass", "ending": script["scenes"][-1]["narration"],
             "voice_style": script.get("voice_style", ""), "music": script.get("music", ""),
             "format": script.get("format", ""), "look": script.get("look", ""), "sources": script.get("sources", [])}
    if upload and slot_run and slot_has_video(_latest_remote_history(), slot_start()):
        print("[main] another run posted this slot's reel meanwhile; not posting a duplicate")
        upload = False
        entry["skipped_duplicate"] = True
    if upload and scheduled and (m := _too_soon(_latest_remote_history())) is not None:
        print(f"[main] another run posted {m:.0f} min ago; not posting this late duplicate")
        upload = False
        entry["skipped_duplicate"] = True
    if upload:
        from .instagram import upload as ig_upload
        try:
            res = ig_upload(final, script)
            entry["media_id"], entry["permalink"] = res["media_id"], res.get("permalink", "")
            try:
                from . import engage
                engage.first_comment(res["media_id"], script)
                engage.reply_recent(history + [entry])
            except Exception as e:  # noqa: BLE001 - community extras never block a post
                print(f"[main] engagement skipped: {e}")
            print(f"[main] posted to Instagram: {entry['permalink'] or entry['media_id']}")
        except Exception as e:  # noqa: BLE001 - recorded for the check-in instead of a failed run
            entry["post_error"] = f"{type(e).__name__}: {str(e)[:300]}"
            print(f"[main] posting to Instagram FAILED: {entry['post_error']}")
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

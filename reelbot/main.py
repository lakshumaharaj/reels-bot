"""Make one reel end-to-end:  python -m reelbot.main [--no-upload] [--offline]"""
import argparse
import json
import os
import shutil
import subprocess
import tempfile
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import config
from .spec import normalize_script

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
    for h in sorted((h for h in history if h.get("media_id")), key=lambda h: h.get("posted_at") or h.get("date") or "",
                    reverse=True)[:1]:
        if h.get("media_id"):
            try:
                t = datetime.strptime(h.get("posted_at") or h["date"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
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


SLOT_GRACE_MIN = 20


def slot_start(now: datetime | None = None) -> datetime:
    """Start of the slot this run belongs to, UTC: the latest (post time - LEAD_MINUTES) at or before now.
    Runs start early so the reel is ready at the post time."""
    from datetime import timedelta
    # GitHub sometimes starts a scheduled run a few minutes EARLY (2 Dec: 09:16 for 09:22): such a run still belongs
    # to the slot it was started for, not to the one before it
    now = (now or datetime.now(timezone.utc)) + timedelta(minutes=SLOT_GRACE_MIN)
    lead = timedelta(minutes=config.LEAD_MINUTES)
    cands = []
    for day in (now.date() + timedelta(days=1), now.date(), (now - timedelta(days=1)).date()):
        for s in config.SLOTS_UTC:
            h, m = (int(x) for x in s.split(":"))
            dt = datetime(day.year, day.month, day.day, h, m, tzinfo=timezone.utc) - lead
            if dt <= now:
                cands.append(dt)
    return max(cands)


def wait_for_post_time(start: datetime) -> None:
    """A reel finished early waits until its slot's post time (at most LEAD_MINUTES), so posts land on time."""
    from datetime import timedelta
    post_at = start + timedelta(minutes=config.LEAD_MINUTES)
    wait = (post_at - datetime.now(timezone.utc)).total_seconds()
    if 0 < wait <= config.LEAD_MINUTES * 60 + 60:
        print(f"[main] reel ready early; waiting {wait / 60:.0f} min to post at {post_at:%H:%M} UTC")
        time.sleep(wait)


def slot_has_video(history: list[dict], start: datetime) -> bool:
    """Was a reel already posted for the slot that starts at `start`? Uses the time it was POSTED when known
    (always at or after the slot's start); older entries only have the time their run started, which can be a few
    minutes before the slot's start."""
    from datetime import timedelta
    for h in history:
        if not h.get("media_id"):
            continue
        try:
            if h.get("posted_at"):
                t = datetime.strptime(h["posted_at"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
            else:
                t = datetime.strptime(h["date"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc) + \
                    timedelta(minutes=SLOT_GRACE_MIN)
        except (KeyError, ValueError):
            continue
        if t >= start:
            return True
    return False


def _token_warning() -> None:
    """Warn (in the log and data/token_warning.json) when the Instagram token expires within 10 days: an expired
    token stops every post, and only the owner can make a new one."""
    import requests
    path = config.DATA_DIR / "token_warning.json"
    try:
        r = requests.get(f"https://{config.IG_API}/debug_token", timeout=30,
                         params={"input_token": config.IG_ACCESS_TOKEN, "access_token": config.IG_ACCESS_TOKEN})
        exp = int(((r.json() or {}).get("data") or {}).get("expires_at") or 0) if r.status_code == 200 else 0
    except Exception:  # noqa: BLE001 - not every token type can be inspected; never block a run over it
        return
    days = (exp - time.time()) / 86400 if exp else None
    if days is not None and days < 10:
        msg = f"the Instagram token expires in {days:.1f} days: make a new long-lived token and update IG_ACCESS_TOKEN"
        print(f"[main] WARNING: {msg}")
        path.write_text(json.dumps({"date": datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), "warning": msg}) + "\n")
    elif path.exists():
        path.unlink()


def _slot_already_tried(history: list[dict], start: datetime) -> bool:
    """Another run already made (and failed) an attempt at this slot (e.g. the backup timer after a failed run)."""
    for h in history:
        if h.get("media_id") or h.get("title") != "(skipped)":
            continue
        try:
            t = datetime.strptime(h["date"], "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
        except (KeyError, ValueError):
            continue
        if t + timedelta(minutes=SLOT_GRACE_MIN) >= start and not any(
                str(p).startswith(("posting is paused", "instagram token")) for p in h.get("problems") or []):
            return True
    return False


def mode3d() -> bool:
    """3D reels switched on (data/mode3d.json {"reels": true})? Then the 2D slot run is only the fallback."""
    try:
        return bool(json.loads((config.DATA_DIR / "mode3d.json").read_text()).get("reels"))
    except (FileNotFoundError, ValueError, OSError):
        return False


def wait_for_3d(start: datetime) -> None:
    """3D mode: the slot's 3D run (blender3d.yml) makes the reel. Wait while it works (it posts by itself); if it
    finishes without posting, or never shows up, this run makes the normal 2D reel."""
    import requests
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (repo and token):
        return
    H = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
    t0, seen = time.time(), False
    while time.time() - t0 < (config.LEAD_MINUTES + 15) * 60:   # a finished 3D reel waits for its post time
        try:
            runs = requests.get(f"https://api.github.com/repos/{repo}/actions/workflows/blender3d.yml/runs",
                                headers=H, params={"branch": "main", "per_page": 5}, timeout=30).json()
        except Exception as e:  # noqa: BLE001
            print(f"[main] couldn't check the 3D run ({e}); making the 2D reel")
            return
        mine = [r for r in runs.get("workflow_runs", [])
                if datetime.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
                >= start - timedelta(minutes=75)]   # the 3D run starts 1 h before this one
        active = [r for r in mine if r.get("status") in ("queued", "in_progress", "waiting", "pending")]
        if active:
            seen = True
            print(f"[main] the slot's 3D reel is being made (run {active[0]['id']}); waiting")
        elif mine or seen:
            print("[main] the 3D run finished" + ("" if slot_has_video(_latest_remote_history(), start) else
                                                  " without posting; making the 2D reel instead"))
            return
        elif time.time() - t0 > 25 * 60:
            print("[main] no 3D run started for this slot; making the 2D reel")
            return
        if slot_has_video(_latest_remote_history(), start):
            return
        time.sleep(120)


def _repeat_allowed() -> bool:
    """A second run for the same slot may only spend requests that today's later slots don't need."""
    from . import budget
    if budget.slot_can_try_again("main"):
        return True
    if budget.switch_to_backup():
        print("[budget] this slot was already tried; the main key's requests are kept for today's later slots")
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
            "performance": notes, "best": best}


def _visual_review(final, spec, script, words, durations, audio, work, name):
    """Agent 4b: contact sheet -> AI look at every line -> one 'fix the pictures only' rewrite -> re-render with the
    same voice. The redrawn reel is used only if it passes the free technical checks."""
    from .agents import assembly, assets, review
    from .agents import qa as qa_agent
    bad = review.review(final, spec, work)
    if not bad:
        return final, spec, script, audio
    fixed = review.fix_pictures(script, bad)
    if not fixed:
        return final, spec, script, audio
    new_objs = {k: v for k, v in (fixed.get("objects") or {}).items() if k not in (script.get("drawn") or {})}
    fixed["drawn"] = dict(script.get("drawn") or {})
    if new_objs:
        from .draw import draw_objects
        fixed["drawn"].update(draw_objects(new_objs))
    from .spec import prune_undrawn
    prune_undrawn(fixed, fixed["drawn"])
    audio2 = assets.remix(fixed, words, durations, work, script.get("_voice") or audio)
    final2, spec2 = assembly.build(fixed, words, durations, audio2, work, name + "-v2")
    if qa_agent.basic(final2, spec2):
        print("[main] the redrawn reel failed the basic checks; keeping the first one")
        return final, spec, script, audio
    print(f"[main] using the visually fixed reel ({len(bad)} line(s) redrawn)")
    (work / "script.json").write_text(json.dumps(fixed, indent=2, ensure_ascii=False))
    return final2, spec2, fixed, audio2


def make_checked_reel(stamp: str, history: list[dict], offline: bool) -> tuple[Path | None, dict | None, list[str]]:
    """Runs the six agents in order (see reelbot/agents): ideation -> audit -> assets -> assembly -> qa.
    (publish runs in run().) Returns (video, script, problems); video is None if no attempt passed the gate."""
    from .agents import assembly, assets, audit, ideation
    from .agents import qa as qa_agent
    t_start = time.time()
    left = lambda: config.TIME_BUDGET_MIN - (time.time() - t_start) / 60  # noqa: E731
    feedback: list[str] = []
    previous = [h["title"] for h in history] + ([] if offline else _sister_titles())
    style = _pick_style(history, offline)
    reserve_run = os.environ.get("RESERVE_FILL") == "true"
    demo_cfg = json.loads(os.environ.get("DEMO") or "{}")   # test runs only (never set on main)
    demo_script = demo_cfg.get("script_file")
    if demo_script:   # a hand-written demo script: no AI writing or AI checks, so it works even without quota
        config.QA_ENABLED = False
        offline_budget = True
    else:
        offline_budget = False
    max_attempts = 1 if offline else (2 if reserve_run else config.MAX_ATTEMPTS)  # a spare run tries at most 2 ideas
    # checkpoints (slot runs): a reel is saved after each stage; Google busy -> wait 25 min, continue the SAME reel
    from . import checkpoint
    use_ck = os.environ.get("USE_CHECKPOINT") == "true" and not offline and not reserve_run
    resume = checkpoint.load() if use_ck else None
    if resume and int(resume.get("tries", 0)) >= checkpoint.MAX_TRIES:
        print(f"[checkpoint] '{resume['script'].get('title')}' had {resume['tries']} tries; dropping it")
        checkpoint.clear()
        resume = None
    if resume:
        # this run is a try too, even if it is later cut off by the time limit (counted before any work starts)
        resume["tries"] = int(resume.get("tries", 0)) + 1
        checkpoint.save(resume)
        print(f"[checkpoint] continuing the saved reel '{resume['script'].get('title')}' from stage "
              f"'{resume.get('stage')}' (try {resume['tries']})")
    busy_tries, carry = 0, []

    def busy_retry(state: dict, files: dict | None = None) -> bool:
        """Google was busy: save the reel; wait 25 min and continue it, while this slot has tries and time left."""
        nonlocal busy_tries, resume
        if not use_ck:
            return False
        state = dict(state, tries=int(state.get("tries", 0)) + 1)
        checkpoint.save(state, files)
        if busy_tries >= checkpoint.TRIES_PER_SLOT or state["tries"] >= checkpoint.MAX_TRIES or \
                left() < checkpoint.BUSY_WAIT_MIN + 35:
            print("[checkpoint] no more tries for this reel in this slot; the next slot continues it")
            carry.append(True)
            return False
        busy_tries += 1
        print(f"[main] Google is busy; waiting {checkpoint.BUSY_WAIT_MIN} min, then continuing the same reel "
              f"(try {busy_tries + 1} of {checkpoint.TRIES_PER_SLOT + 1} in this slot)")
        time.sleep(checkpoint.BUSY_WAIT_MIN * 60)
        from .script_gen import _busy_until
        _busy_until.clear()
        resume = state
        return True

    def is_busy(e) -> bool:
        # Google overloaded (503/500/timeouts), not out of quota: worth waiting and continuing the same reel
        t = str(e).lower()
        return "used up" not in t and "per-day" not in t and any(
            k in t for k in ("busy", "http 500", "http 502", "http 503", "http 504", "timeout", "overloaded"))

    attempt = 0
    while attempt < max_attempts:
        attempt += 1
        if attempt > 1 and left() < 40:
            feedback.append("ran out of time for another attempt")
            break
        if not offline and not offline_budget:
            from . import budget
            from .script_gen import _models
            if budget.key_used_up(_models()[:6]):  # Google said so earlier today: send nothing more on this key
                print(f"[budget] every model's daily limit is used up on the {budget.key_name()} key today; "
                      f"no request sent" + ("; the next reserve window tries again" if reserve_run else ""))
                if not reserve_run and budget.switch_to_backup(need_reel=False):
                    pass
                else:
                    feedback.append("daily AI limit used up")
                    break
            if budget.too_busy():
                print("[budget] Google stayed busy in this run; stopping so the key keeps its requests for later")
                feedback.append("Google stayed busy")
                break
            if reserve_run and not budget.can_start_reel(keep=budget.REEL_COST):
                # spares never eat the test key's last reel's worth (it backs up the slots)
                print(f"[budget] test key has {budget.left()} requests left today; no spare attempt now")
                feedback.append("daily request budget reached")
                break
            if not reserve_run and not budget.can_start_reel() and config.GEMINI_KEY_NAME != "test":
                print(f"[budget] the {budget.key_name()} key has {budget.left()} requests left today")
                budget.switch_to_backup()
            if not reserve_run and attempt > 1 and config.GEMINI_KEY_NAME == "main" and not budget.slot_can_try_again():
                # another try would eat the share of a later slot today: use the backup key if it can spare it
                if budget.switch_to_backup():
                    print("[budget] the main key's requests are kept for today's later slots")
                else:
                    print(f"[budget] main key: {budget.left()} requests left, kept for today's "
                          f"{budget.later_slots_today()} later slot(s); no more tries for this slot")
                    feedback.append("requests kept for later slots")
                    break
            print(f"[budget] {config.GEMINI_KEY_NAME} key: {budget.used()} requests used today, {budget.left()} left")
        work = config.OUT_DIR / f"{stamp}-try{attempt}"
        work.mkdir(parents=True, exist_ok=True)
        print(f"\n[main] ===== attempt {attempt}/{max_attempts} ({left():.0f} min left) =====")

        # agents 1+2: topic & hook, then the script & statement audit
        idea = None
        stage = "script"
        if resume and (resume.get("stage") == "idea" or not (resume.get("script") or {}).get("scenes")):
            # saved before any script was written (Google was busy): write the SAME idea now. (Using the saved
            # "script", which is only a title, crashed with KeyError 'scenes' on 3-4 Dec.)
            carried_idea = resume.get("idea")
            resume = None
        else:
            carried_idea = None
        if resume:  # continue the saved reel (no requests spent again on what is already done)
            script, idea, stage = resume["script"], resume.get("idea"), resume.get("stage", "script")
            ck_state = {k: v for k, v in resume.items() if not k.startswith("_")}
        elif offline:
            script = normalize_script(json.loads(json.dumps(SAMPLE_SCRIPT)))
        elif demo_script:
            script = normalize_script(json.loads((config.ROOT / demo_script).read_text()))
        else:
            try:
                demo = json.loads(os.environ.get("DEMO") or "{}")   # test runs only: a fixed idea / 3D background
                idea = carried_idea or (demo.get("idea") and {"format": "classic", **demo["idea"]}) or \
                    ideation.next_idea(previous, style["performance"],
                                                          avoid_formats=[h.get("format") for h in history[-2:]],
                                                          from_end=os.environ.get("RESERVE_FILL") == "true")
                print(f"[ideas] this slot: {idea.get('title') or idea['topic']} ({idea.get('format')})")
                fmt = idea.get("format") if idea.get("format") in config.FORMATS else style["format"]
                script = ideation.write(idea, previous, feedback, [h["ending"] for h in history if h.get("ending")],
                                        config.FORMATS[fmt].format(best=style.get("best") or "our best video"),
                                        style["performance"])
                script["format"], script["look"] = fmt, style["look"]
                if demo.get("bg3d"):
                    for sc in script["scenes"]:
                        sc["background"] = demo["bg3d"]
                script, problems = audit.audit(script)
            except Exception as e:  # noqa: BLE001 - e.g. Gemini down / out of quota, unusable draft
                print(f"[main] script writing failed: {e}")
                feedback.append(f"script writing failed: {str(e)[:150]}")
                if is_busy(e) and idea and busy_retry({"stage": "idea", "script": {"title": idea.get("title")},
                                                       "idea": idea, "tries": 0}):
                    attempt -= 1
                    resume = None  # nothing written yet: the same idea is taken again from the plan
                    continue
                if reserve_run and ("used up" in str(e) or "busy" in str(e)):
                    break  # the AI is unavailable on the test key: another idea would fail the same way (and cost)
                continue
            if problems:
                feedback += problems
                if any(p.startswith(("safety", "fact-check", "quality")) for p in problems):
                    # a bad premise, or a topic that stayed unfunny after a punch-up, is not tried again:
                    # the next attempt takes a different idea from the plan
                    ideation.drop(idea, problems[0])
                continue
        print(f"[main] script: {script['title']} ({len(script['scenes'])} scenes, star: {script.get('star')})")
        if not resume:
            ck_state = {"stage": "script", "script": script, "idea": idea, "tries": 0}
            if use_ck:
                checkpoint.save(ck_state)

        # agent 3a: drawn objects + preview stills + repair loop (cheap: seconds per round)
        if not offline and stage == "script":
            try:
                problems = assets.visuals(script, work)
            except Exception as e:  # noqa: BLE001 - never crash, never post unchecked
                from .script_gen import ScriptError
                if isinstance(e, ScriptError) and "busy" in str(e) and "used up" not in str(e):
                    # Google is busy right now: the preview is only an early check; the final quality gate still
                    # looks at the finished video before anything is posted
                    print(f"[main] preview check couldn't run (Google busy); the final quality gate still checks the reel")
                    problems = []
                elif isinstance(e, ScriptError):  # every model is out of quota: more attempts would fail the same way
                    print(f"[main] preview check couldn't run: {e}")
                    feedback.append("the AI check was unavailable (free quota used up)")
                    break
                else:
                    # a bug, not the AI: log it fully, and let the final quality gate judge the finished reel instead
                    import traceback
                    traceback.print_exc()
                    print(f"[main] preview check hit an error ({type(e).__name__}: {e}); the final visual check still runs")
                    problems = []
            ai_left = {p.get("scene") for p in problems if p.get("by") != "code"}
            if problems and not any(p.get("by") == "code" for p in problems) and \
                    len(ai_left) <= max(3, len(script["scenes"]) // 3):
                # a few frames the preview AI still doubts: the finished video's own check (with up to 2 rounds of
                # scene fixes) decides, instead of throwing away a written, audited script (8 Dec 2026: three
                # reels were thrown away like this and the day's AI limit ran out before a reel was finished)
                print(f"[main] preview: {len(ai_left)} frame(s) still doubtful; the final check decides")
                feedback += [f"preview (kept): {p['issue']}" for p in problems][:3]
                problems = []
            if problems:
                feedback += [f"visual: {p['issue']}" for p in problems][:6]
                print("[main] preview still has problems after repairs; starting a fresh video")
                if idea:  # an idea whose pictures keep failing is dropped (4-7 Dec: one idea failed ~10 slots)
                    ideation.failed(idea, f"visual: {problems[0].get('issue', '')}")
                resume = None
                if use_ck:
                    checkpoint.clear()
                continue
            ck_state = dict(ck_state, stage="visuals", script=script)
            if use_ck:
                checkpoint.save(ck_state)
        (work / "script.json").write_text(json.dumps(script, indent=2, ensure_ascii=False))

        # agent 3b: voice + sound; agent 4: render + loudness + manifest; agent 5: pre-publish QA
        try:
            if resume and stage == "voice" and Path(resume.get("_dir") or "/nonexistent", "voice.wav").exists():
                words, durations = resume["words"], resume["durations"]
                voice = work / "voice.wav"
                shutil.copy(Path(resume["_dir"], "voice.wav"), voice)
                script["_voice"] = str(voice)
                audio = assets.remix(script, words, durations, work, str(voice))
                print("[checkpoint] using the saved voice")
            else:
                words, durations, audio = assets.audio(script, work, offline)
                ck_state = dict(ck_state, stage="voice", script=script, words=words, durations=durations)
                if use_ck and script.get("_voice"):
                    vdir = Path(tempfile.mkdtemp(prefix="voice-"))
                    shutil.copy(script["_voice"], vdir / "voice.wav")
                    ck_state["_dir"] = str(vdir)
                    checkpoint.save(ck_state, {"voice.wav": vdir / "voice.wav"})
            resume = None
            from . import tts
            if not offline and config.VOICE_ENGINE == "gemini" and tts.last_engine != "gemini" \
                    and (reserve_run or os.environ.get("HAS_RESERVE") == "1"):
                # every reel has the same Gemini voice: a spare is never made with the stand-in voice, and a slot with
                # a spare ready posts the spare instead of a reel in a different voice
                print("[main] the Gemini voice is unavailable right now; not making this reel with a different voice")
                feedback.append("Gemini voice unavailable")
                break
            for rnd in range(3):   # 1 render + up to 2 rounds of scene fixes on the finished video
                name = f"reel-{stamp}-{attempt}{'abc'[rnd]}"
                final, spec = assembly.build(script, words, durations, audio, work, name)
                if not config.QA_ENABLED:
                    return final, script, []
                if not offline and rnd == 0 and left() > 30:
                    # visual self-review: does every frame show what is being said? Fix the pictures once if not.
                    try:
                        final, spec, script, audio = _visual_review(final, spec, script, words, durations, audio, work, name)
                    except Exception as e:  # noqa: BLE001 - the review must never cost the slot its reel
                        print(f"[main] visual review skipped: {type(e).__name__}: {str(e)[:160]}")
                from .qa import QAError, technical_checks
                if offline:
                    bad = qa_agent.basic(final, spec) + technical_checks(final, check_length=False)
                    return (final if not bad else None), script, bad
                report = None
                for tries in range(3):  # a busy AI shouldn't throw away a finished video: wait and ask again
                    try:
                        report = qa_agent.check(final, script, spec, work / f"qa_report_{rnd}.json")
                        break
                    except QAError as e:
                        last = tries == 2 or left() < 12 or "used up" in str(e)
                        print(f"[qa] the visual review couldn't run ({e}); {'giving up' if last else 'asking again in 2 min'}")
                        if last:
                            break
                        time.sleep(120)
                if report is None:
                    feedback.append("the AI review was unavailable")
                    if ck_state.get("stage") == "voice" and \
                            busy_retry(ck_state, {"voice.wav": Path(ck_state.get("_dir", "/x"), "voice.wav")}):
                        attempt -= 1
                        break  # leaves the render loop; the while loop continues the same reel from its voice
                    qa_agent.quarantine(final, "AI review unavailable")
                    break
                if report["pass"]:
                    if idea:
                        ideation.mark_used(idea, script["title"])
                    if use_ck:
                        checkpoint.clear()
                    return final, script, []
                print(f"[main] final check failed: {report}")
                qa_agent.quarantine(final, "; ".join(str(x) for x in (report["technical"] + report["visual"]))[:300])
                if report["technical"]:
                    if rnd == 0 and left() > 25:  # sound/length problems: re-record the voice once
                        words, durations, audio = assets.audio(script, work, offline)
                        continue
                    feedback += [f"technical: {p}" for p in report["technical"]]
                    break
                if rnd < 2 and left() > 25:
                    try:
                        from .autofix import fix_scenes
                        if fix_scenes(script, report["visual"]):
                            continue  # narration unchanged, so the same voice still fits
                    except Exception as e:  # noqa: BLE001 - AI busy: fall through to a fresh attempt / skip
                        print(f"[main] couldn't repair the video: {e}")
                feedback += [f"visual: {p['issue']}" for p in report["visual"]][:6]
                if idea and report["visual"]:
                    ideation.failed(idea, f"visual: {report['visual'][0].get('issue', '')}")
                break
        except Exception as e:  # noqa: BLE001 - a crash in voice/render/checks costs this try, never the slot
            import traceback
            traceback.print_exc()
            print(f"[main] this try hit an error ({type(e).__name__}: {str(e)[:200]}); trying again if time allows")
            feedback.append(f"error: {type(e).__name__}: {str(e)[:120]}")
            continue
    if use_ck and not carry:  # failed for another reason than a busy Google: nothing worth carrying to the next slot
        checkpoint.clear()
    return None, None, feedback


def fill_reserve(stamp: str, history: list[dict]) -> int:
    """Reserve run (TEST key): make a fully checked reel and store it for a slot that can't make its own."""
    from . import reserve
    try:
        n = reserve.count()
    except Exception as e:  # noqa: BLE001
        print(f"[reserve] can't reach the reserve: {e}")
        return 0
    if n >= reserve.KEEP:
        print(f"[reserve] {n} reels already in reserve; nothing to do")
        return 0
    from .agents.publish import metadata
    t0 = time.time()
    made = 0
    while n < reserve.KEEP and made < 1:  # one fully checked spare per reserve run (two windows a day)
        made += 1
        if time.time() - t0 > 70 * 60:  # the job has a 3-hour limit: leave the rest for the next reserve run
            print("[reserve] out of time for another reel; the next reserve run tops it up")
            break
        t = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
        final, script, problems = make_checked_reel(t, history, offline=False)
        if not final:
            print(f"[reserve] no reel passed the checks this time: {problems[-5:]}")
            break
        script.update(metadata(script))
        try:
            n = reserve.save(final, script, t)
        except Exception as e:  # noqa: BLE001 - GitHub unreachable 3 times: keep the file in the run's artifacts
            print(f"[reserve] {e}; the finished reel is in this run's files")
            break
        history = history + [{"date": t, "title": script["title"], "format": script.get("format", ""),
                              "look": script.get("look", ""), "ending": script["scenes"][-1]["narration"]}]
    return 0


def start_reserve_refill() -> None:
    """A reserve reel was just used: start a reserve run now (TEST key) so the next slot is covered again."""
    import requests
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (repo and token):
        return
    try:
        r = requests.post(f"https://api.github.com/repos/{repo}/actions/workflows/reels.yml/dispatches", timeout=30,
                          headers={"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"},
                          json={"ref": "main", "inputs": {"upload": True, "mode": "reserve"}})
        print(f"[reserve] refill started (HTTP {r.status_code})" if r.status_code < 300 else
              f"[reserve] couldn't start a refill: HTTP {r.status_code} {r.text[:200]}")
    except Exception as e:  # noqa: BLE001
        print(f"[reserve] couldn't start a refill: {e}")


def run(upload: bool, offline: bool) -> int:
    import os
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    reserve_fill = os.environ.get("RESERVE_FILL") == "true"
    scheduled = os.environ.get("EVENT") == "schedule" and not reserve_fill  # the reserve run is not a slot
    if scheduled and not (config.IG_USER_ID and config.IG_ACCESS_TOKEN and config.GEMINI_API_KEY):
        print("[main] Instagram/Gemini secrets aren't set up yet; scheduled run does nothing until they are")
        return 0
    slot_run = scheduled or os.environ.get("SLOT_RUN") == "true"
    pause = os.environ.get("PAUSE_UNTIL", "").strip()  # repo variable, e.g. 2026-12-02T08:00Z: no slot runs before it
    if (slot_run or reserve_fill) and pause and not offline:
        try:
            until = datetime.fromisoformat(pause.replace("Z", "+00:00"))
            if datetime.now(timezone.utc) < until:
                print(f"[main] posting is paused until {until:%Y-%m-%d %H:%M} UTC (AI limits refill); nothing to do")
                return 0
        except ValueError:
            print(f"[main] ignoring a bad PAUSE_UNTIL value: {pause}")
    if slot_run and upload and not offline and not reserve_fill and mode3d() and \
            os.environ.get("REPLACEMENT") != "true":
        wait_for_3d(slot_start())   # 3D reels: this run is the fallback (it starts only if the 3D reel didn't post)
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
            _token_warning()
        except Exception as e:  # noqa: BLE001
            print(f"[main] Instagram token problem, not making a video: {e}")
            save_history(history + [{"date": stamp, "title": "(skipped)", "media_id": None, "qa": "fail",
                                     "problems": [f"instagram token invalid: {str(e)[:150]}"]}])
            return 0

    if reserve_fill and not offline:
        return fill_reserve(stamp, history)
    has_reserve = False
    if upload and not offline and os.environ.get("GH_TOKEN"):
        from . import reserve
        try:
            has_reserve = reserve.count() > 0
        except Exception as e:  # noqa: BLE001
            print(f"[main] couldn't check the reserve: {e}")
        if has_reserve and slot_run:  # with a reserve reel ready, never post much later than the slot time
            config.TIME_BUDGET_MIN = min(config.TIME_BUDGET_MIN, config.LEAD_MINUTES + 40)
        if has_reserve:
            os.environ["HAS_RESERVE"] = "1"
        print(f"[main] reserve reel available: {has_reserve}")

    final, script, problems = None, None, []
    replacement = os.environ.get("REPLACEMENT") == "true"  # a missed slot's replacement: a ready spare goes first
    repeat = slot_run and not offline and _slot_already_tried(_latest_remote_history(), slot_start())
    if (replacement or repeat) and has_reserve:
        print("[main] this slot was already tried; posting a ready reserve reel instead of spending more requests")
        from . import reserve
        got = reserve.take([h.get("title", "") for h in _latest_remote_history()])
        if got:
            final, script = got
            script["from_reserve"] = True
            start_reserve_refill()
    if final:
        pass
    elif repeat and not offline and not _repeat_allowed():
        problems = ["this slot was already tried; the main key's requests are kept for today's later slots"]
        print(f"[main] {problems[0]}")
    else:
        try:
            final, script, problems = make_checked_reel(stamp, history, offline)
        except Exception as e:  # noqa: BLE001 - an unexpected crash must still leave the spare reel as a way out
            import traceback
            traceback.print_exc()
            problems = [f"error: {type(e).__name__}: {str(e)[:200]}"]
            print(f"[main] making the reel crashed ({problems[0]}); falling back to the reserve")
    if offline:
        print(f"[main] offline test: {'ok' if final else 'FAILED ' + str(problems)}")
        return 0 if final else 1
    if not final and upload and os.environ.get("GH_TOKEN"):  # a spare may have been stored while this run worked
        from . import reserve
        got = reserve.take([h.get("title", "") for h in _latest_remote_history()])
        if got:
            print(f"[main] this slot's own reel couldn't be made ({problems[-3:]}); posting a reserve reel instead")
            final, script = got
            script["from_reserve"] = True
            start_reserve_refill()  # make a new spare straight away (in its own queue, on the TEST key)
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
             "format": script.get("format", ""), "look": script.get("look", ""), "sources": script.get("sources", []),
             "star": script.get("star", ""), **({"from_reserve": True} if script.get("from_reserve") else {})}
    if upload and slot_run and slot_has_video(_latest_remote_history(), slot_start()):
        print("[main] another run posted this slot's reel meanwhile; not posting a duplicate")
        upload = False
        entry["skipped_duplicate"] = True
    if upload and scheduled and (m := _too_soon(_latest_remote_history())) is not None:
        print(f"[main] another run posted {m:.0f} min ago; not posting this late duplicate")
        upload = False
        entry["skipped_duplicate"] = True
    if upload and slot_run:
        wait_for_post_time(slot_start())
        if slot_has_video(_latest_remote_history(), slot_start()):
            print("[main] another run posted this slot's reel while we waited; not posting a duplicate")
            upload = False
            entry["skipped_duplicate"] = True
    if upload:
        from .agents import publish
        try:
            publish.post(final, script, history, entry)
            entry["title"] = script["title"]
            if entry.get("media_id"):
                entry["posted_at"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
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

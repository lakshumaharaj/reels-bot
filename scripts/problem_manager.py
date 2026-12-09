"""Agent 8 - Problem Manager (owner, 7 Dec 2026): finds and fixes the bot's problems on its own, every hour.

It reads the last day's runs and skipped slots, recognises each problem and applies the known fix:
- a model Google retired (404 "no longer available")    -> never asked again (data/retired_models.json);
- a code error while continuing a saved half-made reel     -> the saved reel is cleared, the next try starts fresh;
- no spare reel in stock                                    -> a spare-reel run is started (TEST key, own queue);
- a slot that no run handled 50+ min after its start        -> its slot run is started (same rules as the watchdog);
- a run stuck in the queue/running far past its time limit -> cancelled, so the queue moves again.
What only the owner can fix (an expired Instagram token) or a new kind of code error is written to
data/incidents.json with an AI diagnosis (TEST key, at most 2 requests a run, only for problems not seen before).
data/health.json: the last 24 h at a glance (posted vs planned, spares, keys, open problems, what was fixed).
It never posts, never changes code or secrets, and never uses the main key.

    python scripts/problem_manager.py
"""
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelbot import config  # noqa: E402

REPO, TOKEN = os.environ.get("GITHUB_REPOSITORY", "lakshumaharaj/reels-bot"), os.environ.get("GH_TOKEN", "")
API = f"https://api.github.com/repos/{REPO}"
H = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}
INCIDENTS = config.DATA_DIR / "incidents.json"
HEALTH = config.DATA_DIR / "health.json"
RETIRED = config.DATA_DIR / "retired_models.json"
NOW = datetime.now(timezone.utc)
DRY = os.environ.get("DRY_RUN") == "1"   # tests: look and report, change nothing

# (kind, pattern, what it means / what the owner must do)
RULES = [
    ("owner", r"instagram token (?:invalid|problem)[^\n\"']{0,160}|Error validating access token[^\n\"']{0,120}|"
              r"the Instagram token expires in [\d.]+ days",
     "Instagram login: make a new long-lived token and update the IG_ACCESS_TOKEN secret (only the owner can)"),
    ("retired", r"models/([\w.-]+) is no longer available", "Google retired this model"),
    ("code_bug", r"(?:KeyError|TypeError|AttributeError|IndexError|NameError|UnboundLocalError|ZeroDivisionError|"
                 r"JSONDecodeError)[:(][^\n\"']{0,140}", "a code error"),
    ("post_failed", r"posting to Instagram FAILED: [^\n\"']{0,160}", "Instagram refused the upload"),
    ("quota", r"daily AI limit used up|every model's DAILY limit is used up[^\n\"']{0,60}", "Google's daily free limit ran out"),
    ("busy", r"HTTP 50[0234]|Google (?:stayed )?busy", "Google's servers were overloaded"),
]
FIXABLE = {"retired", "code_bug"}


def _load(path, default):
    try:
        return json.loads(path.read_text())
    except (FileNotFoundError, ValueError):
        return default


def _save(path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")


def _t(stamp: str):
    try:
        return datetime.strptime(stamp, "%Y%m%d-%H%M%S").replace(tzinfo=timezone.utc)
    except (TypeError, ValueError):
        return None


def _gh(path: str, **params):
    r = requests.get(f"{API}/{path}", headers=H, params=params, timeout=30)
    r.raise_for_status()
    return r.json()


def _only_3d() -> bool:
    """Owner, 9 Dec 2026: only 3D videos - no 2D slot runs and no 2D spares are ever started."""
    try:
        return bool(json.loads((config.DATA_DIR / "mode3d.json").read_text()).get("only_3d"))
    except (OSError, ValueError):
        return False


def _dispatch(inputs: dict) -> int:
    if _only_3d():
        print(f"[problems] 3D-only mode: not starting a 2D run {inputs}")
        return 0
    if DRY:
        print(f"[problems] (dry run) would start: {inputs}")
        return 0
    r = requests.post(f"{API}/actions/workflows/reels.yml/dispatches", headers=H, timeout=30,
                      json={"ref": "main", "inputs": inputs})
    return r.status_code


def _history() -> list[dict]:
    try:
        out = subprocess.run(["git", "show", "origin/main:data/history.json"], capture_output=True, text=True,
                             check=True, cwd=config.ROOT).stdout
        return json.loads(out)
    except Exception:  # noqa: BLE001
        return _load(config.HISTORY_FILE, [])


def classify(text: str) -> list[tuple[str, str, str]]:
    """[(kind, detail, meaning)] for every known problem in a log / problem list (each kind once)."""
    found = []
    for kind, rx, meaning in RULES:
        m = re.search(rx, text)
        if m:
            found.append((kind, (m.group(1) if m.groups() else m.group(0)).strip()[:200], meaning))
    return found


def _traceback(log: str, detail: str) -> str:
    """The traceback that ends in this error (for the auto-fix), or ''."""
    clean = re.sub(r"^.*?\d{4}-\d\d-\d\dT[\d:.]+Z ", "", log, flags=re.M)  # drop GitHub's log prefixes
    at = clean.find(detail[:60])
    start = clean.rfind("Traceback (most recent call last)", 0, at if at >= 0 else len(clean))
    return clean[start:at + 400][-4000:] if start >= 0 and at >= 0 else ""


def _find_traceback(detail: str) -> str:
    """Search the last day's video runs (they catch errors, so they 'succeed') for this error's traceback."""
    try:
        for run in _gh("actions/workflows/reels.yml/runs", branch="main", per_page=15).get("workflow_runs", []):
            log = subprocess.run(["gh", "run", "view", str(run["id"]), "-R", REPO, "--log"], capture_output=True,
                                 text=True, timeout=120).stdout
            if detail[:60] in log:
                tb = _traceback(log, detail)
                if tb:
                    return tb
    except Exception as e:  # noqa: BLE001
        print(f"[problems] couldn't search the logs: {str(e)[:100]}")
    return ""


def _dispatch_fix(inputs: dict) -> int:
    if DRY:
        print(f"[problems] (dry run) would start the auto-fix: {inputs}")
        return 0
    r = requests.post(f"{API}/actions/workflows/auto-fix.yml/dispatches", headers=H, timeout=30,
                      json={"ref": "main", "inputs": inputs})
    return r.status_code


def _diagnose(kind: str, detail: str, context: str) -> str:
    """One AI request (TEST key) that explains a NEW problem and the likely fix, for the owner / Claude."""
    try:
        from reelbot import budget
        from reelbot.script_gen import _gemini
        if budget.left() < budget.REEL_COST + 2:
            return ""
        res = _gemini("You maintain an automated Python bot that makes Instagram reels with Gemini and posts them. "
                      f"It hit this problem ({kind}): {detail}\nContext from the run:\n{context[-3000:]}\n\n"
                      'In plain words, give the likely cause and the fix. Return ONLY JSON: '
                      '{"cause": "one sentence", "fix": "one or two sentences"}', 0.2, tag="problems", light=True)
        return f"{res.get('cause', '')} Fix: {res.get('fix', '')}".strip() if isinstance(res, dict) else ""
    except Exception as e:  # noqa: BLE001
        print(f"[problems] no AI diagnosis: {str(e)[:120]}")
        return ""


def main() -> int:
    actions: list[str] = []
    incidents = _load(INCIDENTS, [])
    history = _history()
    day_ago = NOW - timedelta(hours=24)
    recent = [h for h in history if (_t(h.get("date")) or NOW - timedelta(days=9)) >= day_ago]

    # 1. what went wrong in the last 24 h (skipped slots and failed posts)
    seen_now: dict[tuple, dict] = {}
    for h in recent:
        text = " | ".join(str(p) for p in (h.get("problems") or [])) + " " + str(h.get("post_error") or "")
        for kind, detail, meaning in classify(text):
            p = seen_now.setdefault((kind, detail), {"kind": kind, "detail": detail, "meaning": meaning, "count": 0,
                                                     "context": text})
            p["count"] += 1
            p["latest"] = max(filter(None, [p.get("latest"), _t(h.get("date"))]), default=None)
    try:  # crashed runs too (a crash leaves no history entry)
        for run in _gh("actions/runs", branch="main", per_page=30).get("workflow_runs", []):
            created = datetime.strptime(run["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
            if run.get("conclusion") == "failure" and created >= day_ago:
                log = subprocess.run(["gh", "run", "view", str(run["id"]), "-R", REPO, "--log-failed"],
                                     capture_output=True, text=True, timeout=120).stdout[-20000:]
                for kind, detail, meaning in classify(log):
                    p = seen_now.setdefault((kind, detail), {"kind": kind, "detail": detail, "meaning": meaning,
                                                             "count": 0, "context": log[-3000:]})
                    p["count"] += 1
                    p["latest"] = max(filter(None, [p.get("latest"), created]), default=None)
    except Exception as e:  # noqa: BLE001
        print(f"[problems] couldn't read the runs: {str(e)[:120]}")

    runs = _gh("actions/workflows/reels.yml/runs", branch="main", per_page=20).get("workflow_runs", [])
    active = [r for r in runs if r.get("status") in ("queued", "in_progress", "waiting", "pending")]

    # 2. fixes for what we know how to fix
    retired = set(_load(RETIRED, []))
    for (kind, detail), p in seen_now.items():
        if kind == "retired":
            if detail not in retired:
                retired.add(detail)
                _save(RETIRED, sorted(retired))
                actions.append(f"retired model {detail}: never asked again")
            p["status"] = "fixed"   # already on the list: nothing left to do
        elif kind == "code_bug" and not active:
            # the saved half-made reel is cleared only if it was saved before the error (a newer one is fine)
            from reelbot import checkpoint
            ck = checkpoint.load()
            if ck and p.get("latest") and float(ck.get("saved_at", 0)) <= p["latest"].timestamp() + 300:
                if not DRY:
                    checkpoint.clear()
                actions.append(f"code error '{detail[:60]}': cleared the saved half-made reel so the next try starts fresh")  # stays open: the auto-fix still fixes the code

    # 3. spare reels: keep at least one in stock (a spare covers any slot that can't make its own reel)
    try:
        from reelbot import reserve
        spares = reserve.count()
    except Exception as e:  # noqa: BLE001
        print(f"[problems] couldn't count the spares: {e}")
        spares = -1
    health = _load(HEALTH, {})
    last_spare = _t(health.get("spare_requested", ""))
    from reelbot import budget as _b
    if spares == 0 and not active and (not last_spare or NOW - last_spare > timedelta(hours=5)) \
            and _b.can_start_reel("test", keep=_b.REEL_COST):   # the spare run needs a reel's worth + its reserve
        code = _dispatch({"upload": True, "mode": "reserve"})
        actions.append(f"no spare reel in stock: started a spare-reel run on the test key (HTTP {code})")
        health["spare_requested"] = NOW.strftime("%Y%m%d-%H%M%S")

    # 4. a slot nobody handled (GitHub dropped/delayed its run), 50+ min after its start
    from reelbot.main import _slot_already_tried, slot_has_video, slot_start
    start = slot_start()
    if not _only_3d() and NOW - start >= timedelta(minutes=50) and not active and not slot_has_video(history, start) \
            and not _slot_already_tried(history, start) and NOW - start < timedelta(minutes=config.LEAD_MINUTES + 90):
        code = _dispatch({"upload": True, "mode": "reel", "slot": True})
        actions.append(f"the {start:%H:%M} UTC slot had no run: started it (HTTP {code})")

    # 5. a run far past its time limit (GitHub sometimes leaves one hanging): cancel it so the queue moves
    for r in active:
        started = datetime.strptime(r.get("run_started_at") or r["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        if NOW - started > timedelta(minutes=240):
            if not DRY:
                requests.post(f"{API}/actions/runs/{r['id']}/cancel", headers=H, timeout=30)
            actions.append(f"run {r['id']} was stuck for {(NOW - started).total_seconds() / 3600:.1f} h: cancelled")

    # 6. incident log: new problems get an AI diagnosis (max 2 a run); problems not seen for 48 h are closed
    known = {(i["kind"], i["detail"]): i for i in incidents}
    asked = 0
    for key, p in seen_now.items():
        inc = known.get(key)
        if not inc:
            inc = {"kind": p["kind"], "detail": p["detail"], "meaning": p["meaning"], "first": NOW.strftime("%Y%m%d-%H%M%S"),
                   "count": 0, "status": "open"}
            if p["kind"] in ("code_bug", "post_failed") and asked < 2 and not DRY:
                asked += 1
                inc["diagnosis"] = _diagnose(p["kind"], p["detail"], p["context"])
            incidents.append(inc)
            known[key] = inc
        if p["kind"] == "code_bug" and "Traceback" not in inc.get("context", ""):
            inc["context"] = _traceback(p["context"], p["detail"]) or _find_traceback(p["detail"]) or p["context"][-3000:]
        inc["last"], inc["count"] = NOW.strftime("%Y%m%d-%H%M%S"), max(int(inc.get("count", 0)), p["count"])
        inc["status"] = p.get("status") or ("owner" if p["kind"] == "owner" else
                                            "info" if p["kind"] in ("busy", "quota") else "open")
    for inc in incidents:
        last = _t(inc.get("last", ""))
        if inc.get("status") in ("open", "owner", "info") and last and NOW - last > timedelta(hours=48):
            inc["status"] = "resolved"
    _save(INCIDENTS, incidents[-100:])

    # 6b. auto-fix: a new code error with a traceback -> the auto-fix workflow writes, tests and merges a fix;
    #     an auto-fix followed by NEW code errors within 24 h is reverted
    fixes = _load(config.DATA_DIR / "autofix.json", [])
    for f in fixes:
        applied = _t(f.get("date", ""))
        if f.get("ok") and f.get("commit") and not f.get("reverted") and applied and NOW - applied < timedelta(hours=24):
            later = [i for i in incidents if i.get("kind") == "code_bug" and (_t(i.get("first", "")) or applied) > applied]
            if later:
                code = _dispatch_fix({"mode": "revert", "sha": f["commit"]})
                actions.append(f"new code errors after auto-fix {f['commit'][:7]}: reverting it (HTTP {code})")
                break
    else:
        if any(i.get("kind") == "code_bug" and i.get("status") == "open" and not i.get("fix_tried")
               and 'File "' in i.get("context", "") for i in incidents):
            code = _dispatch_fix({"mode": "fix", "sha": ""})
            actions.append(f"a new code error: started the auto-fix (writes, tests and merges a fix) (HTTP {code})")

    # 7. health report
    from reelbot import budget
    posted = [h for h in recent if h.get("media_id")]
    try:   # 3D safety switch: 3 failed 3D runs in a row -> 2D only for 24 h, then 3D tries again by itself
        import guard3d
        did = guard3d.check("reels")
        if did:
            actions.append(did)
    except Exception as e:  # noqa: BLE001
        print(f"[problems] 3D check skipped: {str(e)[:120]}")
    health.update({
        "updated": NOW.strftime("%Y%m%d-%H%M%S"),
        "last_24h": {"planned": len(config.SLOTS_UTC), "posted": len(posted),
                     "titles": [h.get("title") for h in posted],
                     "skipped": [{"date": h["date"], "why": (h.get("problems") or ["?"])[0][:160]}
                                 for h in recent if not h.get("media_id") and h.get("title") == "(skipped)"]},
        "spares": spares,
        "keys": {k: {"used": budget.used(k), "left": budget.left(k)} for k in ("main", "backup", "test")},
        "needs_owner": [i["meaning"] for i in incidents if i.get("status") == "owner"],
        "open_problems": [f"{i['kind']}: {i['detail'][:100]}" + (f" -> {i['diagnosis']}" if i.get("diagnosis") else "")
                          for i in incidents if i.get("status") == "open"],
        "actions": (health.get("actions", []) + [f"{NOW:%d %b %H:%M} UTC: {a}" for a in actions])[-30:],
    })
    try:
        import guard3d
        health["3d"] = dict(guard3d.LAST_REPORT)
    except Exception:  # noqa: BLE001
        pass
    _save(HEALTH, health)
    print(f"[problems] last 24 h: {len(posted)}/{len(config.SLOTS_UTC)} posted, {spares} spare(s); "
          f"{len(seen_now)} problem kind(s) seen; actions: {actions or 'none needed'}")
    for need in health["needs_owner"]:
        print(f"[problems] NEEDS THE OWNER: {need}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

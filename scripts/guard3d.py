"""3D safety + self-healing (run every hour by the Problem Manager); the 3D videos must never cost a slot.

- Safety switch: if the last 3 daily 3D runs on main all FAILED (crash, Google busy, or the picture gate said no),
  3D is switched off (data/mode3d.json) and the normal 2D runs carry on alone; 24 h later it is switched back on by
  itself for another try. A failed 3D run never loses a slot by itself: the 2D slot run is always the fallback.
- On-time starter: while 3D is on, if no conductor job is running or queued and a 3D start time is still ahead
  today, it starts one (GitHub's own timer is often late; the conductor starts each 3D run on time).
- Report: the last 3D runs go into data/health.json ("3d").
The owner's own switch-off (no auto_off_at in the file) is never undone here.
"""
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"
MODE = DATA / "mode3d.json"
LAST_REPORT: dict = {}


def _gh(path: str) -> dict:
    out = subprocess.run(["gh", "api", path], capture_output=True, text=True, timeout=60).stdout
    return json.loads(out or "{}")


def check(key: str, repo: str | None = None) -> str:
    """key: 'reels' or 'shorts'. Returns what it did ('' = nothing); the report is left in LAST_REPORT."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
    LAST_REPORT.clear()
    try:
        mode = json.loads(MODE.read_text())
    except (OSError, ValueError):
        return ""
    now = datetime.now(timezone.utc)
    LAST_REPORT["on"] = bool(mode.get(key))
    try:
        runs = [r for r in _gh(f"repos/{repo}/actions/workflows/blender3d.yml/runs?branch=main&per_page=10")
                .get("workflow_runs", []) if r.get("event") in ("schedule", "workflow_dispatch")]
    except Exception as e:  # noqa: BLE001
        print(f"[guard3d] couldn't read the 3D runs: {str(e)[:120]}")
        return ""
    LAST_REPORT["last_runs"] = [{"at": r["created_at"], "result": r.get("conclusion") or r.get("status")}
                                for r in runs[:6]]
    if not mode.get(key):
        off = mode.get("auto_off_at")
        if off and now - datetime.fromisoformat(off) > timedelta(hours=24):
            mode[key] = True
            mode.pop("auto_off_at", None)
            mode["since_at"] = now.strftime("%Y-%m-%dT%H:%M:%SZ")
            MODE.write_text(json.dumps(mode, indent=2) + "\n")
            return "3D videos switched back on for another try (24 h after the safety switch)"
        return ""
    since = mode.get("since_at")
    done = [r for r in runs if r.get("status") == "completed" and r.get("conclusion") != "cancelled"
            and r.get("conclusion") != "skipped" and (not since or r["created_at"] > since)]
    last = [r.get("conclusion") for r in done[:3]]
    if len(last) == 3 and all(c == "failure" for c in last) and not mode.get("only_3d"):   # 3D-only: no 2D to fall back on
        mode[key] = False
        mode["auto_off_at"] = now.isoformat()
        mode["auto_off_reason"] = "the last 3 daily 3D runs failed; the normal 2D videos carry on"
        MODE.write_text(json.dumps(mode, indent=2) + "\n")
        return "3D videos switched OFF for 24 h: the last 3 3D runs failed (2D videos carry on)"
    try:   # self-healing: the on-time starter must be running while 3D start times are still ahead today
        times = json.loads((DATA / "conductor.json").read_text())["blender3d_utc"]
        ahead = [t for t in times
                 if now <= now.replace(hour=int(t[:2]), minute=int(t[3:]), second=0, microsecond=0) + timedelta(minutes=30)]
        cond = _gh(f"repos/{repo}/actions/workflows/conductor.yml/runs?per_page=5").get("workflow_runs", [])
        active = [r for r in cond if r.get("status") in ("queued", "in_progress", "waiting", "pending")]
        if ahead and not active:
            r = subprocess.run(["gh", "workflow", "run", "conductor.yml", "-R", repo, "--ref", "main"],
                               capture_output=True, text=True, timeout=60)
            if r.returncode == 0:
                return f"the on-time 3D starter wasn't running ({len(ahead)} 3D start(s) still ahead today): started it"
    except Exception as e:  # noqa: BLE001
        print(f"[guard3d] conductor check skipped: {str(e)[:120]}")
    return ""

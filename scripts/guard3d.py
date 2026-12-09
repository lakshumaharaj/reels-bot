"""3D safety switch (run by the Problem Manager): keeps the 3D videos from ever costing a slot.

- If the last 3 scheduled 3D runs on main all FAILED, 3D is switched off (data/mode3d.json) and the normal 2D
  runs carry on alone; the reason is written into the switch file and the health report.
- 24 h later it is switched back on by itself for another try (fixes may have landed in between).
A failed 3D run never loses a slot by itself: the 2D slot run is always the fallback.
"""
import json
import os
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path

MODE = Path(__file__).resolve().parents[1] / "data" / "mode3d.json"


def check(key: str, repo: str | None = None) -> str:
    """key: 'reels' or 'shorts'. Returns what it did ('' = nothing)."""
    repo = repo or os.environ.get("GITHUB_REPOSITORY", "")
    try:
        mode = json.loads(MODE.read_text())
    except (OSError, ValueError):
        return ""
    now = datetime.now(timezone.utc)
    if not mode.get(key):
        off = mode.get("auto_off_at")
        if off and now - datetime.fromisoformat(off) > timedelta(hours=24):
            mode[key] = True
            mode.pop("auto_off_at", None)
            mode["auto_on_note"] = f"switched back on by itself {now:%Y-%m-%d %H:%M} UTC for another try"
            MODE.write_text(json.dumps(mode, indent=2) + "\n")
            return "3D videos switched back on for another try (24 h after the safety switch)"
        return ""
    try:
        out = subprocess.run(["gh", "api", f"repos/{repo}/actions/workflows/blender3d.yml/runs?branch=main&event=schedule&per_page=6"],
                             capture_output=True, text=True, timeout=60).stdout
        runs = [r for r in json.loads(out or "{}").get("workflow_runs", []) if r.get("status") == "completed"]
    except Exception as e:  # noqa: BLE001
        print(f"[guard3d] couldn't read the 3D runs: {str(e)[:120]}")
        return ""
    since = mode.get("since_at")
    runs = [r for r in runs if not since or r["created_at"] > since]
    last = [r.get("conclusion") for r in runs[:3]]
    if len(last) == 3 and all(c == "failure" for c in last):
        mode[key] = False
        mode["auto_off_at"] = now.isoformat()
        mode["auto_off_reason"] = "the last 3 scheduled 3D runs failed; the normal 2D videos carry on"
        MODE.write_text(json.dumps(mode, indent=2) + "\n")
        return "3D videos switched OFF for 24 h: the last 3 3D runs failed (2D videos carry on)"
    return ""

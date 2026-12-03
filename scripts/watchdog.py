"""Watchdog: 45 minutes after each slot's run should have started, make sure the slot is being handled.

If no reel-bot run is running or queued on main, and the slot has neither a posted reel nor a recorded attempt, it
starts the slot run itself (workflow_dispatch, slot=true). Works without Claude: GitHub runs it on its own timer.
It never starts a second run for a slot that already has one, so it can't double-post.
"""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from reelbot.main import _slot_already_tried, slot_has_video, slot_start  # noqa: E402

REPO, TOKEN = os.environ["GITHUB_REPOSITORY"], os.environ["GH_TOKEN"]
API = f"https://api.github.com/repos/{REPO}/actions/workflows/reels.yml"
H = {"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"}


def main() -> int:
    pause = os.environ.get("PAUSE_UNTIL", "").strip()
    if pause and datetime.now(timezone.utc) < datetime.fromisoformat(pause.replace("Z", "+00:00")):
        print(f"[watchdog] posting is paused until {pause}; nothing to do")
        return 0
    runs = requests.get(f"{API}/runs", headers=H, params={"branch": "main", "per_page": 20}, timeout=30).json()
    active = [r for r in runs.get("workflow_runs", []) if r.get("status") in ("queued", "in_progress", "waiting", "pending")]
    if active:
        print(f"[watchdog] a run is already active ({active[0]['id']}); nothing to do")
        return 0
    history = json.loads(subprocess.run(["git", "show", "origin/main:data/history.json"], capture_output=True,
                                        text=True, check=True).stdout)
    start = slot_start()
    if slot_has_video(history, start) or _slot_already_tried(history, start):
        print(f"[watchdog] the {start:%H:%M} UTC slot was handled; nothing to do")
        return 0
    r = requests.post(f"{API}/dispatches", headers=H, timeout=30,
                      json={"ref": "main", "inputs": {"upload": True, "mode": "reel", "slot": True}})
    print(f"[watchdog] no run handled the {start:%H:%M} UTC slot; started one (HTTP {r.status_code})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

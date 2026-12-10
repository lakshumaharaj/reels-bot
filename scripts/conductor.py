"""The conductor: starts each 3D video run ON TIME (GitHub's own timer often starts runs 1-2 h late).

Runs as one long GitHub job (conductor.yml, started early in the day; a second one queues behind it to cover the
evening). For every start time below it waits, then starts blender3d.yml by workflow_dispatch - which GitHub runs
at once - unless a 3D run for that time already started. A missed time (job started late) is started straight away
if it is less than 90 minutes old. Standard library + GitHub API only.
"""
import json
import os
import sys
import time
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

REPO = os.environ.get("GITHUB_REPOSITORY", "")
TOKEN = os.environ.get("GH_TOKEN", "")
TIMES = json.loads((Path(__file__).resolve().parents[1] / "data" / "conductor.json").read_text())["blender3d_utc"]
JOB_LIMIT_MIN = 345          # GitHub stops a job after 6 h; leave room


def api(path: str, data: dict | None = None):
    req = urllib.request.Request(f"https://api.github.com/repos/{REPO}/{path}",
                                 data=json.dumps(data).encode() if data is not None else None,
                                 headers={"Authorization": f"Bearer {TOKEN}", "Accept": "application/vnd.github+json"},
                                 method="POST" if data is not None else "GET")
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
        return json.loads(body) if body else {}


def started_since(t: datetime) -> bool:
    runs = api("actions/workflows/blender3d.yml/runs?branch=main&per_page=10").get("workflow_runs", [])
    return any(datetime.strptime(r["created_at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) >= t
               for r in runs)


def main() -> int:
    t0 = datetime.now(timezone.utc)
    end = t0 + timedelta(minutes=JOB_LIMIT_MIN)
    today = t0.date()
    todo = []
    for day in (today, today + timedelta(days=1)):
        for s in TIMES:
            h, m = (int(x) for x in s.split(":"))
            at = datetime(day.year, day.month, day.day, h, m, tzinfo=timezone.utc)
            if at - timedelta(minutes=90) < t0 + timedelta(minutes=JOB_LIMIT_MIN) and at > t0 - timedelta(minutes=90):
                todo.append(at)
    todo = [a for a in sorted(todo) if a <= end]
    print(f"[conductor] start times this run: {[a.strftime('%H:%M') for a in todo]}")
    for at in todo:
        wait = (at - datetime.now(timezone.utc)).total_seconds()
        if wait > 0:
            print(f"[conductor] waiting {wait / 60:.0f} min for {at:%H:%M} UTC")
            time.sleep(wait)
        try:
            if started_since(at - timedelta(minutes=20)):
                print(f"[conductor] {at:%H:%M}: a 3D run already started; nothing to do")
                continue
            pause = json.loads((Path(__file__).resolve().parents[1] / "data" / "pause.json").read_text() or "{}") \
                if (Path(__file__).resolve().parents[1] / "data" / "pause.json").exists() else {}
            if pause.get("until_utc") and at < datetime.fromisoformat(pause["until_utc"].replace("Z", "+00:00")):
                print(f"[conductor] {at:%H:%M}: videos are paused until {pause['until_utc']}; not starting")
                continue
            api("actions/workflows/blender3d.yml/dispatches", {"ref": "main", "inputs": {"slot": True}})
            print(f"[conductor] {at:%H:%M}: started the 3D run")
        except Exception as e:  # noqa: BLE001 - one failed start must not stop the rest of the day
            print(f"[conductor] {at:%H:%M}: couldn't start the 3D run: {e}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

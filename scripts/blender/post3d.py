"""Step 4 of a DAILY 3D reel: checks the finished 3D video and posts it in its slot (same rules as a 2D slot).

    python scripts/blender/post3d.py VIDEO.mp4 PLAN_DIR

- never posts if the slot already has a reel (another run, or the 2D fallback, got there first);
- free technical checks (file, size, length, sound) before posting; a broken file is never posted;
- waits for the slot's post time; posts with the usual caption, hashtags and first comment;
- records the reel in data/history.json ("render": "3d") and marks its idea used in the plan.
Exit code 0 = posted or nothing to do; 1 = not posted (the 2D fallback then makes the slot's reel).
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))


def main() -> int:
    from reelbot.agents import ideation, publish
    from reelbot.main import _latest_remote_history, load_history, save_history, slot_has_video, slot_start
    from reelbot.qa import technical_checks
    video, plan_dir = Path(sys.argv[1]), Path(sys.argv[2])
    plan = json.loads((plan_dir / "plan.json").read_text())
    script = json.loads((plan_dir / "script.json").read_text())
    start = datetime.fromisoformat(plan["slot"]) if plan.get("slot") else slot_start()
    if slot_has_video(_latest_remote_history(), start):
        print(f"[post3d] the {start:%H:%M} UTC slot already has a reel; not posting")
        return 0
    bad = technical_checks(video, check_length=True)
    if bad:
        print(f"[post3d] the 3D reel failed the technical checks: {bad}; the 2D fallback makes this slot's reel")
        return 1
    import time
    from datetime import timedelta
    from reelbot import config
    post_at = start + timedelta(minutes=config.LEAD_MINUTES)       # a 3D reel is ready hours early: wait for it
    wait = (post_at - datetime.now(timezone.utc)).total_seconds()
    if 0 < wait <= 5 * 3600:
        print(f"[post3d] reel ready early; waiting {wait / 60:.0f} min to post at {post_at:%H:%M} UTC")
        time.sleep(wait)
    if slot_has_video(_latest_remote_history(), start):
        print("[post3d] another run posted this slot's reel while we waited; not posting a duplicate")
        return 0
    history = load_history()
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    entry = {"date": stamp, "title": script["title"], "category": script.get("category", ""), "media_id": None,
             "qa": "pass", "render": "3d", "ending": script["scenes"][-1]["narration"],
             "format": script.get("format", ""), "sources": script.get("sources", [])}
    try:
        publish.post(video, script, history, entry)
        entry["title"] = script["title"]
        entry["posted_at"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    except Exception as e:  # noqa: BLE001
        entry["post_error"] = f"{type(e).__name__}: {str(e)[:300]}"
        print(f"[post3d] posting FAILED: {entry['post_error']}")
    save_history(history + [entry])
    if plan.get("idea") and entry.get("media_id"):
        ideation.mark_used(plan["idea"], script["title"])
    print(f"[post3d] {'posted' if entry.get('media_id') else 'not posted'}: {script['title']}")
    return 0 if entry.get("media_id") else 1


if __name__ == "__main__":
    sys.exit(main())

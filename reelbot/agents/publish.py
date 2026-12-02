"""Agent 6 - Metadata & Upload.

Builds clean metadata from the approved script (the question as a tidy title, a caption that opens with the hook,
a few searched hashtags), posts the reel to Instagram, then pins the first comment and replies to new comments.
"""
import re
from pathlib import Path


def metadata(script: dict) -> dict:
    title = re.sub(r"\s+", " ", str(script.get("title") or script["scenes"][0]["narration"])).strip()
    if len(title) > 90:
        title = title[:90].rsplit(" ", 1)[0].rstrip(",;:-") + ("?" if title.endswith("?") else "")
    letters = sum(c.isalpha() for c in title)
    if letters and sum(c.isupper() for c in title) > 0.6 * letters:
        title = title.capitalize()  # no all-caps titles
    tags, seen = [], set()
    for t in script.get("tags") or []:
        t = re.sub(r"[^a-z0-9]", "", str(t).lower())
        if t and t not in seen and len(t) <= 30:
            seen.add(t)
            tags.append(t)
    desc = re.sub(r"\s+\n", "\n", str(script.get("description") or "")).strip()
    return {"title": title, "tags": tags[:6], "description": desc}


def post(video: Path, script: dict, history: list[dict], entry: dict) -> dict:
    """Uploads and fills entry with media_id/permalink. Raises on upload failure (the caller records it)."""
    from ..instagram import upload as ig_upload
    script.update(metadata(script))
    print(f"[publish] title: {script['title']} | tags: {', '.join(script['tags'])}")
    import time
    try:
        res = ig_upload(video, script)
    except Exception as e:  # noqa: BLE001 - Instagram hiccup: one more full try (never posts twice: see upload())
        print(f"[publish] posting failed ({str(e)[:200]}); trying once more in 2 min")
        time.sleep(120)
        res = ig_upload(video, script)
    entry["media_id"], entry["permalink"] = res["media_id"], res.get("permalink", "")
    try:
        from .. import engage
        engage.first_comment(res["media_id"], script)
        engage.reply_recent(history + [entry])
    except Exception as e:  # noqa: BLE001 - community extras never block a post
        print(f"[publish] engagement skipped: {e}")
    print(f"[publish] posted to Instagram: {entry['permalink'] or entry['media_id']}")
    return entry

"""Feedback loop: reads how our reels actually did on Instagram and turns it into notes for the writer.

Basic numbers (likes, comments) work with the current token. Views, reach, shares, saves and watch time need the
'instagram_manage_insights' permission on the token; when it's missing we use what we have and say so in the log.
"""
import json

import requests

from . import config

PERF_FILE = config.DATA_DIR / "performance.json"
INSIGHTS = "views,reach,saved,shares,total_interactions,ig_reels_avg_watch_time"


def _get(path: str, **params) -> dict:
    r = requests.get(f"https://{config.IG_API}/{config.IG_API_VERSION}/{path}", timeout=30,
                     params={**params, "access_token": config.IG_ACCESS_TOKEN})
    data = r.json() if r.content else {}
    if r.status_code != 200 or "error" in data:
        raise RuntimeError((data.get("error") or {}).get("message") or r.text[:200])
    return data


def load() -> dict:
    try:
        return json.loads(PERF_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def update(history: list[dict]) -> dict:
    """Refresh stats for our last 30 posted reels. Never raises."""
    perf = load()
    if not (config.IG_ACCESS_TOKEN and config.IG_USER_ID):
        return perf
    insights_ok = True
    for h in [h for h in history if h.get("media_id")][-30:]:
        mid = str(h["media_id"])
        row = perf.get(mid, {})
        row.update({k: h.get(k, "") for k in ("title", "category", "format", "voice_style", "music", "look")})
        try:
            row.update({k: v for k, v in _get(mid, fields="like_count,comments_count,permalink").items() if k != "id"})
        except Exception as e:  # noqa: BLE001
            print(f"[perf] {mid}: {e}")
            continue
        if insights_ok:
            try:
                for m in _get(f"{mid}/insights", metric=INSIGHTS).get("data", []):
                    row[m["name"]] = (m.get("values") or [{}])[0].get("value", m.get("total_value", {}).get("value"))
            except Exception as e:  # noqa: BLE001
                insights_ok = False
                print(f"[perf] insights unavailable ({str(e)[:120]}); add 'instagram_manage_insights' to the token for views/watch time")
        perf[mid] = row
    try:
        PERF_FILE.write_text(json.dumps(perf, indent=1, ensure_ascii=False))
    except OSError:
        pass
    return perf


def score(row: dict) -> float:
    if row.get("views"):
        return float(row["views"]) + 20 * float(row.get("shares") or 0) + 10 * float(row.get("saved") or 0)
    return 10 * float(row.get("like_count") or 0) + 30 * float(row.get("comments_count") or 0)


def summary(perf: dict) -> tuple[str, str]:
    """(notes for the writer, title of our best performer)."""
    rows = [r for r in perf.values() if r.get("title")]
    if len(rows) < 2:
        return "", ""
    rows.sort(key=score, reverse=True)
    stat = lambda r: (f"{r.get('views')} views, " if r.get("views") else "") + f"{r.get('like_count', 0)} likes, {r.get('comments_count', 0)} comments"  # noqa: E731
    lines = ["Best:"] + [f"- {r['title']} ({stat(r)}; format {r.get('format') or '?'}, voice {r.get('voice_style') or '?'})" for r in rows[:4]]
    lines += ["Worst:"] + [f"- {r['title']} ({stat(r)})" for r in rows[-3:]]
    return "\n".join(lines), rows[0]["title"]

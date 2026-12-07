"""Free, key-less market trend sources for the Marketing Manager (shared by the Reels and Shorts bots).

Each source returns a short list of plain strings and NEVER raises (a blocked or changed site just gives []):
- google_trends(geo): today's trending searches (Google Trends' public RSS feed), with rough search volume;
- wikipedia_top():    the most-read English Wikipedia articles yesterday (what people are curious about);
- reddit_top(sub):    today's top posts in curiosity subreddits (Reddit blocks GitHub's servers, so it is off by
                      default; kept for running elsewhere).
"""
import re
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

import requests

UA = {"User-Agent": "content-trends-reader/1.0 (daily topic research)"}
SKIP_WIKI = re.compile(r"^(Main_Page|Special:|Wikipedia:|Portal:|File:|Help:|Template:|Category:|Talk:|User:)|"
                       r"^(Deaths_in_|List_of_|20\d\d_in_)|^-$|^XXX")
CURIOUS_SUBS = ("NoStupidQuestions", "explainlikeimfive", "todayilearned", "askscience", "space", "Damnthatsinteresting")


def _get(url: str, **kw):
    try:
        r = requests.get(url, headers=UA, timeout=25, **kw)
        r.raise_for_status()
        return r
    except Exception as e:  # noqa: BLE001
        print(f"[trends] {url.split('/')[2]}: {str(e)[:100]}")
        return None


def google_trends(geo: str = "US", n: int = 20) -> list[str]:
    r = _get(f"https://trends.google.com/trending/rss?geo={geo}")
    if not r:
        return []
    out = []
    try:
        root = ET.fromstring(r.content)
        for item in root.iter("item"):
            title = (item.findtext("title") or "").strip()
            traffic = next((el.text for el in item if el.tag.endswith("approx_traffic")), "") or ""
            if title:
                out.append(f"{title} ({traffic.strip()} searches)" if traffic else title)
    except ET.ParseError:
        return []
    return out[:n]


def wikipedia_top(n: int = 30) -> list[str]:
    day = datetime.now(timezone.utc) - timedelta(days=1)
    r = _get(f"https://wikimedia.org/api/rest_v1/metrics/pageviews/top/en.wikipedia/all-access/{day:%Y/%m/%d}")
    if not r:
        return []
    try:
        arts = r.json()["items"][0]["articles"]
    except (KeyError, IndexError, ValueError):
        return []
    return [f"{a['article'].replace('_', ' ')} ({a['views']:,} views)" for a in arts
            if not SKIP_WIKI.search(a.get("article", ""))][:n]


def reddit_top(sub: str, n: int = 8) -> list[str]:
    r = _get(f"https://www.reddit.com/r/{sub}/top.json", params={"t": "day", "limit": n})
    if not r:
        return []
    try:
        posts = r.json()["data"]["children"]
    except (KeyError, ValueError):
        return []
    return [f"{p['data']['title'][:140]} ({p['data'].get('ups', 0):,} upvotes)" for p in posts
            if not p["data"].get("over_18")][:n]


def collect() -> dict:
    """Everything at once: {"google_us": [...], "google_in": [...], "wikipedia": [...], "reddit": [...]}."""
    reddit = []
    if __import__("os").environ.get("TRENDS_REDDIT") == "1":  # 403 from GitHub's servers (tested 7 Dec 2026)
        for s in CURIOUS_SUBS:
            reddit += [f"r/{s}: {t}" for t in reddit_top(s, 6)]
    out = {"google_us": google_trends("US"), "google_in": google_trends("IN"), "wikipedia": wikipedia_top(),
           "reddit": reddit}
    print(f"[trends] {', '.join(f'{k}: {len(v)}' for k, v in out.items())}")
    return out

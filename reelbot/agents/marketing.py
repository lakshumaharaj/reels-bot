"""Agent 7 - Marketing Manager (owner, 7 Dec 2026).

Once a day (TEST key, one AI request):
1. reads how every one of our reels did on Instagram (views, reach, watch time, likes, shares, saves);
2. reads what the world is curious about today (Google Trends US/India, Wikipedia's most-read, curiosity subreddits)
   and the Shorts bot's latest market notes;
3. one AI request turns that into a brief: what works on our channel, what doesn't, which trends fit our
   "dumb questions, real answers" style, and ready reel ideas built on them.
The brief is saved in data/marketing.json. The topic planner (ideation.plan_batch) reads it, so the next batch of
reels is planned from the Marketing Manager's ideas and the channel's real numbers.

    python -m reelbot.agents.marketing
"""
import json
import sys
from datetime import datetime, timezone

from .. import config

FILE = config.DATA_DIR / "marketing.json"
SISTER_URL = "https://raw.githubusercontent.com/lakshumaharaj/shorts-bot/main/data/marketing.json"
MAX_AGE_H = 72          # an older brief is not used for planning any more
N_IDEAS = 8

PROMPT = """You are the marketing manager of SYNAPTIC WHAT IF?, an Instagram Reels channel: DUMB QUESTIONS, REAL
ANSWERS (silly, absurd, sarcastic what-if questions answered with real science, hosted by a cartoon guy in a yellow
hoodie). Find what will get views NOW.

OUR REELS AND THEIR REAL NUMBERS (views, reach, average watch time in ms, likes, shares, saves):
{stats}

WHAT PEOPLE ARE SEARCHING / READING / ASKING TODAY:
Google Trends US: {g_us}
Google Trends India: {g_in}
Most-read Wikipedia articles yesterday: {wiki}
Top curiosity posts today: {reddit}
Our sister Shorts channel's market notes: {sister}

Do this:
1. From our numbers: what works (topics, formats, hooks) and what does not. Be concrete; few reels = say so.
2. Pick the trends that can become a funny, family-safe "dumb question" with a real-science answer (skip politics,
   tragedies, deaths, crime, celebrities' private lives, anything that could offend).
3. Write {n} reel ideas: each a question people would type into a search bar, riding a current trend or a proven
   winner of ours. Different subjects; instantly visual; one clear star object.
   3D ONLY: every idea must be fully SHOWABLE with concrete things (objects, animals, people, vehicles, food, money,
   buildings, planets, places); skip abstract or invisible topics (atoms, frequencies, laws, statistics, feelings).

Return ONLY JSON: {{"working": ["..."], "not_working": ["..."], "trend_picks": [{{"trend": "...", "angle": "..."}}],
"ideas": [{{"title": "the question, 30-65 chars", "topic": "...", "hook": "first spoken line, max 10 words",
"star": "the one object on screen", "why": "which trend or winner it rides"}}],
"advice": "2-3 sentences for the script writer"}}"""


def _stats(history: list[dict]) -> list[dict]:
    from .. import performance
    perf = performance.update(history)
    rows = []
    for mid, r in perf.items():
        if r.get("title"):
            rows.append({k: r.get(k) for k in ("title", "category", "format", "views", "reach",
                                                "ig_reels_avg_watch_time", "like_count", "shares", "saved",
                                                "comments_count")})
    rows.sort(key=performance.score, reverse=True)
    return rows


def _sister() -> str:
    try:
        import requests
        d = requests.get(SISTER_URL, timeout=20).json()
        return "; ".join((d.get("brief") or {}).get("working", [])[:3] +
                         [t.get("trend", "") for t in (d.get("brief") or {}).get("trend_picks", [])[:5]])
    except Exception:  # noqa: BLE001
        return "(none)"


def run() -> int:
    from .. import budget, trends
    try:
        history = json.loads(config.HISTORY_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        history = []
    stats = _stats(history)
    tr = trends.collect()
    out = {"date": datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), "stats": stats[:30], "trends": tr}
    if budget.left() < budget.REEL_COST + 2:
        print(f"[marketing] the {budget.key_name()} key has {budget.left()} requests left; saving data, no AI brief")
    else:
        from ..script_gen import _gemini
        j = lambda xs: "; ".join(xs[:25]) or "(unavailable)"  # noqa: E731
        try:
            brief = _gemini(PROMPT.format(stats=json.dumps(stats[:20], ensure_ascii=False) or "(no reels yet)",
                                          g_us=j(tr["google_us"]), g_in=j(tr["google_in"]), wiki=j(tr["wikipedia"]),
                                          reddit=j(tr["reddit"]), sister=_sister(), n=N_IDEAS),
                            0.8, tag="marketing", light=True)
            if isinstance(brief, dict) and brief.get("ideas"):
                out["brief"] = brief
                print(f"[marketing] {len(brief['ideas'])} ideas: {[i.get('title') for i in brief['ideas']]}")
                print(f"[marketing] working: {brief.get('working')}")
        except Exception as e:  # noqa: BLE001 - Google busy: tomorrow's run tries again; the data is still saved
            print(f"[marketing] no AI brief today: {str(e)[:160]}")
    old = load()
    if "brief" not in out and old.get("brief"):
        out["brief"], out["brief_date"] = old["brief"], old.get("brief_date") or old.get("date")
    elif "brief" in out:
        out["brief_date"] = out["date"]
    FILE.write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    return 0


def load() -> dict:
    try:
        return json.loads(FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def brief_for_planner() -> tuple[str, list[dict]]:
    """(text for the topic planner, ready ideas) from a fresh brief, or ("", [])."""
    d = load()
    b, when = d.get("brief") or {}, d.get("brief_date") or d.get("date") or ""
    try:
        age_h = (datetime.now(timezone.utc) - datetime.strptime(when, "%Y%m%d-%H%M%S").replace(
            tzinfo=timezone.utc)).total_seconds() / 3600
    except ValueError:
        return "", []
    if not b or age_h > MAX_AGE_H:
        return "", []
    lines = []
    if b.get("working"):
        lines.append("Works on our channel: " + "; ".join(b["working"][:5]))
    if b.get("not_working"):
        lines.append("Does NOT work: " + "; ".join(b["not_working"][:5]))
    if b.get("trend_picks"):
        lines.append("Trends to ride: " + "; ".join(f"{t.get('trend')} -> {t.get('angle')}" for t in b["trend_picks"][:6]))
    if b.get("advice"):
        lines.append("Advice: " + str(b["advice"]))
    ideas = [i for i in b.get("ideas") or [] if isinstance(i, dict) and i.get("title")]
    return "\n".join(lines), ideas


if __name__ == "__main__":
    sys.exit(run())

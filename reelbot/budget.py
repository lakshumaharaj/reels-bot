"""Daily AI request budget per key, so neither key runs dry before the reels that need it.

Google's free tier gives each key about 20 text requests per model per day, reset at midnight Pacific time
(13:30 IST). EVERY request we send counts, busy/overloaded answers included, so the bot counts its own requests and
plans around them:
- main key: the 4 daily slot reels (about 10-14 requests each);
- test key: 2 spare reels a day, plus backup for a slot whose main key ran out.

Counts are kept per run in data/quota/<pacific-day>-<run>.json (saved with the history) and added up, so two runs
saving at the same time can never overwrite each other's numbers. Each file also remembers which models said
"daily limit used up" on which key, so later steps and later runs that day send nothing to them.
Budgets only decide whether to START a reel; the quality checks are never cut to save requests.
"""
import json
import os
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config

DAILY_LIMIT = {"main": 90, "backup": 90, "test": 90}  # Google: about 20 a day per model, 5 usable models; kept a little under
REEL_COST = 18            # a typical reel (write, check, rewrite, preview, review, final check), with some slack
EXHAUSTED_TTL_H = 3       # a "daily limit used up" answer is trusted for 3 hours (then one request checks again)
BUSY_CAP = {"main": 24, "backup": 24, "test": 12}  # 3 retries after 25-min waits fit inside these  # busy answers per run per key before this run stops asking (each one costs quota)
DIR = config.DATA_DIR / "quota"
FILE = config.DATA_DIR / "quota.json"   # the old single file (still read for today, never written)
_mine: dict | None = None


def _day() -> str:
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


def _run_id() -> str:
    return (os.environ.get("GITHUB_RUN_ID", "local") + "-" + os.environ.get("GITHUB_RUN_ATTEMPT", "1"))


def _my_file():
    return DIR / f"{_day()}-{_run_id()}.json"


def _blank() -> dict:
    return {"used": {}, "busy": {}, "exhausted": {}}


def _me() -> dict:
    """This run's own counts for today (a new Pacific day starts a new file)."""
    global _mine
    if _mine is None or _mine.get("_day") != _day():
        try:
            _mine = json.loads(_my_file().read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            _mine = _blank()
        _mine["_day"] = _day()
    return _mine


def _save() -> None:
    try:
        DIR.mkdir(parents=True, exist_ok=True)
        _my_file().write_text(json.dumps({k: v for k, v in _me().items() if k != "_day"}, indent=1) + "\n")
        for old in DIR.glob("20*.json"):  # files from earlier days are not needed any more
            if old.name[:10] < _day():
                old.unlink(missing_ok=True)
    except OSError:
        pass


def _all_today() -> list[dict]:
    """Every run's counts for today (other runs' files from the repo + this run's in-memory numbers)."""
    out = []
    mine = _my_file().name
    try:
        for f in DIR.glob(f"{_day()}-*.json"):
            if f.name == mine:
                continue
            try:
                out.append(json.loads(f.read_text()))
            except (OSError, json.JSONDecodeError):
                pass
    except OSError:
        pass
    try:  # the old single-file format, for today only
        old = json.loads(FILE.read_text()).get(_day(), {})
        out.append({"used": {k: v for k, v in old.items() if isinstance(v, int)}})
    except (FileNotFoundError, json.JSONDecodeError, AttributeError):
        pass
    out.append(_me())
    return out


def key_name() -> str:
    return getattr(config, "GEMINI_KEY_NAME", "main") or "main"


def used(name: str | None = None) -> int:
    name = name or key_name()
    return sum(int((r.get("used") or {}).get(name, 0)) for r in _all_today())


LEARNED = config.DATA_DIR / "quota" / "learned.json"   # a key's real daily capacity, learned from "used up"


def _learned() -> dict:
    try:
        return json.loads(LEARNED.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def limit(name: str | None = None) -> int:
    """The daily request budget: the planned number, or less if a key ran out early before (learned)."""
    name = name or key_name()
    return min(DAILY_LIMIT.get(name, 60), int(_learned().get(name, 10**6)))


def _learn(name: str) -> None:
    """Every model of this key said 'used up' after `used` requests: that is its real capacity (keep a margin)."""
    n = used(name)
    if 20 <= n < DAILY_LIMIT.get(name, 60):
        data = _learned()
        data[name] = max(20, n - 4)
        try:
            LEARNED.parent.mkdir(parents=True, exist_ok=True)
            LEARNED.write_text(json.dumps(data) + "\n")
            print(f"[budget] the {name} key ran out after {n} requests today; its daily budget is now {data[name]}")
        except OSError:
            pass


def left(name: str | None = None) -> int:
    name = name or key_name()
    return limit(name) - used(name)


def spend(n: int = 1) -> None:
    u = _me()["used"]
    u[key_name()] = u.get(key_name(), 0) + n
    _save()


def busy(n: int = 1) -> int:
    """Counts a busy answer on the current key in this run; returns this run's busy count for the key."""
    b = _me()["busy"]
    b[key_name()] = b.get(key_name(), 0) + n
    _save()
    return b[key_name()]


def busy_count(name: str | None = None) -> int:
    return int(_me()["busy"].get(name or key_name(), 0))


def too_busy(name: str | None = None) -> bool:
    """This run has already spent its share of requests on busy answers for this key."""
    name = name or key_name()
    return busy_count(name) >= BUSY_CAP.get(name, 10)


def mark_exhausted(model: str, name: str | None = None) -> None:
    """Google said this model's DAILY limit is used up on this key: no more requests to it for a few hours."""
    name = name or key_name()
    ex = _me()["exhausted"].get(name)
    if not isinstance(ex, dict):  # older files kept a plain list
        ex = {m: datetime.now(ZoneInfo("UTC")).isoformat() for m in (ex or [])}
        _me()["exhausted"][name] = ex
    ex[model] = datetime.now(ZoneInfo("UTC")).isoformat()
    _save()


def exhausted_models(name: str | None = None) -> set[str]:
    """Models whose daily limit was reported used up on this key in the last EXHAUSTED_TTL_H hours (today only)."""
    name = name or key_name()
    out: set[str] = set()
    now = datetime.now(ZoneInfo("UTC"))
    for r in _all_today():
        ex = (r.get("exhausted") or {}).get(name) or {}
        if isinstance(ex, list):
            out.update(ex)
            continue
        for m, t in ex.items():
            try:
                if (now - datetime.fromisoformat(t)).total_seconds() < EXHAUSTED_TTL_H * 3600:
                    out.add(m)
            except (TypeError, ValueError):
                out.add(m)
    return out


def later_slots_today(now: datetime | None = None) -> int:
    """How many slot posts are still to come in this Pacific day (Google's quota day) after the current slot."""
    from datetime import timedelta
    now = now or datetime.now(ZoneInfo("UTC"))
    pac = ZoneInfo("America/Los_Angeles")
    day_end = (now.astimezone(pac) + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
    n = 0
    for d in (0, 1):
        for s in config.SLOTS_UTC:
            h, m = (int(x) for x in s.split(":"))
            t = (now + timedelta(days=d)).replace(hour=h, minute=m, second=0, microsecond=0)
            if now + timedelta(minutes=config.LEAD_MINUTES + 20) < t < day_end:
                n += 1
    return n


def slot_can_try_again(name: str | None = None) -> bool:
    """A slot may spend more than one reel's worth only if every later slot today still keeps its own share."""
    return left(name) >= REEL_COST * (later_slots_today() + 1)


def key_used_up(models: list[str], name: str | None = None) -> bool:
    """Every model we would use has said 'daily limit used up' on this key today."""
    ex = exhausted_models(name)
    out = bool(models) and all(m in ex for m in models)
    if out and not _me().get("learned_" + (name or key_name())):
        _me()["learned_" + (name or key_name())] = True
        _learn(name or key_name())
    return out


def can_start_reel(name: str | None = None, keep: int = 0) -> bool:
    """Enough requests left on this key for a whole reel (keeping `keep` requests in hand)?"""
    return left(name) >= REEL_COST + keep


def switch_to_backup(need_reel: bool = True) -> str | None:
    """Moves this run to the next backup key that still has requests today (dedicated backup key first, then the
    test key, keeping one spare reel's worth on it). Returns the key's name, or None if none can take it."""
    from .script_gen import _models
    chain = config.backup_chain()
    names = [n for n, _ in chain]
    start = names.index(key_name()) + 1 if key_name() in names else 0
    for name, key in chain[start:]:
        if key == config.GEMINI_API_KEY or key_used_up(_models()[:6], name):
            continue
        if need_reel and not can_start_reel(name, keep=REEL_COST if name == "test" else 0):
            continue
        config.GEMINI_API_KEY, config.GEMINI_KEY_NAME = key, name
        print(f"[budget] switching to the {name} key")
        return name
    return None

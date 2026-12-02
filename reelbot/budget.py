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

DAILY_LIMIT = {"main": 60, "test": 60}
REEL_COST = 14            # a typical reel (write, check, rewrite, preview, review, final check), with some slack
BUSY_CAP = {"main": 20, "test": 10}  # busy answers per run per key before this run stops asking (each one costs quota)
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
        for old in DIR.glob("*.json"):  # files from earlier days are not needed any more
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


def left(name: str | None = None) -> int:
    name = name or key_name()
    return DAILY_LIMIT.get(name, 60) - used(name)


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
    """Google said this model's DAILY limit is used up on this key: remember it until midnight Pacific."""
    name = name or key_name()
    ex = _me()["exhausted"].setdefault(name, [])
    if model not in ex:
        ex.append(model)
        _save()


def exhausted_models(name: str | None = None) -> set[str]:
    name = name or key_name()
    out: set[str] = set()
    for r in _all_today():
        out.update((r.get("exhausted") or {}).get(name, []))
    return out


def key_used_up(models: list[str], name: str | None = None) -> bool:
    """Every model we would use has said 'daily limit used up' on this key today."""
    ex = exhausted_models(name)
    return bool(models) and all(m in ex for m in models)


def can_start_reel(name: str | None = None, keep: int = 0) -> bool:
    """Enough requests left on this key for a whole reel (keeping `keep` requests in hand)?"""
    return left(name) >= REEL_COST + keep

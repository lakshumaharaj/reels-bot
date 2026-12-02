"""Daily AI request budget per key, so neither key runs dry before the reels that need it.

Google's free tier gives each key about 60 text requests a day (3 models x 20), reset at midnight Pacific time
(13:30 IST). Every request we send counts (busy/overloaded answers seem to count too), so the bot counts its own
requests in data/quota.json (saved with the history) and plans around them:
- main key: the 4 daily slot reels (about 10-14 requests each);
- test key: 2 spare reels a day, plus backup for a slot whose main key ran out.
Budgets only decide whether to START a reel; the quality checks are never cut to save requests.
"""
import json
from datetime import datetime
from zoneinfo import ZoneInfo

from . import config

DAILY_LIMIT = {"main": 60, "test": 60}
REEL_COST = 14            # a typical reel (write, check, rewrite, preview, review, final check), with some slack
FILE = config.DATA_DIR / "quota.json"
_state: dict | None = None


def _day() -> str:
    return datetime.now(ZoneInfo("America/Los_Angeles")).strftime("%Y-%m-%d")


def _load() -> dict:
    global _state
    if _state is None:
        try:
            _state = json.loads(FILE.read_text())
        except (FileNotFoundError, json.JSONDecodeError):
            _state = {}
        _state = {d: v for d, v in _state.items() if d >= _day()}  # keep today only (Pacific)
    return _state


def key_name() -> str:
    return getattr(config, "GEMINI_KEY_NAME", "main") or "main"


def used(name: str | None = None) -> int:
    return int(_load().get(_day(), {}).get(name or key_name(), 0))


def left(name: str | None = None) -> int:
    name = name or key_name()
    return DAILY_LIMIT.get(name, 60) - used(name)


def spend(n: int = 1) -> None:
    st = _load()
    day = st.setdefault(_day(), {})
    day[key_name()] = day.get(key_name(), 0) + n
    try:
        config.DATA_DIR.mkdir(exist_ok=True)
        FILE.write_text(json.dumps(st, indent=1) + "\n")
    except OSError:
        pass


def can_start_reel(name: str | None = None, keep: int = 0) -> bool:
    """Enough requests left on this key for a whole reel (keeping `keep` requests in hand)?"""
    return left(name) >= REEL_COST + keep

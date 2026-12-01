"""A reserve of finished, fully checked reels, so a slot is never left empty.

A reserve run (once a day, right after Google's daily AI limits reset, on the TEST key) makes a reel through the
full pipeline and every quality check, then stores it here instead of posting it. If a slot's own reel can't be
made (AI overloaded, limits used up, every attempt failed the checks), that slot posts the oldest reserve reel on
time instead. Stored on this public repo's `reserve` branch (one commit, force-pushed, so history stays small).
"""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from . import config

BRANCH = "reserve"
KEEP = 2  # reels kept in reserve


def _remote() -> str:
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (repo and token):
        raise RuntimeError("GITHUB_REPOSITORY / GH_TOKEN not set")
    return f"https://x-access-token:{token}@github.com/{repo}.git"


def _git(d: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, text=True, timeout=300)


def _checkout(d: Path) -> None:
    """The reserve branch's files in d (empty if the branch doesn't exist yet)."""
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", BRANCH, _remote(), str(d)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        d.mkdir(parents=True, exist_ok=True)
        _git(d, "init", "-q", "-b", BRANCH)


def _push(d: Path) -> None:
    shutil.rmtree(d / ".git", ignore_errors=True)
    _git(d, "init", "-q", "-b", BRANCH)
    _git(d, "add", "-A")
    _git(d, "-c", "user.name=reel-bot", "-c", "user.email=reel-bot@users.noreply.github.com",
         "commit", "-q", "--allow-empty", "-m", "reserve reels")
    _git(d, "push", "-qf", _remote(), BRANCH)


def _items(d: Path) -> list[Path]:
    return sorted(p for p in d.glob("*.json") if (d / (p.stem + ".mp4")).exists())


def count() -> int:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "r"
        _checkout(d)
        return len(_items(d))


def save(video: Path, script: dict, stamp: str) -> int:
    """Adds a checked reel to the reserve. Returns how many are stored now."""
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "r"
        _checkout(d)
        shutil.copy(video, d / f"{stamp}.mp4")
        keep = {k: script[k] for k in script if k not in ("drawn",)}
        (d / f"{stamp}.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1))
        for old in _items(d)[:-KEEP]:  # never more than KEEP: drop the oldest
            old.unlink()
            (d / (old.stem + ".mp4")).unlink(missing_ok=True)
        n = len(_items(d))
        _push(d)
    print(f"[reserve] stored {video.name}; {n} reel(s) in reserve")
    return n


def take(previous_titles: list[str]) -> tuple[Path, dict] | None:
    """Removes the oldest usable reserve reel and returns (video, script), or None if the reserve is empty."""
    try:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "r"
            _checkout(d)
            seen = {x.strip().lower() for x in previous_titles}
            for js in _items(d):
                script = json.loads(js.read_text())
                vid = d / (js.stem + ".mp4")
                if str(script.get("title", "")).strip().lower() in seen:  # already posted somehow: discard it
                    js.unlink()
                    vid.unlink(missing_ok=True)
                    continue
                config.OUT_DIR.mkdir(parents=True, exist_ok=True)
                out = config.OUT_DIR / f"reserve-{js.stem}.mp4"
                shutil.copy(vid, out)
                js.unlink()
                vid.unlink()
                _push(d)
                print(f"[reserve] using reserve reel: {script.get('title')}")
                return out, script
            _push(d)
    except Exception as e:  # noqa: BLE001 - a broken reserve must never crash the slot
        print(f"[reserve] couldn't read the reserve: {e}")
    return None

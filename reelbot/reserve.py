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
import time
from pathlib import Path

from . import config

BRANCH = "reserve"
KEEP = 6  # reels kept in reserve (made up to 2 a day on the test key, so the stock builds up over days)


def _remote() -> str:
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (repo and token):
        raise RuntimeError("GITHUB_REPOSITORY / GH_TOKEN not set")
    return f"https://x-access-token:{token}@github.com/{repo}.git"


def _git(d: Path, *a: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *a], cwd=d, check=True, capture_output=True, text=True, timeout=300)


def _remote_sha(branch: str = BRANCH) -> str:
    """The reserve branch's commit on GitHub ('' if the branch doesn't exist yet). Raises if GitHub can't be asked:
    an unreadable reserve must never be mistaken for an empty one (that would overwrite the stored reels)."""
    r = subprocess.run(["git", "ls-remote", "--heads", _remote(), branch], capture_output=True, text=True, timeout=120)
    if r.returncode != 0:
        raise RuntimeError(f"can't reach the reserve branch: {r.stderr.strip()[:200]}")
    return r.stdout.split()[0] if r.stdout.strip() else ""


def _checkout(d: Path, branch: str = BRANCH) -> str:
    """The reserve branch's files in d (empty if the branch doesn't exist yet). Returns the commit it was read at."""
    sha = _remote_sha(branch)
    if not sha:
        d.mkdir(parents=True, exist_ok=True)
        _git(d, "init", "-q", "-b", branch)
        return ""
    r = subprocess.run(["git", "clone", "-q", "--depth", "1", "--branch", branch, _remote(), str(d)],
                       capture_output=True, text=True, timeout=600)
    if r.returncode != 0:
        raise RuntimeError(f"can't download the reserve: {r.stderr.strip()[:200]}")
    return sha


def _push(d: Path, sha: str, branch: str = BRANCH) -> None:
    """Replaces the branch with d's files, only if nobody changed it since it was read at `sha`."""
    shutil.rmtree(d / ".git", ignore_errors=True)
    _git(d, "init", "-q", "-b", branch)
    _git(d, "add", "-A")
    _git(d, "-c", "user.name=reel-bot", "-c", "user.email=reel-bot@users.noreply.github.com",
         "commit", "-q", "--allow-empty", "-m", f"{branch} files")
    _git(d, "push", "-q", f"--force-with-lease=refs/heads/{branch}:{sha}", _remote(), f"HEAD:refs/heads/{branch}")


def _items(d: Path) -> list[Path]:
    return sorted(p for p in d.glob("*.json") if (d / (p.stem + ".mp4")).exists())


def count() -> int:
    with tempfile.TemporaryDirectory() as t:
        d = Path(t) / "r"
        _checkout(d)
        return len(_items(d))


def save(video: Path, script: dict, stamp: str) -> int:
    """Adds a checked reel to the reserve. Returns how many are stored now. Tried 3 times (a slot may be taking a
    reel at the same moment): a finished, checked spare is never thrown away for a busy moment."""
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory() as t:
                d = Path(t) / "r"
                sha = _checkout(d)
                shutil.copy(video, d / f"{stamp}.mp4")
                keep = {k: script[k] for k in script if k not in ("drawn",)}
                (d / f"{stamp}.json").write_text(json.dumps(keep, ensure_ascii=False, indent=1))
                for old in _items(d)[:-KEEP]:  # never more than KEEP: drop the oldest
                    old.unlink()
                    (d / (old.stem + ".mp4")).unlink(missing_ok=True)
                n = len(_items(d))
                _push(d, sha)
            print(f"[reserve] stored {video.name}; {n} reel(s) in reserve")
            return n
        except Exception as e:  # noqa: BLE001
            print(f"[reserve] couldn't store the reel (try {attempt + 1}/3): {str(e)[:200]}")
            time.sleep(20)
    raise RuntimeError("couldn't store the reserve reel")


def take(previous_titles: list[str]) -> tuple[Path, dict] | None:
    """Removes the oldest usable reserve reel and returns (video, script), or None if the reserve is empty."""
    for attempt in range(3):
        try:
            with tempfile.TemporaryDirectory() as t:
                d = Path(t) / "r"
                sha = _checkout(d)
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
                    _push(d, sha)
                    print(f"[reserve] using reserve reel: {script.get('title')}")
                    return out, script
                if sha:
                    _push(d, sha)
                return None
        except Exception as e:  # noqa: BLE001 - a broken reserve must never crash the slot
            print(f"[reserve] couldn't read the reserve (try {attempt + 1}/3): {str(e)[:200]}")
            time.sleep(15)
    return None

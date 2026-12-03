"""Checkpoints: a slot's reel is saved after every finished stage, so a retry never pays for the same work twice.

Stages: "script" (written + audited), "visuals" (objects drawn, preview repaired), "voice" (voice recorded, with its
word timings). Stored on this repo's `checkpoint` branch (one commit, replaced each time). Used when Google is busy:
the run waits 25 minutes and continues the SAME reel from its last stage (3 tries); if it still can't finish, the
next slot picks the saved reel up and gets 3 more tries; after that it is dropped. Deleted once the reel is posted.
"""
import json
import shutil
import tempfile
import time
from pathlib import Path

from . import reserve

BRANCH = "checkpoint"
BUSY_WAIT_MIN = 25      # owner, 3 Dec: wait 25 minutes when Google is busy, then try the same reel again
TRIES_PER_SLOT = 3      # tries of the same reel in one slot
MAX_TRIES = 6           # this slot + the next slot, then the reel is dropped
MAX_AGE_H = 10          # an older checkpoint is stale (the next slot is 4 hours later)


def load() -> dict | None:
    """The saved reel (state + files copied into a temp folder), or None."""
    try:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "c"
            reserve._checkout(d, BRANCH)
            f = d / "state.json"
            if not f.exists():
                return None
            st = json.loads(f.read_text())
            if time.time() - st.get("saved_at", 0) > MAX_AGE_H * 3600:
                print("[checkpoint] the saved reel is too old; starting fresh")
                return None
            keep = Path(tempfile.mkdtemp(prefix="ckpt-"))
            for p in d.iterdir():
                if p.is_file():
                    shutil.copy(p, keep / p.name)
            st["_dir"] = str(keep)
            return st
    except Exception as e:  # noqa: BLE001 - a broken checkpoint must never stop a slot
        print(f"[checkpoint] couldn't read the saved reel: {e}")
        return None


def save(state: dict, files: dict[str, Path] | None = None) -> None:
    """state: {"stage", "script", "idea", "tries", ...}; files: {name: path} (e.g. the voice)."""
    st = {k: v for k, v in state.items() if not k.startswith("_")}
    st["saved_at"] = time.time()
    for attempt in range(2):
        try:
            with tempfile.TemporaryDirectory() as t:
                d = Path(t) / "c"
                sha = reserve._checkout(d, BRANCH)
                for p in d.iterdir():
                    if p.is_file():
                        p.unlink()
                (d / "state.json").write_text(json.dumps(st, ensure_ascii=False))
                for name, path in (files or {}).items():
                    if path and Path(path).exists():
                        shutil.copy(path, d / name)
                reserve._push(d, sha, BRANCH)
            print(f"[checkpoint] saved at stage '{st.get('stage')}' (try {st.get('tries', 0)})")
            return
        except Exception as e:  # noqa: BLE001
            print(f"[checkpoint] couldn't save ({e}); {'retrying' if attempt == 0 else 'carrying on without it'}")
            time.sleep(10)


def clear() -> None:
    try:
        with tempfile.TemporaryDirectory() as t:
            d = Path(t) / "c"
            sha = reserve._checkout(d, BRANCH)
            if not sha or not (d / "state.json").exists():
                return
            for p in d.iterdir():
                if p.is_file():
                    p.unlink()
            reserve._push(d, sha, BRANCH)
            print("[checkpoint] cleared")
    except Exception as e:  # noqa: BLE001
        print(f"[checkpoint] couldn't clear: {e}")

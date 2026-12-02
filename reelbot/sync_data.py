"""Saves this run's data files on top of the LATEST ones on GitHub without erasing anything another run saved.

Two runs can finish at the same time (a slot run and a reserve run, or a late backup run). A plain git rebase with
"keep mine" on a conflict would drop the other run's lines from data/history.json (on 2 Dec 2026 that erased a
posted reel's entry, so later runs thought the slot was empty). Instead, every data file is merged three ways:
    base   = the files this run started from (a git commit)
    mine   = the files as this run leaves them (the working tree)
    theirs = the latest files on GitHub (another commit)
Only what THIS run changed is applied on top of theirs: lists of entries are merged entry by entry (history by
date, plan ideas by topic, ...), dicts key by key, and files only one side changed are taken from that side.

Usage: python -m reelbot.sync_data BASE_REF THEIRS_REF   (rewrites data/*.json and data/quota/*.json in place)
"""
import json
import subprocess
import sys
from pathlib import Path

from . import config

MISSING = object()
KEYS = ("date", "topic", "media_id", "id", "title")


def _show(ref: str, path: str):
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=config.ROOT, capture_output=True, text=True)
    if r.returncode != 0:
        return MISSING
    try:
        return json.loads(r.stdout)
    except json.JSONDecodeError:
        return MISSING


def _files(ref: str) -> set[str]:
    r = subprocess.run(["git", "ls-tree", "-r", "--name-only", ref, "data"], cwd=config.ROOT,
                       capture_output=True, text=True)
    return {p for p in r.stdout.split() if p.endswith(".json")} if r.returncode == 0 else set()


def _key(items: list):
    """How entries of this list are told apart, or None if they can't be."""
    if not items:
        return None
    if all(not isinstance(x, (dict, list)) for x in items):
        return lambda x: json.dumps(x, sort_keys=True)
    if all(isinstance(x, dict) for x in items):
        for k in KEYS:
            if all(k in x for x in items):
                return lambda x, k=k: str(x[k])
    return None


def merge(base, mine, theirs):
    """Three-way merge of JSON values: theirs plus what changed from base to mine. MISSING = file/key absent."""
    if mine == base:
        return theirs
    if theirs == base or mine == theirs:
        return mine
    if all(isinstance(v, dict) or v is MISSING for v in (base, mine, theirs)) and \
            isinstance(mine, dict) and isinstance(theirs, dict):
        b = base if isinstance(base, dict) else {}
        out = {}
        for k in list(theirs) + [k for k in mine if k not in theirs]:
            v = merge(b.get(k, MISSING), mine.get(k, MISSING), theirs.get(k, MISSING))
            if v is not MISSING:
                out[k] = v
        return out
    if isinstance(mine, list) and isinstance(theirs, list) and (isinstance(base, list) or base is MISSING):
        b = base if isinstance(base, list) else []
        key = _key(b + mine + theirs)
        if key is None:
            return mine
        bm, mm, tm = ({key(x): x for x in v} for v in (b, mine, theirs))
        out = []
        for x in theirs:
            k = key(x)
            if k in bm and k not in mm:  # this run removed it
                continue
            out.append(merge(bm.get(k, MISSING), mm[k], x) if k in mm else x)
        out += [x for x in mine if key(x) not in tm and key(x) not in bm]  # this run added it
        if key is not None and all(isinstance(x, dict) and "date" in x for x in out):
            out.sort(key=lambda x: str(x["date"]))
        return out
    return mine


def sync(base_ref: str, theirs_ref: str) -> list[str]:
    root = Path(config.ROOT)
    local = {str(p.relative_to(root)) for p in (root / "data").glob("*.json")} | \
            {str(p.relative_to(root)) for p in (root / "data" / "quota").glob("*.json")}
    changed = []
    for path in sorted(local | _files(base_ref) | _files(theirs_ref)):
        f = root / path
        try:
            mine = json.loads(f.read_text()) if f.exists() else MISSING
        except json.JSONDecodeError:
            mine = MISSING
        base, theirs = _show(base_ref, path), _show(theirs_ref, path)
        out = merge(base, mine, theirs)
        if out is MISSING:
            if f.exists():
                f.unlink()
                changed.append(path)
            continue
        if out != mine:
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
            changed.append(path)
    return changed


if __name__ == "__main__":
    done = sync(sys.argv[1], sys.argv[2])
    print(f"[sync] merged with the latest data: {', '.join(done) if done else 'nothing to merge'}")

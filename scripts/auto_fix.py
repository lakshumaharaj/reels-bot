"""Problem Manager's auto-fix (owner, 7 Dec 2026: "make them automated to add the solution also in the main").

    python scripts/auto_fix.py fix            -> fix the newest open code error from data/incidents.json
    python scripts/auto_fix.py revert <sha>   -> undo an earlier auto-fix that caused new errors

fix: one AI request (TEST key) reads the error's traceback and the code around it and proposes exact text edits.
The edits are applied only if they pass every safety rule below, then the FULL test suite and an offline test video
run; only if both pass is the fix committed to main. Otherwise everything is undone and the incident says why.
Safety rules (never relaxed by the AI): only bot code (reelbot/, scripts/, renderer/) - never workflows, secrets,
tests, data or this file; at most 60 changed lines; nothing that touches privacy, publishing visibility, API keys
or secrets; at most 2 auto-fixes a day; each incident is tried once. Every fix is logged in data/autofix.json, and
the Problem Manager reverts it automatically if new code errors appear after it.
"""
import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
DATA = ROOT / "data"
INCIDENTS, LOG = DATA / "incidents.json", DATA / "autofix.json"
NOW = datetime.now(timezone.utc)
MAX_PER_DAY, MAX_LINES = 2, 60
ALLOWED = re.compile(r"^(reelbot|scripts|renderer)/[\w./-]+\.(py|js|mjs)$")
FORBIDDEN_FILES = {"scripts/auto_fix.py", "scripts/problem_manager.py"}
FORBIDDEN_TEXT = re.compile(r"privacy|YT_PRIVACY|\bpublic\b|unlisted|API_KEY|secrets?\b|TOKEN|password|"
                            r"subprocess|os\.system|eval\(|exec\(|requests\.(post|delete|put)", re.I)

PROMPT = """You maintain an automated Python bot. A code error stopped it:
ERROR: {detail}
TRACEBACK / LOG:
{context}

CODE AROUND THE ERROR (file paths are relative to the repository root; "N|" is the line number, not part of the code):
{code}

Propose the SMALLEST safe fix so this error can't stop the bot again (e.g. a missing key -> use .get() with a sensible
default, a wrong type -> convert or skip). Keep the behaviour otherwise identical. Don't add features. Don't change
how videos are published, privacy, keys or secrets.
Each edit replaces an EXACT piece of the current code ("old": copied character for character from the code above,
WITHOUT the "N|" prefixes, long enough to be unique in the file) with "new".
Return ONLY JSON: {{"explanation": "one sentence", "edits": [{{"file": "reelbot/x.py", "old": "...", "new": "..."}}]}}
If you are not sure of a safe fix, return {{"explanation": "why", "edits": []}}."""


def sh(*a, check=False, timeout=900) -> subprocess.CompletedProcess:
    return subprocess.run(list(a), cwd=ROOT, capture_output=True, text=True, check=check, timeout=timeout)


def _load(p, d):
    try:
        return json.loads(p.read_text())
    except (FileNotFoundError, ValueError):
        return d


def _save(p, d) -> None:
    p.write_text(json.dumps(d, indent=1, ensure_ascii=False) + "\n")


def _code_context(context: str) -> str:
    """The code around every bot file + line the traceback mentions (+-40 lines)."""
    seen, out = set(), []
    for m in re.finditer(r'File "[^"]*?/((?:reelbot|scripts|renderer)/[\w./-]+\.py)", line (\d+)', context):
        f, n = m.group(1), int(m.group(2))
        if (f, n // 40) in seen or not (ROOT / f).exists():
            continue
        seen.add((f, n // 40))
        lines = (ROOT / f).read_text().splitlines()
        a, b = max(0, n - 40), min(len(lines), n + 40)
        out.append(f"--- {f} (lines {a + 1}-{b}) ---\n" + "\n".join(f"{i + 1}|{lines[i]}" for i in range(a, b)))
    return "\n\n".join(out[-4:])


def _tests() -> tuple[bool, str]:
    for cmd in (["python", "-m", "tests.check"], ["python", "-m", "reelbot.main", "--offline"]):
        r = sh(*cmd)
        if r.returncode != 0:
            return False, f"{' '.join(cmd[2:])} failed: {(r.stdout + r.stderr)[-400:]}"
    return True, ""


def _push(message: str) -> str:
    sh("git", "config", "user.name", "problem-manager")
    sh("git", "config", "user.email", "reel-bot@users.noreply.github.com")
    sh("git", "add", "-A", "reelbot", "scripts", "renderer", "data/incidents.json", "data/autofix.json")
    sh("git", "commit", "-qm", message, check=True)
    for _ in range(5):
        if sh("git", "pull", "-q", "--rebase", "origin", "main").returncode == 0 and \
                sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0:
            return sh("git", "rev-parse", "HEAD").stdout.strip()
    raise RuntimeError("couldn't push to main")


def fix() -> int:
    incidents, log = _load(INCIDENTS, []), _load(LOG, [])
    today = [e for e in log if e.get("action") == "fix" and e.get("ok") and e.get("date", "")[:8] == NOW.strftime("%Y%m%d")]
    if len(today) >= MAX_PER_DAY:
        print(f"[autofix] already {len(today)} auto-fixes today; leaving the rest for tomorrow / Claude")
        return 0
    todo = [i for i in incidents if i.get("kind") == "code_bug" and i.get("status") == "open" and not i.get("fix_tried")]
    if not todo:
        print("[autofix] no open code error to fix")
        return 0
    inc = todo[-1]
    inc["fix_tried"] = NOW.strftime("%Y%m%d-%H%M%S")
    entry = {"date": inc["fix_tried"], "action": "fix", "error": inc["detail"], "ok": False}
    code = _code_context(inc.get("context", ""))
    if not code:
        entry["why"] = inc["fix_result"] = "the log has no traceback pointing at bot code; left for Claude"
        return _finish(incidents, log, entry, push=True)
    from reelbot.script_gen import _gemini
    try:
        res = _gemini(PROMPT.format(detail=inc["detail"], context=inc.get("context", "")[-3000:], code=code),
                      0.1, tag="autofix")
    except Exception as e:  # noqa: BLE001
        inc.pop("fix_tried")  # Google busy: try again next time
        print(f"[autofix] no AI answer now: {str(e)[:150]}")
        return 0
    edits = [e for e in (res.get("edits") or []) if isinstance(e, dict)] if isinstance(res, dict) else []
    entry["explanation"] = str((res or {}).get("explanation", ""))[:300]
    why = _check_and_apply(edits)
    if not why:
        ok, why = _tests()
        if ok:
            entry["ok"], entry["files"] = True, sorted({e["file"] for e in edits})
            inc["status"], inc["fix_result"] = "fixed", f"auto-fixed: {entry['explanation']}"
            log.append(entry)
            _save(INCIDENTS, incidents)
            _save(LOG, log[-100:])
            sha = _push(f"auto-fix: {inc['detail'][:60]}\n\n{entry['explanation']}\n\nMade and tested by the Problem "
                        f"Manager (full test suite + offline test video passed). [skip ci]")
            log[-1]["commit"] = sha
            _save(LOG, log[-100:])
            _push_data(f"auto-fix log: {sha[:7]} [skip ci]")
            print(f"[autofix] fixed and merged to main ({sha[:7]}): {entry['explanation']}")
            return 0
        sh("git", "checkout", "--", "reelbot", "scripts", "renderer")
    entry["why"] = inc["fix_result"] = f"not applied: {why}"
    print(f"[autofix] {entry['why']}")
    return _finish(incidents, log, entry, push=True)


def _check_and_apply(edits: list[dict]) -> str:
    """'' if every edit is safe and applied, else why not (nothing is changed then)."""
    if not edits:
        return "the AI had no safe fix"
    new_files, changed = {}, 0
    for e in edits:
        f, old, new = str(e.get("file", "")), str(e.get("old", "")), str(e.get("new", ""))
        if not ALLOWED.match(f) or f in FORBIDDEN_FILES or ".." in f:
            return f"edit outside the bot's code ({f})"
        if FORBIDDEN_TEXT.search(new) and not FORBIDDEN_TEXT.search(old):
            return f"edit touches a protected area (privacy/keys/publishing/commands) in {f}"
        text = new_files.get(f) or (ROOT / f).read_text()
        if not old or text.count(old) != 1:
            return f"the code to replace was not found exactly once in {f}"
        new_files[f] = text.replace(old, new)
        changed += max(len(old.splitlines()), len(new.splitlines()))
    if changed > MAX_LINES:
        return f"too big ({changed} lines; the limit is {MAX_LINES})"
    for f, text in new_files.items():
        if f.endswith(".py"):
            try:
                compile(text, f, "exec")
            except SyntaxError as e:
                return f"the edit breaks {f}: {e}"
    for f, text in new_files.items():
        (ROOT / f).write_text(text)
    return ""


def _push_data(message: str) -> None:
    sh("git", "add", "data/incidents.json", "data/autofix.json")
    if sh("git", "diff", "--cached", "--quiet").returncode != 0:
        sh("git", "commit", "-qm", message)
        for _ in range(5):
            if sh("git", "pull", "-q", "--rebase", "origin", "main").returncode == 0 and \
                    sh("git", "push", "-q", "origin", "HEAD:main").returncode == 0:
                return


def _finish(incidents, log, entry, push: bool) -> int:
    log.append(entry)
    _save(INCIDENTS, incidents)
    _save(LOG, log[-100:])
    if push:
        sh("git", "config", "user.name", "problem-manager")
        sh("git", "config", "user.email", "reel-bot@users.noreply.github.com")
        _push_data("problems: auto-fix attempt logged [skip ci]")
    return 0


def revert(sha: str) -> int:
    log = _load(LOG, [])
    e = next((x for x in log if x.get("commit", "").startswith(sha) and x.get("action") == "fix"), None)
    if not e or e.get("reverted"):
        print("[autofix] nothing to revert")
        return 0
    sh("git", "config", "user.name", "problem-manager")
    sh("git", "config", "user.email", "reel-bot@users.noreply.github.com")
    if sh("git", "revert", "--no-edit", "--no-commit", e["commit"]).returncode != 0:
        sh("git", "revert", "--abort")
        e["reverted"] = "couldn't revert cleanly; left for Claude"
    else:
        ok, why = _tests()
        if ok:
            e["reverted"] = NOW.strftime("%Y%m%d-%H%M%S")
            _save(LOG, log)
            _push(f"Revert auto-fix {e['commit'][:7]}: new errors appeared after it [skip ci]")
            print(f"[autofix] reverted {e['commit'][:7]}")
            return 0
        sh("git", "reset", "-q", "--hard", "HEAD")
        e["reverted"] = f"revert failed the tests ({why[:120]}); left for Claude"
    _save(LOG, log)
    _push_data("problems: auto-fix revert logged [skip ci]")
    return 0


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "revert":
        sys.exit(revert(sys.argv[2]))
    sys.exit(fix())

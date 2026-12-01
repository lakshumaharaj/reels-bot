"""Agent 2 - Script & Statement Audit.

Inspects every line, the on-screen text and every bold statement BEFORE anything is drawn or rendered:
- free code checks: pacing (words per line, total length), hook length, hook card matches line 1, repetition,
  rhythm (same opening / same emotion too many times), the star changing on screen;
- at most 2 targeted rewrites by the ideation agent for problems the code found (never loops forever);
- then one AI review: facts, safety, quality scores and punch-ups (script_gen.review_draft), with exact fixes.
"""
import json
import re
from collections import Counter

from ..script_gen import review_draft
from . import ideation

MAX_REWRITES = 2
STOP = set("""a an the and or but so of to in on at for with by from as is are was were be been it its this that these
those you your we our they their he she his her them i me my not no yes do does did can could would should will just
than then there here what when why how who which into out up down over very really more most much many some any all
one two three about like if would youd youre""".split())


def _content(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP and len(w) > 3]


def code_checks(d: dict) -> list[str]:
    """Free checks. Returns rewrite notes (empty = fine). Small things are fixed here for free."""
    notes, sc = [], d["scenes"]
    lines = [s["narration"] for s in sc]
    n = sum(len(x.split()) for x in lines)
    if not 70 <= n <= 150:  # (replaces the writer's separate length request: fixed with the other notes)
        notes.append(f"total narration is {n} words; make it 100-120 words (add or trim lines, keep the story)")
    for i, l in enumerate(lines):
        if len(l.split()) > 18:
            notes.append(f"line {i} has {len(l.split())} words; split or cut it to at most 14")
    if len(lines[0].split()) > 13:
        notes.append("line 1 (the hook) is too long; max 10 words, straight into the twist or the dumb question")
    card = (sc[0].get("card") or {}).get("title") or ""
    hook_card = ((d.get("idea") or {}).get("hook_card") or "")
    stems = lambda t: {w[:4] for w in re.findall(r"[a-z]+", t.lower()) if len(w) > 2 and w not in STOP}  # noqa: E731
    if card and not stems(card) & stems(lines[0] + " " + hook_card + " " + d.get("title", "")):
        if hook_card:  # free fix: the planned hook card says the same idea as line 1
            sc[0]["card"] = {**sc[0]["card"], "title": hook_card[:22]}
        else:
            notes.append(f"the hook card '{card}' says something different from line 1; make it the same idea in 1-4 words")
    seen = Counter()
    for l in lines:
        seen.update(set(_content(l)))
    star = str(d.get("star") or "")
    topic_words = set(_content(" ".join([star.replace("_", " "), d.get("title", ""), d.get("topic", "")])))
    over = [w for w, c in seen.items() if c >= 5 and w not in topic_words]  # the topic's own words may repeat
    if over:
        notes.append(f"the word(s) {over} repeat in 5+ lines; vary the wording")
    for i in range(1, len(lines)):
        if lines[i].strip().lower() == lines[i - 1].strip().lower():
            notes.append(f"line {i} repeats line {i - 1}")
    openers = [" ".join(l.lower().split()[:2]) for l in lines]
    for i in range(2, len(openers)):
        if openers[i] == openers[i - 1] == openers[i - 2]:
            notes.append(f"lines {i - 2}-{i} all start with '{openers[i]}'; vary the rhythm")
            break
    # same emotion 4 lines in a row: vary it for free (the voice would drone)
    alt = {"funny": "excited", "excited": "funny", "calm": "mysterious", "mysterious": "dramatic",
           "dramatic": "shocked", "shocked": "funny", "sad": "funny"}
    for i in range(3, len(sc)):
        e = sc[i].get("emotion")
        if e and e == sc[i - 1].get("emotion") == sc[i - 2].get("emotion") == sc[i - 3].get("emotion"):
            sc[i]["emotion"] = alt.get(e, "excited")
    if star:  # the star must visibly change: never shown exactly the same for 4 lines running
        sig = [json.dumps([[p.get("name"), p.get("state"), p.get("size"), p.get("action")] for p in s.get("props") or []]
                          + [s.get("card"), s.get("light")], sort_keys=True) for s in sc]
        run = 1
        for i in range(1, len(sig)):
            run = run + 1 if sig[i] == sig[i - 1] else 1
            if run == 4:
                notes.append(f"lines {i - 3}-{i} show the same picture; make every line change the star '{star}' "
                             f"visibly (state: glow/off/dying/broken/frozen/burning/grow/shrink/stretch/shake/spin, "
                             f"size, an action, a new card)")
                break
    return notes


def audit(d: dict) -> tuple[dict, list[str]]:
    """Returns (the audited script, problems). problems == [] means approved; safe fixes are applied in place."""
    for k in range(MAX_REWRITES + 1):
        notes = code_checks(d)
        if not notes:
            break
        print(f"[audit] {len(notes)} note(s)" + "".join(f"\n[audit]  - {n}" for n in notes))
        if k == MAX_REWRITES:
            print("[audit] rewrite limit reached; the AI review decides")
            break
        try:
            d = ideation.rewrite(d, notes)
        except Exception as e:  # noqa: BLE001 - keep the draft; the AI review still checks it
            print(f"[audit] rewrite failed ({e}); continuing with the draft")
            break
    problems = review_draft(d)
    if not problems and d.get("picture_notes"):  # the picture doesn't show what a line says: fix the visuals once
        notes = d["picture_notes"]
        print(f"[audit] picture doesn't match the words in {len(notes)} place(s)" + "".join(f"\n[audit]  - {n}" for n in notes))
        try:
            keep = {k: d.get(k) for k in ("sources", "fact_check", "quality", "title")}
            new = ideation.rewrite(d, ["CHANGE ONLY THE VISUALS (props, cast, effects, background); keep every narration "
                                       "line word for word"] + notes)
            if [s["narration"] for s in new["scenes"]] == [s["narration"] for s in d["scenes"]]:
                new.update({k: v for k, v in keep.items() if v is not None})
                d = new
            else:
                print("[audit] the visual fix changed the words; keeping the checked script")
        except Exception as e:  # noqa: BLE001
            print(f"[audit] visual fix failed ({e}); keeping the checked script")
    print("[audit] APPROVED" if not problems else f"[audit] REJECTED: {problems}")
    return d, problems

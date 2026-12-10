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

from ..script_gen import review_draft, screen_text
from . import ideation

MAX_REWRITES = 2
STOP = set("""a an the and or but so of to in on at for with by from as is are was were be been it its this that these
those you your we our they their he she his her them i me my not no yes do does did can could would should will just
than then there here what when why how who which into out up down over very really more most much many some any all
one two three about like if would youd youre""".split())


SPECIES = ("goldfish", "shark", "whale", "dolphin", "octopus", "squid", "jellyfish", "crab", "lobster", "shrimp",
           "turtle", "tortoise", "snake", "lizard", "crocodile", "alligator", "frog", "ant", "bee", "wasp", "spider",
           "mosquito", "butterfly", "cockroach", "snail", "worm", "owl", "eagle", "parrot", "pigeon", "crow",
           "flamingo", "ostrich", "emu", "penguin", "rat", "mouse", "hamster", "squirrel", "rabbit", "fox", "wolf",
           "deer", "camel", "kangaroo", "koala", "panda", "sloth", "monkey", "gorilla", "zebra", "hippo", "rhino",
           "giraffe", "elephant", "lion", "tiger", "cheetah", "polar bear", "horse", "cow", "pig", "sheep", "goat",
           "chicken", "dog", "cat", "kitten", "puppy", "tardigrade")


def _content(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z']+", text.lower()) if w not in STOP and len(w) > 3]


_UNITS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen "
                                    "fourteen fifteen sixteen seventeen eighteen nineteen".split())}
_TENS = {w: 10 * i for i, w in enumerate("_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}


def _digits(text: str) -> str:
    """'over sixty percent' -> 'over 60 percent', 'one hundred twenty five' -> '125', so spoken numbers can be
    compared with on-screen ones."""
    out, words = [], re.findall(r"[A-Za-z]+|\S", re.sub(r"(?<=[a-z])-(?=[a-z])", " ", text.lower()))
    cur = None  # number being built from words

    def flush():
        nonlocal cur
        if cur is not None:
            out.append(str(cur))
            cur = None
    for w in words:
        if w in _UNITS or w in _TENS:
            v = _UNITS.get(w, _TENS.get(w))
            cur = v if cur is None else (cur + v if cur % 100 == 0 or (cur % 10 == 0 and v < 10) else (flush() or v))
        elif w == "hundred" and cur is not None:
            cur *= 100
        elif w in ("thousand", "million", "billion") and cur is not None:
            cur *= {"thousand": 1000, "million": 10**6, "billion": 10**9}[w]
            flush()
            out.append(w)
        elif w == "and" and cur is not None and cur >= 100:
            continue
        elif w == "half":
            flush()
            out.append("50")
        else:
            flush()
            out.append(w)
    flush()
    # spoken years: "nineteen thirty-two" -> 19 32 -> also 1932
    years = [str(int(a) * 100 + int(b)) for a, b in zip(out, out[1:])
             if a.isdigit() and b.isdigit() and 10 <= int(a) <= 99 and int(b) <= 99]
    return " ".join(out + years) + " " + text


def _nums(x) -> set:
    return set(re.findall(r"\d+(?:\.\d+)?", str(x).replace(",", "")))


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
    if star and not THREE_D:  # the star must visibly change (2D only: in 3D the director plans the pictures)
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
    # on-screen numbers must be said in the narration (anywhere in the lines that show them, or right next to them)
    said = [_nums(_digits(l)) for l in lines]
    missing: dict = {}
    for i, s_ in enumerate(sc):
        shown = {re.sub(r"\.0+$", "", n) for n in _nums(screen_text(s_))}
        near = set().union(*said[max(0, i - 2):i + 3])
        for n in shown:
            if n not in near and len(n) <= 6 and n not in ("0", "1"):
                missing.setdefault(n, i)
    if missing:
        notes.append("on-screen number(s) " + ", ".join(f"{n} (line {i})" for n, i in sorted(missing.items(), key=lambda x: x[1]))
                     + " are never said in the narration; make the screen show the numbers the narrator says")
    # animals are the EXACT species named: a goldfish line shows a goldfish, not a generic fish or another animal
    from ..spec import ANIMAL_NAMES
    drawn = set((d.get("objects") or {})) | set(d.get("drawn") or {})
    for i, s_ in enumerate(sc):
        named = [a for a in SPECIES if re.search(rf"\b{a}(e?s)?\b", lines[i].lower())]
        shown = {str(p.get("name", "")).lower() for p in s_.get("props") or []}
        for a in named:
            key = a.replace(" ", "_")
            if key in shown or any(key in x for x in shown):
                continue
            how = "" if key in ANIMAL_NAMES or key in drawn else \
                f" (it isn't in the library: add \"{key}\" to \"objects\" with a description so it gets drawn)"
            notes.append(f"line {i} names a {a} but doesn't show one; show the exact animal '{key}'{how}")
            break
    if THREE_D:   # 3D videos: the director plans every picture; the 2D picture checks below don't apply
        return notes
    # comparisons are shown side by side
    for i, s_ in enumerate(sc):
        if re.search(r"\b(as (big|small|tall|heavy|fast|hot|loud|long|wide) as|bigger than|smaller than|heavier than|"
                     r"versus|vs|compared (to|with)|same as|is like|works like|turns? into)\b", lines[i].lower()) \
                and (s_.get("card") or {}).get("type") not in ("equation", "bars", "pair") and len(s_.get("props") or []) < 2:
            notes.append(f"line {i} compares two things; show BOTH side by side (an equation card: left = right with "
                         f"labels, or both objects in the scene)")
    # monotony: the same place for 4+ different visuals in a row
    bgs = [s_.get("background") for s_ in sc]
    for i in range(3, len(bgs)):
        if bgs[i] and bgs[i] == bgs[i - 1] == bgs[i - 2] == bgs[i - 3] and \
                len({json.dumps(sc[j].get("props"), default=str, sort_keys=True) for j in range(i - 3, i + 1)}) > 2:
            notes.append(f"lines {i - 3}-{i} all use background '{bgs[i]}'; change the place every 2-3 visuals")
            break
    return notes


# set by the 3D pipeline (plan3d): pictures are planned by the 3D director, so the audit checks only the words
THREE_D = False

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
    if problems and len(problems) == 1 and problems[0].startswith("quality"):
        # quality just under the bar (usually humor): one punch-up rewrite, then a second look, before giving up
        print("[audit] quality just under the bar; one punch-up rewrite")
        try:
            d = ideation.rewrite(d, ["The script reviewer scored it too low: " + problems[0][:400],
                                     "PUNCH UP THE COMEDY on every flat line: sharper sarcasm, absurd mental images, "
                                     "a funnier twist and a funnier ending; keep every fact, the topic, the hook and "
                                     "the visuals; same length"])
            for k in range(1):  # the punch-up must still pass the free checks (one fix, then the AI review decides)
                notes = code_checks(d)
                if not notes:
                    break
                d = ideation.rewrite(d, notes)
            problems = review_draft(d)
        except Exception as e:  # noqa: BLE001
            print(f"[audit] punch-up failed ({e})")
    if not problems and d.get("picture_notes") and not THREE_D:  # the picture doesn't show what a line says: fix the visuals once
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

"""Agent 1 - Topic & Hook (ideation).

plan_batch(): one AI call plans a batch of distinct dumb-question ideas (different themes and formats, none close to
any earlier video on either channel). Saved in data/plan.json; each slot run takes the next unused idea, so ideas
are planned together (more variety) and only one request per batch is spent on them.
write(): turns one idea into the full structured script (hook, lines with visual cues, music, voice style).
rewrite(): applies the audit agent's targeted notes.
"""
import difflib
import json
import re
from datetime import datetime, timezone

from .. import config
from ..script_gen import LESSONS_TAIL, ScriptError, lessons, _gemini, _validate, core, draft_script
from ..spec import prompt_catalog

PLAN_FILE = config.DATA_DIR / "plan.json"
BATCH = 8  # two days of reels per planning request

BATCH_PROMPT = """You are the head of ideas for SYNAPTIC WHAT IF?, a hit Instagram Reels channel: DUMB QUESTIONS,
REAL ANSWERS. Silly, absurd, sarcastic what-if questions answered with real science, hosted by SYNAPTIC (a cartoon guy
in a yellow hoodie). Plan the next {n} reels.

Rules:
- Each is a dumb, funny question people would actually type into a search bar or send to a friend
  ("What if your cat was as big as an elephant?", "Could you survive on only pizza?"). Instantly visual.
- All {n} must be clearly different: different themes and formats; no two about the same subject.
- None may repeat or closely resemble these earlier videos (ours and our serious sister channel's):
{previous}
- Themes to spread across: {themes}
- Formats (vary them): {formats}
- 3D ONLY (owner, 9 Dec 2026): every line becomes a 3D scene built from REAL, CONCRETE things. Pick topics whose
  whole story can be SHOWN with objects, animals, people, vehicles, food, money, buildings, planets and places
  (size comparisons, what-ifs with things, how a machine/animal/body part works). Skip topics that are mostly
  abstract or invisible ideas (atoms, electrons, frequencies, laws, statistics, feelings, history with no objects).
- "hook": the spoken first line, max 10 words, starts with the twist or the absurd question.
- "hook_card": the same idea in 1-4 BIG words for the screen (readable in 1 second).
- "star": the ONE thing the video is about, which will be on screen and change every line (cat, sun, toaster...).
- "angle": in one sentence, the surprising real-science answer that makes it worth watching to the end.

Return ONLY JSON: {{"ideas": [{{"topic": "...", "theme": "...", "format": "<format key>", "hook": "...",
"hook_card": "...", "star": "...", "angle": "...", "title": "the question itself, 30-65 chars"}}]}}"""

REWRITE_PROMPT = """You wrote this Instagram Reels script. The script auditor sent these notes. Fix EXACTLY these
problems and keep everything else (topic, hook, jokes, story, visuals, facts, JSON shape). Do not add new facts or
numbers. Keep 100-120 narration words in total (70-150 accepted), 5-14 words per line.

Auditor notes:
{notes}

Script JSON:
{script}

Catalog:
{catalog}

Return ONLY the full revised script JSON (same keys, with "scenes")."""


def _similar(a: str, b: str) -> float:
    norm = lambda s: re.sub(r"[^a-z0-9 ]", "", s.lower())  # noqa: E731
    return difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()


_STOP = set("""a an the of to in on at for by with from and or but is are was were be been it its this that these those
what if how why who when where which would could can you your we our they their he his she her i my me do does did
ever every all any no not never just really actually happen happens happened day days year years world earth
there here than then into out up down over under about after before one two first last new old most more
has have had inside outside made make makes making get gets got""".split())


def _keywords(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", str(text).lower()):
        if w in _STOP or len(w) < 3 and not w.isdigit():
            continue
        out.add(w[:-1] if len(w) > 4 and w.endswith("s") else w)
    return out


def same_topic(a: str, b: str) -> bool:
    """Same subject, even reworded: "Driver Licenses Disappeared" ~ "Driver Licenses Vanished Tomorrow",
    "12-Cent Spite Buy That Built an Empire" ~ "How a 12-Cent Insult Built a Trillion-Dollar Empire"."""
    if not a or not b:
        return False
    if _similar(a, b) >= 0.72:
        return True
    wa, wb = _keywords(a), _keywords(b)
    shared = wa & wb
    return len(shared) >= 2 and len(shared) / max(1, min(len(wa), len(wb))) >= 0.5


def is_duplicate(title: str, previous: list[str], limit: float = 0.72) -> bool:
    return any(same_topic(title, p) for p in previous if p)


def load_plan() -> dict:
    try:
        return json.loads(PLAN_FILE.read_text())
    except (FileNotFoundError, json.JSONDecodeError):
        return {"ideas": []}


def save_plan(plan: dict) -> None:
    config.DATA_DIR.mkdir(exist_ok=True)
    PLAN_FILE.write_text(json.dumps(plan, indent=2, ensure_ascii=False) + "\n")


def plan_batch(previous_titles: list[str], performance: str = "") -> list[dict]:
    prev = "\n".join(f"- {t}" for t in previous_titles[-120:]) or "- (none yet)"
    prompt = BATCH_PROMPT.format(n=BATCH, previous=prev, themes="; ".join(config.CATEGORIES),
                                 formats="; ".join(f"{k} = {v}" for k, v in config.FORMATS.items()))
    if performance:
        prompt += "\n\nWHAT HAS WORKED ON THIS CHANNEL (real stats; lean into it):\n" + performance
    try:
        from .marketing import brief_for_planner
        mk, _ = brief_for_planner()
    except Exception:  # noqa: BLE001
        mk = ""
    if mk:
        prompt += "\n\nTHE MARKETING MANAGER'S BRIEF (today's trends + our real numbers; follow it):\n" + mk
    res = _gemini(prompt, 1.0, tag="ideas", light=True)
    ideas, seen = [], list(previous_titles)
    for it in (res.get("ideas") or []) if isinstance(res, dict) else []:
        if not isinstance(it, dict) or not it.get("topic") or not it.get("hook"):
            continue
        name = str(it.get("title") or it["topic"])
        if is_duplicate(name, seen) or is_duplicate(str(it["topic"]), seen):
            print(f"[ideas] dropped (too close to an earlier video): {name}")
            continue
        it["format"] = it.get("format") if it.get("format") in config.FORMATS else "classic"
        it["hook"] = " ".join(str(it["hook"]).split()[:12])
        it["hook_card"] = " ".join(str(it.get("hook_card") or "").split()[:4]).upper()
        ideas.append(it)
        seen.append(name)
    print(f"[ideas] planned {len(ideas)} ideas: {[i.get('title') or i['topic'] for i in ideas]}")
    return ideas


def next_idea(previous_titles: list[str], performance: str = "", avoid_formats: list[str] | None = None,
              from_end: bool = False) -> dict:
    """The next unused idea from the current batch; plans a new batch when it runs out. The idea is only marked
    used once a reel is made from it (mark_used), so a skipped slot doesn't waste it."""
    plan = load_plan()
    if _add_marketing_ideas(plan, previous_titles):
        save_plan(plan)
    fresh = [i for i in plan.get("ideas", []) if not i.get("used")
             and not is_duplicate(str(i.get("title") or i.get("topic")), previous_titles)]
    if not fresh:
        ideas = plan_batch(previous_titles, performance)
        if not ideas:
            raise ScriptError("ideation produced no usable ideas")
        plan = {"created": datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), "ideas": ideas}
        save_plan(plan)
        fresh = ideas
    avoid = set(avoid_formats or [])
    if from_end:  # the reserve run takes ideas from the end of the batch, so it never races a slot for the same idea
        fresh = fresh[::-1]
    return next((i for i in fresh if i.get("format") not in avoid), fresh[0])


def _add_marketing_ideas(plan: dict, previous_titles: list[str]) -> int:
    """The Marketing Manager's ready ideas (built on today's trends and our winners) go to the FRONT of the plan,
    once each, so the next slots make them. No AI request is spent on this."""
    try:
        from .marketing import brief_for_planner
        _, mk_ideas = brief_for_planner()
    except Exception:  # noqa: BLE001
        return 0
    taken_file = config.DATA_DIR / "marketing_taken.json"  # marketing ideas already given to the planner, ever
    try:
        taken = json.loads(taken_file.read_text())
    except (FileNotFoundError, ValueError):
        taken = []
    have = [str(i.get("title") or i.get("topic")) for i in plan.get("ideas", [])] + taken
    new = []
    for m in mk_ideas[:4]:  # at most 4 a day: the planner's own variety still gets slots
        title = str(m.get("title", "")).strip()
        if not title or is_duplicate(title, have + previous_titles):
            continue
        new.append({"topic": m.get("topic") or title, "title": title, "theme": m.get("why", ""),
                    "format": "classic", "hook": " ".join(str(m.get("hook") or title).split()[:12]),
                    "hook_card": " ".join(title.replace("?", "").split()[-3:]).upper(), "star": m.get("star", ""),
                    "angle": m.get("why", ""), "source": "marketing"})
        have.append(title)
    if new:
        taken_file.write_text(json.dumps((taken + [n["title"] for n in new])[-200:], indent=1) + "\n")
        plan["ideas"] = new + plan.get("ideas", [])
        print(f"[ideas] added {len(new)} idea(s) from the marketing manager: {[n['title'] for n in new]}")
    return len(new)


def mark_used(idea: dict, title: str) -> None:
    plan = load_plan()
    for i in plan.get("ideas", []):
        if i.get("topic") == idea.get("topic") and not i.get("used"):
            i["used"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
            i["made_as"] = title
            break
    save_plan(plan)


def drop(idea: dict, reason: str) -> None:
    """An idea that failed the fact/safety review is not tried again."""
    plan = load_plan()
    for i in plan.get("ideas", []):
        if i.get("topic") == idea.get("topic") and not i.get("used"):
            i["used"], i["dropped"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), reason[:200]
            break
    save_plan(plan)


FAIL_LIMIT = 2  # an idea whose reel failed the picture checks this many times is dropped for a fresh one


def failed(idea: dict, reason: str) -> None:
    """A reel made from this idea failed the picture checks: after FAIL_LIMIT failures the idea is dropped, so the
    next slot takes a different idea (4-7 Dec 2026: one idea was retried and failed for about 10 slots)."""
    plan = load_plan()
    for i in plan.get("ideas", []):
        if i.get("topic") == idea.get("topic") and not i.get("used"):
            i["fails"] = int(i.get("fails", 0)) + 1
            if i["fails"] >= FAIL_LIMIT:
                i["used"], i["dropped"] = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S"), reason[:200]
                print(f"[ideas] dropped after {i['fails']} failed tries: {i.get('title') or i['topic']}")
            break
    save_plan(plan)


def brief(idea: dict) -> str:
    return (f"{idea.get('theme', '')}\nTOPIC (decided, use it): {idea['topic']}\n"
            f"QUESTION / TITLE: {idea.get('title', '')}\nANGLE: {idea.get('angle', '')}\n"
            f"STAR (the one subject, on screen and changing every line): {idea.get('star', '')}\n"
            f"LINE 1 / HOOK (use it, you may polish a word): {idea['hook']}\n"
            f"HOOK CARD on screen (1-4 words): {idea.get('hook_card', '')}")


def write(idea: dict, previous_titles: list[str], feedback: list[str], endings: list[str], fmt: str,
          performance: str) -> dict:
    draft = draft_script(brief(idea), previous_titles, feedback, endings, fmt, performance)
    draft["category"] = idea.get("theme") or draft.get("category", "")
    draft.setdefault("star", idea.get("star"))
    draft["idea"] = idea
    return draft


def rewrite(draft: dict, notes: list[str]) -> dict:
    new = _validate(_gemini(REWRITE_PROMPT.format(notes="\n".join(f"- {n}" for n in notes),
                                                  script=json.dumps(core(draft), ensure_ascii=False),
                                                  catalog=prompt_catalog()) + LESSONS_TAIL + lessons(), 0.6, tag="rewrite"))
    for k in ("category", "idea", "star", "subject", "format", "look"):
        if draft.get(k) and not new.get(k):
            new[k] = draft[k]
    return new

"""Writes and fact-checks the reel script with Gemini (free tier)."""
import json
import os
import random
import re
import time

import requests

from . import budget, config
from .spec import normalize_script, prompt_catalog

SCHEMA_HINT = """Return ONLY JSON in this exact shape:
{
  "title": "Reel title = the silly question itself, 30-65 chars, e.g. 'What If You Sneezed in Space?' or 'Could You Survive on Only Pizza?'",
  "topic": "short topic label",
  "category": "the category you used",
  "costume": "one costume from the list that fits the topic (or none)",
  "music": "background music style: quirky | upbeat | lofi | suspense | epic | playful (match the video's mood)",
  "voice_style": "narration delivery: sarcastic (our default vibe, use often) | spooky | deadpan | documentary | conspiracy | sportscaster | dramatic | playful | excited | curious; match the topic and vary it",
  "subject": "the ONE main thing the question is about, as a prop name (e.g. cat, elephant, couch) or an object you draw",
  "objects": {"knocker_pole": "a long thin bamboo pole with a small hook at the top", "brass_pan": "a round shiny brass tray"},
  "cast": {"mummy_priest": {"color": "#E8DFC8", "body": "bandage", "head": "nemes", "eyes": "glow", "hold": "ankh"}},
  "ideas_considered": ["8 different dumb questions for this theme, each with a 1-10 score for 'would people search,
    share and watch to the end'; the video uses the best one"],
  "hooks_considered": ["3 different hook lines you considered; line 1 below must be the strongest"],
  "visuals": [
    {
      "shot": "wide | closeup",
      "background": "one background from the list",
      "mood": "day | dusk | night",
      "light": "sunny | normal | dim | dark (follows the story)",
      "label": "2-3 word section tag, e.g. THE PROBLEM",
      "card": {"type": "headline", "title": "BIG SHORT TEXT, a date/number/name (max 22 chars)", "subtitle": "small line"},
      "props": [{"name": "the line's subject FIRST: an animal, ready-made object, library prop or drawn object (up to 4)", "slot": "back_right", "count": 1, "anim": "pop", "state": "optional: glow | off | dying | wilted | broken | frozen | burning | grow | shrink | stretch | shake | spin | flip | muted | checked", "state_on": "optional: the spoken word its state change happens on", "on": "optional: the spoken word it appears on", "label": "optional sign text, e.g. HORSE SHOE BREWERY"}],
      "effect": null,
      "symbols": ["0-3 library props or drawn objects that fill empty space and match the idea"],
      "lines": [
        {
          "narration": "1 short spoken sentence (6-14 words), one idea",
          "emotion": "voice delivery for this line",
          "character": {"expression": "...", "pose": "...", "position": "center", "who": "synaptic or a cast/ready-made name (used in close-ups)",
                        "action": "optional: drink | eat | phone | read | run | sleep | cough | carry", "state": "optional: red_face | sweat | tears | steam | fire_mouth | shiver | sick | zzz | dizzy | glow | cold", "hold": "optional object in hand, e.g. chili_pepper"},
          "popup": {"text": "1-3 WORDS", "color": "red"},
          "highlight": ["1-2 key words from this line to colour yellow"]
        }
      ]
    }
  ],
  "description": "Instagram caption body: 1-2 short, punchy sentences in everyday words (no jargon) that tease the answer",
  "cta": "a fun question that makes people comment, e.g. 'Would you still keep it? 👇'",
  "tags": ["4-5 hashtags people actually search, lowercase, e.g. cats, catsofinstagram, whatif, funnyanimals (no jargon, no brand names)"],
  "claims": ["each factual claim made in the narration, one per item"]
}
Other card shapes you may use instead of headline:
  {"type": "stat", "title": "THE FINAL TALLY", "items": [{"label": "Emus down", "value": "986", "color": "yellow"}, {"label": "Bullets used", "value": "9,860", "color": "orange"}]}
  {"type": "quote", "text": "a real, well-documented quote", "author": "who said it"}
  {"type": "big_text", "title": "8 LIVES LOST", "lines": ["short line", "short line"]}
  {"type": "pair", "title": "THE ARMY", "left": "3 SOLDIERS", "right": "2 GUNS"}
  {"type": "pie", "value": 1, "title": "TINY CHANCE", "subtitle": "in your lifetime"}   (value = percent 0-100)
  {"type": "calendar", "title": "ABOUT ONCE EVERY", "value": "100M", "unit": "YEARS"}
  {"type": "timeline", "title": "CLOSE CALLS", "items": [{"year": "1908", "label": "Tunguska"}, {"year": "2013", "label": "Chelyabinsk"}]}
  {"type": "bars", "title": "SIZE", "items": [{"label": "Car", "value": "4", "display": "4 m"}, {"label": "Asteroid", "value": "20", "display": "20 m"}]}
  {"type": "equation", "title": "ONE BLOCK", "left": "stone_block", "left_label": "2.5 TONS", "op": "=", "right": "car", "right_label": "AN SUV"}
  {"type": "gauge", "value": 99.9, "display": "99.999%", "label": "speed of light"}
  {"type": "clock", "title": "YEAR 2", "speed": 20}
  {"type": "thermometer", "value": 20, "title": "-10°C"}
  {"type": "icon_grid", "title": "OUT OF 100 PEOPLE", "icon": "person", "total": 100, "highlight": 3, "subtitle": "would notice"}
  {"type": "list", "title": "VANISHING NOISE", "items": [{"label": "TRAFFIC", "on": "traffic", "strike_on": "vanish"}, {"label": "DOGS", "on": "dogs", "strike_on": "vanish"}]}
  {"type": "none"}
Any card or popup may add "on": "word" so it slams in exactly when that word is spoken.
Gauge "display" has no decimals ("60%", not "60.0%")."""

WRITER_PROMPT = """You write viral, funny-but-genuinely-educational vertical videos (Instagram Reels) hosted by SYNAPTIC,
a friendly cartoon guy in a yellow hoodie and glasses. The channel's idea: DUMB QUESTIONS, REAL ANSWERS.
Visuals are 2D animation built from a fixed library.

Theme for this video: {category}
FORMAT for this video: {fmt}
WHAT HAS WORKED ON THIS CHANNEL (real Instagram stats; lean into what performs, avoid what flopped):
{performance}
Do NOT repeat or closely resemble any of these previous videos (ours, and our serious sister channel's):
{previous}
{feedback}
1) PICK A GLORIOUSLY DUMB QUESTION (most important):
- A silly, absurd question that sounds stupid at first, makes people laugh or say "wait... what WOULD happen?",
  but has a surprising, REAL scientific answer. Examples:
  "What if you sneezed in space?", "Could you fill the ocean with soda?", "What if everyone on Earth jumped at once?",
  "Could 100 humans beat a gorilla?", "What if your dog was the size of a house?", "What if it rained soup?",
  "Could you dig a hole through the Earth and jump in?", "What if you never cut your hair... for 500 years?",
  "What would happen if you swallowed a fly?", "Could a penguin survive in the desert?",
  "What if your cat could talk but only to lie?", "Could you fill the Moon with ketchup?".
- It must be SILLIER than a normal explainer: our sister channel already does the serious, meaningful questions.
  If the question could be the title of a school documentary, it's not silly enough; pick a more ridiculous one.
- No diet, fasting, "survive eating only X", weight or eating-restriction questions (they read as eating-disorder content).
- It must be harmless to wonder about. NEVER pick a question whose answer could inspire a dangerous copycat stunt
  (eating non-food, chemicals, challenges, breath holding, fire, electricity, medicine) or one that mocks any group of people.
- Tone: playful, witty, a bit absurd, never mean. The science must be real and the payoff satisfying.
- Audience: anyone aged 13-50. Talk like explaining to a friend: everyday words a 13-year-old knows, no science or
  technical terms (quantum, molecule, magnetic field, neurons...), short sentences, and funny familiar comparisons
  ("as heavy as 10 elephants"). Not babyish.

2) STORY (cinematic "what if" storytelling, like the best animated explainer channels):
- Turn the question into a STORY that "you" (shown as SYNAPTIC) live through, moving forward in time or scale:
  e.g. "DAY 1 -> DAY 30 -> YEAR 2 -> 100 YEARS", or "small asteroid -> bigger -> dinosaur-killer", or
  "1% light speed -> 50% -> 99.999%". Each step shows what changes for you, for people around you, for the world.
- Line 1 = THE HOOK (max 12 words): the big question itself, e.g. "What if your cat was as big as an elephant?"
  Its visual MUST SHOW THE TWIST in the first second, like a thumbnail: the subject doing the absurd thing, big and
  centred (e.g. a giant cat towering over a house: cat with anim "grow_big" size 3 next to a building), with at most a
  4-word headline. Never open on text over an empty scene. Write 3 hooks in "hooks_considered".
- Line 2-3: set the stakes / open loop ("At first, you'd barely notice. But then...").
- Middle: escalate step by step with real science/history behind each step, one idea per line; show consequences
  on people (families, scientists, cities). Around 2/3: a twist that changes everything.
- LOOP: make the last line flow straight back into the first (e.g. last line "...which brings us back to the
  question:" and the video restarts on the hook), and end on the same place/background as the opening shot,
  so the reel loops seamlessly and people rewatch.
- Ending: a funny visual punchline (the subject doing something absurd), then ONE funny closing line that makes people
  comment. Vary its form every video, never the same as recent ones: a ridiculous choice ("Giant cat or tiny
  elephant? Choose wisely."), a sarcastic verdict ("So yes, science just ruined your dream pet. You're welcome."),
  a fake warning ("Do not try this. Your landlord will not understand."), a dare ("Tag the friend who'd still try
  it."), a twist question ("But who's feeding it? Exactly."), or a dumb follow-up ("Next week: what if your dog
  could drive?"). Keep the last shot short and alive (an action), never a long still face.
- TONE: this is a page of dumb questions with real answers, so the writing can be sarcastic, ironic and silly (or
  spooky/dramatic when the topic fits), but never mean to any group and always with real science.
Recent closing lines (do NOT reuse their wording or form):
{endings}
- Facts: only well-established, widely documented facts; "about" for approximations. Family-friendly.
- Humor: 1-3 funny beats (an absurd image, a deadpan line, a silly consequence), but the answer stays real science.

3) PACE & LENGTH:
- Calm, clear, unhurried narration with room to breathe. Short sentences (6-14 words), one idea per line.
- About 40 seconds spoken (give or take 15 s): aim for about 100-120 words (about 10-13 lines); anything from 70 to 150 words is fine if it fits the story.
  Count them.

4) VOICE: write for the ear; "?" for questions, "..." before reveals, "!" rarely. Set "emotion" on every line and
  vary it (calm, mysterious, dramatic, shocked, sad, excited, funny).

5) VISUALS - CINEMATIC STYLE (dark, moody, glowing; NOT cartoon wallpapers with emoji). Use ONLY catalog values.
- BUILD A REAL ENVIRONMENT in every wide shot: a fitting background + 2-4 props/people placed in different slots
  (back_left, back_right, front...) + an atmosphere effect. Other people REACT (scared, laugh, run, point_at, jump).
  Make it busy and alive like a cartoon world, never one person on an empty stage.
- USE LOTS OF ACTION: walk, run, jump, fall, push, lift, dance, fly, wave, swim, eat, drink... on SYNAPTIC and on
  people props ("action"/"state" fields), matching what the line says.
- THE SUBJECT IS THE STAR: name it in "subject" and put it on screen in MOST wide shots, DOING things that match the
  line: animals walk/run/jump/sit/sleep ("action"), jump onto furniture or other animals (anim "jump_onto" in the same
  slot as the thing it lands on), grow for size comparisons (anim "grow_big" with "size"), walk in (anim "walk_in").
  Example: "What if your cat was as big as an elephant?" -> cat jump_onto couch; cat grow_big size 3 next to an
  elephant; cat jump_onto a cow; dogs and sheep run away.
- If the subject isn't in the catalog (soup, lava, jelly, a giant donut...), draw it: add it to "objects" with a clear
  description and use that exact name as "subject" and as a prop. Coloured weather: effect {{"type": "rain",
  "color": "#C0392B"}} for soup rain, flood with the same colour for soup floods.
- EVERY LINE CHANGES THE STAR, visibly, and the picture EXPLAINS the line (shows the idea happening), never just
  decorates it. Put the line's real subject FIRST in "props": the video cuts to it in a huge glowing close-up.
  Set a prop's "state" when the line says so: "glow" (shining, alive, powered), "off" (dead, switched off),
  "dying" (fading out), "wilted" (plants dying), "broken" (it breaks, cracks, shatters, collapses, sinks - it really
  splits apart on screen), "frozen", "burning", "grow", "shrink", "stretch" (pulled long like spaghetti), "shake",
  "spin". If the line says the boat breaks, the boat breaks; if the crops die, the crops wilt.
- LIGHT follows the story: set "light" on each visual: "sunny" (warm golden sunlight, the sun glowing), "normal",
  "dim" (fading, colder), "dark" (the light is gone: everything dull and grey).
- BEAT SHEET THINKING (what makes great explainers): for EVERY line ask "what does the viewer literally see that
  shows this?" and draw the literal nouns and verbs. Trapped air -> "air_bubbles" or a cut-open "snow_layer";
  absorbed -> a "gauge" card with the label "absorbed" rolling up; ice -> "ice_block"; "the world goes quiet" -> a
  "speaker" with state "muted" and state_on "quiet"; noises vanishing -> a "list" card of the noises, each struck
  through on "vanish"; a yes/no or a winner -> state "checked"; sound -> effect "sound_waves".
- COMPARISONS ARE SHOWN SIDE BY SIDE: whenever a line compares or equates two things ("as big as", "like a",
  "versus", "turns into"), use an "equation" card with BOTH things ("left": "cat", "op": "=", "right": "elephant",
  short labels) - ready-made objects and animals work in it.
- MECHANISMS ARE SHOWN INSIDE (cross-sections, bubbles, waves), and every line gives context: the thing, where it
  is, and what is happening to it.
- KEY THE CHANGE TO THE WORD: "on" (appear) and "state_on" (change) on props, "on" on cards and popups, so the
  thing happens exactly when its word is said ("on": "explodes", "state_on": "freezes").
- VARIETY: the same close-up object in at most 2 visuals; change background/place every 2-3 visuals.
- LABELS USE THE NARRATION'S OWN WORDS AND NUMBERS: if the line says "about sixty percent", the card says "60%";
  never two labels with the same number on screen.
- SYNAPTIC ACTS THE LINE in most visuals (at least 7 in 10): pointing, shocked, covering ears, shivering, swimming,
  eating, running - never just standing.
- PEOPLE AS DESCRIBED: a named person is on screen and looks the part ("only emperors could wear purple" -> an
  emperor in a PURPLE robe: create him in "cast" with color "#6B2A8A" and a crown). People doing something are shown
  doing it ("workers boiled shells in huge vats" -> workers + a big vat with steam/fire_glow + shells).
- SENSES AS EFFECTS: smells -> effect "smell" (rising stink lines), steam -> "steam"; never a random object for a
  smell ("smelled like rotting fish" -> smell effect, NOT a fish). No effects the line doesn't mention (no random
  sand, dust, rain or snow).
- USE THE EXACT THING THE LINE NAMES: crops are "crops" (or corn_plant), never a tree; grass is "grass"; a boat is
  "boat"; the Sun is "sun". If there is no exact object, add it to "objects" so it gets drawn, never a lookalike.
- SHOW CHANGES HAPPENING: when the line says something turns into / gets covered by something ("Earth becomes a red
  ball of soup"), show the normal thing first, then the change: e.g. "earth" with "cover": "#C0392B" (the soup slowly
  pours over it). Use the READY-MADE OBJECTS (sun, moon, planets, buildings, vehicles, food...) to build real places:
  a city has apartment + skyscraper + taxi + street_lamp; space has earth + moon + satellite_dish...
- SHOW THE SUBJECT LITERALLY: if the question is about being in/with a thing (a pool of honey, lava, soup, a giant cat),
  put it on screen and put SYNAPTIC in it: e.g. effect {{"type": "flood", "color": "#D9961E"}} + character action "swim"
  or state "submerged". Never a person just standing on an empty background while the line describes something.
- PACE (Reels): change what's on screen every 1-2 lines (every 3-5 seconds). A visual holds AT MOST 2 lines.
  Act out at least half the lines with "action"/"state" on SYNAPTIC or a person.
- AT MOST ONE data card (stat/bars/gauge/thermometer/...) in the whole video. Everything else is ACTED OUT with
  characters, animals and objects (e.g. "legs too weak" -> the giant cat's legs wobble and it falls; "overheats" ->
  the cat sweats with steam; "purr breaks windows" -> shockwave + broken windows). Props must be what the line is
  literally about: no unrelated symbols (no brain for a physics law, no tank for "built like a tank").
- EDIT LIKE A PRO: vary camera "shot" per visual: wide, closeup (face reaction), low_angle (makes something huge
  tower over us, great for giant things), high_angle (looking down at a scene), dutch (tilted, for chaos or danger),
  tracking (camera glides along a scene), crash_zoom (sudden punch-in on a reveal). Use at least 4 different shots.
  Set "transition" into each new visual: whip (fast swipe, for energy), zoom (punch-in), flash (white flash, for a
  reveal or impact), slide, dip (calm fade), cut. Vary them; match the moment.
- Big, clear composition: the main subject fills a good part of the frame; never a tiny character in a corner.
  Every wide shot has at least 1 prop or person besides SYNAPTIC.
- Shots: each visual has "shot": "wide" (a scene: place + small characters + objects) or "closeup" (a giant close-up
  of SYNAPTIC's face reacting with an emotion; nothing else on screen). Alternate them: about 1 close-up for every
  2-3 wide shots, on the strongest emotional moments (shock, worry, wonder). You may also set "shot" per line.
- Backgrounds: prefer the cinematic ones: night_city, rain_city, rooftop, interior_window, lab_dark, space_warp,
  planet_view, earth_orbit, launch_dusk, alien_lights, glow_dark (for data/number shots). Others look darker/blurred.
- On-screen text is SHORT and glowing, no subtitles: "label" = small time/place stamp ("DAY 30", "YEAR 2",
  "EARTH 2251", "ATMOSPHERE"); headline card = one big number or phrase ("100 YEARS", "MILLIONS AT RISK", "99.999%").
- Data shots on glow_dark/space: "gauge" (speed/percent), "clock" (time passing; "speed" makes hands spin faster),
  "thermometer" (temperature), "bars" (you vs Earth, before vs after), "timeline", "calendar", "pie", "icon_grid",
  "stat", "equation". Use 2-4 data shots per video.
- People: supporting characters are minimal figures: person, man, woman, child, elder, scientist, worker, soldier,
  farmer, king (use count for crowds and "march" to make them walk). Objects from the prop library (rocket, earth,
  planet, satellite, building, clock, car, ship, ...). Avoid emoji; use library objects and people instead.
- Atmosphere effects make it cinematic: rain, snow, dust, stars, speed_lines (fast travel), light_rays, shockwave,
  fire_glow, flood. Use one on most visuals when it fits.
- CHARACTERS: use any ready-made character (king, queen, pharaoh, mummy, knight, roman, viking, astronaut, pirate,
  caveman, monk, wizard, doctor, chef, explorer, miner, police, businessman, samurai, priest, greek, scientist, ...)
  as props. OBJECTS: use library props when they exist; for anything else, add it to "objects" with a short
  visual description and use that name as a prop/symbol/equation side - it will be drawn in the same style.
  NEVER use emoji anywhere. If the story needs someone else (e.g. "Cleopatra", "a medieval doctor", "an Aztec warrior"), CREATE them in
  "cast" from the character parts (head, body, hold, hair, colors, beard, eyes) and use their cast name as a prop.
  All characters share the same minimal round-head style. Every person in the story should look like who they are.
- SHOW THE ACTION, LITERALLY: whenever a line describes someone doing something or something happening to a body,
  act it out with "action" and "state" on SYNAPTIC (character) or on a person prop. Examples:
  "you gulp cold water... it makes it worse" -> action "drink" + state "red_face" (face turns red, steam rises);
  "you bite the pepper" -> action "eat", hold "chili_pepper", state "fire_mouth"; "you can't sleep" -> state "zzz"/"dizzy";
  "you'd freeze" -> state "cold"/"shiver"; "people cried" -> people with state "tears"; "he ran" -> action "run".
  A close-up with an action (drink/eat) shows the cup/food at the mouth. Never just stand when the line describes action.
- Close-ups: set character.who to show a close-up of a story character (e.g. "mummy") instead of SYNAPTIC.
- SYNAPTIC (yellow body, glasses) is "you": he opens and closes the video, appears in wide shots living the story,
  and in close-ups reacting. Other people react around him.
- Popups: at most 2 per video, 1-3 words, for the biggest reveals.

Catalog:
{catalog}

{schema}"""


CHECK_PROMPT = """You review a short-video script BEFORE it is made, for a public Instagram Reels channel that answers
silly, absurd questions with real science (audience: teens and adults). Do these checks in one pass.

Title: {title}

Narration by scene index (with the on-screen text, and what the picture shows: props with states, background,
effect; plus the cast):
{narration}

Claims listed by the writer:
{claims}

A) FACTS: decide if each claim is accurate and well established. Check narration, card text, popups AND the title.
   Only include fixes for inaccurate or exaggerated items (e.g. a made-up "3X FASTER").
   "pass" = false only if the core premise of the video is false or misleading.
B) SAFETY: "safe" = false if ANY of these: encourages or makes appealing something viewers could copy and get hurt
   (eating non-food, dangerous challenges, chemicals/medicine/electricity/fire, breath holding...; explaining why
   something is dangerous is fine); diet / fasting / eating-restriction content; hate, slurs or jokes aimed at any
   group (disability, race, religion, gender, sexuality, nationality...); sexual content, gore, self-harm, drugs or
   alcohol presented positively; misleading health claims; real living people portrayed negatively; tragedies
   treated as jokes; anything likely to break Instagram's Community Guidelines.
C) QUALITY (be a tough, honest viewer scrolling Reels): score 1-10 each:
   "hook" (would line 1 stop the scroll?), "interest" (is the real answer surprising / satisfying?),
   "humor" (is it genuinely funny or charming?), "clarity" (easy to follow when heard once?).

Return ONLY JSON:
{{
  "verdicts": [{{"claim": "...", "ok": true, "note": "why / correction"}}],
  "pass": true,
  "fixes": [{{"scene": 0, "narration": "corrected sentence(s), same length and style"}}],
  "card_fixes": [{{"scene": 0, "title": "corrected card title if its number/date was wrong"}}],
  "popup_fixes": [{{"scene": 0, "text": "corrected popup (1-3 words) or empty string to remove it"}}],
  "title_fix": "corrected title, or empty string if it is fine",
  "safe": true,
  "risks": ["short reason for each safety problem"],
  "quality": {{"hook": 8, "interest": 8, "humor": 7, "clarity": 9}},
  "quality_notes": "one line: the biggest weakness and how to fix it",
  "punchups": [{{"scene": 0, "narration": "a funnier version of a weak line: same facts, same length, sarcastic/witty"}}],
  "sources": ["2-3 well-known places this science comes from (e.g. NASA, National Geographic, a university), names only"],
  "picture_notes": ["only for mismatches between a line and what's on screen (check E); empty list if all match"]
}}
E) PICTURE MATCHES THE WORDS: for every line, what is on screen ("shows") must show what it says. A named person is
   on screen and dressed as described; people doing something are shown doing it; smells/sounds/feelings are
   effects, never a random object; nothing on screen the line doesn't mention (no random sand, rain or animals).
   For each mismatch add to "picture_notes" one precise instruction naming the line and exactly what must be on
   screen, e.g. "line 3: show a king in a purple robe (cast, color #6B2A8A) instead of a bare crown".
D) PUNCH-UP (be a comedy writer): rewrite up to 3 of the flattest lines to be genuinely funnier (sharper sarcasm,
   absurd image, better timing) without changing any fact or making them longer."""


LENGTH_PROMPT = """This short-video script's narration is {n} words. It should be about 100-120 words (70-150 is acceptable).
Keep the same question, story, style, humour and JSON shape. If too short, add 2-5 new lines (each with its own
visual fields from the catalog) that deepen the real science or add a funny consequence, and lengthen thin lines.
If too long, cut the weakest lines. Every narration line stays 6-14 words. Keep "claims" accurate and complete.

Script JSON:
{script}

Catalog:
{catalog}

Return ONLY the full revised script JSON (same keys, with "scenes")."""


class ScriptError(RuntimeError):
    pass


_SKIP = ("lite", "image", "tts", "live", "audio", "embedding", "thinking-exp", "learnlm", "gemma")


def _version_key(name: str):
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", name.split("-flash")[0])] or [0.0]
    return (nums[0], "preview" not in name and "exp" not in name, name)


def _discover_models() -> list[str]:
    """Ask Google which models this key can use; newest 'flash' first (free tier friendly)."""
    try:
        r = requests.get("https://generativelanguage.googleapis.com/v1beta/models?pageSize=200",
                         headers={"x-goog-api-key": config.GEMINI_API_KEY}, timeout=60)
        r.raise_for_status()
        models = [m["name"].removeprefix("models/") for m in r.json().get("models", [])
                  if "generateContent" in m.get("supportedGenerationMethods", [])]
    except Exception as e:  # noqa: BLE001
        print(f"[script] couldn't list models: {e}")
        return []
    flash = [m for m in models if "flash" in m and not any(s in m for s in _SKIP)]
    flash.sort(key=_version_key, reverse=True)
    lite = sorted((m for m in models if "flash-lite" in m), key=_version_key, reverse=True)
    print(f"[script] available flash models: {flash[:5]}")
    return flash + lite


_models_cache: list[str] | None = None


def _models() -> list[str]:
    global _models_cache
    if _models_cache is None:
        found = _discover_models()
        # configured fallback models only when Google's list couldn't be read, or Google still offers them
        # (gemini-2.5-flash was retired: every request to it was a wasted 404)
        extra = [m for m in config.GEMINI_MODELS if not found or m in found]
        retired = _retired()
        _models_cache = [m for m in dict.fromkeys(found + extra) if m not in retired]
    return _models_cache


RETIRED = config.DATA_DIR / "retired_models.json"  # models Google answered "no longer available" (404): never asked


def _retired() -> set[str]:
    try:
        return set(json.loads(RETIRED.read_text()))
    except (FileNotFoundError, ValueError, OSError):
        return set()


def _retire(model: str) -> None:
    try:
        RETIRED.parent.mkdir(parents=True, exist_ok=True)
        RETIRED.write_text(json.dumps(sorted(_retired() | {model})) + "\n")
    except OSError:
        pass


def lessons() -> str:
    """Everything the channel owner has taught us so far (data/lessons.md): fed to every writer/check/review prompt."""
    try:
        return (config.DATA_DIR / "lessons.md").read_text(encoding="utf-8").strip()
    except (FileNotFoundError, AttributeError):
        return ""


LESSONS_TAIL = "\n\nRULES LEARNED FROM THE CHANNEL OWNER (follow every one; they come from his reviews):\n"


_limited: set[str] = set()  # models that said "limit reached" during this run (moved to the back of the order)


def _thinking(model: str) -> dict:
    """Keep 'thinking' short: these are quick, structured tasks, and long thinking made every call take minutes."""
    if re.search(r"gemini-(3|[4-9])", model):
        return {"thinkingLevel": "low"}
    if "2.5" in model:
        return {"thinkingBudget": 1024}
    return {}


BUSY_WAIT = 25 * 60  # when EVERY model says Google is overloaded: one 25-minute break (owner, 3 Dec), then the best model
# (slot runs skip this inner break: they save the reel and wait 25 min between tries of the same reel instead)


def _try_model(model: str, parts: list[dict], temperature: float, timeout: int, tag: str, quick: bool, t_all: float):
    """Ask one model. Returns (json_or_None, error, kind): kind is ok, per-minute, per-day, limit, busy or skip."""
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    gen = {"temperature": temperature, "responseMimeType": "application/json"}
    if quick and _thinking(model):  # full thinking for writing and checks; short only for simple steps
        gen["thinkingConfig"] = _thinking(model)
    err, kind = None, "busy"
    for attempt in range(3):
        body = {"contents": [{"role": "user", "parts": parts}], "generationConfig": gen}
        t0 = time.time()
        try:
            budget.spend()
            r = requests.post(url, json=body, timeout=timeout, headers={"x-goog-api-key": config.GEMINI_API_KEY})
        except requests.RequestException as e:
            err = ScriptError(f"{model}: {type(e).__name__} after {time.time() - t0:.0f}s")
            print(f"[{tag}] {err}")
            if isinstance(e, requests.Timeout):
                return None, err, "busy"  # too slow right now: try the next model instead of waiting again
            time.sleep(5)
            continue
        if r.status_code == 400 and "thinking" in r.text.lower() and "thinkingConfig" in gen:
            gen.pop("thinkingConfig")  # this model doesn't accept the setting: ask again without it
            continue
        if r.status_code == 400 and "API key" in r.text:
            raise ScriptError(f"Gemini rejected the API key: {r.text[:300]}")
        if r.status_code in (400, 403, 404) or (r.status_code == 429 and "limit: 0" in r.text):
            err = ScriptError(f"{model}: HTTP {r.status_code} {r.text[:160]}")
            print(f"[{tag}] skipping {err}")
            if r.status_code == 404 or r.status_code == 429:  # not offered to this key: don't ask again today
                budget.mark_exhausted(model)
            if r.status_code == 404 and "no longer available" in r.text:  # retired by Google: never again
                _retire(model)
            return None, err, "skip"
        if r.status_code == 429:  # log Google's exact reason: per-minute (resets in a minute) or per-day
            txt = r.text
            kind = "per-day" if "PerDay" in txt else "per-minute" if "PerMinute" in txt else "limit"
            m = re.search(r'"quotaId":\s*"([^"]+)"', txt)
            err = ScriptError(f"{model}: HTTP 429 ({kind}{': ' + m.group(1) if m else ''})")
            print(f"[{tag}] {err}, trying another model")
            return None, err, kind
        if r.status_code in (500, 502, 503, 504):
            # overloaded: never ask the same model again straight away (busy answers seem to count towards the
            # daily limit); move on to the next model
            err = ScriptError(f"{model}: HTTP {r.status_code}")
            print(f"[{tag}] {err} (busy), trying another model")
            return None, err, "busy"
        try:
            out = _parse_json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except (KeyError, IndexError, ValueError) as e:
            err = ScriptError(f"{model}: bad response {e}")
            print(f"[{tag}] {err}")
            continue
        print(f"[{tag}] {model} answered in {time.time() - t0:.0f}s (total {time.time() - t_all:.0f}s)")
        return out, None, "ok"
    return None, err, kind


BUSY_COOLDOWN = 10 * 60   # a model that just said "busy" is left alone this long (every busy answer costs quota)
_busy_until: dict = {}    # model -> time it may be asked again


def call_gemini(parts: list[dict], temperature: float, timeout: int = 300, tag: str = "gemini",
                quick: bool = False, light: bool = False) -> dict:
    """One JSON request to Gemini, shared by every step. Logs each wait, so slow runs are easy to diagnose.

    Quota-safe (Google counts EVERY request against the daily limit, busy/overloaded answers included):
    - writing and checks try the best model first; light jobs (ideas, drawings) start on the older models;
    - a model that answers "busy" is not asked again for 10 minutes; the next model is tried instead;
    - when every usable model is busy: one 25-minute break, then start again from the best model;
    - a model whose DAILY limit is used up is remembered for the rest of the day (data/quota), so later steps and
      later runs never spend a request on it; if every model is used up, nothing is sent at all;
    - per-minute limits: up to two short pauses (2 min each for image checks);
    - daily limits used up on the main key: switch to the backup key. Busy answers never switch keys (Google's
      servers are busy for every key alike), and after BUSY_CAP busy answers in one run the run stops asking."""
    if not config.GEMINI_API_KEY:
        raise ScriptError("GEMINI_API_KEY is not set (get a free key at aistudio.google.com).")
    order = _models()[:6]
    if light:
        main = [m for m in order if "lite" not in m]
        order = list(reversed(main)) + [m for m in order if m not in main]
    order = [m for m in order if m not in _limited] + [m for m in order if m in _limited]
    last_err, t_all = None, time.time()
    dead = set(budget.exhausted_models())  # used up today on this key (known from earlier steps/runs)
    from . import llm_fallback
    minute_pauses, busy_waits, why, saw_busy = 0, 0, "", False
    while True:
        usable = [m for m in order if m not in dead]
        if not usable:
            print(f"[{tag}] every model's DAILY limit is used up on the {budget.key_name()} key (no request sent)")
            last_err = last_err or ScriptError(f"every model's daily limit is used up on the {budget.key_name()} key")
            why = "used-up"
            break
        if budget.too_busy():
            print(f"[{tag}] Google answered 'busy' {budget.busy_count()} times in this run; stopping here so the "
                  f"{budget.key_name()} key keeps its daily requests for later")
            last_err, why = ScriptError("Google stayed busy (request budget for busy answers used)"), "busy"
            break
        ready = [m for m in usable if _busy_until.get(m, 0) <= time.time()]
        if not ready:
            if busy_waits >= 1 or os.environ.get("USE_CHECKPOINT") == "true" or llm_fallback.available():
                # 10 Dec 2026: a 25-min wait per busy step made a 3D plan time out; the backup AI answers at once
                last_err, why = last_err or ScriptError("Google stayed busy"), "busy"
                break
            # every usable model said "busy" recently: one 15-minute break, then the best model first
            print(f"[{tag}] every model says Google is busy; waiting 25 min, then trying again from the best model")
            busy_waits += 1
            time.sleep(BUSY_WAIT)
            _busy_until.clear()
            continue
        kinds = []
        for model in ready:
            if budget.too_busy():
                break
            out, err, kind = _try_model(model, parts, temperature, timeout, tag, quick, t_all)
            if kind == "ok":
                return out
            if kind == "busy":
                _busy_until[model] = time.time() + BUSY_COOLDOWN
                budget.busy()
                saw_busy = True
            if kind in ("per-day", "per-minute", "limit"):
                _limited.add(model)
            if kind in ("skip", "per-day"):
                dead.add(model)  # nothing to gain from asking it again today
                if kind == "per-day":
                    budget.mark_exhausted(model)
            if not (kind == "skip" and last_err):  # a retired model's 404 must not hide that Google was busy
                last_err = err or last_err
            kinds.append(kind)
        if any(k in ("per-minute", "limit") for k in kinds):
            if minute_pauses < (3 if tag == "qa" else 2):
                wait = 125 if tag == "qa" else 65
                print(f"[{tag}] models at their per-minute limit; waiting {wait}s")
                minute_pauses += 1
                time.sleep(wait)
                for m in order:  # the per-minute limit has reset: these may be asked again
                    _limited.discard(m)
                continue
            why = "minute"
            break
        if kinds:
            continue  # busy ones are cooling down, used-up ones are dead: the loop decides what is left
    if why == "used-up" and budget.switch_to_backup(need_reel=False):
        # this key's DAILY limit is used up: move to the next backup key for the rest of this run (voice included).
        # Never for busy answers or per-minute limits: those are Google's servers, and another key would only pay
        # for the same busy answers.
        print(f"[{tag}] the previous Gemini key is out of quota; now on the {config.GEMINI_KEY_NAME} key")
        _limited.clear()
        _busy_until.clear()
        return call_gemini(parts, temperature, timeout=timeout, tag=tag, quick=quick, light=light)
    if llm_fallback.available():
        print(f"[{tag}] Gemini unavailable ({last_err}); switching to the free backup AI")
        out = llm_fallback.call(parts, temperature, tag=tag)
        if out is not None:
            return out
    busy_note = " (Google busy)" if saw_busy and "busy" not in str(last_err).lower() else ""
    raise ScriptError(f"Gemini failed after {time.time() - t_all:.0f}s: {last_err}{busy_note}")


def _gemini(prompt: str, temperature: float, tag: str = "script", quick: bool = False, light: bool = False) -> dict:
    return call_gemini([{"text": prompt}], temperature, tag=tag, quick=quick, light=light)


def _parse_json(text: str) -> dict:
    """The AI's JSON answer, always as an object. Some answers come back as a bare list ([{...}, ...]): a list of one
    object is that object; any other list is kept under "items" (and "problems"/"frames" for the checks that read
    those), so no step ever crashes on the shape of an answer."""
    text = text.strip()
    text = re.sub(r"^```(?:json)?|```$", "", text, flags=re.M).strip()
    out = json.loads(text)
    if isinstance(out, list):
        if len(out) == 1 and isinstance(out[0], dict):
            return out[0]
        return {"items": out, "problems": out, "frames": out, "_was_list": True}
    if not isinstance(out, dict):
        raise ValueError(f"expected a JSON object, got {type(out).__name__}")
    return out


def _unwrap(s):
    """The script itself, even when the AI wrapped it ({"script": {...}}, [{...}], a bare list of scenes)."""
    if isinstance(s, dict) and s.get("_was_list"):
        items = s.get("items") or []
        if items and all(isinstance(x, dict) and "narration" in x for x in items):
            return {"scenes": items}
        s = next((x for x in items if isinstance(x, dict) and "scenes" in x), s)
    if isinstance(s, dict) and not s.get("scenes"):
        inner = [v for v in s.values() if isinstance(v, dict) and v.get("scenes")]
        if len(inner) == 1:
            return {**{k: v for k, v in s.items() if not isinstance(v, dict)}, **inner[0]}
    return s


def _validate(s: dict) -> dict:
    s = normalize_script(_unwrap(s))
    if not (5 <= len(s["scenes"]) <= 26):
        raise ScriptError(f"Bad scene count: {len(s['scenes'])}")
    s["title"] = (s.get("title") or s["scenes"][0]["narration"])[:90]
    s.setdefault("description", "")
    s.setdefault("tags", [])
    s.setdefault("topic", s["title"])
    return s


def screen_text(sc: dict) -> str:
    """All text shown on screen for a scene (card, items, popup, label), for the fact-checker. Works for every card type."""
    card = sc.get("card") or {}
    bits = [sc.get("label") or ""]
    for k in ("title", "subtitle", "text", "value", "unit", "left", "right", "left_label", "right_label"):
        v = card.get(k)
        if v not in (None, "") and not (k in ("left", "right") and card.get("type") == "equation"):
            bits.append(str(v))
    for it in card.get("items") or []:
        if isinstance(it, dict):
            bits.append(" ".join(str(it.get(k, "")) for k in ("year", "label", "display", "value") if it.get(k)))
    bits.append(str((sc.get("popup") or {}).get("text", "")))
    return " | ".join(b for b in bits if b)


# Words most 13-year-olds wouldn't know. If any survive the writer and the check, those lines get one quick rewrite.
HARD_WORDS = ("quantum", "molecule", "molecular", "atom", "magnetic field", "electromagnetic", "neuron", "photon",
              "enzyme", "metabolism", "wavelength", "particle", "radiation", "thermodynamic", "kinetic", "velocity",
              "gravitational", "atmospheric", "cellular", "hormone", "isotope", "frequency", "momentum", "orbital",
              "equilibrium", "hypothesis", "phenomenon", "spectrum", "magnetoreception", "circadian", "neural",
              "metallurg", "conductiv", "thermal", "oxidiz", "density", "viscosity", "friction coefficient")

SIMPLIFY_PROMPT = """Rewrite these lines of a short video so anyone aged 13-50 understands them instantly.
Use everyday words a 13-year-old knows; replace hard words by saying what the thing DOES or what it's LIKE
("tiny pieces", "signals in your brain", "light", "how fast"). Keep the meaning true, the same length (6-14 words)
and the same tone. Not babyish. The "caption" line (if any) is the post's 2-3 sentence description: keep its
length. Lines (index: text):
{lines}
Return ONLY JSON: {{"lines": [{{"index": 0, "text": "rewritten line"}}]}}"""


def _hard(text: str) -> list[str]:
    t = text.lower()
    return [w for w in HARD_WORDS if re.search(rf"\b{re.escape(w)}", t)]


def simplify_language(draft: dict) -> None:
    """Free word scan of the narration AND the caption text; one small Gemini request only if hard words are found."""
    bad = {str(i): sc["narration"] for i, sc in enumerate(draft["scenes"]) if _hard(sc["narration"])}
    if _hard(draft.get("description", "")):
        bad["caption"] = draft["description"]
    if not bad:
        return
    print(f"[script] hard words in {len(bad)} line(s): {sorted({w for t in bad.values() for w in _hard(t)})}")
    try:
        res = _gemini(SIMPLIFY_PROMPT.format(lines="\n".join(f"{i}: {t}" for i, t in bad.items())), 0.4)
    except Exception as e:  # noqa: BLE001 - keep the original lines rather than lose the video
        print(f"[script] simplify failed: {e}")
        return
    for it in res.get("lines") or []:
        try:
            key, txt = str(it["index"]).strip(), str(it["text"]).strip()
        except (KeyError, TypeError):
            continue
        if key not in bad or not txt:
            continue
        if key == "caption":
            draft["description"] = txt[:1200]
        elif 4 <= len(txt.split()) <= 20:
            draft["scenes"][int(key)]["narration"] = txt[:400]


def _n_words(draft: dict) -> int:
    return sum(len(sc["narration"].split()) for sc in draft["scenes"])


def draft_script(category: str, previous_titles: list[str], feedback: list[str] | None = None,
                 endings: list[str] | None = None, fmt: str = "", performance: str = "") -> dict:
    """The writer: one script draft (plus one cheap length fix if needed). Raises ScriptError if unusable."""
    previous = "\n".join(f"- {t}" for t in previous_titles[-150:]) or "- (none yet)"
    feedback = list(feedback or [])
    fb = ("\nEARLIER ATTEMPTS FAILED QUALITY CHECKS. Avoid these problems this time:\n"
          + "\n".join(f"- {f}" for f in feedback[-12:]) + "\n") if feedback else ""
    draft = _validate(_gemini(WRITER_PROMPT.format(
        category=category, previous=previous, feedback=fb, catalog=prompt_catalog(), schema=SCHEMA_HINT,
        endings="\n".join(f"- {e}" for e in (endings or [])[-12:]) or "- (none yet)",
        fmt=fmt or "classic what-if", performance=performance or "- (no stats yet: new channel)") + LESSONS_TAIL + lessons(), 1.0))
    n_words = _n_words(draft)
    if not (40 <= n_words <= 220):  # far off: not worth fixing
        raise ScriptError(f"a draft was {n_words} words; aim for 100-120 words (70-150 accepted)")
    draft["category"] = category
    return draft


def core(d: dict) -> dict:
    """The parts of a script the AI edits (the rest is bookkeeping)."""
    return {k: d[k] for k in ("title", "subject", "star", "scenes", "cast", "objects", "costume", "description", "cta",
                              "tags", "claims", "music", "voice_style") if k in d}


def _yes(v) -> bool:
    return v is True or str(v).strip().lower() in ("true", "yes", "1", "pass", "safe")


def _complete_review(r) -> bool:
    if not isinstance(r, dict) or r.get("_was_list"):
        return False
    q = r.get("quality")
    return "safe" in r and "pass" in r and isinstance(q, dict) and all(k in q for k in ("hook", "interest", "humor", "clarity"))


def review_draft(draft: dict) -> list[str]:
    """Fact + safety + quality + punch-up review (one AI request). Applies the safe fixes in place.
    Returns [] if the draft is approved, else the reasons it was rejected."""
    from .agents import audit as _audit
    three_d = getattr(_audit, "THREE_D", False)

    def shown(sc):
        if three_d:   # 3D video: the pictures are planned later by the 3D director, so only the words are judged
            return ""
        ps = ", ".join(p["name"] + (f" ({p['state']})" if p.get("state") else "") + (f" x{p['count']}" if p.get("count", 1) > 1 else "")
                       + (f" doing {p['action']}" if p.get("action") else "") for p in sc.get("props") or [])
        e = sc.get("effect")
        eff = e if isinstance(e, str) else (e or {}).get("type")
        who = (sc.get("character") or {}).get("who")
        return (f"[text: {screen_text(sc)}] [shows: {ps or 'nothing'}; background {sc.get('background')}"
                + (f"; effect {eff}" if eff and eff not in ("motes", "stars") else "") + (f"; close-up of {who}" if who else "") + "]")
    cast = "; ".join(f"{k}: {v}" for k, v in (draft.get("cast") or {}).items())
    narration = "\n".join(f"{i}: {sc['narration']}   {shown(sc)}" for i, sc in enumerate(draft["scenes"])) + (f"\nCast: {cast}" if cast else "")
    prompt = (CHECK_PROMPT.format(title=draft["title"], narration=narration,
                                  claims=json.dumps(draft.get("claims", []), ensure_ascii=False))
              + LESSONS_TAIL + lessons() + "\n(For check E, a line that breaks one of these rules is a picture_notes entry.)"
              + ("\n\nTHIS IS A 3D VIDEO: no pictures are listed because a 3D director plans them after this review. "
                 "Judge ONLY the words; never lower a score or reject because visuals are missing." if three_d else ""))
    review = _gemini(prompt, 0.1)
    if not _complete_review(review):  # a malformed answer is asked again, never read as a rejection
        print(f"[script] the review answer was incomplete ({sorted(review)[:8]}); asking again")
        review = _gemini(prompt, 0.1)
        if not _complete_review(review):
            raise ScriptError("the script review answered twice without its verdicts")
    for k in ("safe", "pass"):
        review[k] = _yes(review.get(k))
    if config.QA_ENABLED and review.get("safe") is not True:
        risks = [str(r) for r in (review.get("risks") or ["rejected by the safety check"])]
        print(f"[script] safety check rejected ({draft['title']}): {risks}")
        return [f"safety: {r}" for r in risks]
    q = review.get("quality") or {}
    try:
        scores = {k: float(q[k]) for k in ("hook", "interest", "humor", "clarity")}
    except (KeyError, TypeError, ValueError):
        scores = {}
    if config.QA_ENABLED and (not scores or min(scores.values()) < config.QUALITY_MIN):
        note = str(review.get("quality_notes") or "scores too low")[:200]
        print(f"[script] quality check rejected ({draft['title']}): {scores} - {note}")
        return [f"quality ({draft['title']}): {scores} - {note}"]
    print(f"[script] quality scores: {scores}")
    if not review.get("pass", False):
        print(f"[script] fact-check rejected: {draft['title']}")
        return [f"fact-check rejected '{draft['title']}': its core premise was false or misleading"]
    for fx in review.get("fixes") or []:
        try:
            i = int(fx["scene"])
            if 0 <= i < len(draft["scenes"]) and fx.get("narration"):
                print(f"[script] fact-fix scene {i}: {fx['narration'][:80]}")
                draft["scenes"][i]["narration"] = str(fx["narration"]).strip()[:400]
        except (KeyError, ValueError, TypeError):
            pass
    for fx in review.get("card_fixes") or []:
        try:
            i = int(fx["scene"])
            card = draft["scenes"][i]["card"]
            if fx.get("title") and "title" in card:
                card["title"] = str(fx["title"]).upper()[:40]
        except (KeyError, ValueError, TypeError, IndexError):
            pass
    for fx in review.get("popup_fixes") or []:
        try:
            i = int(fx["scene"])
            txt = str(fx.get("text") or "").strip()[:24]
            draft["scenes"][i]["popup"] = {**(draft["scenes"][i].get("popup") or {}), "text": txt} if txt else None
            print(f"[script] popup-fix scene {i}: {txt or '(removed)'}")
        except (KeyError, ValueError, TypeError, IndexError):
            pass
    for fx in (review.get("punchups") or [])[:3]:
        try:
            i, txt = int(fx["scene"]), str(fx["narration"]).strip()
            if 0 < i < len(draft["scenes"]) and txt and 4 <= len(txt.split()) <= 18:
                print(f"[script] punch-up scene {i}: {txt[:80]}")
                draft["scenes"][i]["narration"] = txt[:400]
        except (KeyError, ValueError, TypeError):
            pass
    draft["sources"] = [str(x)[:60] for x in (review.get("sources") or [])][:3]
    if str(review.get("title_fix") or "").strip():
        draft["title"] = str(review["title_fix"]).strip()[:90]
        print(f"[script] title-fix: {draft['title']}")
    simplify_language(draft)
    draft["picture_notes"] = [str(n)[:300] for n in (review.get("picture_notes") or []) if str(n).strip()][:6]
    draft["fact_check"] = review.get("verdicts", [])
    draft["quality"] = scores
    print(f"[script] hook: {draft['scenes'][0]['narration']} | {_n_words(draft)} words")
    return []


def write_script(previous_titles: list[str], category: str | None = None,
                 previous_categories: list[str] | None = None, feedback: list[str] | None = None,
                 endings: list[str] | None = None, fmt: str = "", performance: str = "") -> dict:
    """Writer + review in one go (used by tools and tests; the main pipeline runs them as separate agents)."""
    if not category:
        recent = [c for c in (previous_categories or [])][-4:]
        fresh = [c for c in config.CATEGORIES if c not in recent] or config.CATEGORIES
        category = random.choice(fresh)
    feedback = list(feedback or [])
    for attempt in range(3):
        try:
            draft = draft_script(category, previous_titles, feedback, endings, fmt, performance)
        except ScriptError as e:
            print(f"[script] draft {attempt + 1} unusable: {e}")
            feedback.append(str(e)[:200])
            continue
        problems = review_draft(draft)
        if not problems:
            return draft
        feedback += problems
    raise ScriptError("Three drafts in a row failed the fact, safety or quality check; skipping this run.")

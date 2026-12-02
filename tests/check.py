"""Fast offline checks run on every push (no API keys needed)."""
import json

from reelbot.script_gen import CHECK_PROMPT, SCHEMA_HINT, WRITER_PROMPT
from reelbot.spec import normalize_script, prompt_catalog
from reelbot import config

# prompts must format without KeyError (literal braces must be doubled)
WRITER_PROMPT.format(category="x", previous="- a", feedback="", endings="- e", fmt="f", performance="p", catalog=prompt_catalog(), schema=SCHEMA_HINT)
CHECK_PROMPT.format(title="t", narration="0: a", claims="[]")
from reelbot.script_gen import LENGTH_PROMPT  # noqa: E402
LENGTH_PROMPT.format(n=1, script="{}", catalog="x")

# visuals -> lines flattening keeps the visual on screen
s = normalize_script({"title": "T", "visuals": [
    {"background": "desert", "card": {"type": "headline", "title": "1932"},
     "lines": [{"narration": "One two.", "emotion": "excited"}, {"narration": "Three four.", "emotion": "funny"}]}]})
assert len(s["scenes"]) == 2 and s["scenes"][1]["background"] == "desert", s
assert s["scenes"][1]["card"]["title"] == "1932"

# Synaptic opens and closes every video, but may be hidden in middle scenes
h = normalize_script({"scenes": [{"narration": "Hi.", "character": {"position": "hidden"}},
                                 {"narration": "Mid.", "character": {"position": "hidden"}},
                                 {"narration": "Bye.", "character": {"position": "hidden"}}]})
pos = [x["character"]["position"] for x in h["scenes"]]
assert pos == ["corner", "hidden", "corner"], pos

# the fact-checker's screen-text helper must handle every card type
from reelbot.script_gen import screen_text  # noqa: E402
from reelbot.spec import normalize_scene  # noqa: E402
cards = [{"type": "headline", "title": "1932", "subtitle": "x"}, {"type": "stat", "items": [{"label": "a", "value": "1"}]},
         {"type": "quote", "text": "q", "author": "a"}, {"type": "big_text", "title": "T", "lines": ["l"]},
         {"type": "pair", "left": "a", "right": "b"}, {"type": "pie", "value": 3, "title": "3%"},
         {"type": "calendar", "value": "100M", "unit": "years"}, {"type": "timeline", "items": [{"year": "1908", "label": "a"}, {"year": "2013", "label": "b"}]},
         {"type": "bars", "items": [{"label": "a", "value": "1"}, {"label": "b", "value": "2"}]},
         {"type": "icon_grid", "total": 10, "highlight": 2}, {"type": "equation", "left": "stone_block", "right": "car"}, {"type": "none"}]
for c in cards:
    sc = normalize_scene({"narration": "x y.", "card": c, "popup": {"text": "Wow"}, "symbols": ["gear"]}, 0)
    screen_text(sc)

# quality-gate prompts format, and the gate is on by default
from reelbot.qa import VISUAL_PROMPT  # noqa: E402
VISUAL_PROMPT.format(n=3, title="t", texts="x")
assert config.QA_ENABLED and config.QUALITY_MIN >= 6

# Instagram caption stays inside Instagram's limits
from reelbot.instagram import caption_for  # noqa: E402
cap = caption_for({"title": "What If You Sneezed in Space?", "description": "x" * 5000,
                   "tags": ["space", "#Space", "science fun"] + [f"t{i}" for i in range(40)]})
assert len(cap) <= 2200 and cap.count("#") <= 30, (len(cap), cap.count("#"))
assert "#sciencefun" in cap and cap.count("#space") == 1

# the brand reaches the renderer
from reelbot.spec import build_render_spec  # noqa: E402
assert build_render_spec(s, [], [1.0, 1.0], "a.wav")["brand"] == config.BRAND_NAME
print("checks ok:", json.dumps({"scenes": len(s["scenes"]), "brand": config.BRAND_NAME}))

# autofix applies a repair without touching narration, and drops broken drawn objects
import reelbot.script_gen as _sg  # noqa: E402
from reelbot.autofix import fix_scenes, FIX_PROMPT  # noqa: E402
FIX_PROMPT.format(problems="-", scenes="-", catalog="-", objects="-")
fx = normalize_script({"title": "T", "objects": {"blob": "a blob"}, "scenes": [
    {"narration": "One two three.", "card": {"type": "headline", "title": "WAY TOO LONG HEADLINE"}, "props": [{"name": "blob"}]},
    {"narration": "Four five six.", "popup": {"text": "Wow"}}]})
fx["drawn"] = {"blob": "<g><rect/></g>"}
_orig = _sg._gemini
_sg._gemini = lambda *a, **k: {"scenes": [{"index": 0, "scene": {"narration": "CHANGED", "card": {"type": "headline", "title": "SHORT"}}}],
                               "remove_objects": ["blob"]}
assert fix_scenes(fx, [{"scene": 0, "issue": "card text cut off"}])
_sg._gemini = _orig
assert fx["scenes"][0]["narration"] == "One two three." and fx["scenes"][0]["card"]["title"] == "SHORT", fx["scenes"][0]
assert "blob" not in fx["drawn"] and all(p["name"] != "blob" for sc in fx["scenes"] for p in sc["props"])
print("autofix ok")

# backup AI: Gemini-style parts convert to OpenAI-style messages
from reelbot.llm_fallback import _messages, _size  # noqa: E402
m, v = _messages([{"text": "hi"}])
assert m[0]["content"] == "hi" and not v
m, v = _messages([{"text": "look"}, {"inline_data": {"mime_type": "image/jpeg", "data": "QUJD"}}])
assert v and m[0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")
assert _size("llama-3.3-70b-versatile") == 70.0
print("fallback ok")

from reelbot.script_gen import _hard, SIMPLIFY_PROMPT  # noqa: E402
SIMPLIFY_PROMPT.format(lines="0: x")
assert _hard("Quantum particles move") == ["quantum", "particle"] and not _hard("tiny pieces move")
print("simple words ok")

from reelbot.spec import _text  # noqa: E402
assert _text("HEAT CONDUCTIVITY", 16) == "HEAT CONDUCTIVITY"
assert _text("ONE TWO THREE FOUR FIVE SIX", 12) == "ONE TWO"
assert _text("short", 16) == "short"
import reelbot.script_gen as _sg2  # noqa: E402
_d = {"description": "Physics and metallurgy make it a nightmare.", "scenes": [{"narration": "A plain easy line here."}]}
_o = _sg2._gemini
_sg2._gemini = lambda *a, **k: {"lines": [{"index": "caption", "text": "Science turns it into a nightmare."}]}
_sg2.simplify_language(_d)
_sg2._gemini = _o
assert _d["description"] == "Science turns it into a nightmare.", _d
print("caption + word-cut ok")

# per-slot guard
from datetime import datetime, timezone  # noqa: E402
from reelbot.main import slot_start, slot_has_video  # noqa: E402
st = slot_start(datetime(2026, 12, 1, 12, 5, tzinfo=timezone.utc))
assert (st.hour, st.minute) == (9, 22), st  # 10:37 post time - 75 min lead
assert slot_has_video([{"date": "20261201-110500", "media_id": "1"}], st)
assert not slot_has_video([{"date": "20261201-090000", "media_id": "1"}, {"date": "20261201-110500"}], st)
assert slot_start(datetime(2026, 12, 1, 1, 0, tzinfo=timezone.utc)).day == 30
print("slot guard ok")

# shot planner, story-driven states and light, and the audit agent's free checks
from reelbot.spec import plan_shots, infer_states  # noqa: E402
from reelbot.agents.audit import code_checks  # noqa: E402
_sc = [{"start": 0, "end": 5, "props": [{"name": "boat"}], "shot": "wide"},
       {"start": 5, "end": 9, "props": [{"name": "boat", "state": "broken", "state_t0": 5}], "shot": "wide"},
       {"start": 9, "end": 12, "props": [], "shot": "closeup"}]
_shots = plan_shots(_sc, "boat")
assert all(b["start"] < a["end"] + 1e-6 and a["end"] - a["start"] <= 2.5 for a, b in zip(_shots, _shots[1:])), _shots
assert all(a["kind"] != b["kind"] or a["scene"] != b["scene"] for a, b in zip(_shots, _shots[1:])), _shots
assert any(s["kind"] == "hero" and s.get("subject") == "boat" for s in _shots), _shots
_st = [{"narration": "Then the sun goes out.", "props": [{"name": "sun"}, {"name": "crops"}]},
       {"narration": "The crops die and the boat breaks apart.", "props": [{"name": "crops"}, {"name": "boat"}]}]
infer_states(_st)
assert _st[0]["light"] == "dark" and _st[0]["props"][0]["state"] == "off", _st
assert _st[1]["props"][0]["state"] == "wilted" and _st[1]["props"][1]["state"] == "broken", _st
assert code_checks({"scenes": [{"narration": "What if the sun switched off?", "card": {"title": "SUN OFF"}}] +
                    [{"narration": t, "props": []} for t in ("Plants stop growing.", "Oceans start to freeze.",
                     "Your boat gets stuck.", "Snacks run out fast.", "So say thanks today.")], "title": "x"})[0].startswith("total narration")
print("shots + states + audit ok")

# patient, quality-first Gemini calls (simulated answers: no network)
import json as _json  # noqa: E402
from reelbot import script_gen as _g, llm_fallback as _lf  # noqa: E402
_g._models_cache, _lf.available = ["new", "old"], (lambda: False)
config.GEMINI_API_KEY, config.GEMINI_BACKUP_API_KEY = "x", ""
_sleeps, _seq, _asked = [], [], []
_g.time.sleep = lambda s: _sleeps.append(s)
class _R:
    def __init__(s, code, text=""): s.status_code, s.text = code, text
    def json(s): return _json.loads(s.text)
_OK = _R(200, _json.dumps({"candidates": [{"content": {"parts": [{"text": '{"ok": 1}'}]}}]}))
def _post(url, **k):
    _asked.append(url.split("/models/")[1].split(":")[0])
    return _seq.pop(0) if _seq else _OK
_g.requests.post = _post
import tempfile as _tf  # noqa: E402
from pathlib import Path as _P  # noqa: E402
from reelbot import budget as _bud  # noqa: E402
_bud.FILE, _bud._state = _P(_tf.mkdtemp()) / "quota.json", None   # tests never touch the real data/quota.json
_seq[:] = [_R(503), _R(503)]   # every model busy: no instant retry, one 15-min wait, then the BEST model answers
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1} and 900 in _sleeps and _asked == ["new", "old", "new"], (_asked, _sleeps)
assert _bud.used() == 3, _bud.used()   # every request is counted against the key's daily budget
_asked.clear(); _g._limited.clear()
_seq[:] = [_R(503)]            # one busy model: straight on to the next one, no waiting
_g.call_gemini([{"text": "x"}], 0.1)
assert _asked == ["new", "old"], _asked
_asked.clear()
_g.call_gemini([{"text": "x"}], 0.1, light=True)          # simple jobs start on the older model
assert _asked[0] == "old", _asked
_asked.clear(); _seq[:] = [_R(429, "GenerateRequestsPerDayPerProjectPerModel"), _R(429, "PerDay")]
try:
    _g.call_gemini([{"text": "x"}], 0.1)                  # daily limits: no waiting
    raise SystemExit("should have failed")
except _g.ScriptError:
    pass
print("gemini calls ok")

# beat-sheet features: list card, word-keyed changes, figures of speech, explaining scenes stay on screen
from reelbot.spec import normalize_scene, _physical  # noqa: E402
_c = normalize_scene({"narration": "x", "card": {"type": "list", "title": "noise", "on": "Traffic,",
                      "items": [{"label": "traffic", "strike_on": "Vanish."}]}}, 0)["card"]
assert _c["type"] == "list" and _c["on"] == "traffic" and _c["items"][0]["strike_on"] == "vanish", _c
assert "break" not in _physical("they break the law every day")
_w = [{"word": "the", "start": 0.0, "end": 0.2}, {"word": "world", "start": 0.2, "end": 0.5}, {"word": "mutes.", "start": 0.5, "end": 0.9}]
_sp = build_render_spec({"scenes": [{"narration": "the world mutes", "props": [{"name": "speaker", "state": "muted", "state_on": "mutes"}],
                                     "card": {"type": "gauge", "value": 60, "display": "60%"}, "character": {}}]}, _w, [1.0], "a.wav")
assert _sp["scenes"][0]["props"][0]["state_t0"] == 0.5 and all(x["kind"] == "base" for x in _sp["shots"]), _sp["shots"]
print("beat sheet ok")

_bud._state = {}
_bud.spend(50)
assert not _bud.can_start_reel() and _bud.can_start_reel("test") and _bud.left() == 10
print("budget ok")

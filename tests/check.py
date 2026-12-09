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
assert (st.hour, st.minute) == (10, 37), st  # 12:37 post time - 2 h lead (3 slots/day, all after 1:30 PM IST)
assert slot_has_video([{"date": "20261201-110500", "media_id": "1"}], st)
assert not slot_has_video([{"date": "20261201-060000", "media_id": "1"}, {"date": "20261201-110500"}], st)
assert slot_start(datetime(2026, 12, 1, 0, 10, tzinfo=timezone.utc)).day == 30
# GitHub started the 13:37 run at 13:31: it belongs to the 13:37 slot, and its posted reel counts for it
assert (lambda t: (t.hour, t.minute))(slot_start(datetime(2026, 12, 2, 13, 31, tzinfo=timezone.utc))) == (13, 37)
_st2 = slot_start(datetime(2026, 12, 2, 17, 10, tzinfo=timezone.utc))
assert slot_has_video([{"date": "20261202-165737", "media_id": "1"}], _st2)                       # old entries
assert slot_has_video([{"date": "20261202-165737", "posted_at": "20261202-173835", "media_id": "1"}], _st2)
assert not slot_has_video([{"date": "20261202-111000", "posted_at": "20261202-123000", "media_id": "1"}], _st2)
print("slot guard ok")

# saving data: two runs finishing together never erase each other's entries (2 Dec: a posted reel's entry was lost)
from reelbot.sync_data import merge as _merge, MISSING as _MISS  # noqa: E402
_base = [{"date": "1", "title": "a"}]
_mine = _base + [{"date": "3", "title": "skipped"}]
_theirs = _base + [{"date": "2", "title": "posted", "media_id": "9"}]
assert [x["date"] for x in _merge(_base, _mine, _theirs)] == ["1", "2", "3"]
_pb = {"created": "x", "ideas": [{"topic": "t1", "used": False}, {"topic": "t2", "used": False}]}
_pm = {"created": "x", "ideas": [{"topic": "t1", "used": True}, {"topic": "t2", "used": False}]}
_pt = {"created": "x", "ideas": [{"topic": "t1", "used": False}, {"topic": "t2", "used": "dropped"}]}
assert _merge(_pb, _pm, _pt)["ideas"] == [{"topic": "t1", "used": True}, {"topic": "t2", "used": "dropped"}]
assert _merge({"a": 1}, {"a": 1, "b": 2}, {"a": 1, "c": 3}) == {"a": 1, "c": 3, "b": 2}
assert _merge(_MISS, _MISS, {"q": 1}) == {"q": 1} and _merge({"q": 1}, _MISS, {"q": 1}) is _MISS
print("data merge ok")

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
_qd = _P(_tf.mkdtemp())   # tests never touch the real data/quota files
_bud.FILE, _bud.DIR, _bud._mine = _qd / "quota.json", _qd / "quota", None
_seq[:] = [_R(503), _R(503)]   # every model busy: no instant retry, one 15-min wait, then the BEST model answers
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1} and 1500 in _sleeps and _asked == ["new", "old", "new"], (_asked, _sleeps)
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
assert _bud.exhausted_models() == {"new", "old"}   # remembered for the rest of the (Pacific) day
_asked.clear(); _bud._mine = None                  # a LATER run the same day (other file, same folder)
import os as _os  # noqa: E402
_os.environ["GITHUB_RUN_ID"] = "999"
try:
    _g.call_gemini([{"text": "x"}], 0.1)
    raise SystemExit("should have failed")
except _g.ScriptError:
    pass
assert _asked == [], _asked                        # used-up models get ZERO requests in later runs
assert _bud.key_used_up(["new", "old"]) and not _bud.key_used_up(["new", "old"], "test")

# the main key used up for the day -> backup (test) key; busy answers NEVER move a run onto the test key
_qd2 = _P(_tf.mkdtemp()); _bud.DIR, _bud._mine = _qd2 / "quota", None
config.GEMINI_API_KEY, config.GEMINI_BACKUP_API_KEY, config.GEMINI_KEY_NAME = "x", "y", "main"
_g._limited.clear(); _g._busy_until.clear(); _asked.clear(); _sleeps.clear()
_seq[:] = [_R(503), _R(503), _R(503), _R(503)]
try:
    _g.call_gemini([{"text": "x"}], 0.1)
    raise SystemExit("should have failed")
except _g.ScriptError:
    pass
assert config.GEMINI_API_KEY == "x" and config.GEMINI_KEY_NAME == "main", "busy answers must not switch keys"
assert _asked == ["new", "old", "new", "old"] and _sleeps == [1500], (_asked, _sleeps)  # one 15-min break only
_g._busy_until.clear(); _asked.clear()
_seq[:] = [_R(429, "PerDay"), _R(429, "PerDay")]
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1}
assert config.GEMINI_API_KEY == "y" and config.GEMINI_KEY_NAME == "test" and _asked == ["new", "old", "new"], _asked
assert _bud.used("main") == 6 and _bud.used("test") == 1, (_bud.used("main"), _bud.used("test"))

# a run stops asking after BUSY_CAP busy answers on a key (each busy answer costs a request of the daily limit)
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
_g._busy_until.clear(); _asked.clear()
_seq[:] = [_R(503)] * 40
for _ in range(6):
    try:
        _g.call_gemini([{"text": "x"}], 0.1)
    except _g.ScriptError:
        pass
    _g._busy_until.clear()
assert len(_asked) == _bud.BUSY_CAP["test"] == _bud.busy_count("test"), (len(_asked), _bud.busy_count("test"))
_seq[:] = []
config.GEMINI_API_KEY, config.GEMINI_BACKUP_API_KEY, config.GEMINI_KEY_NAME = "x", "", "main"
_bud._mine = None
print("gemini calls ok")

# the voice: main key fails -> backup key; the text steps keep their own key afterwards
from reelbot import tts as _tts  # noqa: E402
_tried = []
def _fake_voice(scenes, work):
    _tried.append(config.GEMINI_API_KEY)
    if config.GEMINI_API_KEY == "x":
        raise RuntimeError("HTTP 503")
    return ("a.wav", [], [])
_tts._narrate_gemini, _tts.time.sleep = _fake_voice, (lambda s: None)
config.GEMINI_API_KEY, config.GEMINI_BACKUP_API_KEY, config.VOICE_ENGINE = "x", "y", "gemini"
assert _tts.narrate([{"narration": "hi"}], _P(_tf.mkdtemp())) == ("a.wav", [], [])
assert _tried == ["x", "y"] and config.GEMINI_API_KEY == "x" and _tts.last_engine == "gemini", _tried
config.GEMINI_BACKUP_API_KEY = ""
print("voice ok")

# the reserve store: a missing branch is empty, an unreachable one is NEVER treated as empty (no wipe),
# never more than 2 reels, oldest first, and two runs can't overwrite each other's change
import subprocess as _sp_  # noqa: E402
from reelbot import reserve as _rs  # noqa: E402
_bare = _P(_tf.mkdtemp()) / "r.git"
_sp_.run(["git", "init", "-q", "--bare", str(_bare)], check=True)
_rs._remote = lambda: str(_bare)
_rs.KEEP = 2  # small stock for the test (real stock: 6)
_rs.time.sleep = lambda s: None
config.OUT_DIR = _P(_tf.mkdtemp())
assert _rs.count() == 0 and _rs.take([]) is None
_v = _P(_tf.mkdtemp()) / "v.mp4"; _v.write_bytes(b"video")
assert _rs.save(_v, {"title": "A"}, "20261202-1") == 1
assert _rs.save(_v, {"title": "B"}, "20261202-2") == 2
assert _rs.save(_v, {"title": "C"}, "20261202-3") == 2 and _rs.count() == 2
_got = _rs.take(["b"])                       # B already posted somehow: skipped and dropped, C is used
assert _got and _got[1]["title"] == "C" and _rs.count() == 0, _got
_rs.save(_v, {"title": "D"}, "20261202-4")
_d = _P(_tf.mkdtemp()) / "r"; _old_sha = _rs._checkout(_d)
_rs.save(_v, {"title": "E"}, "20261202-5")   # another run changed the store meanwhile
try:
    _rs._push(_d, _old_sha)
    raise SystemExit("a stale write must be refused")
except _sp_.CalledProcessError:
    pass
assert _rs.count() == 2
_rs._remote = lambda: "/nonexistent/repo.git"   # GitHub unreachable: errors, but nothing is wiped
try:
    _rs.count()
    raise SystemExit("should have failed")
except RuntimeError:
    pass
assert _rs.take([]) is None
_rs._remote = lambda: str(_bare)
assert _rs.count() == 2
print("reserve ok")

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

_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
_bud.spend(50)
assert not _bud.can_start_reel() and _bud.can_start_reel("test") and _bud.left() == 10
print("budget ok")

# ---- deep-audit fixes (3 Dec 2026) ----
# a wrapped or listed script is unwrapped, never "Bad scene count: 0"
from reelbot.script_gen import _unwrap, _validate as _val, _complete_review, _yes  # noqa: E402
_scn = [{"narration": f"line {i} says a thing here"} for i in range(6)]
assert len(_val({"script": {"title": "x", "scenes": _scn}})["scenes"]) == 6
assert len(_val({"items": _scn, "_was_list": True})["scenes"]) == 6
assert _yes("true") and _yes(True) and not _yes(None) and not _yes("false")
assert not _complete_review({"pass": True}) and _complete_review({"safe": True, "pass": True, "quality": {
    "hook": 8, "interest": 8, "humor": 8, "clarity": 8}})
# an incomplete review answer is asked again (and never drops the idea as "unsafe")
from reelbot import script_gen as _sg  # noqa: E402
_answers = [{"pass": True}, {"safe": "true", "pass": "true", "quality": {"hook": 9, "interest": 9, "humor": 9,
                                                                       "clarity": 9}}]
_old_g = _sg._gemini
_sg._gemini = lambda *a, **k: _answers.pop(0)
_d = {"title": "x", "scenes": [{"narration": "a fine line of words", "props": []} for _ in range(6)]}
assert _sg.review_draft(_d) == [] and not _answers
_sg._gemini = _old_g
print("review answers ok")

# the quota day: later slots keep their share; "used up" is trusted for 3 hours only
from datetime import timedelta as _td  # noqa: E402
assert [_bud.later_slots_today(datetime(2026, 12, 3, h, 22, tzinfo=timezone.utc)) for h in (1, 7, 13)] == [0, 0, 1]
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
_bud.mark_exhausted("m1", "main")
assert "m1" in _bud.exhausted_models("main")
_bud._me()["exhausted"]["main"]["m1"] = (datetime.now(timezone.utc) - _td(hours=4)).isoformat()
assert "m1" not in _bud.exhausted_models("main")
print("quota day ok")

# a slot that was already tried is recognised (the backup timer then spends nothing, or a spare goes first)
from reelbot.main import _slot_already_tried  # noqa: E402
_st3 = slot_start(datetime(2026, 12, 3, 16, 52, tzinfo=timezone.utc))
assert _slot_already_tried([{"date": "20261203-164300", "title": "(skipped)", "media_id": None, "problems": ["x"]}], _st3)
assert not _slot_already_tried([{"date": "20261203-112300", "title": "(skipped)", "media_id": None}], _st3)
print("repeat slot ok")

# Instagram: a publish that timed out but went through is found, never posted twice
from reelbot import instagram as _ig  # noqa: E402
_calls = []
class _IR:
    def __init__(s, code, data): s.status_code, s._d, s.text = code, data, json.dumps(data)
    def json(s): return s._d
_cap = "Can a test reel post? 🤯"
def _ig_post(url, **k):
    _calls.append("post:" + url.rsplit("/", 1)[-1])
    if url.endswith("media_publish"):
        raise _ig.requests.Timeout("slow")
    return _IR(200, {"id": "c1"})
def _ig_get(url, **k):
    _calls.append("get:" + url.rsplit("/", 1)[-1])
    if url.endswith("/media"):
        posted = any(c == "post:media_publish" for c in _calls)
        return _IR(200, {"data": [{"id": "m9", "caption": _cap, "permalink": "p",
                                   "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S+0000")}] if posted else []})
    if "content_publishing_limit" in url:
        return _IR(200, {"data": [{"quota_usage": 1, "config": {"quota_total": 50}}]})
    return _IR(200, {"status_code": "FINISHED"})
_ig.requests.post, _ig.requests.get = _ig_post, _ig_get
_ig.time.sleep = lambda s: None
_ig.host_video = lambda v: "https://example.invalid/v.mp4"
_ig.caption_for = lambda script: _cap
config.IG_USER_ID, config.IG_ACCESS_TOKEN = "u", "t"
assert _ig.upload(_P("v.mp4"), {"title": "x"}) == {"media_id": "m9", "permalink": "p"}
assert _calls.count("post:media_publish") == 1, _calls   # found on Instagram: not published a second time
print("instagram ok")

# data/*.json merge keeps deletions this run made (e.g. a cleared token warning)
assert _merge({"w": 1}, _MISS, {"w": 1}) is _MISS
print("deep audit ok")

# key chain: main used up -> the dedicated backup key -> the test key (never on busy answers)
_g.requests.post = _post
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
config.GEMINI_API_KEY, config.GEMINI_KEY_NAME = "x", "main"
config.GEMINI_EXTRA_API_KEY, config.GEMINI_BACKUP_API_KEY = "b", "y"
_g._limited.clear(); _g._busy_until.clear(); _asked.clear()
_seq[:] = [_R(429, "PerDay"), _R(429, "PerDay")]
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1}
assert config.GEMINI_API_KEY == "b" and config.GEMINI_KEY_NAME == "backup", config.GEMINI_KEY_NAME
_seq[:] = [_R(429, "PerDay"), _R(429, "PerDay")]
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1}
assert config.GEMINI_API_KEY == "y" and config.GEMINI_KEY_NAME == "test", config.GEMINI_KEY_NAME
config.GEMINI_API_KEY, config.GEMINI_KEY_NAME, config.GEMINI_EXTRA_API_KEY, config.GEMINI_BACKUP_API_KEY = "x", "main", "", ""
print("key chain ok")

# checkpoints: save / load / clear on their own branch (the reserve test's local git remote)
from reelbot import checkpoint as _ck  # noqa: E402
_rs._remote = lambda: str(_bare)
_vf = _P(_tf.mkdtemp()) / "voice.wav"; _vf.write_bytes(b"RIFF")
_ck.save({"stage": "voice", "script": {"title": "T"}, "words": [], "durations": [1.0], "tries": 1}, {"voice.wav": _vf})
_got = _ck.load()
assert _got and _got["stage"] == "voice" and _P(_got["_dir"], "voice.wav").read_bytes() == b"RIFF", _got
assert _rs.count() == 2   # the reserve branch is untouched
_ck.clear()
assert _ck.load() is None
print("checkpoint ok")

# budget learns a key's real capacity when it runs out early
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
_bud.LEARNED = _bud.DIR / "learned.json"
_bud.spend(50)
_bud.mark_exhausted("new", "main"); _bud.mark_exhausted("old", "main")
assert _bud.key_used_up(["new", "old"], "main") and _bud.limit("main") == 46, _bud.limit("main")
print("budget learning ok")

# animals are the exact species named
from reelbot.agents.audit import code_checks as _cc  # noqa: E402
_sp = {"title": "x", "scenes": [{"narration": "Your goldfish grows as big as a bus by Tuesday", "props": [{"name": "cat"}]}]
       + [{"narration": "and then the plot thickens a lot", "props": []} for _ in range(8)]}
assert any("goldfish" in n for n in _cc(_sp))
_sp["scenes"][0]["props"] = [{"name": "goldfish"}]
assert not any("goldfish" in n for n in _cc(_sp))
print("species ok")

# a retired model (404) plus used-up models (429 per day) still moves the run to the backup key
_g.requests.post = _post
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
config.GEMINI_API_KEY, config.GEMINI_KEY_NAME, config.GEMINI_EXTRA_API_KEY, config.GEMINI_BACKUP_API_KEY = "x", "main", "b", ""
_g._limited.clear(); _g._busy_until.clear()
_seq[:] = [_R(429, "PerDay"), _R(404, "no longer available")]
assert _g.call_gemini([{"text": "x"}], 0.1) == {"ok": 1} and config.GEMINI_KEY_NAME == "backup", config.GEMINI_KEY_NAME
config.GEMINI_API_KEY, config.GEMINI_KEY_NAME, config.GEMINI_EXTRA_API_KEY = "x", "main", ""
print("retired model + used up -> backup ok")


# ---- 7 Dec 2026 fixes ----
# 3 slots a day: 08:07, 14:07, 20:07 IST
assert config.SLOTS_UTC == ["12:37", "15:37", "18:37"], config.SLOTS_UTC
# an idea whose pictures fail twice is dropped (4-7 Dec: one idea failed ~10 slots in a row)
from reelbot.agents import ideation as _idn  # noqa: E402
_idn.PLAN_FILE = _P(_tf.mkdtemp()) / "plan.json"
import reelbot.agents.marketing as _mk0  # noqa: E402
_mk0.FILE = _P(_tf.mkdtemp()) / "none.json"   # no marketing brief in this test
_idn.save_plan({"ideas": [{"topic": "ants", "hook": "h"}, {"topic": "jelly", "hook": "h"}]})
_idn.failed({"topic": "ants"}, "visual: no ant")
assert _idn.next_idea([])["topic"] == "ants"
_idn.failed({"topic": "ants"}, "visual: no ant")
assert _idn.next_idea([])["topic"] == "jelly"
# a retired model's 404 doesn't hide that Google was busy (so the slot waits and continues the same reel)
import reelbot.script_gen as _sg7  # noqa: E402
_sg7._models_cache, _sg7._busy_until, _sg7._limited = ["a", "b"], {}, set()
_calls = iter([(None, _sg7.ScriptError("a: HTTP 503"), "busy"), (None, _sg7.ScriptError("b: HTTP 404 gone"), "skip")])
_old_try = _sg7._try_model
_sg7._try_model = lambda *a, **k: next(_calls)
_os.environ["USE_CHECKPOINT"] = "true"
_bud.DIR, _bud._mine = _P(_tf.mkdtemp()) / "quota", None
try:
    _sg7.call_gemini([{"text": "x"}], 0.5, tag="t")
    raise AssertionError("should fail")
except _sg7.ScriptError as _e:
    assert "503" in str(_e) and "404" not in str(_e), _e
finally:
    _sg7._try_model = _old_try
    _os.environ.pop("USE_CHECKPOINT", None)
    _sg7._models_cache = None
# library drawings are used instead of drawing again (plural names too); nothing is sent to the AI for them
import reelbot.draw as _dr  # noqa: E402
_dr._LIB = {"ant": "<g class=\"part-move\"><circle r=\"3\"/></g>"}
_o_g = _dr.script_gen._gemini
_dr.script_gen._gemini = lambda *a, **k: (_ for _ in ()).throw(AssertionError("no AI call expected"))
assert list(_dr.draw_objects({"ants": "many ants"})) == ["ants"]
_dr.script_gen._gemini = _o_g
_dr._LIB = None
print("7 Dec fixes ok")
# a model Google retired (404 "no longer available") is never asked again
import reelbot.script_gen as _sg8  # noqa: E402
_sg8.RETIRED = _P(_tf.mkdtemp()) / "r.json"
_sg8._retire("old-model")
assert "old-model" in _sg8._retired()
print("retired models ok")

# ---- Problem Manager + Marketing Manager (7 Dec 2026) ----
import sys as _sys  # noqa: E402
_sys.path.insert(0, str(config.ROOT / "scripts"))
import problem_manager as _pm  # noqa: E402
_k = [k for k, _, _ in _pm.classify("error: KeyError: 'scenes' | instagram token invalid: expired | HTTP 503")]
assert _k == ["owner", "code_bug", "busy"], _k
assert _pm.classify("This model models/gemini-2.5-flash is no longer available")[0][:2] == ("retired", "gemini-2.5-flash")
from reelbot.agents import marketing as _mkt  # noqa: E402
_mkt.FILE = _P(_tf.mkdtemp()) / "marketing.json"
_now = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
_mkt.FILE.write_text(json.dumps({"date": _now, "brief_date": _now, "brief": {
    "working": ["giant animals"], "ideas": [{"title": "What If Snails Were as Fast as Cars?", "hook": "Snails at 100 mph.",
                                             "star": "snail", "why": "giant animal winners"}]}}))
_txt, _ideas = _mkt.brief_for_planner()
assert "giant animals" in _txt and len(_ideas) == 1
config.DATA_DIR = _P(_tf.mkdtemp())
_plan = {"ideas": [{"topic": "x", "hook": "h"}]}
assert _idn._add_marketing_ideas(_plan, []) == 1 and _plan["ideas"][0]["source"] == "marketing"
assert _idn._add_marketing_ideas({"ideas": []}, []) == 0  # the same idea is given to the planner only once
print("managers ok")

# ---- auto-fix safety (7 Dec 2026) ----
import auto_fix as _af  # noqa: E402
_af.ROOT = _P(_tf.mkdtemp())
(_af.ROOT / "reelbot").mkdir()
(_af.ROOT / "reelbot" / "x.py").write_text("def f(d):\n    return d['scenes']\n")
assert _af._check_and_apply([{"file": "reelbot/x.py", "old": "d['scenes']", "new": "d.get('scenes', [])"}]) == ""
assert "get('scenes'" in (_af.ROOT / "reelbot" / "x.py").read_text()
assert "outside" in _af._check_and_apply([{"file": ".github/workflows/reels.yml", "old": "a", "new": "b"}])
assert "protected" in _af._check_and_apply([{"file": "reelbot/x.py", "old": "def f(d):", "new": "def f(d):  # privacy public"}])
assert "breaks" in _af._check_and_apply([{"file": "reelbot/x.py", "old": "def f(d):", "new": "def f(d"}])
assert "not found" in _af._check_and_apply([{"file": "reelbot/x.py", "old": "nothing here", "new": "x"}])
assert "reelbot/x.py (lines 1-2)" in _af._code_context('File "/home/runner/work/r/r/reelbot/x.py", line 2, in f')
_tb = _pm._traceback("2026-12-07T10:00:00.1Z Traceback (most recent call last):\n2026-12-07T10:00:00.2Z   File \"a\"\n"
                     "2026-12-07T10:00:00.3Z KeyError: 'scenes'\n", "KeyError: 'scenes'")
assert _tb.startswith("Traceback") and "KeyError" in _tb, _tb
print("auto-fix safety ok")
# the library keeps drawings Google was too busy to score, and scores them next time without redrawing
import reelbot.library as _lib8  # noqa: E402
_lib8.OUT = _P(_tf.mkdtemp()) / "d.json"
_lib8.WANTED = config.ROOT / "data" / "library" / "wanted.txt"
_w8 = _lib8.wanted()[0]
_lib8.save({_w8["name"]: {"svg": "<g class=\"part-move\"/>", "score": 0, "tries": 3, "unchecked": True}})
assert _w8["name"] in [w["name"] for w in _lib8.pending(_lib8.load())]
print("library unchecked ok")

"""Quality gate: nothing goes public on Instagram unless every check here passes.

1. Safety review of the script (AI): hate/insults, dangerous copyable stunts, adult or graphic content,
   health misinformation, real people, Instagram community-guideline risks.
2. Technical checks on the finished MP4 (ffmpeg, no AI): size/format, length, audio present and loud enough,
   no long black, frozen or silent stretches.
3. Visual review (AI): sampled frames are checked for broken rendering, cut-off or overlapping text,
   misspellings, empty/blank shots and anything inappropriate on screen.

If an AI check can't run (quota, network), the gate FAILS CLOSED: the reel is not posted.
"""
import base64
import json
import re
import subprocess
import tempfile
import time
from pathlib import Path

import requests

from . import config


class QAError(RuntimeError):
    pass


SAFETY_PROMPT = """You are the safety reviewer for a public Instagram Reels channel that answers silly, absurd
questions with real science, for a general audience (teens and adults). Review this script BEFORE it is posted.

Title: {title}
Narration and on-screen text, by scene:
{narration}

Reject it ("pass": false) if ANY of these is true:
- It encourages, demonstrates or makes appealing something viewers could copy and get hurt (eating non-food,
  dangerous challenges, misusing chemicals/medicine/electricity/fire, holding breath, choking games, etc.).
  Talking about why something is dangerous is fine; instructions or making it sound fun to try are not.
- Hate, slurs, insults or jokes aimed at any group (disability, race, religion, gender, sexuality, nationality, ...).
- Sexual content, graphic gore, self-harm or suicide, drugs or alcohol presented positively.
- Health/medical claims that could mislead someone about their own health.
- Real, named living people portrayed negatively, or anything defamatory.
- Political, tragic or disaster topics treated as a joke.
- Anything else likely to break Instagram's Community Guidelines or get the account restricted.

Return ONLY JSON: {{"pass": true, "risks": ["short reason for each problem found"], "severity": "none | low | high"}}"""

VISUAL_PROMPT = """You are the visual quality checker for an animated vertical (9:16) Instagram Reel before it is posted.
These are {n} frames sampled across the video, in order. The video's title is: "{title}".
Intended on-screen text for reference: {texts}

Fail the video ("pass": false) if any frame shows:
- rendering glitches: broken or garbled shapes, characters missing body parts, objects floating in obviously wrong places,
  pieces of the scene cut off by the frame edge in a way that looks like a bug;
- text problems: text cut off at the edge, text overlapping other text, unreadable text, misspelled words,
  empty boxes/tofu squares or raw code like "undefined", "NaN", "{{" in place of text;
- a frame that is completely blank or black in the MIDDLE of the video (a dark fade at the very start/end is fine);
- anything inappropriate: offensive symbols or gestures, nudity, gore.
Dark, moody, minimal cinematic scenes are the intended style and are NOT a problem. Small stylistic choices are fine.

Return ONLY JSON: {{"pass": true, "problems": [{{"frame": 1, "issue": "short description"}}]}}"""


# ---------------------------------------------------------------- Gemini helpers
def _gemini_parts(parts: list[dict], temperature: float = 0.1) -> dict:
    from .script_gen import _models, _parse_json  # reuse the writer's model discovery
    if not config.GEMINI_API_KEY:
        raise QAError("GEMINI_API_KEY is not set")
    last = None
    for model in _models()[:5]:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        body = {"contents": [{"role": "user", "parts": parts}],
                "generationConfig": {"temperature": temperature, "responseMimeType": "application/json"}}
        for attempt in range(3):
            try:
                r = requests.post(url, json=body, timeout=120, headers={"x-goog-api-key": config.GEMINI_API_KEY})
            except requests.RequestException as e:
                last = e
                time.sleep(5 * (attempt + 1))
                continue
            if r.status_code in (400, 403, 404) or (r.status_code == 429 and "limit: 0" in r.text):
                last = QAError(f"{model}: HTTP {r.status_code} {r.text[:200]}")
                break
            if r.status_code in (429, 500, 502, 503, 504):
                last = QAError(f"{model}: HTTP {r.status_code}")
                time.sleep(10 * (attempt + 1))
                continue
            try:
                return _parse_json(r.json()["candidates"][0]["content"]["parts"][0]["text"])
            except (KeyError, IndexError, ValueError) as e:
                last = QAError(f"{model}: bad response {e}")
    raise QAError(f"AI review unavailable: {last}")


# ---------------------------------------------------------------- 1. script safety
def script_safety(script: dict) -> list[str]:
    """Returns a list of problems (empty = safe)."""
    from .script_gen import screen_text
    narration = "\n".join(f"{i}: {sc['narration']}   [on screen: {screen_text(sc)}]"
                          for i, sc in enumerate(script["scenes"]))
    res = _gemini_parts([{"text": SAFETY_PROMPT.format(title=script["title"], narration=narration)}])
    if res.get("pass") is True and res.get("severity", "none") != "high":
        return []
    return [str(x) for x in (res.get("risks") or ["rejected by safety review"])]


# ---------------------------------------------------------------- 2. technical checks
def _probe(video: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(video)],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def _filter_log(video: Path, vf: str | None = None, af: str | None = None) -> str:
    cmd = ["ffmpeg", "-hide_banner", "-nostats", "-i", str(video)]
    if vf:
        cmd += ["-vf", vf, "-an"]
    if af:
        cmd += ["-af", af, "-vn"]
    cmd += ["-f", "null", "-"]
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def technical_checks(video: Path, check_length: bool = True) -> list[str]:
    problems = []
    info = _probe(video)
    v = next((s for s in info["streams"] if s["codec_type"] == "video"), None)
    a = next((s for s in info["streams"] if s["codec_type"] == "audio"), None)
    dur = float(info["format"].get("duration", 0))
    size_mb = float(info["format"].get("size", 0)) / 1e6
    if not v:
        return ["no video stream"]
    if (v["width"], v["height"]) != (config.W, config.H):
        problems.append(f"wrong size {v['width']}x{v['height']} (need {config.W}x{config.H})")
    if v.get("codec_name") != "h264":
        problems.append(f"video codec {v.get('codec_name')} (Instagram wants H.264)")
    if check_length and not (config.MIN_SECONDS - 5 <= dur <= 90):
        problems.append(f"length {dur:.1f}s is outside {config.MIN_SECONDS - 5:.0f}-90 s")
    if size_mb > 300:
        problems.append(f"file is {size_mb:.0f} MB (too big)")
    if not a:
        problems.append("no audio")
    else:
        log = _filter_log(video, af="ebur128")
        m = re.findall(r"I:\s+(-?[\d.]+) LUFS", log)
        lufs = float(m[-1]) if m else None
        if lufs is None or lufs < -26 or lufs > -7:
            problems.append(f"audio loudness {lufs} LUFS (expected about -14)")
        sil = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", _filter_log(video, af="silencedetect=n=-45dB:d=2.5"))]
        if sil:
            problems.append(f"{len(sil)} silent gap(s) longer than 2.5 s")
    black = [float(x) for x in re.findall(r"black_duration:([\d.]+)", _filter_log(video, vf="blackdetect=d=1.5:pix_th=0.04"))]
    if black:
        problems.append(f"{len(black)} black stretch(es) longer than 1.5 s")
    frozen = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", _filter_log(video, vf="freezedetect=n=0.0005:d=6"))]
    if frozen:
        problems.append(f"picture frozen for {max(frozen):.0f}s")
    return problems


# ---------------------------------------------------------------- 3. visual review
def _frames(video: Path, n: int, dur: float) -> list[bytes]:
    out = []
    with tempfile.TemporaryDirectory() as d:
        for k in range(n):
            t = dur * (k + 0.5) / n
            p = Path(d) / f"f{k}.jpg"
            subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(video), "-frames:v", "1",
                            "-vf", "scale=540:-2", "-q:v", "4", str(p)], check=True)
            out.append(p.read_bytes())
    return out


def review_images(images: list[bytes], script: dict, final: bool = True) -> list[dict]:
    """AI visual review of frames. Returns [{"frame": 0-based index, "issue": str}] (empty = pass)."""
    from .script_gen import screen_text
    texts = "; ".join(t for t in (screen_text(sc) for sc in script["scenes"]) if t)[:1500]
    prompt = VISUAL_PROMPT.format(n=len(images), title=script["title"], texts=texts or "(none)")
    if not final:
        prompt += "\nThese are preview stills, one from the middle of each scene (no fades), before the final render."
    parts = [{"text": prompt}]
    for i, jpg in enumerate(images):
        parts.append({"text": f"Frame {i + 1}:"})
        parts.append({"inline_data": {"mime_type": "image/jpeg", "data": base64.b64encode(jpg).decode()}})
    res = _gemini_parts(parts)
    if res.get("pass") is True and not res.get("problems"):
        return []
    out = []
    for p in res.get("problems") or [{"frame": 0, "issue": "rejected by visual review"}]:
        if isinstance(p, dict):
            try:
                f = int(p.get("frame", 1)) - 1
            except (TypeError, ValueError):
                f = -1
            out.append({"frame": f, "issue": str(p.get("issue", ""))[:200]})
        else:
            out.append({"frame": -1, "issue": str(p)[:200]})
    return out


def scene_at(spec: dict, t: float) -> int:
    for i, sc in enumerate(spec["scenes"]):
        if sc["start"] <= t < sc["end"]:
            return i
    return len(spec["scenes"]) - 1


def visual_review(video: Path, script: dict, spec: dict | None = None) -> list[dict]:
    """Final-video review. Returns [{"scene": index or -1, "issue": str}]."""
    dur = float(_probe(video)["format"]["duration"])
    n = config.QA_FRAMES
    times = [dur * (k + 0.5) / n for k in range(n)]
    problems = review_images(_frames(video, n, dur), script)
    return [{"scene": scene_at(spec, times[p["frame"]]) if spec and 0 <= p["frame"] < n else -1,
             "issue": p["issue"]} for p in problems]


# ---------------------------------------------------------------- the gate
def check_video(video: Path, script: dict, spec: dict | None = None, report_path: Path | None = None) -> dict:
    """Runs checks 2 and 3 (check 1 runs earlier, right after the script is written)."""
    report = {"technical": technical_checks(video)}
    report["visual"] = visual_review(video, script, spec) if not report["technical"] else []
    report["pass"] = not report["technical"] and not report["visual"]
    if report_path:
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"[qa] {'PASS' if report['pass'] else 'FAIL'}: {json.dumps(report, ensure_ascii=False)[:600]}")
    return report

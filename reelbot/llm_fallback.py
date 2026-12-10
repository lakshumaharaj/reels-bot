"""Free backup AI for when Gemini's free limits run out.

Tries, in order, every provider whose key is set (both have free tiers, OpenAI-style APIs):
  GROQ_API_KEY        console.groq.com           (fast open models)
  OPENROUTER_API_KEY  openrouter.ai              (only models priced at $0, the ":free" ones)
Models are discovered from each provider's model list, so retired models never break the bot.
Image checks (visual review) only go to models that accept images.
"""
import os
import re
import time

import requests

PROVIDERS = [
    {"name": "groq", "key": "GROQ_API_KEY", "base": "https://api.groq.com/openai/v1"},
    {"name": "groq-2", "key": "GROQ_API_KEY_2", "base": "https://api.groq.com/openai/v1"},
    {"name": "grok", "key": "GROK_API_KEY", "base": "https://api.x.ai/v1"},
    {"name": "grok-2", "key": "GROK_API_KEY_2", "base": "https://api.x.ai/v1"},
    {"name": "openrouter", "key": "OPENROUTER_API_KEY", "base": "https://openrouter.ai/api/v1"},
]
_SKIP = ("whisper", "tts", "guard", "embed", "moderation", "audio", "transcribe", "orpheus", "playai", "compound")
_VISION_HINTS = ("grok-4", "grok-2-vision", "vision", "scout", "maverick", "-vl", "vl-", "llava", "pixtral", "gemma-3", "omni")
_cache: dict[str, list[tuple[str, bool]]] = {}


def available() -> bool:
    return any(os.environ.get(p["key"], "").strip() for p in PROVIDERS)


def _size(mid: str) -> float:
    m = re.findall(r"(\d+(?:\.\d+)?)b\b", mid.lower())
    return max(float(x) for x in m) if m else 0.0


def _models(p: dict, key: str) -> list[tuple[str, bool]]:
    """[(model_id, accepts_images)], best first."""
    if p["name"] in _cache:
        return _cache[p["name"]]
    out: list[tuple[str, bool, float]] = []
    try:
        r = requests.get(f"{p['base']}/models", headers={"Authorization": f"Bearer {key}"}, timeout=30)
        r.raise_for_status()
        for m in r.json().get("data", []):
            mid = m.get("id", "")
            if not mid or any(s in mid.lower() for s in _SKIP):
                continue
            if p["name"] == "openrouter":
                pr = m.get("pricing") or {}
                if str(pr.get("prompt", "1")) not in ("0", "0.0") or str(pr.get("completion", "1")) not in ("0", "0.0"):
                    continue  # never use a paid model
                vision = "image" in ((m.get("architecture") or {}).get("input_modalities") or [])
                score = float(m.get("context_length") or 0) / 1e6 + _size(mid)
            else:
                if m.get("active") is False:
                    continue
                vision = any(h in mid.lower() for h in _VISION_HINTS)
                score = _size(mid) + float(m.get("context_window") or 0) / 1e6
            out.append((mid, vision, score))
    except Exception as e:  # noqa: BLE001
        print(f"[fallback] {p['name']}: couldn't list models: {e}")
    out.sort(key=lambda x: x[2], reverse=True)
    _cache[p["name"]] = [(a, b) for a, b, _ in out]
    print(f"[fallback] {p['name']} models: {[a for a, _ in _cache[p['name']][:5]]}")
    return _cache[p["name"]]


def _messages(parts: list[dict]) -> tuple[list[dict], bool]:
    content, has_image = [], False
    for part in parts:
        if "text" in part:
            content.append({"type": "text", "text": part["text"]})
        elif "inline_data" in part:
            d = part["inline_data"]
            content.append({"type": "image_url", "image_url": {"url": f"data:{d['mime_type']};base64,{d['data']}"}})
            has_image = True
    if not has_image:  # plain string is the most widely supported form
        return [{"role": "user", "content": "\n".join(c["text"] for c in content)}], False
    return [{"role": "user", "content": content}], True


# Groq's free tier refuses any request whose prompt + answer limit is over the model's per-minute token budget
# (8,000 for its big models) with HTTP 413. The 3D script prompt alone is ~7,000 tokens, so for the backup AI the
# prompt is tightened: blank runs collapsed and long bulleted lists (past titles, catalogue rows) cut to their last
# entries. The rules, schema and the idea itself stay whole.
BUDGET = 7600          # tokens a single request may use on the free tier
MIN_ANSWER = 1800      # a script needs at least this much room to answer


def _tokens(text: str) -> int:
    return len(text) // 3 + 1          # pessimistic estimate (real ratio is ~4 chars per token)


# sections of the writer prompt that only the old 2D renderer used (3D shots are planned by the director)


def _shrink(text: str, room: int) -> str:
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    if _tokens(text) > room:
        text = "\n\n".join(b for b in text.split("\n\n")
                             if not re.match(r"\s*(\d+\) VISUALS|Catalog:)", b))
    for keep in (25, 12, 6, 3):
        if _tokens(text) <= room:
            break
        lines, out, run = text.split("\n"), [], []
        for ln in lines + [""]:
            if ln.lstrip().startswith(("- ", "* ", "• ")):
                run.append(ln)
                continue
            if run:
                out.extend(run[-keep:] if len(run) > keep else run)
                run = []
            out.append(ln)
        text = "\n".join(out[:-1])
    return text


def call(parts: list[dict], temperature: float, tag: str = "fallback") -> dict | None:
    """Same contract as Gemini: returns parsed JSON, or None if no backup could answer."""
    from .script_gen import _parse_json
    messages, needs_vision = _messages(parts)
    if not needs_vision:
        messages[0]["content"] = _shrink(messages[0]["content"], BUDGET - MIN_ANSWER - 50) + \
            "\n\nReply with ONE valid JSON object only."
    answer = 1200 if needs_vision else max(MIN_ANSWER, min(3000, BUDGET - _tokens(messages[0]["content"])))
    for p in PROVIDERS:
        key = os.environ.get(p["key"], "").strip()
        if not key:
            continue
        models = _models(p, key)
        if needs_vision:
            cands = ([m for m, vision in models if vision] or [m for m, _ in models if _size(m) == 0 or _size(m) >= 20])[:3]
        else:  # small models (under 20B) write poor scripts; unknown sizes are allowed
            cands = [m for m, _ in models if _size(m) == 0 or _size(m) >= 20][:3]
        for model in cands:
            # free tiers count prompt + the LONGEST possible answer against a small per-minute token limit: without a
            # cap the request is refused as too large (HTTP 413, 10 Dec 2026). A script answer fits in 3000 tokens.
            body = {"model": model, "messages": messages, "temperature": temperature,
                    "response_format": {"type": "json_object"}, "max_tokens": answer}
            if "gpt-oss" in model:   # its hidden reasoning counts against the answer limit: keep it short
                body["reasoning_effort"] = "low"
            for attempt in range(3):
                t0 = time.time()
                try:
                    r = requests.post(f"{p['base']}/chat/completions", json=body, timeout=240,
                                      headers={"Authorization": f"Bearer {key}"})
                except requests.RequestException as e:
                    print(f"[{tag}] {p['name']}/{model}: {type(e).__name__}")
                    break
                if r.status_code == 413 and body["max_tokens"] > 1000:   # still too big: a shorter answer limit
                    body["max_tokens"] = max(1000, body["max_tokens"] // 2)
                    continue
                if r.status_code == 400 and "reasoning_effort" in body:
                    body.pop("reasoning_effort")  # model doesn't take that setting: ask again without it
                    continue
                if r.status_code == 400 and "response_format" in body:
                    body.pop("response_format")  # model doesn't support JSON mode: ask again without it
                    continue
                if r.status_code == 429 and attempt == 0:
                    # free tiers limit tokens per MINUTE: wait for the reset once, then ask again
                    try:
                        wait = min(65.0, float(r.headers.get("retry-after") or 30))
                    except ValueError:
                        wait = 30.0
                    print(f"[{tag}] {p['name']}/{model}: per-minute limit, waiting {wait:.0f}s")
                    time.sleep(wait)
                    continue
                if r.status_code != 200:
                    print(f"[{tag}] {p['name']}/{model}: HTTP {r.status_code} {r.text[:160]!r}")
                    break
                try:
                    text = r.json()["choices"][0]["message"]["content"] or ""
                    text = text[text.find("{"): text.rfind("}") + 1]
                    out = _parse_json(text)
                except (KeyError, IndexError, ValueError) as e:
                    print(f"[{tag}] {p['name']}/{model}: bad answer ({type(e).__name__})")
                    break
                print(f"[{tag}] backup AI {p['name']}/{model} answered in {time.time() - t0:.0f}s")
                return out
    return None

"""Free backup AI for when Gemini's free limits run out.

GPT (GitHub Models) comes first, but only once Gemini is fully used up on both keys and only if switched on.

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
    # GPT through GitHub Models (free with the GitHub account the bot runs on; the run's own token, no new key).
    # Used ONLY when every Gemini model on BOTH keys has its daily limit used up, and only while the owner has
    # switched it on (repo variable GPT_BACKUP=on). Off by default.
    {"name": "github-gpt", "key": "GH_MODELS_TOKEN", "base": "https://models.github.ai/inference",
     "models": ["openai/gpt-4.1", "openai/gpt-4o"], "only_when_gemini_used_up": True, "switch": "GPT_BACKUP"},
    {"name": "groq", "key": "GROQ_API_KEY", "base": "https://api.groq.com/openai/v1"},
    {"name": "openrouter", "key": "OPENROUTER_API_KEY", "base": "https://openrouter.ai/api/v1"},
]
_SKIP = ("whisper", "tts", "guard", "embed", "moderation", "audio", "transcribe", "orpheus", "playai", "compound")
_VISION_HINTS = ("vision", "scout", "maverick", "-vl", "vl-", "llava", "pixtral", "gemma-3", "omni")
_cache: dict[str, list[tuple[str, bool]]] = {}
_spent: set[str] = set()


def _enabled(p: dict, gemini_used_up: bool) -> bool:
    if not os.environ.get(p["key"], "").strip():
        return False
    if p.get("switch") and os.environ.get(p["switch"], "off").strip().lower() != "on":
        return False  # the owner hasn't switched this one on
    return gemini_used_up or not p.get("only_when_gemini_used_up")


def available(gemini_used_up: bool = True) -> bool:
    return any(_enabled(p, gemini_used_up) for p in PROVIDERS)


def _size(mid: str) -> float:
    m = re.findall(r"(\d+(?:\.\d+)?)b\b", mid.lower())
    return max(float(x) for x in m) if m else 0.0


def _models(p: dict, key: str) -> list[tuple[str, bool]]:
    """[(model_id, accepts_images)], best first."""
    if p["name"] in _cache:
        return _cache[p["name"]]
    if p.get("models"):  # a fixed list: GPT-4.1, then GPT-4o (both read images)
        _cache[p["name"]] = [(m, True) for m in p["models"]]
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
            content.append({"type": "image_url", "image_url": {"url": f"data:{d['mime_type']};base64,{d['data']}",
                                                               "detail": "low"}})  # small: fits free request limits
            has_image = True
    if not has_image:  # plain string is the most widely supported form
        return [{"role": "user", "content": "\n".join(c["text"] for c in content)}], False
    return [{"role": "user", "content": content}], True


def call(parts: list[dict], temperature: float, tag: str = "fallback", gemini_used_up: bool = False) -> dict | None:
    """Same contract as Gemini: returns parsed JSON, or None if no backup could answer."""
    from .script_gen import _parse_json
    messages, needs_vision = _messages(parts)
    messages[0]["content"] = messages[0]["content"] if needs_vision else \
        messages[0]["content"] + "\n\nReply with ONE valid JSON object only, compact (no indentation or line breaks inside it)."
    for p in PROVIDERS:
        if not _enabled(p, gemini_used_up):
            continue
        key = os.environ.get(p["key"], "").strip()
        models = _models(p, key)
        if needs_vision:
            cands = [m for m, vision in models if vision][:3]
        else:  # small models (under 20B) write poor scripts; unknown sizes are allowed
            cands = [m for m, _ in models if _size(m) == 0 or _size(m) >= 20][:3]
        cands = [m for m in cands if m not in _spent]
        for model in cands:
            body = {"model": model, "messages": messages, "temperature": temperature,
                    "response_format": {"type": "json_object"},
                    "max_tokens": 4000}  # the default is short and cut scripts off mid-JSON (GitHub's free cap: 4000)
            for attempt in range(2):
                t0 = time.time()
                try:
                    hdr = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
                    if p["name"] == "github-gpt":  # GitHub's REST headers (without them it answers a bare "OK")
                        hdr.update({"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"})
                    r = requests.post(f"{p['base']}/chat/completions", json=body, timeout=240, headers=hdr,
                                      allow_redirects=False)
                    if r.status_code in (301, 302, 307, 308) and r.headers.get("location"):
                        r = requests.post(r.headers["location"], json=body, timeout=240, headers=hdr)
                    if p["name"] == "github-gpt" and "json" not in (r.headers.get("content-type") or ""):
                        # GitHub's older (Azure) address for the same models: model names without "openai/"
                        print(f"[{tag}] github-gpt: {r.status_code} {r.text[:40]!r} from {p['base']}; trying the Azure address")
                        alt = dict(body, model=model.split("/")[-1])
                        r = requests.post("https://models.inference.ai.azure.com/chat/completions", json=alt,
                                          timeout=240, headers={"Authorization": f"Bearer {key}",
                                                                "Content-Type": "application/json"})
                        print(f"[{tag}] github-gpt (azure): HTTP {r.status_code} {r.headers.get('content-type')} {r.text[:160]!r}")
                except requests.RequestException as e:
                    print(f"[{tag}] {p['name']}/{model}: {type(e).__name__}")
                    break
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
                if r.status_code == 429 and attempt == 1:
                    _spent.add(model)  # still limited after the wait: its daily allowance is gone for this run
                if r.status_code != 200:
                    print(f"[{tag}] {p['name']}/{model}: HTTP {r.status_code} {r.text[:200]}")
                    break
                text = ""
                try:
                    choice = r.json()["choices"][0]
                    text = choice["message"]["content"] or ""
                    if not text.strip() or "{" not in text:
                        print(f"[{tag}] {p['name']}/{model}: no JSON in the reply; raw: {r.text[:700]}")
                    if choice.get("finish_reason") == "length":
                        print(f"[{tag}] {p['name']}/{model}: answer cut off at the length limit ({len(text)} chars)")
                    raw_text = text
                    text = text[text.find("{"): text.rfind("}") + 1]
                    if not text:
                        print(f"[{tag}] {p['name']}/{model}: finish={choice.get('finish_reason')} len={len(raw_text)} "
                              f"usage={r.json().get('usage')} start={raw_text[:120]!r} end={raw_text[-160:]!r}")
                    out = _parse_json(text)
                except (KeyError, IndexError, ValueError) as e:
                    print(f"[{tag}] {p['name']}/{model}: bad answer ({type(e).__name__}: {str(e)[:120]}) ending: ...{text[-160:]!r} | HTTP {r.status_code} {r.headers.get('content-type')} body={r.text[:300]!r}")
                    break
                print(f"[{tag}] backup AI {p['name']}/{model} answered in {time.time() - t0:.0f}s")
                return out
    return None

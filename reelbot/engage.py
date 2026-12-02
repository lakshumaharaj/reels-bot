"""Community: a first comment on each new reel, and short witty replies to new comments on recent reels.

Needs the 'instagram_manage_comments' permission on the token; without it this logs once and does nothing.
Replies are written by the free backup AI (Groq/OpenRouter) when set up, so they never use Gemini quota.
"""
import json

import requests

from . import config

DONE_FILE = config.DATA_DIR / "engaged.json"
REPLY_PROMPT = """You run the Instagram page 'SYNAPTIC WHAT IF?' (dumb questions, real answers; sarcastic, funny, kind).
Write a SHORT reply (max 18 words, 0-1 emoji) to each comment on our reel "{title}". Be witty and warm, never mean,
no links, no politics. If a comment is rude or spam, reply with an empty string.
Comments (id: text):
{comments}
Return ONLY JSON: {{"replies": [{{"id": "...", "text": "..."}}]}}"""


def _api(method: str, path: str, **params):
    r = requests.request(method, f"https://{config.IG_API}/{config.IG_API_VERSION}/{path}", timeout=30,
                         params={**params, "access_token": config.IG_ACCESS_TOKEN})
    data = r.json() if r.content else {}
    if r.status_code != 200 or "error" in data:
        raise RuntimeError((data.get("error") or {}).get("message") or r.text[:200])
    return data


def first_comment(media_id: str, script: dict) -> None:
    src = ", ".join(script.get("sources") or [])
    text = (script.get("cta") or "Would you? 👇") + (f"\n\n📚 Science from: {src}" if src else "")
    try:
        _api("POST", f"{media_id}/comments", message=text[:300])
        print("[engage] posted the first comment")
    except Exception as e:  # noqa: BLE001
        print(f"[engage] couldn't comment ({str(e)[:120]}); add 'instagram_manage_comments' to the token to enable")


def reply_recent(history: list[dict], max_replies: int = 8) -> None:
    try:
        done = set(json.loads(DONE_FILE.read_text()))
    except (FileNotFoundError, json.JSONDecodeError):
        done = set()
    from . import llm_fallback
    sent = 0
    for h in [h for h in history if h.get("media_id")][-3:]:
        try:
            cs = _api("GET", f"{h['media_id']}/comments", fields="id,text,username").get("data", [])
        except Exception as e:  # noqa: BLE001
            print(f"[engage] can't read comments ({str(e)[:120]})")
            return
        new = [c for c in cs if c["id"] not in done and c.get("username") != "synaptic.whatif"][: max_replies - sent]
        if not new:
            continue
        prompt = REPLY_PROMPT.format(title=h.get("title", ""), comments="\n".join(f"{c['id']}: {c.get('text', '')[:200]}" for c in new))
        res = llm_fallback.call([{"text": prompt}], 0.8, tag="engage") if llm_fallback.available(gemini_used_up=False) else None
        for rp in (res or {}).get("replies", []):
            if not rp.get("text") or rp.get("id") not in {c["id"] for c in new}:
                done.add(str(rp.get("id")))
                continue
            try:
                _api("POST", f"{rp['id']}/replies", message=str(rp["text"])[:200])
                sent += 1
            except Exception as e:  # noqa: BLE001
                print(f"[engage] reply failed ({str(e)[:120]})")
                return
            done.add(rp["id"])
        if sent >= max_replies:
            break
    try:
        DONE_FILE.write_text(json.dumps(sorted(done)[-2000:]))
    except OSError:
        pass
    print(f"[engage] replied to {sent} comment(s)")

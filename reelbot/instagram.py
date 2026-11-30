"""Posts a finished reel to Instagram with Meta's official Graph API (Reels, resumable upload).

Flow (Meta "Content Publishing" docs):
  1. POST /{ig-user-id}/media  media_type=REELS, upload_type=resumable, caption  -> container id (+ upload uri)
  2. POST https://rupload.facebook.com/ig-api-upload/{version}/{container-id}  (the video bytes)
  3. GET  /{container-id}?fields=status_code  until FINISHED
  4. POST /{ig-user-id}/media_publish  creation_id={container-id}
Instagram allows 50 API posts per rolling 24 hours; this bot uses 12.
"""
import time
from pathlib import Path

import requests

from . import config


class InstagramError(RuntimeError):
    pass


def _base() -> str:
    return f"https://{config.IG_API}/{config.IG_API_VERSION}"


def _check(r: requests.Response, what: str) -> dict:
    try:
        data = r.json()
    except ValueError:
        data = {}
    if r.status_code != 200 or "error" in data:
        err = data.get("error", {}) if isinstance(data, dict) else {}
        msg = err.get("message") or r.text[:300]
        raise InstagramError(f"{what} failed (HTTP {r.status_code}): {msg}")
    return data


def _require() -> None:
    missing = [n for n in ("IG_USER_ID", "IG_ACCESS_TOKEN") if not getattr(config, n)]
    if missing:
        raise InstagramError(f"Missing Instagram secrets: {', '.join(missing)}")


def caption_for(script: dict) -> str:
    tags = [t.strip("# ").lower().replace(" ", "") for t in script.get("tags", []) if t.strip("# ")]
    tags = list(dict.fromkeys(tags))[:8]  # Instagram allows up to 30 hashtags; fewer, relevant ones read better
    hook = script["title"].strip()[:150]
    body = (script.get("description") or "").strip()[:1200]  # caption limit is 2,200 characters
    return f"{hook}\n\n{body}\n\nFollow for more dumb questions with real answers.\n\n" + " ".join(f"#{t[:40]}" for t in tags)


def publishing_quota() -> dict | None:
    """How many posts this account has used in the last 24 h (None if the API won't say)."""
    try:
        r = requests.get(f"{_base()}/{config.IG_USER_ID}/content_publishing_limit",
                         params={"fields": "config,quota_usage", "access_token": config.IG_ACCESS_TOKEN}, timeout=30)
        data = _check(r, "quota check").get("data") or [{}]
        return data[0]
    except Exception as e:  # noqa: BLE001
        print(f"[instagram] couldn't read publishing quota: {e}")
        return None


def upload(video: Path, script: dict, timeout_s: int = 900) -> dict:
    """Publishes the reel. Returns {"media_id": ..., "permalink": ...}."""
    _require()
    tok = config.IG_ACCESS_TOKEN
    q = publishing_quota()
    if q and q.get("quota_usage") is not None:
        total = (q.get("config") or {}).get("quota_total", 50)
        print(f"[instagram] posts in last 24h: {q['quota_usage']}/{total}")
        if q["quota_usage"] >= total:
            raise InstagramError("Instagram's 24-hour publishing limit is used up")

    # 1. container
    r = requests.post(f"{_base()}/{config.IG_USER_ID}/media", timeout=60, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption_for(script),
        "share_to_feed": "true" if config.IG_SHARE_TO_FEED else "false", "access_token": tok})
    c = _check(r, "create container")
    cid = c["id"]
    uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{config.IG_API_VERSION}/{cid}"
    print(f"[instagram] container {cid}")

    # 2. upload bytes
    size = video.stat().st_size
    with open(video, "rb") as f:
        r = requests.post(uri, data=f, timeout=600, headers={
            "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(size)})
    up = _check(r, "video upload")
    if up.get("success") is False:
        raise InstagramError(f"video upload not accepted: {up}")
    print(f"[instagram] uploaded {size / 1e6:.1f} MB")

    # 3. wait for Instagram to process it
    t0, status = time.time(), ""
    while time.time() - t0 < timeout_s:
        r = requests.get(f"{_base()}/{cid}", timeout=30,
                         params={"fields": "status_code,status", "access_token": tok})
        s = _check(r, "status check")
        status = s.get("status_code", "")
        if status == "FINISHED":
            break
        if status in ("ERROR", "EXPIRED"):
            raise InstagramError(f"Instagram couldn't process the video: {s.get('status') or status}")
        time.sleep(10)
    else:
        raise InstagramError(f"processing timed out (last status {status or 'unknown'})")

    # 4. publish
    r = requests.post(f"{_base()}/{config.IG_USER_ID}/media_publish", timeout=60,
                      data={"creation_id": cid, "access_token": tok})
    media_id = _check(r, "publish")["id"]
    permalink = ""
    try:
        r = requests.get(f"{_base()}/{media_id}", timeout=30,
                         params={"fields": "permalink", "access_token": tok})
        permalink = _check(r, "permalink").get("permalink", "")
    except Exception as e:  # noqa: BLE001 - it's posted; the link is just nice to have
        print(f"[instagram] posted, but couldn't fetch the link: {e}")
    return {"media_id": media_id, "permalink": permalink}

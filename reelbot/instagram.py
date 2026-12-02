"""Posts a finished reel to Instagram with Meta's official Graph API (Reels, resumable upload).

Flow (Meta "Content Publishing" docs):
  1. POST /{ig-user-id}/media  media_type=REELS, upload_type=resumable, caption  -> container id (+ upload uri)
  2. POST https://rupload.facebook.com/ig-api-upload/{version}/{container-id}  (the video bytes)
  3. GET  /{container-id}?fields=status_code  until FINISHED
  4. POST /{ig-user-id}/media_publish  creation_id={container-id}
Instagram allows 50 API posts per rolling 24 hours; this bot uses 6.
"""
import subprocess
import time
from datetime import datetime, timezone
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
    tags = list(dict.fromkeys([t for t in tags if t != "whatif"][:4] + ["whatif"]))  # 3-5 searched hashtags
    hook = script["title"].strip()[:150]
    body = (script.get("description") or "").strip()[:600]  # caption limit is 2,200 characters
    cta = (script.get("cta") or "Would you? 👇").strip()[:120]
    src = ", ".join(script.get("sources") or [])
    return (f"{hook} 🤯\n\n{body}\n\n{cta}\n\nDumb question. Real answer. Follow @synaptic.whatif for more.\n"
            + (f"📚 Science: {src}\n" if src else "") + "🤖 Animated with AI tools\n\n" + " ".join(f"#{t[:40]}" for t in tags))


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


def _wait(cid: str, timeout_s: int = 900) -> None:
    tok, t0, status = config.IG_ACCESS_TOKEN, time.time(), ""
    while time.time() - t0 < timeout_s:
        r = requests.get(f"{_base()}/{cid}", timeout=30, params={"fields": "status_code,status", "access_token": tok})
        s = _check(r, "status check")
        status = s.get("status_code", "")
        if status == "FINISHED":
            return
        if status in ("ERROR", "EXPIRED"):
            raise InstagramError(f"Instagram couldn't process the video: {s.get('status') or status}")
        time.sleep(10)
    raise InstagramError(f"processing timed out (last status {status or 'unknown'})")


def _container_resumable(video: Path, caption: str) -> str:
    """Method 1: upload the file's bytes straight to Instagram."""
    tok = config.IG_ACCESS_TOKEN
    r = requests.post(f"{_base()}/{config.IG_USER_ID}/media", timeout=60, data={
        "media_type": "REELS", "upload_type": "resumable", "caption": caption, "thumb_offset": "1500",
        "share_to_feed": "true" if config.IG_SHARE_TO_FEED else "false", "access_token": tok})
    c = _check(r, "create container")
    cid = c["id"]
    uri = c.get("uri") or f"https://rupload.facebook.com/ig-api-upload/{config.IG_API_VERSION}/{cid}"
    data = video.read_bytes()
    r = requests.post(uri, data=data, timeout=600, headers={
        "Authorization": f"OAuth {tok}", "offset": "0", "file_size": str(len(data)),
        "Content-Type": "application/octet-stream"})
    up = _check(r, "video upload")
    if up.get("success") is False:
        raise InstagramError(f"video upload not accepted: {up}")
    print(f"[instagram] uploaded {len(data) / 1e6:.1f} MB to container {cid}")
    _wait(cid)
    return cid


def host_video(video: Path) -> str:
    """Puts the video on this public repo's `media` branch and returns its direct URL (for Instagram to fetch)."""
    import os
    import shutil
    import subprocess
    import tempfile
    repo, token = os.environ.get("GITHUB_REPOSITORY", ""), os.environ.get("GH_TOKEN", "")
    if not (repo and token):
        raise InstagramError("can't host the video: GITHUB_REPOSITORY / GH_TOKEN not set")
    with tempfile.TemporaryDirectory() as d:
        shutil.copy(video, Path(d) / video.name)
        git = lambda *a: subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)  # noqa: E731
        git("init", "-q", "-b", "media")
        git("add", "-A")
        git("-c", "user.name=reel-bot", "-c", "user.email=reel-bot@users.noreply.github.com", "commit", "-qm", "reel video")
        git("push", "-qf", f"https://x-access-token:{token}@github.com/{repo}.git", "media")
    url = f"https://raw.githubusercontent.com/{repo}/media/{video.name}"
    time.sleep(10)  # let GitHub's file server catch up
    return url


def _container_url(video: Path, caption: str) -> str:
    """Method 2: Instagram downloads the video from a public URL."""
    url = host_video(video)
    print(f"[instagram] hosted at {url}")
    r = requests.post(f"{_base()}/{config.IG_USER_ID}/media", timeout=60, data={
        "media_type": "REELS", "video_url": url, "caption": caption, "thumb_offset": "1500",
        "share_to_feed": "true" if config.IG_SHARE_TO_FEED else "false", "access_token": config.IG_ACCESS_TOKEN})
    cid = _check(r, "create container (url)")["id"]
    print(f"[instagram] container {cid} (from url)")
    _wait(cid)
    return cid


def make_container(video: Path, script: dict) -> str:
    """Uploads and waits until Instagram has processed it. The public-URL method first (it has worked every time;
    the direct upload failed with ProcessingFailedError on every try so far), then the direct upload."""
    caption = caption_for(script)
    try:
        return _container_url(video, caption)
    except (InstagramError, requests.RequestException, subprocess.CalledProcessError) as e:
        print(f"[instagram] public-URL method failed ({str(e)[:200]}); trying the direct upload")
        return _container_resumable(video, caption)


def _recent_post(caption: str, minutes: int = 30) -> dict | None:
    """Our post with this caption from the last few minutes, if Instagram already has it (so a retry never posts
    the same reel twice)."""
    try:
        r = requests.get(f"{_base()}/{config.IG_USER_ID}/media", timeout=30, params={
            "fields": "id,caption,permalink,timestamp", "limit": 5, "access_token": config.IG_ACCESS_TOKEN})
        for m in _check(r, "recent media").get("data") or []:
            ts = datetime.strptime(m.get("timestamp", "")[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
            if (m.get("caption") or "").strip()[:80] == caption.strip()[:80] and \
                    (datetime.now(timezone.utc) - ts).total_seconds() < minutes * 60:
                return {"media_id": m["id"], "permalink": m.get("permalink", "")}
    except Exception as e:  # noqa: BLE001
        print(f"[instagram] couldn't read recent posts: {e}")
    return None


def upload(video: Path, script: dict) -> dict:
    """Publishes the reel. Returns {"media_id": ..., "permalink": ...}."""
    _require()
    tok = config.IG_ACCESS_TOKEN
    q = publishing_quota()
    if q and q.get("quota_usage") is not None:
        total = (q.get("config") or {}).get("quota_total", 50)
        print(f"[instagram] posts in last 24h: {q['quota_usage']}/{total}")
        if q["quota_usage"] >= total:
            raise InstagramError("Instagram's 24-hour publishing limit is used up")
    caption = caption_for(script)
    if (done := _recent_post(caption)):  # an earlier try of this same run already went out
        print("[instagram] this reel is already on Instagram (an earlier try went through)")
        return done
    cid = make_container(video, script)
    media_id = None
    for k in range(3):  # publish, carefully: a timed-out publish may still have gone through
        try:
            r = requests.post(f"{_base()}/{config.IG_USER_ID}/media_publish", timeout=90,
                              data={"creation_id": cid, "access_token": tok})
            media_id = _check(r, "publish")["id"]
            break
        except (InstagramError, requests.RequestException) as e:
            print(f"[instagram] publish try {k + 1} failed: {str(e)[:200]}")
            time.sleep(30)
            if (done := _recent_post(caption)):
                print("[instagram] it went through after all")
                return done
            if k == 2:
                raise InstagramError(f"publish failed 3 times: {e}") from e
    permalink = ""
    try:
        r = requests.get(f"{_base()}/{media_id}", timeout=30, params={"fields": "permalink", "access_token": tok})
        permalink = _check(r, "permalink").get("permalink", "")
    except Exception as e:  # noqa: BLE001 - it's posted; the link is just nice to have
        print(f"[instagram] posted, but couldn't fetch the link: {e}")
    return {"media_id": media_id, "permalink": permalink}

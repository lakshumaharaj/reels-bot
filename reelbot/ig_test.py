"""Instagram upload test WITHOUT posting: python -m reelbot.ig_test [video.mp4]
Uploads the newest video in output/ with both methods and waits for Instagram to process it, but never publishes."""
import sys
from pathlib import Path

from . import config, instagram

video = Path(sys.argv[1]) if len(sys.argv) > 1 else sorted(config.OUT_DIR.glob("*.mp4"))[-1]
script = {"title": "Upload test", "description": "test", "tags": ["test"]}
caption = instagram.caption_for(script)
ok = False
for name, fn in (("direct upload", instagram._container_resumable), ("public URL", instagram._container_url)):
    try:
        cid = fn(video, caption)
        print(f"[ig_test] {name}: OK, processed (container {cid}, NOT published)")
        ok = True
    except Exception as e:  # noqa: BLE001
        print(f"[ig_test] {name}: FAILED: {e}")
sys.exit(0 if ok else 1)

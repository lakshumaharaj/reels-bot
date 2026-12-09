"""All settings come from environment variables (GitHub secrets / vars)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "output"
MUSIC_DIR = ROOT / "assets" / "music"
HISTORY_FILE = DATA_DIR / "history.json"


def env(name: str, default: str = "") -> str:
    return os.environ.get(name, default).strip()


# --- Script writing (free: Google AI Studio key) ---
GEMINI_API_KEY = env("GEMINI_API_KEY")
# Used only when the main key's free quota is fully used up (the test key, for scheduled runs)
GEMINI_BACKUP_API_KEY = env("GEMINI_BACKUP_API_KEY")   # the TEST key, as the slots' last backup (spares come first)
GEMINI_EXTRA_API_KEY = env("GEMINI_EXTRA_API_KEY")     # the owner's dedicated backup key (own Google project): slots only


def backup_chain() -> list[tuple[str, str]]:
    """Keys a slot may move to once the main key's daily limit is used up, in order: the dedicated backup key,
    then the test key (which mainly makes the spare reels)."""
    return [(n, k) for n, k in (("backup", GEMINI_EXTRA_API_KEY), ("test", GEMINI_BACKUP_API_KEY)) if k]
# extra models to try; normally empty because the newest models are discovered from Google automatically
GEMINI_MODELS = [m for m in env("GEMINI_MODELS", "").split(",") if m]

# --- Images (free) ---
# Optional Cloudflare Workers AI (free daily allowance). Pollinations needs no key.
CF_ACCOUNT_ID = env("CF_ACCOUNT_ID")
CF_API_TOKEN = env("CF_API_TOKEN")
IMAGE_STYLE = env(
    "IMAGE_STYLE",
    "hyper-detailed 3D animated render, cinematic lighting, dramatic close-up, "
    "soft depth of field, vibrant colors, clean background, no text, no watermark",
)

# --- Voice ---
# kokoro = free open-source neural voice (default), piper = lighter backup, edge = Microsoft (often blocked on GitHub)
VOICE_ENGINE = env("VOICE_ENGINE", "gemini")
KOKORO_VOICE = env("KOKORO_VOICE", "am_fenrir")
KOKORO_SPEED = float(env("KOKORO_SPEED", "1.0"))
PITCH_SHIFT = env("PITCH_SHIFT", "0") == "1"
# Target video length: 50-70 s, with a buffer (45-80 s allowed). Voice is gently sped up / slowed down to fit.
MIN_SECONDS = float(env("MIN_SECONDS", "25"))
MAX_SECONDS = float(env("MAX_SECONDS", "60"))
GEMINI_VOICE = env("GEMINI_VOICE", "Charon")  # used when VOICE_ENGINE=gemini
TTS_VOICE = env("TTS_VOICE", "en-US-AndrewMultilingualNeural")
TTS_RATE = env("TTS_RATE", "+8%")
# Backup voice that runs inside the bot (https://rhasspy.github.io/piper-samples/)
PIPER_VOICE = env("PIPER_VOICE", "en_US-ryan-high")
PIPER_LENGTH_SCALE = float(env("PIPER_LENGTH_SCALE", "0.9"))  # <1 = faster speech

# --- Brand ---
BRAND_NAME = env("BRAND_NAME", "SYNAPTIC WHAT IF?")  # shown as the glowing wordmark at the end of every reel

# --- Instagram (Graph API, official) ---
IG_USER_ID = env("IG_USER_ID")            # numeric Instagram professional account id
IG_ACCESS_TOKEN = env("IG_ACCESS_TOKEN")  # long-lived token with content-publish permission
IG_API = env("IG_API", "graph.facebook.com")  # graph.facebook.com (Facebook Login) or graph.instagram.com (Instagram Login)
IG_API_VERSION = env("IG_API_VERSION", "v27.0")
IG_SHARE_TO_FEED = env("IG_SHARE_TO_FEED", "1") == "1"
# Minimum minutes between two posts. Slots are 4 hours apart, so a late scheduled run that would land
# within this gap of the previous post skips itself instead of double-posting.
POST_GAP_MINUTES = float(env("POST_GAP_MINUTES", "150"))
# The 3 daily slots in UTC (08:07, 14:07, 20:07 India time; owner, 7 Dec 2026: "3 in a day, daily at any cost").
# Each slot posts at most one reel. 14:07 IST is just after Google's daily reset (13:30 IST), so the main key's
# day (13:30 -> 13:30 IST) holds all 3 slots: 14:07, 20:07 and the next 08:07.
# owner, 9 Dec 2026: every video after Google's 1:30 PM IST reset; 3D renders spaced so they never overlap.
# Posts at 12:37, 15:37, 18:37 UTC = 6:07 PM, 9:07 PM, 12:07 AM IST (3D runs start 3 h before, 2D fallback 2 h before;
# the Shorts bot's 3D runs are at 08:07, 11:07, 14:07 UTC, ours at 09:37, 12:37, 15:37: never at the same time)
SLOTS_UTC = [s for s in env("SLOTS_UTC", "12:37,15:37,18:37").split(",") if s]
# Making a reel takes a while (writing, checks, rendering), so each slot's run starts this many minutes BEFORE the
# post time; a finished reel then waits and is posted right at the slot time.
LEAD_MINUTES = float(env("LEAD_MINUTES", "120"))  # 2 h: GitHub often starts scheduled runs 40-90 min late
# The serious sister channel (YouTube Shorts bot): its topics are never repeated here.
# the Shorts bot's finished drawing library (same SVG format): reused here, so those objects are never redrawn
SISTER_LIBRARY_URL = env("SISTER_LIBRARY_URL",
                         "https://raw.githubusercontent.com/lakshumaharaj/shorts-bot/main/data/library/drawings.json")
SISTER_HISTORY_URL = env("SISTER_HISTORY_URL",
                         "https://raw.githubusercontent.com/lakshumaharaj/shorts-bot/main/data/history.json")

# --- Quality gate (runs before anything goes public) ---
QA_ENABLED = env("QA_ENABLED", "1") == "1"
QA_FRAMES = int(env("QA_FRAMES", "8"))   # frames sampled for the AI visual review
QUALITY_MIN = float(env("QUALITY_MIN", "7"))      # every quality score (hook, interest, humor, clarity) must reach this
GEMINI_KEY_NAME = env("GEMINI_KEY_NAME", "main")   # which key GEMINI_API_KEY is ("main" or "test"), for the daily budget
MAX_ATTEMPTS = int(env("MAX_ATTEMPTS", "3"))        # whole new videos tried per slot before skipping it
PREVIEW_FIXES = int(env("PREVIEW_FIXES", "3"))      # repair rounds on the preview stills per attempt (a round costs 2 requests; a new attempt ~15)
TIME_BUDGET_MIN = float(env("TIME_BUDGET_MIN", "150"))  # stop starting new work after this many minutes

# --- Video ---
STYLE = env("STYLE", "cinematic")            # cinematic (dark, glowing, minimal characters) | flat (bright cartoon)
CAPTIONS = env("CAPTIONS", "1") == "1"  # subtitles: most people watch Reels muted
SOUND_DESIGN = env("SOUND_DESIGN", "1") == "1"  # subtle ambience, whooshes, intro/outro, music pad       # word-by-word captions (off in cinematic style, like the references)
W, H, FPS = 1080, 1920, 30
CAPTION_FONT = env("CAPTION_FONT", "DejaVu Sans")
MUSIC_VOLUME = float(env("MUSIC_VOLUME", "0.12"))

# Absurd / "dumb" questions, always answered with real science. Rotated so topics don't cluster.
CATEGORIES = [
    "ridiculous food questions (what if a food was giant / alive / rained from the sky...)",
    "absurd body questions (what if you never..., could a human...)",
    "silly animal matchups and animal 'what ifs' (could a... beat a..., what if cats were...)",
    "dumb space questions (what if you sneezed / farted / sat on... in space)",
    "impossible everyday scenarios (what if your phone..., what if gravity / the floor / water...)",
    "everyone-on-Earth-at-once questions (what if everyone jumped / screamed / flushed at the same time)",
    "absurd size and scale questions (what if ants / bananas / your dog were the size of...)",
    "ridiculous history 'what ifs' (what if a caveman / a pharaoh / a knight had...)",
    "silly weather and planet questions (what if it rained soup / the sun was a disco ball...)",
    "shower-thought questions that sound dumb but have real answers",
]

# Recurring formats (a channel needs series, not random one-offs). "part2" follows up our best performer.
FORMATS = {
    "classic": "classic what-if: one absurd question, the story of what happens step by step",
    "survive": "could you survive...?: put the viewer in the absurd situation, rate their chances at the end",
    "mythbust": "dumb question vs real answer: what people THINK happens, then what REALLY happens",
    "ranking": "ranking: 3 dumb what-ifs on one theme, ranked from bad to worst, the worst one last",
    "part2": "part 2: a follow-up to our best-performing video ({best}), with a new twist on it",
    "you_asked": "'you asked': answer a hilarious question a viewer might comment, as if it came from the comments",
}
LOOKS = ["classic", "neon", "sunset", "toxic", "noir", "candy", "ember"]

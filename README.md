# reels-bot: SYNAPTIC WHAT IF? (dumb questions, real answers, on Instagram, automatic)

3 times a day (08:07, 14:07, 20:07 India time) GitHub's servers wake this bot up. Each run:

1. **Picks a gloriously dumb question** ("What if you sneezed in space?", "Could you survive on only pizza?")
   from a rotating list of themes, avoiding this channel's past topics AND the Shorts bot's (this one stays sillier).
2. **Writes a 45–70 second script** with Google Gemini: funny, but the answer is real science.
3. **Fact-checks it**, then runs a **safety review** (no copyable dangerous stunts, no insults aimed at any group,
   no adult/graphic content, no health misinformation). A draft that fails is rewritten; after 3 failures the run stops.
4. **Voices it** with Gemini's Charon voice (Kokoro as backup), adds sound design, and **animates it** in the same
   cinematic 2D style as the Shorts bot, ending on the brand wordmark.
5. **Preview + auto-repair**: one still per scene (seconds) and a layout audit (text cut off, off-screen,
   overlapping, broken). An AI also reviews the stills. Problems are sent back to the AI, which rewrites only the
   broken parts (shorter text, different prop...). Up to 2 repair rounds, then the full video is made.
6. **Quality gate on the finished video**:
   - technical checks with ffmpeg: 1080×1920 H.264, length, audio present and at the right loudness,
     no long black, frozen or silent stretches;
   - **AI visual review** of 10 frames: broken shapes, cut-off/overlapping/misspelled text, blank frames,
     anything inappropriate.
   If it fails, the bot repairs the problem scenes and re-renders once (or re-records the voice for sound issues).
   Still failing: it starts a new video, with the problems as notes for the writer. **Max 3 videos per slot**;
   if none passes, the slot is skipped (recorded in `data/history.json`, no failed run and no GitHub email).
   The checks are never relaxed, and nothing is posted unless every check passes.
7. **Posts it to Instagram Reels** with Meta's official Graph API, publicly, with caption and hashtags.

Scheduled runs do nothing until the secrets below are set.

## Setup

### 1. Gemini key
aistudio.google.com → *Get API key*. Use a key from a **different Google Cloud project** than the Shorts bot:
free-tier limits are per project, and 6 + 6 videos a day (plus repairs) on one key will run out of free voice quota.
Repo → **Settings → Secrets and variables → Actions → New repository secret**: `GEMINI_API_KEY`.

### 1b. Free backup AI (optional, recommended)
When Gemini's free limits run out, the bot switches to these free services instead of skipping the slot.
Add either or both as secrets:
- `GROQ_API_KEY`: console.groq.com → API Keys → Create
- `OPENROUTER_API_KEY`: openrouter.ai → Keys → Create (the bot only uses models priced at $0)
The voice falls back to Kokoro (free, built in).

### 2. Instagram
1. Instagram app → switch the account to a **Professional** account (Creator or Business).
2. Link it to a **Facebook Page** (an empty Page is fine).
3. developers.facebook.com → create an app with Instagram publishing permissions, and get a **long-lived access
   token** for the account plus its **Instagram user id**.
4. Add secrets `IG_USER_ID` and `IG_ACCESS_TOKEN`.

### 3. Test
Repo → **Actions** → *Make & post reel* → **Run workflow** → untick "Post to Instagram" → Run.
Download the video and `qa_report.json` from the run's **Artifacts**. When happy, run with posting ticked.

## Settings (Settings → Secrets and variables → Actions → *Variables*)
| Variable | Default | What it does |
|---|---|---|
| `BRAND_NAME` | `SYNAPTIC WHAT IF?` | Wordmark shown at the end of every reel |
| `GEMINI_VOICE` | `Charon` | Gemini voice |
| `QA_ENABLED` | `1` | Quality gate on/off (leave on) |
| `IG_API` | `graph.facebook.com` | `graph.instagram.com` if you set up "Instagram Login" instead of a Facebook Page |

Schedule: `.github/workflows/reels.yml` (runs start at `22 1,7,13 * * *` UTC and post at 08:07, 14:07, 20:07 India time). Themes: `CATEGORIES` in `reelbot/config.py`.

## Things to know
- Instagram allows 50 API posts per 24 hours; this uses 6.
- Instagram labels AI content; you may need to add the "AI info" label in the app if Instagram asks.
- The AI checks reduce mistakes but can't catch everything. Skim the reels now and then.

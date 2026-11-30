# reels-bot: dumb questions, real answers, on Instagram (automatic)

Every 2 hours (12 reels a day) GitHub's servers wake this bot up. Each run:

1. **Picks a gloriously dumb question** ("What if you sneezed in space?", "Could you survive on only pizza?")
   from a rotating list of themes, avoiding anything already in `data/history.json`.
2. **Writes a 45–70 second script** with Google Gemini: funny, but the answer is real science.
3. **Fact-checks it**, then runs a **safety review** (no copyable dangerous stunts, no insults aimed at any group,
   no adult/graphic content, no health misinformation). A draft that fails is rewritten; after 3 failures the run stops.
4. **Voices it** with Gemini's Charon voice (Kokoro as backup), adds sound design, and **animates it** in the same
   cinematic 2D style as the Shorts bot, ending on the brand wordmark.
5. **Quality gate on the finished video**:
   - technical checks with ffmpeg: 1080×1920 H.264, length, audio present and at the right loudness,
     no long black, frozen or silent stretches;
   - **AI visual review** of 10 frames: broken shapes, cut-off/overlapping/misspelled text, blank frames,
     anything inappropriate.
   If any check fails, or the AI review can't run, **the reel is not posted**. The run fails (GitHub emails you)
   and the video plus `qa_report.json` are kept for 7 days on the run page.
6. **Posts it to Instagram Reels** with Meta's official Graph API, publicly, with caption and hashtags.

Scheduled runs do nothing until the secrets below are set.

## Setup

### 1. Gemini key
aistudio.google.com → *Get API key*. Use a key from a **different Google Cloud project** than the Shorts bot:
free-tier limits are per project, and 12 + 6 videos a day on one key will run out of free voice quota.
Repo → **Settings → Secrets and variables → Actions → New repository secret**: `GEMINI_API_KEY`.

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
| `BRAND_NAME` | `RETARDEDSYNAPTIC` | Wordmark shown at the end of every reel |
| `GEMINI_VOICE` | `Charon` | Gemini voice |
| `QA_ENABLED` | `1` | Quality gate on/off (leave on) |
| `IG_API` | `graph.facebook.com` | `graph.instagram.com` if you set up "Instagram Login" instead of a Facebook Page |

Schedule: `.github/workflows/reels.yml` (`7 1-23/2 * * *` UTC = 06:37, 08:37 … 04:37 India time, offset from the
Shorts bot's runs). Themes: `CATEGORIES` in `reelbot/config.py`.

## Things to know
- Instagram allows 50 API posts per 24 hours; this uses 12. Posting this often from a brand-new account can look
  spammy to Instagram. Consider starting with fewer slots and increasing.
- Instagram labels AI content; you may need to add the "AI info" label in the app if Instagram asks.
- The AI checks reduce mistakes but can't catch everything. Skim the reels now and then.

# News Reels runbook (for scheduled Claude runs)

Owner's rules: **English only**, simple everyday words (no heavy words), Indian-accent voice at normal speed
(engine default: Kokoro `hm_omega`, en-us, 1x), very light sound effects (engine default), real news-site names
small at the bottom of every scene (`source` field), a hook in the first 3 seconds, Hook -> how it works ->
Proof A -> Proof B -> clear verdict. 9-12 lines, 40-60 s. Balanced: no party favouritism, never accuse a named
person of a crime, only facts found in the sources. The owner posts manually; deliver the MP4 in the chat.
**Chat output of every video run: only the MP4 (SendUserFile) and the caption code block. No other text at all.**
Posting slots (IST): 08:30, 12:30, 18:30, 21:30.

## Setup (every run)
    cd /home/user/reels-bot 2>/dev/null || git clone -q https://github.com/lakshumaharaj/reels-bot /home/user/reels-bot && cd /home/user/reels-bot
    git fetch -q origin newsreels && git checkout -q newsreels && git reset -q --hard origin/newsreels
    bash newsreels/setup.sh

## Video run
1. Open `newsreels/queue.json`; take today's (IST date) first entry with `"status": "todo"` for the next slot.
   If its `facts` are thin or `"research": true`, do ONE web search to get facts + source names.
2. Write `newsreels/specs/<date>_<slot>.json` by copying the structure of `newsreels/specs/EXAMPLE.json`
   (do not read the engine code; shot types are listed in the docstring of `engine/reel_from_spec.py` if needed).
   Quality rules: 9-12 lines, 40-60 s; line 1 is a hook question or shocking fact; numbers as words in `say`,
   digits in `caption`; every line has a `source`; 1-2 shots per line; backgrounds by section (hook black,
   how-it-works grid, Proof A map/teal, Proof B teal/grid, verdict red, end black); big/flow/verdict text short
   (max ~16 characters per line); a doc card for each proof; bars and big text only on dark backgrounds (map/teal/black/red); balanced, simple words.
3. Render: `cd newsreels/engine && python3 reel_from_spec.py ../specs/<file>.json ../out` (about 3 min).
4. One cheap quality check: `ffmpeg -v error -y -i ../out/<name>.mp4 -vf "fps=1/5,scale=120:-1,tile=12x1" -frames:v 1 ../out/check.png`
   and look at it once. Fix and re-render only if text is cut off, overlapping or a scene is empty.
   Then send `newsreels/out/<name>.mp4` with SendUserFile, caption "<slot> IST · <title>".
5. Right after the video, post a ready-to-paste Instagram caption in the chat (one code block):
   a 1-2 line hook (may use 1-2 emojis), one line on what the viewer learns, a question to drive comments,
   "Sources: <outlet names>", then 8-12 hashtags: 3-4 broad (#Explained #IndiaNews #ReelsIndia), 4-5 topic
   (#RBI #EMI), 2-3 niche/community (#PersonalFinanceIndia). No misleading or unrelated tags.
6. Set the entry's status to "done", then `git add newsreels/specs newsreels/queue.json && git commit -m ... && git push origin newsreels`.

## Planner run (evening, for tomorrow): Claude picks the topics
1. 2-3 web searches for current India news (economy, courts, Parliament, government schemes, elections,
   everyday-life policy). Pick 4 topics with solid reporting from known outlets, not already in queue.json.
2. Add tomorrow's 4 entries to `queue.json` (slot, title, angle, facts with outlet names, sources, status todo).
3. Commit + push; post the 4 titles with their slots in the chat in one short message (no question needed).

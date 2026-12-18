# News Reels runbook (for scheduled Claude runs)

Owner's rules: **English only**, simple everyday words (no heavy words), Indian-accent voice at normal speed
(engine default: Kokoro `hm_omega`, en-us, 1x), very light sound effects (engine default), real news-site names
small at the bottom of every scene (`source` field), a hook in the first 3 seconds, Hook -> how it works ->
Proof A -> Proof B -> clear verdict. 9-12 lines, 40-60 s. Balanced: no party favouritism, never accuse a named
person of a crime, only facts found in the sources. The owner posts manually; deliver the MP4 in the chat.
Posting slots (IST): 08:30, 12:30, 18:30, 21:30.

## Setup (every run)
    cd /home/user/reels-bot 2>/dev/null || git clone -q https://github.com/lakshumaharaj/reels-bot /home/user/reels-bot && cd /home/user/reels-bot
    git fetch -q origin newsreels && git checkout -q newsreels && git reset -q --hard origin/newsreels
    bash newsreels/setup.sh

## Video run
1. Open `newsreels/queue.json`; take today's (IST date) first entry with `"status": "todo"` for the next slot.
   If its `facts` are thin or `"research": true`, do ONE web search to get facts + source names.
2. Write `newsreels/specs/<date>_<slot>.json` using the shot types in the docstring of
   `newsreels/engine/reel_from_spec.py` (read only the docstring, not the code). Write numbers in `say` as words
   ("six percent", "twenty twenty six"); put digits in `caption`. 1-2 shots per line, vary backgrounds by section.
3. Render: `cd newsreels/engine && python3 reel_from_spec.py ../specs/<file>.json ../out` (about 3 min).
4. Send `newsreels/out/<name>.mp4` with SendUserFile, caption "<slot> IST · <title>". Do not look at frames
   unless the render failed (saves tokens).
5. Set the entry's status to "done", then `git add newsreels/specs newsreels/queue.json && git commit -m ... && git push origin newsreels`.

## Planner run (evening, for tomorrow): Claude picks the topics
1. 2-3 web searches for current India news (economy, courts, Parliament, government schemes, elections,
   everyday-life policy). Pick 4 topics with solid reporting from known outlets, not already in queue.json.
2. Add tomorrow's 4 entries to `queue.json` (slot, title, angle, facts with outlet names, sources, status todo).
3. Commit + push; post the 4 titles with their slots in the chat in one short message (no question needed).

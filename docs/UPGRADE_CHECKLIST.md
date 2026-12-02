# Upgrade checklist (2 Dec 2026) - beat-sheet reels

Ported from the Shorts bot's update and the owner's upgrade kit / prompt, adapted to this channel
(dumb questions, real answers; our own Synaptic; small white subtitles).

- [x] 1. Lessons file `data/lessons.md`, appended to the writer, the script check, every rewrite and the visual review.
       Rule 0: this channel asks dumb, silly questions. New feedback becomes a rule the same day.
- [x] 2. Word-keyed beats: props `on` / `state_on`, cards and popups `on`, list items `on` / `strike_on`,
       resolved to exact word times in `spec.build_render_spec` (`when()`).
- [x] 3. New visuals: list card (appear + strike-through on the word), gauge that rolls up and counts, states
       `muted` (red X) / `checked` (green tick) / `flip`, effect `sound_waves`, equation card with real animated
       objects/animals, new objects `speaker`, `ear`, `air_bubbles`, `acoustic_foam`, `snow_layer`, `ice_block`.
- [x] 4. Shot plan: explaining scenes (chart/list/word-keyed change) stay on screen, the close-up shows the line's own
       subject, the same subject gets close-ups in at most 2 visuals, host face close-ups only on strong emotions
       (about 1 in 3 lines), a thing that changes on its line gets its close-up.
- [x] 5. Layout: cards lift/shrink so they never cover the subject (glow halos not counted), popups never cover cards.
- [x] 6. Free script checks: on-screen numbers must be spoken ("sixty" -> 60, "one hundred twenty five" -> 125),
       comparisons shown side by side, no same place 4+ visuals in a row; gauge displays without decimals.
- [x] 7. Visual self-review (`reelbot/agents/review.py`): contact sheet of one frame per line -> light model judges
       each frame -> one "fix the pictures only" rewrite (narration identical) -> re-render with the same voice; used
       only if the redrawn reel passes the basic checks; can never cost a slot its reel.
- [x] 8. Writer prompt: beat-sheet thinking, comparisons side by side, mechanisms shown inside, change on the word,
       variety, labels in the narration's words, Synaptic acts the line in 7 of 10 visuals.

Picked from the upgrade prompt because they genuinely help reels:
- [x] Host acts the line in most scenes; a hero object in at most 2 scenes; on-screen numbers match the narration.
- [x] Key content kept away from the right edge and bottom (Instagram buttons and caption) - lessons rule 14.
- [x] Careful facts ("about"/"up to" when sources differ); serious subjects respectful, never shown or joked about.
- [x] Contact-sheet QA of one frame per line (item 7).
Not taken (doesn't fit an automated reels bot): ElevenLabs/human voiceover step, the Pillow renderer, big yellow
keyword captions (owner chose small white ones), the kit's redesigned character (owner keeps our Synaptic).

Verified locally (no AI quota): unit checks, offline pipeline run, a full test render of a story using every new
feature (mute X on "mute", gauge to 90% on "ninety", bubbles on "pockets", snow = foam, list struck on "vanish").

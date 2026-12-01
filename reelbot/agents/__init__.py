"""The Reels pipeline as six agents, run in order for every video:

1. ideation  - Topic & Hook: plans a batch of distinct dumb-question ideas (one per slot), then writes the chosen
               idea's hook, lines, visual cues, music and voice style as structured JSON.
2. audit     - Script & Statement Audit: free code checks on every line (pacing, hook, repetition, rhythm, the star
               changing), at most 2 targeted rewrites, then one AI review of facts, safety and quality.
3. assets    - Asset & Voice: drawn objects, the preview-and-repair loop, the voice-over with exact word timings,
               and the sound design / music bed. Logs every line's timestamps.
4. assembly  - Assembly & Captions: renders the 1080x1920 reel (shot plan, burned-in captions), balances loudness
               to -14 LUFS, writes the mp4 plus manifest.json.
5. qa        - Pre-publish QA: file, size, length, audio, caption timing, then the motion + AI visual review.
               Broken renders are quarantined instead of posted.
6. publish   - Metadata & Upload: tidy title, caption and hashtags; posts the reel to Instagram, then the first
               comment and replies.
"""

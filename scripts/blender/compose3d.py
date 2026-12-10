"""Step 3 of a 3D video: rendered shots + voice/music + captions (word by word) + number cards -> final mp4.

    python scripts/blender/compose3d.py PLAN_DIR SHOTS_DIR OUT.mp4

SHOTS_DIR/s<i>/f_NNNN.jpg for every shot in PLAN_DIR/plan.json. 720x1280 renders are upscaled to 1080x1920.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

FONT_DIR = Path(__file__).resolve().parents[2] / "renderer" / "fonts"


def ts(t: float) -> str:
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def ass(plan: dict) -> str:
    head = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Inter Black,74,&H00FFFFFF,&H00FFFFFF,&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,6,2,2,80,80,430,1
Style: CardT,Inter ExtraBold,52,&H00FFFFFF,&H00FFFFFF,&H00201818,&H00201818,1,0,0,0,100,100,2,0,1,5,0,8,90,90,150,1
Style: CardV,Inter Black,96,&H003CCDFF,&H003CCDFF,&H00201818,&H00201818,1,0,0,0,100,100,0,0,1,7,3,8,90,90,215,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    ev = []
    words = [w for w in plan["words"] if w.get("word")]
    # captions: 3 words at a time, the spoken word in yellow (CAPTION_STYLE=small: Shorts' small, low, plain white)
    small = os.environ.get("CAPTION_STYLE") == "small"
    if small:
        head = head.replace("Style: Cap,Inter Black,74,", "Style: Cap,Inter Bold,50,").replace(",2,80,80,430,1", ",2,80,80,250,1")
    for i in range(0, len(words), 3):
        grp = words[i:i + 3]
        for j, w in enumerate(grp):
            a = w["start"]
            b = grp[j + 1]["start"] if j + 1 < len(grp) else w["end"] + 0.05
            txt = " ".join(g["word"] if small else
                           (r"{\c&H003CCDFF&}" + g["word"].upper() + r"{\c&H00FFFFFF&}") if k == j else g["word"].upper()
                           for k, g in enumerate(grp))
            ev.append(f"Dialogue: 0,{ts(a)},{ts(b)},Cap,,0,0,0,,{txt}")
    for s in plan["shots"]:
        c = s.get("card")
        if c:
            a, b = s["start"] + 0.15, s["end"]
            ev.append(f"Dialogue: 1,{ts(a)},{ts(b)},CardT,,0,0,0,,{{\\fad(150,150)}}{c['title'].upper()}")
            ev.append(f"Dialogue: 1,{ts(a)},{ts(b)},CardV,,0,0,0,,{{\\fad(150,150)}}{c['value']}")
    return head + "\n".join(ev) + "\n"


def main() -> int:
    plan_dir, shots_dir, out = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
    plan = json.loads((plan_dir / "plan.json").read_text())
    fps = plan["fps"]
    lst = plan_dir / "concat.txt"
    lines = []
    for i, s in enumerate(plan["shots"]):
        d = shots_dir / f"s{i}"
        frames = sorted(d.glob("f_*.jpg"))
        if not frames:
            raise SystemExit(f"shot {i} has no frames")
        clip = plan_dir / f"clip{i}.mp4"
        src, vf, loop = d, "scale=1080:1920:flags=lanczos", []
        g = s.get("reuse")
        if isinstance(g, int) and 0 <= g < len(plan["shots"]) and g != i and sorted((shots_dir / f"s{g}").glob("f_*.jpg")):
            # 10 Dec 2026: a shot the final picture check rejected shows a passing shot's footage (mirrored, slowly
            # zoomed) for exactly its own length, so the voice and captions stay in sync.
            src, loop = shots_dir / f"s{g}", ["-stream_loop", "-1"]
            vf = ("hflip,scale=1188:2112:flags=lanczos,crop=1080:1920:'(iw-ow)/2+(iw-ow)/2*sin(t/2)':'(ih-oh)/2'")
        subprocess.run(["ffmpeg", "-v", "error", "-y", *loop, "-framerate", str(fps), "-pattern_type", "glob", "-i",
                        str(src / "f_*.jpg"), "-vf", vf, "-frames:v", str(len(frames)), "-c:v", "libx264",
                        "-crf", "16", "-pix_fmt", "yuv420p", str(clip)], check=True)
        lines.append(f"file '{clip.name}'")
    lst.write_text("\n".join(lines) + "\n")
    (plan_dir / "subs.ass").write_text(ass(plan))
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lst), "-i",
                    str(plan_dir / "audio.wav"),
                    "-vf", f"subtitles={plan_dir / 'subs.ass'}:fontsdir={FONT_DIR}",
                    "-c:v", "libx264", "-preset", "slow", "-crf", "17", "-pix_fmt", "yuv420p", "-profile:v", "high",
                    "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-shortest", "-movflags", "+faststart", out],
                   check=True)
    print(f"[compose3d] {out}: {len(plan['shots'])} shots, {plan['duration']:.1f}s")
    return 0


if __name__ == "__main__":
    sys.exit(main())

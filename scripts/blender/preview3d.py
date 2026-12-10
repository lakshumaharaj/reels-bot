"""Preview check BEFORE the expensive render (owner, 9 Dec 2026: every shot must show its line).

    python scripts/blender/preview3d.py PLAN_DIR       exit 0 = every shot passed, 1 = stop this 3D video

One quick low-resolution frame of every shot -> the AI picture editor scores each against its line (same rules as the
final gate). Shots below 7/10 are re-planned by the director with the editor's notes, their new objects are built
(library3d.ensure), and they are previewed again: up to 3 repair rounds. If a shot still fails, the 3D video stops
here (the 2D video is made instead) - no render time is wasted on a video that would be thrown away.
"""
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))
import gate3d  # noqa: E402
from director3d import REPLAN, SHOTS  # noqa: E402

ROUNDS = 3


def render_preview(plan_path: Path, i: int, out: Path) -> Path | None:
    plan = json.loads(plan_path.read_text())
    f = int(plan["shots"][i]["frames"] * 0.55)
    r = subprocess.run([sys.executable, str(HERE / "shots3d.py"), str(plan_path), str(i), str(out / f"s{i}"),
                        "--only", str(f), "--samples", "8", "--size", "270x480", "--blur", "0"],
                       capture_output=True, text=True, timeout=600)
    img = out / f"s{i}" / f"f_{f:04d}.jpg"
    if r.returncode or not img.exists():
        print(f"[preview3d] shot {i}: could not render ({(r.stderr or r.stdout)[-300:]})")
        return None
    return img


def _unbuilt(plan: dict) -> dict[int, list[str]]:
    """World shots whose subject has no checked 3D model yet (the director named something the catalogue can't build
    and the AI's design scored under 8/10). Those shots are re-planned with catalogue things instead of stopping the
    whole video (10 Dec 2026: one 'mustard bottle' stopped a reel)."""
    out = {}
    for i, s in enumerate(plan["shots"]):
        if s.get("template") != "world":
            continue
        from catalog3d import CATALOG
        names = [a.get("name") or a.get("kind") for a in (s.get("params") or {}).get("actors") or []
                 if (a.get("kind") and a.get("kind") not in CATALOG)
                 or (not a.get("kind") and a.get("name") not in (plan.get("models") or {}))]
        if names:
            out[i] = names
    return out


def main() -> int:
    from PIL import Image
    from reelbot.script_gen import _gemini
    import library3d
    plan_dir = Path(sys.argv[1])
    plan_path = plan_dir / "plan.json"
    out = plan_dir / "preview"
    out.mkdir(exist_ok=True)
    todo = list(range(len(json.loads(plan_path.read_text())["shots"])))
    for rnd in range(ROUNDS + 1):
        plan = json.loads(plan_path.read_text())
        unbuilt = _unbuilt(plan)
        have = sorted(library3d.good(library3d.load()))
        bad = [(i, 0, f"these things could not be built in 3D: {', '.join(n)}. Show the line with catalogue builders "
                      f"(actors with \"kind\") or ready library objects ({', '.join(have[:60])}) instead")
               for i, n in unbuilt.items()]
        imgs, texts, idx = [], [], []
        for i in todo:
            if i in unbuilt:
                continue
            img = render_preview(plan_path, i, out)
            imgs.append(Image.open(img).convert("RGB") if img else Image.new("RGB", (270, 480), (0, 0, 0)))
            texts.append(plan["shots"][i]["text"])
            idx.append(i)
        scores = gate3d.score(imgs, texts) if imgs else []
        bad += [(i, v, note) for i, (v, note) in zip(idx, scores) if v < gate3d.PASS]
        for i, (v, note) in zip(idx, scores):
            print(f"[preview3d] round {rnd}: shot {i + 1} {v:g}/10 {note}")
        for i, n in unbuilt.items():
            print(f"[preview3d] round {rnd}: shot {i + 1} needs {n}, which could not be built: re-planning it")
        if not bad:
            print(f"[preview3d] every shot passed the preview (round {rnd})")
            return 0
        if rnd == ROUNDS:
            # 10 Dec 2026: 5 of 6 shots scored 8/10 and one 'flight simulator' couldn't be built -> the whole short was
            # thrown away. Up to 2 failing shots now reuse the nearest passing shot's scene with a different camera.
            bad_i = sorted({i for i, _, _ in bad})
            good_i = [i for i in range(len(plan["shots"])) if i not in bad_i and plan["shots"][i].get("template") == "world"]
            if len(bad_i) <= 2 and good_i:
                import copy
                cams = ["orbit", "drone_rise", "low_hero", "side_dolly", "push_in", "pull_out"]
                for n, i in enumerate(bad_i):
                    g = min(good_i, key=lambda j: abs(j - i))
                    prm = copy.deepcopy(plan["shots"][g]["params"])
                    prm["camera"] = next(c for c in cams[n:] + cams if c != prm.get("camera"))
                    prm["_index"] = i
                    plan["shots"][i]["template"] = "world"
                    plan["shots"][i]["params"] = prm
                    print(f"[preview3d] shot {i + 1}: reusing shot {g + 1}'s scene with a {prm['camera']} camera")
                plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
                return 0
            print(f"[preview3d] {len(bad)} shot(s) still fail after {ROUNDS} repairs: this 3D video stops here")
            return 1
        lines = "\n".join(f"- line {i}: \"{plan['shots'][i]['text']}\" | editor: {note} | old plan: "
                          f"{json.dumps(plan['shots'][i].get('params'))[:600]}" for i, _, note in bad)
        res = _gemini(REPLAN.format(shots=SHOTS, bad=lines), 0.5, tag="director-fix")
        fixed = {int(s.get("line", -1)): s for s in (res.get("shots") or []) if isinstance(s, dict)}
        for i, _, _ in bad:
            s = fixed.get(i)
            if s and s.get("template") == "world" and (s.get("params") or {}).get("actors"):
                plan["shots"][i]["template"] = "world"
                plan["shots"][i]["params"] = {**s["params"], "_index": i}
        plan_path.write_text(json.dumps(plan, indent=1, ensure_ascii=False))
        library3d.ensure(str(plan_path))   # new objects for the new plan; any that fail are re-planned next round
        try:
            import assets3d
            assets3d.prefetch(json.loads(plan_path.read_text()))
        except Exception as e:  # noqa: BLE001
            print(f"[preview3d] prefetch skipped: {str(e)[:120]}")
        todo = sorted({i for i, _, _ in bad})
    return 1


if __name__ == "__main__":
    sys.exit(main())

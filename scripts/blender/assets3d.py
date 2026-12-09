"""Real-world 3D assets: free photo-scanned models, textures and 360-degree lighting.

Sources (all free to use, no key needed):
  * Poly Haven (polyhaven.com) - CC0: scanned models (food, props, furniture, plants, rocks...),
    photo textures (bread, rusty iron, wood, concrete, skin, grass...) and real-world HDRI lighting.
  * NASA 3D Resources (github.com/nasa/NASA-3D-Resources) - NASA media guidelines: planets, moons,
    rockets, spacecraft, rovers.

The index (data/assets3d/index.json, a few hundred KB) is committed; the files themselves are
downloaded on demand into ASSET_CACHE (kept between runs by actions/cache), so the repo stays small.

CLI:  assets3d.py index            refresh the index (GitHub runner; needs internet)
      assets3d.py find WORDS...    show the best matches
      assets3d.py fetch SOURCE KIND ID   download one asset into the cache (SOURCE polyhaven|nasa)
"""
from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.parse
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parents[2]
INDEX = ROOT / "data" / "assets3d" / "index.json"
CACHE = Path(os.environ.get("ASSET_CACHE", Path.home() / ".cache" / "assets3d"))
PH = "https://api.polyhaven.com"
NASA_TREE = "https://api.github.com/repos/nasa/NASA-3D-Resources/git/trees/master?recursive=1"
NASA_RAW = "https://raw.githubusercontent.com/nasa/NASA-3D-Resources/master/"
UA = {"User-Agent": "reels-bot-3d/1.0 (open-source video bot)"}
RES = os.environ.get("ASSET_RES", "1k")

# real photo surfaces the object designer may use (finish "tex:<id>"); all Poly Haven CC0
TEXTURES = {
    "wood": ["wood_table_001", "kitchen_wood", "wood_planks", "bark_brown_02", "rough_wood"],
    "metal": ["metal_plate", "rusty_metal_04", "rusty_corrugated_iron", "painted_metal_shutter", "corrugated_iron"],
    "stone": ["rock_wall_08", "stone_tiles", "concrete", "concrete_wall_008", "brick_4", "white_bricks", "cobblestone_floor_04"],
    "ground": ["asphalt_track", "forrest_ground_01", "aerial_beach_01", "aerial_grass_rock", "red_mud_stones"],
    "fabric": ["denim_fabric", "fabric_pattern_07", "leather_red_03", "wool_boucle", "terry_cloth"],
    "other": ["plastered_wall", "marble_01", "terrazzo_tiles", "rubber_tiles", "macro_flour"],
}
# places shown with a REAL 360-degree photo as the background + a matching real ground surface:
# name: (hdri, ground texture or "", ground tiling, light strength)
PHOTO_PLACES = {
    "city": ("wide_street_02", "asphalt_track", 0.3, 1.0), "city_night": ("cobblestone_street_night", "asphalt_track", 0.3, 1.2),
    "beach": ("secluded_beach", "sand_02", 0.5, 1.0), "forest": ("schachen_forest", "forest_ground_04", 0.5, 1.0),
    "desert": ("goegap", "sand_01", 0.4, 1.0), "snow": ("snow_field", "snow_03", 0.4, 1.0),
    "mountain": ("table_mountain_1", "rock_2", 0.3, 1.0), "park": ("rooitou_park", "leafy_grass", 0.5, 1.0),
    "farm": ("farm_field", "sparse_grass", 0.5, 1.0), "lake": ("lakes", "sparse_grass", 0.5, 1.0),
    "sky": ("qwantani_sunset_puresky", "", 1, 1.0), "clouds": ("wasteland_clouds_puresky", "", 1, 1.0),
    "stadium": ("stadium_01", "leafy_grass", 0.4, 1.2), "factory": ("factory_yard", "concrete", 0.4, 1.0),
    "room": ("reading_room", "wood_floor", 0.6, 1.2), "office": ("unfinished_office", "floor_tiles_08", 0.6, 1.2),
    "hospital": ("hospital_room", "floor_tiles_09", 0.6, 1.2), "bathroom": ("modern_bathroom", "floor_tiles_06", 0.8, 1.2),
    "garage": ("garage", "concrete", 0.5, 1.2), "museum": ("museum_of_history", "floor_tiles_08", 0.5, 1.2),
    "school": ("school_hall", "wood_floor", 0.6, 1.2), "paris": ("little_paris_eiffel_tower", "cobblestone_floor_04", 0.4, 1.0),
}
# real-photo lighting + surfaces each 3D place uses (maker3d.PLACES); prefetched once per video
PLACE_ASSETS = {**{k: {"hdris": [h], "textures": [t] if t else []} for k, (h, t, _, _) in PHOTO_PLACES.items()},
    "tunnel": {"hdris": ["concrete_tunnel"], "textures": ["concrete_wall_008", "asphalt_track"]},
    "road": {"hdris": ["rural_asphalt_road"], "textures": ["asphalt_track"]},
    "track": {"hdris": ["rural_asphalt_road"], "textures": ["asphalt_track"]},
    "kitchen": {"hdris": ["kiara_interior"], "textures": ["kitchen_wood"]},
    "studio": {"hdris": ["kiara_interior"], "textures": ["concrete"]},
}

_STOP = set("a an the of and or with in on at to for from by 01 02 03 04 05 06 1k 2k 4k model".split())


def _get(url: str, **kw):
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=60, **kw)
            if r.status_code == 200:
                return r
            if r.status_code in (404, 403):
                return None
        except requests.RequestException:
            pass
        time.sleep(3 * (i + 1))
    return None


def _words(text: str) -> set[str]:
    out = set()
    for w in re.findall(r"[a-z]+", text.lower().replace("_", " ")):
        if w in _STOP or len(w) < 2:
            continue
        out.add(w[:-1] if w.endswith("s") and len(w) > 3 else w)
    return out


# ------------------------------------------------------------------ index
def build_index() -> dict:
    idx: dict = {"made": time.strftime("%Y-%m-%d"), "polyhaven": {}, "nasa": {}}
    for kind in ("hdris", "textures", "models"):
        r = _get(f"{PH}/assets", params={"t": kind})
        if not r:
            print(f"[assets3d] Poly Haven {kind}: not reachable")
            continue
        data = r.json()
        idx["polyhaven"][kind] = {k: {"name": v.get("name", k), "tags": v.get("tags", []),
                                      "cat": v.get("categories", [])} for k, v in data.items()}
        print(f"[assets3d] Poly Haven {kind}: {len(data)}")
    r = _get(NASA_TREE)
    if r:
        for t in r.json().get("tree", []):
            p = t.get("path", "")
            if t.get("type") == "blob" and p.startswith("3D Models/") and p.lower().endswith((".glb", ".gltf", ".stl", ".obj", ".3ds", ".fbx")):
                name = p.split("/")[1]
                cur = idx["nasa"].get(name)
                rank = [".glb", ".gltf", ".obj", ".stl", ".fbx", ".3ds"]
                ext = Path(p).suffix.lower()
                if not cur or rank.index(ext) < rank.index(Path(cur).suffix.lower()):
                    idx["nasa"][name] = p
        print(f"[assets3d] NASA models: {len(idx['nasa'])}")
    return idx


def load_index() -> dict:
    try:
        return json.loads(INDEX.read_text())
    except (OSError, ValueError):
        return {"polyhaven": {}, "nasa": {}}


# ------------------------------------------------------------------ search
def find(query: str, kind: str = "models", limit: int = 5) -> list[tuple[float, str, str]]:
    """Best real assets for a phrase. kind: models | textures | hdris. Returns (score, source, id)."""
    idx, q = load_index(), _words(query)
    if not q:
        return []
    hits = []
    for aid, meta in idx.get("polyhaven", {}).get(kind, {}).items():
        name = _words(meta["name"]) | _words(aid)
        tags = set().union(*[_words(t) for t in meta["tags"] + meta["cat"]]) if (meta["tags"] or meta["cat"]) else set()
        score = 2.0 * len(q & name) + 1.0 * len(q & (tags - name))
        if score:
            hits.append((score / (1 + 0.15 * len(name - q)), "polyhaven", aid))
    if kind == "models":
        for name in idx.get("nasa", {}):
            n = _words(name)
            if q & n:
                hits.append((2.0 * len(q & n) / (1 + 0.15 * len(n - q)), "nasa", name))
    hits.sort(reverse=True)
    return hits[:limit]


def best(query: str, kind: str = "models", min_score: float = 1.5):
    h = find(query, kind, 1)
    return h[0] if h and h[0][0] >= min_score else None


# ------------------------------------------------------------------ download
def _save(url: str, dest: Path) -> bool:
    if dest.exists() and dest.stat().st_size:
        return True
    r = _get(url)
    if not r:
        return False
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(r.content)
    return True


def fetch(source: str, kind: str, aid: str) -> dict:
    """Download one asset into the cache. Returns the local paths it needs."""
    out = CACHE / source / kind / re.sub(r"[^\w.-]", "_", aid)
    done = out / "paths.json"
    if done.exists():                      # stored relative to the cache, so a moved cache still works
        return {k: str(CACHE / v) if not os.path.isabs(v) else v for k, v in json.loads(done.read_text()).items()}
    paths: dict = {}
    if source == "nasa":
        p = load_index()["nasa"].get(aid)
        if p and _save(NASA_RAW + urllib.parse.quote(p), out / Path(p).name):
            paths["model"] = str(out / Path(p).name)
            folder = p.rsplit("/", 1)[0]          # textures next to an .obj
            if p.lower().endswith(".obj"):
                tree = _get(NASA_TREE)
                for t in (tree.json().get("tree", []) if tree else []):
                    q = t.get("path", "")
                    if q.startswith(folder + "/") and q.lower().endswith((".mtl", ".jpg", ".png")):
                        _save(NASA_RAW + urllib.parse.quote(q), out / Path(q).name)
    else:
        r = _get(f"{PH}/files/{aid}")
        files = r.json() if r else {}
        if kind == "hdris":
            f = files.get("hdri", {}).get(RES, {}).get("hdr")
            if f and _save(f["url"], out / f"{aid}.hdr"):
                paths["hdri"] = str(out / f"{aid}.hdr")
        elif kind == "textures":
            for key, names in (("diffuse", ["Diffuse", "diff_png"]), ("normal", ["nor_gl"]),
                               ("rough", ["Rough", "rough_ao"]), ("arm", ["arm"]), ("disp", ["Displacement"])):
                for n in names:
                    f = files.get(n, {}).get(RES, {})
                    f = f.get("jpg") or f.get("png")
                    if f and _save(f["url"], out / f"{aid}_{key}{Path(f['url']).suffix}"):
                        paths[key] = str(out / f"{aid}_{key}{Path(f['url']).suffix}")
                        break
        else:
            g = files.get("gltf", {}).get(RES, {}).get("gltf")
            if g and _save(g["url"], out / Path(urllib.parse.urlparse(g["url"]).path).name):
                for rel, inc in g.get("include", {}).items():
                    _save(inc["url"], out / rel)
                paths["model"] = str(out / Path(urllib.parse.urlparse(g["url"]).path).name)
    if paths:
        done.parent.mkdir(parents=True, exist_ok=True)
        done.write_text(json.dumps({k: os.path.relpath(v, CACHE) for k, v in paths.items()}))
    return paths


def prefetch(plan: dict) -> int:
    """Downloads every real asset a video's shots need (places, real scans, photo surfaces) into the cache."""
    got = 0
    want: set[tuple[str, str, str]] = set()
    for sh in plan.get("shots", []):
        pa = sh.get("params") or {}
        for kind, ids in PLACE_ASSETS.get(pa.get("place", ""), {}).items():
            want |= {("polyhaven", kind, i) for i in ids}
    for m in (plan.get("models") or {}).values():
        if isinstance(m, dict) and m.get("real"):
            want.add((m["real"]["source"], "models", m["real"]["id"]))
        for part in (m.get("parts") or []) if isinstance(m, dict) else []:
            f = str(part.get("finish", ""))
            if f.startswith("tex:"):
                want.add(("polyhaven", "textures", f[4:]))
    for src, kind, aid in sorted(want):
        ok = bool(fetch(src, kind, aid))
        got += ok
        print(f"[assets3d] {'ok  ' if ok else 'MISS'} {src}/{kind}/{aid}")
    return got


# ------------------------------------------------------------------ Blender helpers
def world_hdri(aid: str, strength: float = 1.0, rotation: float = 0.0, visible: bool = False) -> bool:
    """Light the scene with a real 360-degree photo. visible=False keeps our own background colour."""
    import bpy
    p = fetch("polyhaven", "hdris", aid).get("hdri")
    if not p:
        return False
    w = bpy.context.scene.world or bpy.data.worlds.new("World")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    old_bg = next((n for n in nt.nodes if n.type == "BACKGROUND"), None)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(p, check_existing=True)
    mapping, coord = nt.nodes.new("ShaderNodeMapping"), nt.nodes.new("ShaderNodeTexCoord")
    mapping.inputs["Rotation"].default_value[2] = rotation
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    light = nt.nodes.new("ShaderNodeBackground")
    light.inputs["Strength"].default_value = strength
    nt.links.new(env.outputs["Color"], light.inputs["Color"])
    if visible or old_bg is None:
        nt.links.new(light.outputs["Background"], out.inputs["Surface"])
    else:                                   # lit by the photo, camera still sees our own backdrop
        lp, mix = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
        nt.links.new(light.outputs["Background"], mix.inputs[1])
        nt.links.new(old_bg.outputs["Background"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return True


def texture_material(aid: str, scale: float = 1.0, tint=None):
    """A real photo-scanned surface (bread crust, rusty iron, asphalt...) as a Blender material."""
    import bpy
    key = f"tex:{aid}:{scale}:{tint}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    p = fetch("polyhaven", "textures", aid)
    if not p.get("diffuse"):
        return None
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    coord, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    nt.links.new(coord.outputs["Object"], mp.inputs["Vector"])

    def img(path, colour=True):
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(path, check_existing=True)
        if not colour:
            t.image.colorspace_settings.name = "Non-Color"
        t.projection = "BOX"
        t.projection_blend = 0.3
        nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
        return t
    d = img(p["diffuse"])
    if tint:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs["Factor"].default_value = 1.0
        nt.links.new(d.outputs["Color"], mix.inputs["A"])
        mix.inputs["B"].default_value = (*tint, 1)
        nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    else:
        nt.links.new(d.outputs["Color"], b.inputs["Base Color"])
    if p.get("rough"):
        nt.links.new(img(p["rough"], False).outputs["Color"], b.inputs["Roughness"])
    if p.get("normal"):
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nt.links.new(img(p["normal"], False).outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    return m


def import_model(source: str, aid: str, size: float = 1.0, name: str | None = None):
    """Import a real scanned model, centred on the ground and scaled so its largest side is `size`."""
    import bpy
    from mathutils import Vector
    p = fetch(source, "models", aid).get("model")
    if not p:
        return None
    before = set(bpy.data.objects)
    ext = Path(p).suffix.lower()
    try:
        if ext in (".glb", ".gltf"):
            bpy.ops.import_scene.gltf(filepath=p)
        elif ext == ".obj":
            bpy.ops.wm.obj_import(filepath=p)
        elif ext == ".stl":
            bpy.ops.wm.stl_import(filepath=p)
        elif ext == ".fbx":
            bpy.ops.import_scene.fbx(filepath=p)
        else:
            return None
    except (RuntimeError, AttributeError) as e:
        print(f"[assets3d] import failed for {aid}: {e}")
        return None
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        return None
    root = bpy.data.objects.new(name or f"real:{aid}", None)
    bpy.context.scene.collection.objects.link(root)
    for o in new:
        if o.parent is None:
            o.parent = root
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    big = max(hi - lo) or 1.0
    k = size / big
    for o in new:
        if o.parent is root:
            o.location = (o.location - Vector(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2, lo.z))) * k
            o.scale = o.scale * k
    return root


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "index":
        idx = build_index()
        if not idx["polyhaven"] and not idx["nasa"]:
            sys.exit("[assets3d] no source reachable; index left as it was")
        INDEX.parent.mkdir(parents=True, exist_ok=True)
        INDEX.write_text(json.dumps(idx, separators=(",", ":")))
        print(f"[assets3d] index saved: {INDEX.stat().st_size // 1024} KB")
    elif cmd == "probe":                     # show Poly Haven's file layout for one asset
        r = _get(f"{PH}/files/{sys.argv[2]}")
        def walk(d, pre="", depth=0):
            for k, v in (d.items() if isinstance(d, dict) else []):
                if isinstance(v, dict) and depth < 4 and "url" not in v:
                    walk(v, pre + k + "/", depth + 1)
                else:
                    print(pre + k, (v.get("url", "") if isinstance(v, dict) else "")[-60:])
        walk(r.json() if r else {})
    elif cmd == "prefetch":
        print(f"[assets3d] {prefetch(json.loads(Path(sys.argv[2]).read_text()))} real asset(s) ready")
    elif cmd == "find":
        for kind in ("models", "textures", "hdris"):
            print(kind, find(" ".join(sys.argv[2:]), kind))
    elif cmd == "fetch":
        print(fetch(sys.argv[2], sys.argv[3], sys.argv[4]))
    else:
        print(__doc__)

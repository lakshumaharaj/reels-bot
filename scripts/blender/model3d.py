"""3D objects from a safe JSON description (no code is ever run): the AI describes an object as parts, Blender
builds it. Used by the 3D object library (library3d.py) and by every 3D shot.

Spec: {"name": "drum", "parts": [
   {"shape": "cylinder", "size": [0.6, 0.6, 0.4], "at": [0, 0, 0.2], "rot": [0, 0, 0], "color": "#c0392b",
    "finish": "gloss", "bevel": 0.02, "smooth": true, "bumpy": 0, "glow": 0, "anim": "none"}, ...]}
- shape: cube | sphere | cylinder | cone | torus | capsule | plane
- size: the part's width, depth, height in metres; at: its centre; rot: degrees; the object stands on z=0, front = -Y
- finish: matte | gloss | metal | glass | glow | rubber | fur | water | lava | tex:<id> (a real photo-scanned
  surface from assets3d.TEXTURES, e.g. tex:bark_brown_02, tinted by color); glow: emission strength 0-30
- bumpy: 0-1 surface roughness (rock, bark, fur); bevel: rounded edges in metres
- anim: none | spin | bob | pulse | flicker | wobble | flap | sway | drip (parts move on their own in every shot)
build(spec) -> the parent object (scale it, move it, animate it as one).
"""
import math
import random

import bpy

SHAPES = {"cube", "sphere", "cylinder", "cone", "torus", "capsule", "plane"}
FINISH = {"matte": (0.8, 0.0, 0), "gloss": (0.15, 0.0, 0), "metal": (0.2, 1.0, 0), "glass": (0.02, 0.0, 1),
          "glow": (0.4, 0.0, 0), "rubber": (0.6, 0.0, 0), "fur": (0.95, 0.0, 0), "water": (0.03, 0.0, 1),
          "lava": (0.5, 0.0, 0)}
MAX_PARTS = 80


def _hex(c, default=(0.8, 0.8, 0.8)):
    try:
        c = str(c).lstrip("#")
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    except (ValueError, TypeError):
        return default


def _num(v, d, lo=-100.0, hi=100.0):
    try:
        return max(lo, min(hi, float(v)))
    except (TypeError, ValueError):
        return d


def _vec(v, d):
    if not isinstance(v, (list, tuple)) or len(v) != 3:
        return d
    return tuple(_num(x, dd) for x, dd in zip(v, d))


_MATS: dict = {}


def _material(color, finish, glow, bumpy):
    key = (color, finish, round(glow, 1), round(bumpy, 1))
    if key in _MATS:
        return _MATS[key]
    if finish.startswith("tex:"):          # a real photo surface (bread crust, bark, brushed steel...)
        try:
            import assets3d
            tint = None if max(color) > 0.97 and min(color) > 0.97 else color
            m = assets3d.texture_material(finish[4:], 1.0, tint)
        except Exception:  # noqa: BLE001 - offline: plain colour instead
            m = None
        if m:
            _MATS[key] = m
            return m
        finish = "matte"
    rough, metal, trans = FINISH.get(finish, FINISH["matte"])
    m = bpy.data.materials.new(f"m{len(_MATS)}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if trans:
        b.inputs["Transmission Weight"].default_value = trans
        b.inputs["IOR"].default_value = 1.33 if finish == "water" else 1.45
    if finish == "gloss":
        b.inputs["Coat Weight"].default_value = 0.5
    if finish in ("glow", "lava") or glow > 0:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = glow or (8 if finish == "lava" else 4)
    if finish == "lava":   # cracked glowing rock: dark crust over bright lava
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 6
        rp = nt.nodes.new("ShaderNodeValToRGB")
        rp.color_ramp.elements[0].position, rp.color_ramp.elements[0].color = 0.45, (*color, 1)
        rp.color_ramp.elements[1].position, rp.color_ramp.elements[1].color = 0.55, (0.08, 0.05, 0.04, 1)
        nt.links.new(nz.outputs["Fac"], rp.inputs["Fac"])
        nt.links.new(rp.outputs["Color"], b.inputs["Base Color"])
        inv = nt.nodes.new("ShaderNodeInvert")
        nt.links.new(rp.outputs["Color"], inv.inputs["Color"])
        nt.links.new(rp.outputs["Color"], b.inputs["Emission Color"])
    if bumpy > 0:
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 18 if finish == "fur" else 8
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = min(1.0, bumpy)
        nt.links.new(nz.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
    _MATS[key] = m
    return m


def _make(shape):
    if shape == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1)
    elif shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=0.5)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=0.5, depth=1)
    elif shape == "cone":
        bpy.ops.mesh.primitive_cone_add(vertices=48, radius1=0.5, radius2=0, depth=1)
    elif shape == "torus":
        bpy.ops.mesh.primitive_torus_add(major_radius=0.4, minor_radius=0.1, major_segments=48, minor_segments=16)
    elif shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=1)
    else:   # capsule: a cylinder with round ends (rounded by the bevel below)
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.5, depth=1)
    return bpy.context.active_object


def build(spec: dict, name: str | None = None):
    """Builds the object and returns its parent (an empty at the object's base)."""
    root = bpy.data.objects.new(name or spec.get("name", "model"), None)
    bpy.context.scene.collection.objects.link(root)
    rnd = random.Random(7)
    for i, p in enumerate((spec.get("parts") or [])[:MAX_PARTS]):
        if not isinstance(p, dict):
            continue
        shape = p.get("shape") if p.get("shape") in SHAPES else "cube"
        o = _make(shape)
        o.name = f"{root.name}_{i}"
        size = _vec(p.get("size"), (0.3, 0.3, 0.3))
        size = tuple(max(0.005, abs(s)) for s in size)
        o.scale = size if shape != "torus" else (size[0] / 1.0, size[1] / 1.0, size[2] / 0.2)
        o.location = _vec(p.get("at"), (0, 0, size[2] / 2))
        o.rotation_euler = tuple(math.radians(a) for a in _vec(p.get("rot"), (0, 0, 0)))
        bev = _num(p.get("bevel"), 0.0, 0.0, 0.3) or (0.25 if shape == "capsule" else 0.0)
        if bev and shape in ("cube", "cylinder", "capsule"):
            mod = o.modifiers.new("bevel", "BEVEL")
            mod.width, mod.segments, mod.limit_method = min(bev, min(size) / 2 * 0.98) if shape != "capsule" \
                else 0.49, 6, "NONE"
            mod.affect = "EDGES"
        if p.get("smooth", True):
            bpy.ops.object.shade_smooth()
        finish = p.get("finish") if p.get("finish") in FINISH or str(p.get("finish", "")).startswith("tex:") else "matte"
        o.data.materials.append(_material(_hex(p.get("color")), finish, _num(p.get("glow"), 0, 0, 30),
                                          _num(p.get("bumpy"), 0, 0, 1)))
        o.parent = root
        anim = p.get("anim", "none")
        if anim != "none":
            o["anim"] = anim
            o["phase"] = rnd.random() * 6.28
    return root


def animate(root, frames: int, fps: int = 24) -> None:
    """Brings the parts marked with "anim" to life for a shot of `frames` frames."""
    prefs = bpy.context.preferences.edit
    old, prefs.keyframe_new_interpolation_type = prefs.keyframe_new_interpolation_type, "BEZIER"
    for o in root.children:
        a, ph = o.get("anim"), float(o.get("phase", 0))
        if not a:
            continue
        loc, rot, sc = tuple(o.location), tuple(o.rotation_euler), tuple(o.scale)
        for f in range(0, frames + 1, 4):
            t = f / fps * 2 * math.pi
            if a == "spin":
                o.rotation_euler = (rot[0], rot[1], rot[2] + t * 0.8)
                o.keyframe_insert("rotation_euler", frame=f)
            elif a == "bob":
                o.location = (loc[0], loc[1], loc[2] + 0.04 * math.sin(t * 0.6 + ph))
                o.keyframe_insert("location", frame=f)
            elif a in ("pulse", "flicker"):
                k = 1 + (0.08 if a == "pulse" else 0.15) * math.sin(t * (1.2 if a == "pulse" else 3.1) + ph)
                o.scale = (sc[0] * k, sc[1] * k, sc[2] * k)
                o.keyframe_insert("scale", frame=f)
            elif a in ("wobble", "sway", "flap"):
                amp = {"wobble": 6, "sway": 10, "flap": 30}[a]
                spd = {"wobble": 1.0, "sway": 0.5, "flap": 2.4}[a]
                o.rotation_euler = (rot[0] + math.radians(amp * math.sin(t * spd + ph)), rot[1], rot[2])
                o.keyframe_insert("rotation_euler", frame=f)
            elif a == "drip":
                o.location = (loc[0], loc[1], loc[2] - 0.05 * ((f % 24) / 24))
                o.keyframe_insert("location", frame=f)
    prefs.keyframe_new_interpolation_type = old


def bounds(spec: dict) -> float:
    """The object's height in metres (top of its tallest part)."""
    h = 0.0
    for p in spec.get("parts") or []:
        if isinstance(p, dict):
            s = _vec(p.get("size"), (0.3, 0.3, 0.3))
            at = _vec(p.get("at"), (0, 0, s[2] / 2))
            h = max(h, at[2] + abs(s[2]) / 2)
    return h or 1.0


def extent(spec: dict) -> float:
    """The object's largest dimension in metres (width, depth or height), for fitting it into a frame."""
    lo, hi = [9e9] * 3, [-9e9] * 3
    for p in spec.get("parts") or []:
        if isinstance(p, dict):
            s = _vec(p.get("size"), (0.3, 0.3, 0.3))
            at = _vec(p.get("at"), (0, 0, s[2] / 2))
            for i in range(3):
                lo[i], hi[i] = min(lo[i], at[i] - abs(s[i]) / 2), max(hi[i], at[i] + abs(s[i]) / 2)
    return max((hi[i] - lo[i]) for i in range(3)) if hi[0] > lo[0] else 1.0

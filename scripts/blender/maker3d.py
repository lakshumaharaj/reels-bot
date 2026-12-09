"""The 3D maker: builds ANY line as a realistic animated 3D scene from a small plan.

A shot plan (one per script line, written by Gemini in the SAME call as the script, no extra tokens):
  {"template": "world", "params": {
      "place":   "tunnel",                                   # see PLACES
      "actors":  [{"name": "f1_car", "action": "climb_ceiling", "size": 5}],   # see ACTIONS
      "host":    {"where": "ride", "poses": ["cheer"]},     # Synaptic: ride | side | none
      "effects": [{"kind": "forces", "actor": 0, "forces": [
                     {"label": "GRAVITY", "dir": "down", "size": 1.0, "color": "red"},
                     {"label": "DOWNFORCE", "dir": "up", "size": 1.6, "color": "cyan"}]},
                  {"kind": "speed_lines"}],                  # see EFFECTS
      "camera":  "chase"}}                                   # see CAMERAS

Realism: places are lit by real 360-degree photos (Poly Haven HDRIs) and covered with real photo-scanned
surfaces (asphalt, concrete, wood...); objects come from real 3D scans when one exists (assets3d), else
from the 3D object library (model3d specs built to real-life proportions).
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

import assets3d as A
import families3d as F
import model3d as M
import synaptic3d as S


class MissingSubject(RuntimeError):
    """A shot's subject could not be built: the shot is never rendered with a placeholder (owner, 9 Dec 2026)."""

COLORS = {"red": (1.0, 0.12, 0.10), "cyan": (0.1, 0.85, 1.0), "yellow": (1.0, 0.85, 0.1),
          "green": (0.2, 1.0, 0.35), "white": (1, 1, 1), "orange": (1.0, 0.5, 0.05), "purple": (0.7, 0.3, 1.0)}


# ------------------------------------------------------------------ small builders
def _mat(name, color, rough=0.5, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def _surface(tex_id, fallback, scale=1.0, tint=None):
    """A real photo surface when it can be downloaded, else a plain colour."""
    try:
        m = A.texture_material(tex_id, scale, tint)
    except Exception as e:   # noqa: BLE001 - offline / missing asset: never stop a render
        print(f"[maker3d] texture {tex_id} unavailable: {e}")
        m = None
    return m or _mat(f"plain:{tex_id}", fallback, rough=0.7)


def _hdri(aid, strength=1.0, rotation=0.0, visible=False):
    try:
        return A.world_hdri(aid, strength, rotation, visible)
    except Exception as e:   # noqa: BLE001
        print(f"[maker3d] lighting {aid} unavailable: {e}")
        return False


def _dark_world(color=(0.01, 0.01, 0.015), strength=1.0):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*color, 1)
    bg.inputs["Strength"].default_value = strength


def _light(kind, energy, color, loc, rot=(0, 0, 0), size=1.0):
    bpy.ops.object.light_add(type=kind, location=loc)
    lt = bpy.context.active_object
    lt.data.energy, lt.data.color = energy, color
    lt.rotation_euler = tuple(math.radians(a) for a in rot)
    if kind == "AREA":
        lt.data.size = size
    return lt


# ------------------------------------------------------------------ PLACES
# Every place: a real-photo surface + real-photo lighting. Returns info the actions need (e.g. tunnel radius).
def place_tunnel(rnd, length=400.0, radius=4.2):
    _dark_world()
    _hdri("concrete_tunnel", 0.6)
    bpy.ops.mesh.primitive_cylinder_add(vertices=96, radius=radius, depth=length, end_fill_type="NOTHING",
                                        location=(0, length / 2 - 30, radius), rotation=(math.radians(90), 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(_surface("concrete_wall_008", (0.35, 0.35, 0.36), scale=0.25))
    bpy.ops.object.shade_smooth()
    # a flat road along the bottom (real asphalt) with lane marks
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, length / 2 - 30, 0.02))
    road = bpy.context.active_object
    road.scale = (radius * 1.3, length, 1)
    road.data.materials.append(_surface("asphalt_track", (0.08, 0.08, 0.09), scale=0.4))
    lane = _mat("lane", (1, 1, 1), rough=0.4, emit=0.6)
    for y in range(-30, int(length) - 30, 8):
        bpy.ops.mesh.primitive_plane_add(size=1, location=(0, y, 0.03))
        o = bpy.context.active_object
        o.scale = (0.12, 3.0, 1)
        o.data.materials.append(lane)
    # strip lights along the upper walls (what makes a tunnel read as a tunnel)
    lamp = _mat("tunnel_lamp", (1.0, 0.82, 0.55), emit=14)
    for ang in (-48, 48):
        a = math.radians(ang)
        for y in range(-30, int(length) - 30, 6):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(math.sin(a) * (radius - 0.08), y, radius + math.cos(a) * (radius - 0.08)))
            o = bpy.context.active_object
            o.scale = (0.12, 2.2, 0.12)
            o.rotation_euler = (0, a, 0)
            o.data.materials.append(lamp)
    # the far end is the tunnel exit: bright daylight, not a black hole
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=radius, fill_type="NGON",
                                      location=(0, length - 30.5, radius), rotation=(math.radians(90), 0, 0))
    bpy.context.active_object.data.materials.append(_mat("exit", (1.0, 0.96, 0.88), emit=12))
    for y in range(-20, int(length) - 30, 24):
        _light("POINT", 700, (1.0, 0.8, 0.55), (0, y, radius))
    return {"radius": radius, "floor": 0.0, "length": length}


def place_road(rnd, length=500.0):
    _hdri("rural_asphalt_road", 1.0, visible=True)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, length / 2 - 40, 0))
    road = bpy.context.active_object
    road.scale = (12, length, 1)
    road.data.materials.append(_surface("asphalt_track", (0.08, 0.08, 0.09), scale=0.4))
    _light("SUN", 3.5, (1.0, 0.95, 0.88), (0, 0, 0), rot=(50, 0, 30))
    return {"floor": 0.0, "length": length}


def place_kitchen(rnd):
    _hdri("kiara_interior", 1.0, visible=True)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 1.5, 0))
    top = bpy.context.active_object
    top.scale = (12, 6, 1)
    top.data.materials.append(_surface("kitchen_wood", (0.45, 0.3, 0.18), scale=1.5))
    _light("AREA", 600, (1.0, 0.95, 0.9), (0, -1, 6), size=6)
    return {"floor": 0.0}


def place_studio(rnd):
    """A clean photo studio: a seamless curved backdrop (no texture seams), soft key + coloured rim lights."""
    _dark_world((0.02, 0.025, 0.04))
    _hdri("kiara_interior", 0.35)
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
    floor = bpy.context.active_object
    floor.scale = (80, 80, 1)
    floor.data.materials.append(_mat("studio_floor", (0.22, 0.23, 0.28), rough=0.35))
    for loc, rot in (((0, 45, 30), (90, 0, 0)), ((45, 0, 30), (90, 0, 90)), ((-45, 0, 30), (90, 0, 90)),
                     ((0, -45, 30), (90, 0, 0))):          # far walls all round: any camera angle sees a backdrop
        bpy.ops.mesh.primitive_plane_add(size=90, location=loc, rotation=tuple(math.radians(a) for a in rot))
        bpy.context.active_object.data.materials.append(_mat("studio_wall", (0.16, 0.18, 0.26), rough=0.8))
    _light("AREA", 900, (1.0, 0.75, 0.5), (5, -3, 6), rot=(50, 0, 40), size=5)
    _light("AREA", 700, (0.4, 0.6, 1.0), (-5, 4, 5), rot=(-50, 0, -140), size=4)
    return {"floor": 0.0}


def place_photo(name):
    """A real place: its 360-degree photo is the background and the light; a matching real ground surface."""
    hdri, tex, tile, strength = A.PHOTO_PLACES[name]

    def build(rnd):
        if not _hdri(hdri, strength, visible=True):
            _dark_world((0.35, 0.45, 0.6), 0.8)
        if tex:
            bpy.ops.mesh.primitive_plane_add(size=1, location=(0, 0, 0))
            g = bpy.context.active_object
            g.scale = (300, 300, 1)
            g.data.materials.append(_surface(tex, (0.4, 0.4, 0.38), scale=tile))
        _light("SUN", 2.5, (1.0, 0.95, 0.88), (0, 0, 0), rot=(50, 0, 35))
        return {"floor": 0.0 if tex else -50.0}
    return build


def place_space(rnd):
    """Deep space that never reads as a black screen: dense stars over glowing blue-purple nebula clouds."""
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    vor, star_ramp = nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vor.inputs["Scale"].default_value = 420
    star_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    star_ramp.color_ramp.elements[1].position, star_ramp.color_ramp.elements[1].color = 0.06, (0, 0, 0, 1)
    nt.links.new(coord.outputs["Generated"], vor.inputs["Vector"])
    nt.links.new(vor.outputs["Distance"], star_ramp.inputs["Fac"])
    neb, neb_ramp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    neb.inputs["Scale"].default_value, neb.inputs["Detail"].default_value = 2.2, 10
    nt.links.new(coord.outputs["Generated"], neb.inputs["Vector"])
    nt.links.new(neb.outputs["Fac"], neb_ramp.inputs["Fac"])
    cr = neb_ramp.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0.35, (0.01, 0.01, 0.03, 1)
    cr.elements[1].position, cr.elements[1].color = 0.75, (0.25, 0.08, 0.45, 1)
    mid = cr.elements.new(0.55)
    mid.color = (0.03, 0.12, 0.35, 1)
    add = nt.nodes.new("ShaderNodeMix")
    add.data_type, add.blend_type = "RGBA", "ADD"
    add.inputs[0].default_value = 1
    nt.links.new(neb_ramp.outputs["Color"], add.inputs[6])
    nt.links.new(star_ramp.outputs["Color"], add.inputs[7])
    nt.links.new(add.outputs[2], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = 0.65
    _light("SUN", 4, (1.0, 0.95, 0.9), (0, 0, 0), rot=(40, 0, -60))
    return {"floor": -200.0, "space": True}


def place_underwater(rnd):
    _dark_world((0.0, 0.12, 0.2), 1.0)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
    bpy.context.active_object.data.materials.append(_surface("sand_02", (0.6, 0.55, 0.4), scale=0.5, tint=(0.6, 0.85, 0.9)))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 15))          # blue water haze
    vol = bpy.context.active_object
    vol.scale = (200, 200, 30)
    mat = bpy.data.materials.new("water_haze")
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Color"].default_value = (0.1, 0.45, 0.6, 1)
    v.inputs["Density"].default_value = 0.03
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    vol.data.materials.append(mat)
    _light("SUN", 5, (0.7, 0.95, 1.0), (0, 0, 0), rot=(20, 0, 10))
    return {"floor": 0.0}


PLACES = {"tunnel": place_tunnel, "road": place_road, "track": place_road, "kitchen": place_kitchen,
          "studio": place_studio, "space": place_space, "underwater": place_underwater,
          **{k: place_photo(k) for k in A.PHOTO_PLACES}}


# ------------------------------------------------------------------ ACTORS (objects)
def make_actor(a: dict, models: dict):
    """The actor exactly as planned: a catalogue builder (families3d), an approved library model, or a real scan.
    Never a placeholder: if none of them can build it, MissingSubject stops the video."""
    name, kind = a.get("name", "thing"), a.get("kind")
    if kind in F.BUILDERS:
        o = F.build(kind, a.get("params") or {}, name)
        k = max(0.3, min(3.0, float(a.get("scale", 1.0) or 1.0)))
        o.scale = (k, k, k)
        return o
    size = max(0.3, min(8.0, float(a.get("size", 2.0) or 2.0)))
    if name in models:
        spec = models[name]
        if isinstance(spec, dict) and spec.get("real"):
            o = A.import_model(spec["real"]["source"], spec["real"]["id"], size, name)
            if o:
                return o
        else:
            sp = spec if "parts" in spec else spec.get("spec", spec)
            o = M.build(sp, name)
            k = size / max(1e-6, M.extent(sp))
            o.scale = (k, k, k)
            return o
    raise MissingSubject(f"no 3D model for '{name}'")


def bounds(objs) -> tuple[Vector, Vector]:
    """World bounding box of objects and all their children."""
    bpy.context.view_layer.update()
    pts = []
    stack = list(objs)
    while stack:
        o = stack.pop()
        stack.extend(o.children)
        if o.type in ("MESH", "FONT", "CURVE"):
            pts.extend(o.matrix_world @ Vector(c) for c in o.bound_box)
    if not pts:
        return Vector((-1, -1, 0)), Vector((1, 1, 2))
    lo = Vector([min(q[i] for q in pts) for i in range(3)])
    hi = Vector([max(q[i] for q in pts) for i in range(3)])
    return lo, hi


# ------------------------------------------------------------------ ACTIONS
def _key(o, path, frame, value):
    setattr(o, path, value)
    o.keyframe_insert(path, frame=frame)


def act_drive(o, n, info, speed=18.0, start=-4.0):
    """Drives forward (+Y) at speed (units per second), wheels spin via the model's own anim."""
    _key(o, "location", 0, Vector((0, start, info.get("floor", 0))))
    _key(o, "location", n, Vector((0, start + speed * n / 24, info.get("floor", 0))))
    return o


def act_climb_ceiling(o, n, info, speed=26.0, start=-2.0):
    """Drives along the tunnel floor, up the curved wall and onto the ceiling, upside down."""
    r = info.get("radius", 4.2)
    pivot = bpy.data.objects.new("climb_pivot", None)
    bpy.context.scene.collection.objects.link(pivot)
    o.parent = pivot
    o.location = (0, 0, -r + 0.02)
    _key(pivot, "location", 0, Vector((0, start, r)))
    _key(pivot, "location", n, Vector((0, start + speed * n / 24, r)))
    # roll round the tunnel: floor for the first 20%, wall around the middle, ceiling for the last 30%
    pivot.rotation_euler = (0, 0, 0)
    pivot.keyframe_insert("rotation_euler", frame=0)
    pivot.keyframe_insert("rotation_euler", frame=int(n * 0.2))
    pivot.rotation_euler = (0, math.radians(180), 0)
    pivot.keyframe_insert("rotation_euler", frame=int(n * 0.7))
    pivot.keyframe_insert("rotation_euler", frame=n)
    for fc in _fcurves(pivot):
        if fc.data_path == "rotation_euler":
            for k in fc.keyframe_points:
                k.interpolation = "BEZIER"
    return pivot


def act_ceiling_fall(o, n, info, speed=10.0, start=2.0):
    """Driving upside down on the ceiling, too slow: it peels off and drops onto its roof."""
    r = info.get("radius", 4.2)
    pivot = bpy.data.objects.new("fall_pivot", None)
    bpy.context.scene.collection.objects.link(pivot)
    o.parent = pivot
    pivot.rotation_euler = (0, math.radians(180), 0)
    _key(pivot, "location", 0, Vector((0, start, r)))
    _key(pivot, "location", n, Vector((0, start + speed * n / 24, r)))
    drop = int(n * 0.35)
    _key(o, "location", 0, Vector((0, 0, -r + 0.02)))
    _key(o, "location", drop, Vector((0, 0, -r + 0.02)))
    _key(o, "location", min(n, drop + 16), Vector((0, 0, r - 1.1)))      # lands on its roof
    o.rotation_euler = (0, 0, 0)
    o.keyframe_insert("rotation_euler", frame=drop)
    o.rotation_euler = (math.radians(12), math.radians(8), math.radians(20))
    o.keyframe_insert("rotation_euler", frame=min(n, drop + 16))
    return pivot


def act_appear(o, n, info, **_):
    s = tuple(o.scale)
    _key(o, "scale", 0, tuple(x * 0.01 for x in s))
    _key(o, "scale", min(n, 12), s)
    return o


def act_spin(o, n, info, **_):
    _key(o, "rotation_euler", 0, (0, 0, 0))
    _key(o, "rotation_euler", n, (0, 0, math.radians(300)))
    return o


def act_fall(o, n, info, **_):
    z = o.location.z
    _key(o, "location", 0, Vector((o.location.x, o.location.y, z + 8)))
    _key(o, "location", min(n, 18), Vector((o.location.x, o.location.y, z)))
    return o


def act_fly(o, n, info, **_):
    """Flies past high up, banking a little."""
    _key(o, "location", 0, Vector((-3, -2, 6)))
    _key(o, "location", n, Vector((3, 40, 9)))
    _key(o, "rotation_euler", 0, (0, math.radians(-10), 0))
    _key(o, "rotation_euler", n, (0, math.radians(10), 0))
    return o


def act_walk(o, n, info, speed=1.4, **_):
    """Walks/moves slowly forward with a little bob (animals, people, robots)."""
    for f in range(0, n + 1, 6):
        o.location = (0, speed * f / 24, info.get("floor", 0) + 0.04 * abs(math.sin(f * 0.52)))
        o.keyframe_insert("location", frame=f)
    return o


def act_crash(o, n, info, **_):
    """Drives in fast and slams to a stop, tipping forward."""
    hit = int(n * 0.45)
    _key(o, "location", 0, Vector((0, -20, info.get("floor", 0))))
    _key(o, "location", hit, Vector((0, 0, info.get("floor", 0))))
    _key(o, "rotation_euler", hit, (0, 0, 0))
    _key(o, "rotation_euler", min(n, hit + 6), (math.radians(-14), 0, math.radians(8)))
    _key(o, "rotation_euler", min(n, hit + 14), (0, 0, math.radians(12)))
    return o


def act_explode(o, n, info, **_):
    """Swells, then bursts: it vanishes in a flash and its pieces fly apart."""
    s = tuple(o.scale)
    boom = int(n * 0.4)
    _key(o, "scale", 0, s)
    _key(o, "scale", boom, tuple(x * 1.25 for x in s))
    _key(o, "scale", boom + 2, tuple(x * 0.001 for x in s))
    rnd = random.Random(5)
    hot = _mat("blast", (1.0, 0.55, 0.15), emit=25)
    for i in range(26):
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rnd.uniform(0.08, 0.3), location=o.location + Vector((0, 0, 1)))
        b = bpy.context.active_object
        b.data.materials.append(hot)
        d = Vector((rnd.uniform(-1, 1), rnd.uniform(-1, 1), rnd.uniform(0, 1.2))).normalized() * rnd.uniform(4, 9)
        _key(b, "scale", boom, (0.001, 0.001, 0.001))
        _key(b, "scale", boom + 2, (1, 1, 1))
        _key(b, "location", boom + 2, b.location.copy())
        _key(b, "location", min(n, boom + 30), b.location + d)
        _key(b, "scale", min(n, boom + 30), (0.2, 0.2, 0.2))
    return o


def act_grow(o, n, info, **_):
    s = tuple(o.scale)
    _key(o, "scale", 0, tuple(x * 0.3 for x in s))
    _key(o, "scale", n, s)
    return o


def act_shrink(o, n, info, **_):
    s = tuple(o.scale)
    _key(o, "scale", 0, s)
    _key(o, "scale", n, tuple(x * 0.25 for x in s))
    return o


def act_float(o, n, info, **_):
    for f in range(0, n + 1, 8):
        o.location = (o.location.x, o.location.y, info.get("floor", 0) + 0.8 + 0.25 * math.sin(f * 0.18))
        o.keyframe_insert("location", frame=f)
    return o


def act_sink(o, n, info, **_):
    z = info.get("floor", 0)
    _key(o, "location", 0, Vector((0, 0, z + 3)))
    _key(o, "location", n, Vector((0, 0, z - 2)))
    return o


def act_orbit(o, n, info, radius=6.0, **_):
    """Circles round the centre (moons, satellites, electrons)."""
    for f in range(0, n + 1, 4):
        a = 2 * math.pi * f / max(48, n)
        o.location = (math.cos(a) * radius, 4 + math.sin(a) * radius, info.get("floor", 0) + 2)
        o.keyframe_insert("location", frame=f)
    return o


def act_appear_late(o, n, info, **_):
    """Pops in half way through the line (the 'after' of a before/after: cash -> pennies)."""
    s = tuple(o.scale)
    _key(o, "scale", 0, tuple(x * 0.001 for x in s))
    _key(o, "scale", int(n * 0.45), tuple(x * 0.001 for x in s))
    _key(o, "scale", min(n, int(n * 0.45) + 14), s)
    return o


def act_vanish(o, n, info, **_):
    """Shrinks away half way through the line."""
    s = tuple(o.scale)
    _key(o, "scale", 0, s)
    _key(o, "scale", int(n * 0.4), s)
    _key(o, "scale", min(n, int(n * 0.4) + 12), tuple(x * 0.001 for x in s))
    return o


def act_drop_in(o, n, info, **_):
    """Falls from the sky and lands with a bounce."""
    z = o.location.z
    _key(o, "location", 0, Vector((o.location.x, o.location.y, z + 14)))
    _key(o, "location", min(n, 16), Vector((o.location.x, o.location.y, z)))
    _key(o, "location", min(n, 20), Vector((o.location.x, o.location.y, z + 0.4)))
    _key(o, "location", min(n, 24), Vector((o.location.x, o.location.y, z)))
    return o


ACTIONS = {"appear_late": act_appear_late, "vanish": act_vanish, "drop_in": act_drop_in, "fly": act_fly, "walk": act_walk, "crash": act_crash, "explode": act_explode, "grow": act_grow,
           "shrink": act_shrink, "float": act_float, "sink": act_sink, "orbit": act_orbit,
           "drive": act_drive, "race": lambda o, n, i, **k: act_drive(o, n, i, speed=40),
           "climb_ceiling": act_climb_ceiling, "ceiling_fall": act_ceiling_fall, "appear": act_appear, "spin": act_spin, "fall": act_fall,
           "still": lambda o, n, i, **k: o}


def _fcurves(o):
    """Blender 5 layered actions: f-curves live in channelbags."""
    ad = o.animation_data
    if not ad or not ad.action:
        return []
    out = []
    for layer in getattr(ad.action, "layers", []):
        for strip in layer.strips:
            for bag in getattr(strip, "channelbags", []):
                out.extend(bag.fcurves)
    return out or list(getattr(ad.action, "fcurves", []))


# ------------------------------------------------------------------ EFFECTS
def _text(label, color, size=0.45):
    bpy.ops.object.text_add()
    t = bpy.context.active_object
    t.data.body = label
    t.data.size = size
    t.data.align_x, t.data.align_y = "CENTER", "CENTER"
    t.data.extrude = 0.02
    t.data.materials.append(_mat(f"lbl:{label}", color, emit=2.5))
    return t


def force_arrow(parent, label, direction, size, color, n, cam, delay=0, offset=(0, 0, 0), world=False, push=False):
    """A glowing 3D arrow on an object, pointing the way the force pushes, with its name; it grows in.
    world=True: the direction is the world's (gravity always points at the ground, even for a car on the
    ceiling); else it turns with the object (downforce presses the car into whatever it drives on)."""
    col = COLORS.get(color, COLORS["yellow"]) if isinstance(color, str) else color
    dirs = {"down": (0, 0, -1), "up": (0, 0, 1), "back": (0, -1, 0), "forward": (0, 1, 0),
            "left": (-1, 0, 0), "right": (1, 0, 0)}
    d = Vector(dirs.get(direction, (0, 0, -1)))
    centre = bpy.data.objects.new(f"centre:{label}", None)
    bpy.context.scene.collection.objects.link(centre)
    centre.parent, centre.location = parent, offset
    if world:                      # follows the object's position but keeps the world's directions
        anchor = bpy.data.objects.new(f"anchor:{label}", None)
        bpy.context.scene.collection.objects.link(anchor)
        anchor.constraints.new("COPY_LOCATION").target = centre
    else:
        anchor = centre
    root = bpy.data.objects.new(f"force:{label}", None)
    bpy.context.scene.collection.objects.link(root)
    root.parent = anchor
    m = _mat(f"arrow:{label}", col, rough=0.3, emit=3)
    length = 0.85 * min(size, 1.5)          # stronger force = longer AND thicker arrow (kept inside the frame)
    thick = 0.06 + 0.04 * min(size, 2.0)
    # pull: starts at the object and points away (gravity pulling it down);
    # push: comes from outside and ends on the object (air pressing a car into the road)
    root.location = -d * (length + 1.3) if push else d * 0.3
    bpy.ops.mesh.primitive_cylinder_add(radius=thick, depth=length, location=(0, 0, length / 2))
    shaft = bpy.context.active_object
    bpy.ops.mesh.primitive_cone_add(radius1=thick * 2.8, depth=0.5, location=(0, 0, length + 0.25))
    head = bpy.context.active_object
    for p in (shaft, head):
        p.data.materials.append(m)
        p.parent = root
    root.rotation_euler = Vector((0, 0, 1)).rotation_difference(d).to_euler()
    lbl = _text(label, col, size=0.38)
    lbl.parent = anchor
    lbl.location = -d * (length + 1.6) if push else d * (length + 0.9)
    c = lbl.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = cam, "TRACK_Z", "UP_Y"
    for o in (root, lbl):
        s = tuple(o.scale)
        _key(o, "scale", delay, tuple(x * 0.001 for x in s))
        _key(o, "scale", delay + 10, s)
    return root


def speed_lines(n, center_y_speed=26.0, radius=3.6, count=70, seed=3):
    rnd = random.Random(seed)
    m = _mat("speed", (0.9, 0.95, 1.0), emit=8)
    for i in range(count):
        a = rnd.uniform(0, 2 * math.pi)
        r = rnd.uniform(radius * 0.55, radius * 0.95)
        y0 = rnd.uniform(0, 60)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=rnd.uniform(2, 5),
                                            location=(math.cos(a) * r, y0, radius + math.sin(a) * r),
                                            rotation=(math.radians(90), 0, 0))
        o = bpy.context.active_object
        o.data.materials.append(m)
        _key(o, "location", 0, o.location.copy())
        _key(o, "location", n, o.location + Vector((0, center_y_speed * n / 24 * 0.4, 0)))


# ------------------------------------------------------------------ CAMERAS
# ------------------------------------------------------------------ INVISIBLE THINGS MADE VISIBLE
WAVE_COLORS = {"radio": (0.3, 0.85, 1.0), "sound": (1.0, 0.8, 0.2), "light": (1.0, 0.95, 0.7), "heat": (1.0, 0.35, 0.1),
               "wifi": (0.4, 1.0, 0.5), "signal": (0.6, 0.5, 1.0), "magnetic": (1.0, 0.3, 0.8)}


def _centre_of(obj):
    lo, hi = bounds([obj])
    return (lo + hi) / 2, max(0.3, (hi - lo).length / 2)


def fx_waves(src, n, kind="radio", count=4, reach=2.2):
    """Glowing wave rings spreading out from an object (radio, sound, wifi, heat...), one after another."""
    c, rad = _centre_of(src)
    col = WAVE_COLORS.get(kind, WAVE_COLORS["radio"])
    m = _mat(f"wave_{kind}", col, rough=0.3, emit=5)
    period = max(8, n // max(1, count))
    for i in range(count + 2):
        bpy.ops.mesh.primitive_torus_add(major_radius=1, minor_radius=0.012, location=c,
                                         rotation=(math.radians(90), 0, 0), major_segments=64, minor_segments=8)
        ring = bpy.context.active_object
        ring.data.materials.append(m)
        f0 = i * period - period
        r0, r1 = rad * 0.35, rad * 0.6 + reach
        for f, sc in ((max(0, f0), r0 if f0 >= 0 else r0 + (r1 - r0) * (-f0 / (period * 3))),
                      (f0 + period * 3, r1)):
            ring.scale = (sc, sc, sc)
            ring.keyframe_insert("scale", frame=f)
        ring.scale = (0.001,) * 3
        ring.keyframe_insert("scale", frame=f0 + period * 3 + 1)


def fx_beam(a, b, n, kind="radio", blocked_by=None, style="wave"):
    """A travelling wave from one object to another (a signal through a wall, light hitting it...). With blocked_by,
    it stops at that object with a flash (the wall absorbs it)."""
    ca, ra = _centre_of(a)
    cb, rb = _centre_of(b)
    end = cb
    if blocked_by is not None:
        cw, _ = _centre_of(blocked_by)
        end = cw
    col = WAVE_COLORS.get(kind, WAVE_COLORS["radio"])
    cu = bpy.data.curves.new(f"beam_{kind}", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.035, 3
    sp = cu.splines.new("POLY")
    d = end - ca
    length = d.length
    side = d.cross(Vector((0, 0, 1)))
    side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
    steps = 160
    sp.points.add(steps - 1)
    waves = max(3, int(length / 0.6)) if style == "wave" else 0
    for i in range(steps):
        t = i / (steps - 1)
        off = side * 0.18 * math.sin(t * waves * 2 * math.pi) if waves else Vector()
        q = ca + d * t + off + Vector((0, 0, 0.12 * math.sin(t * waves * 2 * math.pi))) * 0
        sp.points[i].co = (q.x, q.y, q.z, 1)
    ob = bpy.data.objects.new(f"beam_{kind}", cu)
    bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(_mat(f"beam_{kind}", col, rough=0.3, emit=10))
    start = int(n * 0.15)
    cu.bevel_factor_end = 0.0
    cu.keyframe_insert("bevel_factor_end", frame=start)
    cu.bevel_factor_end = 1.0
    cu.keyframe_insert("bevel_factor_end", frame=min(n, start + int(n * 0.45)))
    if blocked_by is not None:      # a flash where it is stopped
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.35, location=end)
        fl = bpy.context.active_object
        fl.data.materials.append(_mat("absorb_flash", (1.0, 0.5, 0.2), emit=20))
        hit = min(n, start + int(n * 0.45))
        _key(fl, "scale", 0, (0.001,) * 3)
        _key(fl, "scale", hit, (0.001,) * 3)
        _key(fl, "scale", min(n, hit + 5), (1.2,) * 3)
        _key(fl, "scale", min(n, hit + 14), (0.001,) * 3)
    return ob


def fx_glow(obj, n, kind="heat"):
    """The object glows and pulses (hot, charged, radioactive, magic)."""
    c, rad = _centre_of(obj)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=rad * 1.15, location=c)
    g = bpy.context.active_object
    m = bpy.data.materials.new(f"glow_{kind}")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    em, tr, mix = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent"), nt.nodes.new("ShaderNodeMixShader")
    em.inputs["Color"].default_value = (*WAVE_COLORS.get(kind, (1.0, 0.4, 0.1)), 1)
    em.inputs["Strength"].default_value = 3
    mix.inputs["Fac"].default_value = 0.25
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    g.data.materials.append(m)
    for f in range(0, n + 1, 12):
        s = 1.0 + 0.08 * math.sin(f * 0.5)
        _key(g, "scale", f, (s, s, s))


# ------------------------------------------------------------------ CINEMATIC CAMERAS
# Every shot MOVES (owner, 9 Dec 2026: "the static camera looks very worst"). Distances are fitted to the real size
# of what is in the shot, so the subject always fills the frame and the camera is never inside an object.
# move: (start, end) as (azimuth deg, elevation deg, distance x fit, lens mm)
MOVES = {
    "push_in":    ((-28, 12, 1.25, 30), (-14, 8, 0.8, 34)),
    "pull_out":   ((-12, 8, 0.75, 34), (-30, 22, 1.3, 28)),
    "orbit":      ((-40, 12, 1.05, 30), (25, 15, 1.05, 30)),
    "drone_rise": ((-20, 5, 0.75, 28), (-8, 40, 1.15, 24)),
    "flyover":    ((-70, 40, 1.15, 24), (60, 34, 1.05, 24)),
    "low_hero":   ((-35, -2, 0.95, 22), (-15, 6, 0.75, 22)),
    "side_dolly": ((-95, 10, 1.05, 32), (-55, 12, 1.0, 32)),
    "close_up":   ((-18, 6, 0.62, 45), (-8, 4, 0.52, 50)),
    "top_down":   ((0, 85, 1.5, 26), (40, 82, 1.2, 26)),
    "reveal":     ((15, 2, 0.55, 35), (-25, 20, 1.4, 26)),
}
MOVE_ORDER = ["push_in", "orbit", "drone_rise", "low_hero", "pull_out", "side_dolly", "flyover", "close_up", "reveal"]


def _fit(dims, lens: float) -> float:
    """Distance at which the subject (width/depth, height) fills the portrait frame: ~70% of its height or ~88% of
    its width, whichever needs more room."""
    w, h, depth = max(dims[0], dims[1]), dims[2], min(dims[0], dims[1])
    tan_v = 12.0 / lens                      # sensor 24 mm high
    tan_h = tan_v * 9 / 16
    return 0.9 * max(h / (2 * 0.66 * tan_v), w / (2 * 0.80 * tan_h)) + depth / 2   # room round the edges


def camera_move(move: str, n: int, centre: Vector, dims, follow=None, floor: float = 0.0, tunnel=None):
    """A moving camera around `centre` (fitted to `radius`); with `follow`, the whole move travels with that object."""
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    bpy.context.scene.camera = cam
    cam.data.sensor_fit, cam.data.sensor_height = "VERTICAL", 24.0
    cam.data.clip_start, cam.data.clip_end = 0.05, 5000
    rig = bpy.data.objects.new("cam_rig", None)
    bpy.context.scene.collection.objects.link(rig)
    aim = bpy.data.objects.new("aim", None)
    bpy.context.scene.collection.objects.link(aim)
    rig.location = aim.location = centre
    if follow is not None:          # travels with a moving subject (a racing car): copy its position
        for o in (rig, aim):
            c = o.constraints.new("COPY_LOCATION")
            c.target, c.use_offset = follow, True
        rig.location = aim.location = centre - follow.matrix_world.translation
    cam.parent = rig
    t = cam.constraints.new("TRACK_TO")
    t.target, t.track_axis, t.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    a0, a1 = MOVES.get(move, MOVES["push_in"])
    prev = bpy.context.preferences.edit.keyframe_new_interpolation_type
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
    for f, (az, el, dk, lens) in ((0, a0), (n, a1)):
        d = _fit(dims, lens) * dk
        if tunnel:
            d = min(d, 14.0)
        az_r, el_r = math.radians(az), math.radians(el)
        off = Vector((math.sin(az_r) * math.cos(el_r), -math.cos(az_r) * math.cos(el_r), math.sin(el_r))) * d
        if centre.z + off.z < floor + 0.25:           # never under the ground
            off.z = floor + 0.25 - centre.z
        if tunnel:                                    # stay inside the tube
            r = tunnel - 0.8
            x, z = off.x, centre.z + off.z - tunnel
            k = (x * x + z * z) ** 0.5
            if k > r:
                off.x, off.z = x * r / k, tunnel + z * r / k - centre.z
        cam.location = off
        cam.keyframe_insert("location", frame=f)
        cam.data.lens = lens
        cam.data.keyframe_insert("lens", frame=f)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = prev
    return cam


# ------------------------------------------------------------------ the shot
def build_world(n: int, p: dict) -> None:
    rnd = random.Random(7)
    info = PLACES.get(p.get("place"), place_studio)(rnd)
    floor = info.get("floor", 0.0)
    models = p.get("_models") or {}
    actors = (p.get("actors") or [])[:4]
    holders, built = [], []
    for k, a in enumerate(actors):
        o = make_actor(a, models)                       # raises MissingSubject: never a placeholder
        o.rotation_euler = (0, 0, math.radians(float(a.get("turn", 180 if a.get("kind") in (None, "f1_car") else 0))))
        holder = bpy.data.objects.new(f"actor{k}", None)
        bpy.context.scene.collection.objects.link(holder)
        o.parent = holder
        o.location = (0, 0, 0)
        M.animate(o, n)
        holders.append(holder)
        built.append(o)
    # lay the actors out side by side (by their real widths), unless the plan places them
    widths = []
    for o in built:
        lo, hi = bounds([o])
        widths.append(max(0.4, hi.x - lo.x))
    # portrait frame: things stand in a diagonal (front-left to back-right), not in a wide row
    x, y = 0.0, 0.0
    for k, (holder, w, a) in enumerate(zip(holders, widths, actors)):
        if k:
            x += (widths[k - 1] + w) * 0.32 + 0.3
            y += (widths[k - 1] + w) * 0.45 + 0.3
        holder.location = (float(a["x"]) if "x" in a else x, float(a["y"]) if "y" in a else y,
                           floor + float(a.get("z", 0) or 0))
    if len(holders) > 1:          # centre the group on x
        mid = sum(h.location.x for h in holders) / len(holders)
        for h, a in zip(holders, actors):
            if "x" not in a:
                h.location.x -= mid
    movers = []
    for holder, a in zip(holders, actors):
        movers.append(ACTIONS.get(a.get("action", "still"), ACTIONS["still"])(holder, n, info))
    host = p.get("host") or {}
    rig = None
    if host.get("where", "side") != "none":
        rig = S.build(helmet=host.get("helmet", p.get("place") in ("space", "underwater")), location=(0, 0, 0))
        S.act(rig, [x for x in (host.get("poses") or ["present"]) if x in S.POSES], n, wobble=4)
        if host.get("where") == "ride" and holders:
            rig["root"].parent = holders[0]
            rig["root"].location = (0, -0.25, 0.35)
            rig["root"].scale = (0.42, 0.42, 0.42)
        else:
            lo, hi = bounds(built) if built else (Vector((-0.5, 0, 0)), Vector((0.5, 0, 1)))
            rig["root"].location = (lo.x - 0.9, (lo.y + hi.y) / 2 - 0.6, floor)
    # what the camera must show: the actors (at frame 0) plus the host beside them
    bpy.context.scene.frame_set(int(n * 0.5))
    lo, hi = bounds(built + ([rig["root"]] if rig and host.get("where") != "ride" else [])) if (built or rig) else \
        (Vector((-1, -1, floor)), Vector((1, 1, floor + 2)))
    centre = (lo + hi) / 2
    dims = [max(0.5, v) for v in (hi - lo)]
    move = p.get("camera") if p.get("camera") in MOVES else None
    moving = any(a.get("action") in ("drive", "race", "climb_ceiling", "ceiling_fall", "fly", "walk", "crash")
                 for a in actors)
    if move is None:
        move = "side_dolly" if moving else MOVE_ORDER[int(p.get("_index", 0)) % len(MOVE_ORDER)]
    follow = holders[0] if moving and holders else None
    if follow is not None:     # for a travelling subject, frame the subject itself (not its whole path)
        bpy.context.scene.frame_set(0)
        lo, hi = bounds([built[0]])
        centre, dims = (lo + hi) / 2, [max(0.8, v) for v in (hi - lo)]
    # three-point light on the subject, scaled to its size: every shot is bright and readable
    big = max(dims)
    for off, energy, col in (((-1.2, -1.6, 1.4), 900, (1.0, 0.95, 0.88)), ((1.5, -1.2, 0.8), 350, (0.75, 0.85, 1.0)),
                             ((0.6, 1.6, 1.6), 700, (1.0, 0.8, 0.6))):
        lt = _light("AREA", energy * max(1.0, big / 2.5) ** 2, col, tuple(centre + Vector(off) * max(2.0, big)),
                    size=max(2.0, big))
        tr = lt.constraints.new("TRACK_TO")
        tr.target, tr.track_axis, tr.up_axis = None, "TRACK_NEGATIVE_Z", "UP_Y"
        aim_l = bpy.data.objects.new("light_aim", None)
        bpy.context.scene.collection.objects.link(aim_l)
        aim_l.location = centre
        tr.target = aim_l
    bpy.context.scene.frame_set(0)
    cam = camera_move(move, n, centre, dims, follow=follow, floor=floor, tunnel=info.get("radius"))
    for e in p.get("effects") or []:
        if e.get("kind") == "forces" and holders:
            ai = min(int(e.get("actor", 0)), len(holders) - 1)
            holder = holders[ai]
            upside = actors[ai].get("action") in ("climb_ceiling", "ceiling_fall")
            for i, f in enumerate(e.get("forces") or []):
                force_arrow(holder, f.get("label", "FORCE").upper()[:14], f.get("dir", "down"),
                            float(f.get("size", 1.0)), f.get("color", "yellow"), n, cam,
                            delay=int(f.get("at", 0.15 + 0.2 * i) * n),
                            offset=((i - (len(e.get("forces") or []) - 1) / 2) * 1.5, 0, 0.9),
                            world=f.get("frame", "world" if any(w in f.get("label", "").upper()
                                                                for w in ("GRAVITY", "WEIGHT")) else "object") == "world",
                            push=f.get("style", "pull" if upside and any(w in f.get("label", "").upper()
                                                                         for w in ("GRAVITY", "WEIGHT")) else "push") == "push")
        elif e.get("kind") == "speed_lines":
            speed_lines(n, radius=info.get("radius", 3.6))
        elif e.get("kind") == "waves" and built:
            fx_waves(built[min(int(e.get("from", 0)), len(built) - 1)], n, e.get("wave", "radio"),
                     int(e.get("count", 5) or 5))
        elif e.get("kind") == "beam" and len(built) >= 2:
            k = lambda key, d: min(int(e.get(key, d)), len(built) - 1)   # noqa: E731
            blk = e.get("blocked_by")
            fx_beam(built[k("from", 0)], built[k("to", 1)], n, e.get("wave", "radio"),
                    built[min(int(blk), len(built) - 1)] if blk is not None else None, e.get("style", "wave"))
        elif e.get("kind") == "glow" and built:
            fx_glow(built[min(int(e.get("actor", 0)), len(built) - 1)], n, e.get("wave", "heat"))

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
import model3d as M
import synaptic3d as S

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
    _dark_world((0.02, 0.02, 0.035))
    _hdri("kiara_interior", 0.35)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 10, 0))
    bpy.context.active_object.data.materials.append(_surface("concrete", (0.2, 0.2, 0.22), scale=0.3))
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
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes["Background"]
    vor, ramp = nt.nodes.new("ShaderNodeTexVoronoi"), nt.nodes.new("ShaderNodeValToRGB")
    vor.inputs["Scale"].default_value = 300
    ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.04, (0.002, 0.002, 0.006, 1)
    nt.links.new(vor.outputs["Distance"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    _light("SUN", 4, (1.0, 0.95, 0.9), (0, 0, 0), rot=(40, 0, -60))
    return {"floor": 0.0, "space": True}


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
def make_actor(name: str, size: float, models: dict):
    """A real scan if one matches well, else the 3D library's model (built to real proportions)."""
    if name in models:
        spec = models[name]
        if isinstance(spec, dict) and spec.get("real"):
            o = A.import_model(spec["real"]["source"], spec["real"]["id"], size, name)
            if o:
                return o
        o = M.build(spec if "parts" in spec else spec.get("spec", spec), name)
        k = size / max(1e-6, M.extent(spec if "parts" in spec else spec.get("spec", spec)))
        o.scale = (k, k, k)
        return o
    hit = A.best(name.replace("_", " "))
    if hit:
        o = A.import_model(hit[1], hit[2], size, name)
        if o:
            return o
    bpy.ops.mesh.primitive_cube_add(size=size * 0.6, location=(0, 0, size * 0.3))   # last resort: a block
    return bpy.context.active_object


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


ACTIONS = {"fly": act_fly, "walk": act_walk, "crash": act_crash, "explode": act_explode, "grow": act_grow,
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
def cam_follow(target, n, mode="chase", lens=24, info=None, scale=1.0):
    bpy.ops.object.camera_add()
    cam = bpy.context.active_object
    bpy.context.scene.camera = cam
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    aim = bpy.data.objects.new("aim", None)
    bpy.context.scene.collection.objects.link(aim)
    c = aim.constraints.new("COPY_LOCATION")      # aim follows the actor (world position, any parent)
    c.target = target
    c.use_z = False if mode == "chase_level" else True
    rig = bpy.data.objects.new("cam_rig", None)
    bpy.context.scene.collection.objects.link(rig)
    c2 = rig.constraints.new("COPY_LOCATION")
    c2.target, c2.use_x, c2.use_z = target, False, False   # rides along the road with the actor
    cam.parent = rig
    # made for a 5.6 m car; scaled to the actor. Portrait frame: "side" is a 3/4 view, not a flat profile
    offsets = {"chase": (2.4, -8.5, 2.0), "side": (3.2, -7.5, 1.3), "front": (1.2, 9.0, 1.4),
               "low": (1.6, -6.0, 0.5), "wide": (2.6, -13.0, 3.0)}
    x, y, z = (v * scale for v in offsets.get(mode, offsets["chase"]))
    r = (info or {}).get("radius")
    if r:                       # inside a tunnel: the camera must stay inside the tube
        x = max(-(r - 0.8), min(r - 0.8, x))
        z = max(0.4, min(2 * r - 0.8, z))
        if (x * x + (z - r) ** 2) ** 0.5 > r - 0.8:
            k = (r - 0.8) / (x * x + (z - r) ** 2) ** 0.5
            x, z = x * k, r + (z - r) * k
    cam.location = (x, y, z)
    t = cam.constraints.new("TRACK_TO")
    t.target, t.track_axis, t.up_axis = aim, "TRACK_NEGATIVE_Z", "UP_Y"
    return cam


# ------------------------------------------------------------------ the shot
def build_world(n: int, p: dict) -> None:
    rnd = random.Random(7)
    info = PLACES.get(p.get("place"), place_studio)(rnd)
    models = p.get("_models") or {}
    movers = []
    for k, a in enumerate((p.get("actors") or [])[:3]):
        # giant real sizes (a planet, a 330 m ship) are shown at a filmable scale; the place and camera do the rest
        a["size"] = max(0.2, min(12.0, float(a.get("size", 3.0) or 3.0)))
        o = make_actor(a.get("name", "thing"), a["size"], models)
        o.rotation_euler = (0, 0, math.radians(float(a.get("turn", 180))))   # library cars face -Y
        holder = bpy.data.objects.new(f"actor{k}", None)
        bpy.context.scene.collection.objects.link(holder)
        o.parent = holder
        o.location = (0, 0, 0)
        M.animate(o, n)
        holder.location = (float(a.get("x", 0)), 0, info.get("floor", 0))
        mover = ACTIONS.get(a.get("action", "still"), ACTIONS["still"])(holder, n, info)
        movers.append((holder, mover))
    host = p.get("host") or {}
    if host.get("where", "side") != "none":
        rig = S.build(helmet=host.get("helmet", True), location=(0, 0, 0))
        S.act(rig, [x for x in (host.get("poses") or ["cheer"]) if x in S.POSES], n, wobble=4)
        if host.get("where") == "ride" and movers:
            rig["root"].parent = movers[0][0]
            rig["root"].location = (0, -0.25, 0.35)
            rig["root"].scale = (0.42, 0.42, 0.42)
        else:
            rig["root"].location = (-2.2, 3.0, info.get("floor", 0))
    target = movers[0][0] if movers else bpy.data.objects.new("centre", None)
    if not movers:
        bpy.context.scene.collection.objects.link(target)
        target.location = (0, 1.5, 1.2)
    size0 = float(((p.get("actors") or [{}])[0]).get("size", 5.6)) if movers else 5.6
    cam = cam_follow(target, n, p.get("camera", "chase"), info=info, scale=max(0.35, min(2.5, size0 / 5.6)))
    for e in p.get("effects") or []:
        if e.get("kind") == "forces" and movers:
            ai = min(int(e.get("actor", 0)), len(movers) - 1)
            holder = movers[ai][0]
            upside = ((p.get("actors") or [{}])[ai].get("action") in ("climb_ceiling", "ceiling_fall"))
            for i, f in enumerate(e.get("forces") or []):
                force_arrow(holder, f.get("label", "FORCE").upper()[:14], f.get("dir", "down"),
                            float(f.get("size", 1.0)), f.get("color", "yellow"), n, cam,
                            delay=int(f.get("at", 0.15 + 0.2 * i) * n),
                            offset=((i - (len(e.get("forces") or []) - 1) / 2) * 1.5, 0, 0.9),
                            world=f.get("frame", "world" if any(w in f.get("label", "").upper()
                                                                for w in ("GRAVITY", "WEIGHT")) else "object") == "world",
                            # gravity on the ground: drawn from above pressing down (an arrow into the floor
                            # would be hidden); upside down on a ceiling: hanging below, pulling it down
                            push=f.get("style", "pull" if upside and any(w in f.get("label", "").upper()
                                                                         for w in ("GRAVITY", "WEIGHT")) else "push") == "push")
        elif e.get("kind") == "speed_lines":
            speed_lines(n, radius=info.get("radius", 3.6))

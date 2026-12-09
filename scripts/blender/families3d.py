"""Reliable 3D builders for the things videos talk about most (no AI design, never a placeholder block).

Every builder returns a root empty with the object standing on z=0, front facing -Y, at a filmable size
(about 0.3-8 m: a planet, a ship or a mountain is shown as a model, the camera makes it feel huge).
CATALOG (name -> one-line description) is shown to the AI director, which must pick from it.

    obj = build("person", {"look": "bald man in a navy suit", "label": "JEFF BEZOS"})
"""
from __future__ import annotations

import math
import random

import bpy
from mathutils import Vector

from catalog3d import CATALOG  # noqa: E402,F401  (the director's list)


# ------------------------------------------------------------------ helpers
def _mat(name, color, rough=0.5, metal=0.0, emit=0.0, alpha=1.0):
    key = f"fam:{name}:{color}:{rough}:{metal}:{emit}:{alpha}"
    if key in bpy.data.materials:
        return bpy.data.materials[key]
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        b.inputs["Transmission Weight"].default_value = 0.6
    return m


def _add(kind, root, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), mat=None, bevel=0.0, smooth=True, **kw):
    ops = {"cube": bpy.ops.mesh.primitive_cube_add, "sphere": bpy.ops.mesh.primitive_uv_sphere_add,
           "cyl": bpy.ops.mesh.primitive_cylinder_add, "cone": bpy.ops.mesh.primitive_cone_add,
           "torus": bpy.ops.mesh.primitive_torus_add, "ico": bpy.ops.mesh.primitive_ico_sphere_add}
    if kind == "sphere":
        kw.setdefault("segments", 48)
        kw.setdefault("ring_count", 24)
    if kind in ("cyl", "cone"):
        kw.setdefault("vertices", 48)
    ops[kind](location=loc, rotation=tuple(math.radians(a) for a in rot), **kw)
    o = bpy.context.active_object
    o.scale = scale
    if mat:
        o.data.materials.append(mat)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 4
    if smooth and kind != "cube":
        bpy.ops.object.shade_smooth()
    o.parent = root
    return o


def _root(name):
    r = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(r)
    return r


def _hex(c, d=(0.5, 0.5, 0.5)):
    names = {"red": (0.75, 0.05, 0.05), "blue": (0.05, 0.2, 0.7), "navy": (0.03, 0.06, 0.18), "black": (0.02, 0.02, 0.02),
             "white": (0.9, 0.9, 0.9), "grey": (0.35, 0.35, 0.37), "gray": (0.35, 0.35, 0.37), "green": (0.05, 0.45, 0.12),
             "yellow": (0.95, 0.75, 0.05), "orange": (0.95, 0.35, 0.02), "brown": (0.3, 0.16, 0.06), "silver": (0.75, 0.75, 0.78),
             "purple": (0.35, 0.08, 0.55), "pink": (0.9, 0.4, 0.55), "beige": (0.8, 0.7, 0.55)}
    if isinstance(c, str):
        if c.lower() in names:
            return names[c.lower()]
        c = c.lstrip("#")
        if len(c) == 6:
            try:
                return tuple((int(c[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4))
            except ValueError:
                pass
    return d


def _instances(proto, positions, rotations, root):
    """Many copies sharing one mesh (fast to build and render)."""
    out = []
    for p, r in zip(positions, rotations):
        o = proto.copy()
        bpy.context.scene.collection.objects.link(o)
        o.location, o.rotation_euler, o.parent = p, r, root
        out.append(o)
    return out


# ------------------------------------------------------------------ people
SKIN = {"light": (0.85, 0.62, 0.5), "tan": (0.72, 0.5, 0.35), "brown": (0.45, 0.28, 0.17), "dark": (0.25, 0.14, 0.08)}


def person(p, name):
    """A person with real proportions (1.8 m): head, neck, torso, arms, legs, hands, shoes, face, clothes."""
    r = _root(name)
    skin = _mat("skin", SKIN.get(p.get("skin", "light"), SKIN["light"]), rough=0.55)
    outfit = p.get("outfit", "suit")
    oc = _hex(p.get("outfit_color", "navy" if outfit == "suit" else "grey"))
    cloth = _mat("cloth", oc, rough=0.8)
    shirt = _mat("shirt", (0.92, 0.92, 0.95), rough=0.7)
    trousers = _mat("trousers", oc if outfit == "suit" else (0.08, 0.1, 0.18), rough=0.8)
    shoe = _mat("shoe", (0.03, 0.03, 0.03), rough=0.3)
    dark = _mat("eye", (0.02, 0.02, 0.02), rough=0.2)
    white = _mat("eyewhite", (0.95, 0.95, 0.95), rough=0.2)
    # legs + shoes
    for x in (-0.11, 0.11):
        _add("cone", r, (x, 0, 0.47), (0.085, 0.085, 0.86), mat=trousers, radius1=0.8, radius2=1.0, depth=1)
        _add("cube", r, (x, -0.05, 0.05), (0.06, 0.14, 0.05), mat=shoe, bevel=0.03)
    # torso (jacket) + shirt + tie
    _add("sphere", r, (0, 0, 1.12), (0.22, 0.135, 0.38), mat=cloth, radius=1)
    for x in (-0.19, 0.19):                                                          # shoulders
        _add("sphere", r, (x, 0, 1.38), (0.1, 0.09, 0.085), mat=cloth, radius=1)
    _add("cube", r, (0, -0.105, 1.3), (0.06, 0.02, 0.14), mat=shirt)
    if outfit == "suit":
        _add("cube", r, (0, -0.125, 1.25), (0.022, 0.01, 0.13), mat=_mat("tie", (0.5, 0.05, 0.08)))
    # arms + hands
    for x in (-0.25, 0.25):
        _add("cyl", r, (x, 0.01, 1.12), (0.055, 0.06, 0.3), rot=(0, 6 if x > 0 else -6, 0), mat=cloth, radius=1, depth=2)
        _add("sphere", r, (x * 1.06, 0.0, 0.8), (0.045, 0.03, 0.08), mat=skin, radius=1)
    # neck + head
    _add("cyl", r, (0, 0, 1.52), (0.05, 0.05, 0.06), mat=skin, radius=1, depth=2)
    head = _add("sphere", r, (0, 0, 1.68), (0.105, 0.115, 0.13), mat=skin, radius=1)
    _add("sphere", r, (0, -0.1, 1.66), (0.02, 0.025, 0.03), mat=skin, radius=1)          # nose
    for x in (-0.04, 0.04):
        _add("sphere", r, (x, -0.098, 1.7), (0.018, 0.01, 0.012), mat=white, radius=1)
        _add("sphere", r, (x, -0.105, 1.7), (0.009, 0.006, 0.009), mat=dark, radius=1)
        _add("cube", r, (x, -0.1, 1.725), (0.022, 0.004, 0.004), mat=dark)                 # eyebrows
    _add("cube", r, (0, -0.104, 1.615), (0.03, 0.004, 0.004), mat=_mat("lips", (0.45, 0.15, 0.13)))
    for x in (-0.105, 0.105):
        _add("sphere", r, (x, 0, 1.68), (0.015, 0.025, 0.035), mat=skin, radius=1)        # ears
    hair = p.get("hair", "short")
    if hair != "bald":
        hc = (0.5, 0.5, 0.5) if hair == "grey" else (0.07, 0.05, 0.03)
        _add("sphere", r, (0, 0.01, 1.72), (0.11, 0.12, 0.11 if hair != "long" else 0.14), mat=_mat("hair", hc, 0.9),
             radius=1)
    else:
        head.data.materials[0] = _mat("skin_bald", SKIN.get(p.get("skin", "light"), SKIN["light"]), rough=0.3)
    if str(p.get("glasses", "")).lower() in ("true", "1", "yes"):
        for x in (-0.042, 0.042):
            _add("torus", r, (x, -0.108, 1.7), (1, 1, 1), rot=(90, 0, 0), mat=dark, major_radius=0.022,
                 minor_radius=0.003)
    if p.get("label"):
        bpy.ops.object.text_add(location=(0, 0, 2.05))
        t = bpy.context.active_object
        t.data.body = str(p["label"]).upper()[:24]
        t.data.size, t.data.align_x, t.data.extrude = 0.16, "CENTER", 0.01
        t.rotation_euler = (math.radians(90), 0, 0)
        t.data.materials.append(_mat("label", (1, 0.85, 0.2), emit=3))
        t.parent = r
    return r


# ------------------------------------------------------------------ money
COINS = {"penny": ((0.72, 0.36, 0.18), 0.019, 0.0015), "gold": ((1.0, 0.72, 0.2), 0.03, 0.003),
         "silver": ((0.8, 0.8, 0.82), 0.025, 0.002), "euro": ((0.85, 0.68, 0.3), 0.023, 0.002)}


def _coin_proto(kind, scale=1.0):
    col, rad, th = COINS.get(kind, COINS["penny"])
    bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=rad * scale, depth=th * scale * 1.5)
    o = bpy.context.active_object
    o.data.materials.append(_mat(f"coin_{kind}", col, rough=0.25, metal=1.0))
    b = o.modifiers.new("bevel", "BEVEL")
    b.width, b.segments = th * scale * 0.4, 2
    return o


def coin(p, name):
    r = _root(name)
    c = _coin_proto(p.get("kind", "penny"), scale=20)     # a hero coin, 0.8 m across
    c.rotation_euler = (math.radians(90), 0, 0)
    c.location = (0, 0, 0.42)
    c.parent = r
    return r


def coin_pile(p, name):
    """Coins as a heap / mountain / tower / wave. The coins are enlarged so they read on screen."""
    r = _root(name)
    rnd = random.Random(3)
    form = p.get("form", "mountain")
    n = max(50, min(4000, int(p.get("count", 3000) or 3000)))
    proto = _coin_proto(p.get("kind", "penny"), scale=6 if form != "tower" else 18)   # ~0.23 m coins; tower 0.7 m
    pos, rot = [], []
    for i in range(n):
        if form == "tower":
            pos.append(Vector((rnd.gauss(0, 0.02), rnd.gauss(0, 0.02), i * 0.082)))
            rot.append((0, 0, rnd.uniform(0, 6.28)))
            continue
        u = rnd.random()
        rad = (3.2 if form == "mountain" else 1.6) * math.sqrt(u)
        a = rnd.uniform(0, 2 * math.pi)
        h = (4.5 if form == "mountain" else 1.2) * (1 - rad / (3.2 if form == "mountain" else 1.6))
        z = max(0.0, h - abs(rnd.gauss(0, 0.06)))          # coins lie ON the surface of the pile
        x, y = rad * math.cos(a), rad * math.sin(a)
        if form == "wave":
            y += 1.5 * math.sin(x * 0.8)
        pos.append(Vector((x, y, z + 0.02)))
        rot.append((rnd.uniform(-1.2, 1.2), rnd.uniform(-1.2, 1.2), rnd.uniform(0, 6.28)))
    _instances(proto, pos, rot, r)
    proto.parent = r
    proto.location = (0, 0, 0.02)
    if form == "mountain":    # a solid core so the mountain has no holes
        _add("cone", r, (0, 0, 2.15), (3.05, 3.05, 4.3), mat=_mat(f"coin_core_{p.get('kind', 'penny')}",
             tuple(c * 0.35 for c in COINS.get(p.get("kind", "penny"), COINS["penny"])[0]), rough=0.6, metal=0.8),
             radius1=1, depth=1)
    return r


def cash_stack(p, name):
    r = _root(name)
    cur = p.get("currency", "dollar")
    col = {"dollar": (0.45, 0.62, 0.42), "euro": (0.55, 0.5, 0.75), "rupee": (0.75, 0.55, 0.6)}.get(cur, (0.45, 0.62, 0.42))
    note = _mat(f"note_{cur}", col, rough=0.85)
    band = _mat("band", (0.95, 0.9, 0.75), rough=0.8)
    n = max(1, min(60, int(p.get("stacks", 12) or 12)))
    form = p.get("form", "pyramid")
    bw, bd, bh = 0.32, 0.15, 0.12          # a stack of 100 notes, enlarged x2 to read on screen
    places = []
    if form == "wall":
        cols = max(1, int(math.sqrt(n * 2)))
        for i in range(n):
            places.append((((i % cols) - cols / 2) * bw * 1.02, 0, (i // cols) * bh))
    elif form == "block":
        side = max(1, round(n ** (1 / 3)))
        for i in range(n):
            places.append((((i % side) - side / 2) * bw, ((i // side) % side - side / 2) * bd * 1.05, (i // (side * side)) * bh))
    else:
        layer, i, z = max(2, int(math.sqrt(n)) + 1), 0, 0
        while i < n and layer > 0:
            for a in range(layer):
                for b in range(max(1, layer // 2)):
                    if i >= n:
                        break
                    places.append(((a - layer / 2) * bw, (b - layer / 4) * bd * 1.05, z))
                    i += 1
            layer -= 1
            z += bh
    for x, y, z in places:
        _add("cube", r, (x, y, z + bh / 2), (bw / 2 * 0.98, bd / 2 * 0.98, bh / 2), mat=note, bevel=0.004)
        _add("cube", r, (x, y, z + bh / 2), (0.03, bd / 2 * 1.01, bh / 2 * 1.01), mat=band)
    return r


def money_bag(p, name):
    r = _root(name)
    sack = _mat("sack", (0.55, 0.42, 0.25), rough=0.95)
    _add("sphere", r, (0, 0, 0.55), (0.5, 0.45, 0.55), mat=sack, radius=1)
    _add("cone", r, (0, 0, 1.15), (0.22, 0.22, 0.25), mat=sack, radius1=1, depth=1)
    _add("torus", r, (0, 0, 1.05), (1, 1, 1), mat=_mat("rope", (0.35, 0.25, 0.12)), major_radius=0.2, minor_radius=0.03)
    bpy.ops.object.text_add(location=(0, -0.47, 0.42))
    t = bpy.context.active_object
    t.data.body, t.data.size, t.data.align_x, t.data.extrude = "$", 0.5, "CENTER", 0.03
    t.rotation_euler = (math.radians(90), 0, 0)
    t.data.materials.append(_mat("dollar_sign", (0.1, 0.35, 0.1)))
    t.parent = r
    return r


def gold_bar(p, name):
    r = _root(name)
    gold = _mat("gold", (1.0, 0.7, 0.2), rough=0.2, metal=1.0)
    n = max(1, min(40, int(p.get("count", 10) or 10)))
    i, layer, z = 0, 4, 0
    while i < n:
        for a in range(layer):
            if i >= n:
                break
            _add("cube", r, ((a - layer / 2) * 0.27, 0, z + 0.05), (0.12, 0.25, 0.05), mat=gold, bevel=0.02)
            i += 1
        layer, z = max(1, layer - 1), z + 0.1
    return r


# ------------------------------------------------------------------ space
PLANETS = {"earth": [(0.05, 0.2, 0.6), (0.1, 0.45, 0.15), (0.95, 0.95, 0.95)], "moon": [(0.55, 0.55, 0.55), (0.35, 0.35, 0.36)],
           "mars": [(0.7, 0.28, 0.12), (0.45, 0.18, 0.08)], "jupiter": [(0.8, 0.65, 0.45), (0.6, 0.38, 0.22)],
           "saturn": [(0.9, 0.78, 0.5), (0.7, 0.58, 0.35)], "sun": [(1.0, 0.7, 0.2), (1.0, 0.45, 0.05)],
           "venus": [(0.9, 0.75, 0.45), (0.8, 0.6, 0.35)], "neptune": [(0.15, 0.3, 0.85), (0.1, 0.2, 0.6)]}


def planet(p, name):
    kind = p.get("kind", "earth") if p.get("kind") in PLANETS else "earth"
    r = _root(name)
    cols = PLANETS[kind]
    m = bpy.data.materials.new(f"planet_{kind}")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    noise, ramp = nt.nodes.new("ShaderNodeTexNoise"), nt.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value = 3.0 if kind in ("earth", "moon", "mars") else 1.5
    noise.inputs["Detail"].default_value = 8
    if kind in ("jupiter", "saturn", "venus", "neptune"):     # banded gas giants
        coord = nt.nodes.new("ShaderNodeTexCoord")
        wave = nt.nodes.new("ShaderNodeTexWave")
        wave.inputs["Scale"].default_value, wave.inputs["Distortion"].default_value = 2.0, 6.0
        nt.links.new(coord.outputs["Object"], wave.inputs["Vector"])
        nt.links.new(wave.outputs["Fac"], ramp.inputs["Fac"])
    else:
        nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    ramp.color_ramp.elements[0].color = (*cols[0], 1)
    ramp.color_ramp.elements[1].color = (*cols[1], 1)
    if kind == "earth":
        ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.5, 0.53
    nt.links.new(ramp.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.6
    if kind == "sun":
        b.inputs["Emission Color"].default_value = (1, 0.6, 0.15, 1)
        b.inputs["Emission Strength"].default_value = 12
    _add("sphere", r, (0, 0, 2.5), (2.5, 2.5, 2.5), radius=1).data.materials.append(m)
    if kind == "earth":       # clouds + thin blue atmosphere
        _add("sphere", r, (0, 0, 2.5), (2.53, 2.53, 2.53), radius=1, mat=_mat("clouds", (1, 1, 1), 0.9, alpha=0.35))
        _add("sphere", r, (0, 0, 2.5), (2.6, 2.6, 2.6), radius=1, mat=_mat("atmo", (0.3, 0.55, 1.0), emit=0.6, alpha=0.12))
    if kind == "saturn":
        _add("torus", r, (0, 0, 2.5), (1, 1, 0.06), rot=(20, 0, 0), major_radius=4.0, minor_radius=0.9,
             mat=_mat("rings", (0.85, 0.75, 0.55), 0.7, alpha=0.8))
    return r


# ------------------------------------------------------------------ buildings, places-as-objects
def skyscraper(p, name, x=0.0, y=0.0, rnd=None):
    r = _root(name)
    rnd = rnd or random.Random(1)
    floors = max(10, min(120, int(p.get("floors", 60) or 60)))
    h, w = floors * 0.06, rnd.uniform(0.9, 1.4)
    glass = _mat("glass_tower", (0.25, 0.4, 0.55), rough=0.08, metal=0.6)
    frame = _mat("tower_frame", (0.7, 0.72, 0.75), rough=0.4, metal=0.5)
    _add("cube", r, (x, y, h / 2), (w / 2, w / 2, h / 2), mat=glass)
    for k in range(0, floors, 3):
        _add("cube", r, (x, y, k * 0.06), (w / 2 + 0.01, w / 2 + 0.01, 0.008), mat=frame)
    _add("cube", r, (x, y, h + 0.15), (w / 3, w / 3, 0.15), mat=frame)
    return r


def city(p, name):
    r = _root(name)
    rnd = random.Random(4)
    n = max(6, min(30, int(p.get("count", 14) or 14)))
    for i in range(n):
        s = skyscraper({"floors": rnd.randint(25, 110)}, f"{name}_{i}", rnd.uniform(-5, 5), rnd.uniform(-2, 6), rnd)
        s.parent = r
    return r


def mountain(p, name):
    r = _root(name)
    hgt = 4.5 * max(0.5, min(2.0, float(p.get("height", 1) or 1)))
    bpy.ops.mesh.primitive_cone_add(vertices=96, radius1=5, depth=hgt, location=(0, 0, hgt / 2))
    m = bpy.context.active_object
    sub = m.modifiers.new("sub", "SUBSURF")
    sub.subdivision_type, sub.levels, sub.render_levels = "SIMPLE", 5, 5
    tex = bpy.data.textures.new("rocks", "CLOUDS")
    tex.noise_scale, tex.noise_depth = 1.6, 3
    d = m.modifiers.new("disp", "DISPLACE")
    d.texture, d.strength = tex, 0.45
    m.data.materials.append(_mat("rock", (0.22, 0.2, 0.19), rough=0.95))
    m.parent = r
    if str(p.get("snow", "true")).lower() != "false":
        _add("cone", r, (0, 0, hgt * 0.78 + 0.25), (2.2 * 1.0, 2.2, hgt * 0.45), mat=_mat("snow", (0.95, 0.96, 1.0), 0.6),
             radius1=1, depth=1)
    return r


def volcano(p, name):
    r = mountain({"snow": "false", "height": 1.0}, name)
    _add("cylinder" if False else "cyl", r, (0, 0, 4.45), (0.9, 0.9, 0.1), mat=_mat("lava", (1.0, 0.35, 0.05), emit=18),
         radius=1, depth=1)
    for i in range(5):
        _add("ico", r, (0.2 * i, 0, 5.2 + i * 0.6), (0.6 + i * 0.2,) * 3, mat=_mat("smoke", (0.25, 0.25, 0.27), 1.0, alpha=0.6),
             subdivisions=3)
    return r


def ship(p, name):
    r = _root(name)
    kind = p.get("kind", "aircraft_carrier")
    grey = _mat("navy_grey", (0.32, 0.35, 0.38), rough=0.6, metal=0.3)
    deck = _mat("deck", (0.18, 0.19, 0.2), rough=0.8)
    if kind == "aircraft_carrier":
        _add("cube", r, (0, 0, 0.4), (0.9, 4.2, 0.4), mat=grey, bevel=0.1)
        _add("cube", r, (0, 0, 0.82), (1.05, 4.4, 0.03), mat=deck)
        _add("cube", r, (0.75, 0.6, 1.25), (0.15, 0.5, 0.42), mat=grey, bevel=0.03)
        for k in range(-3, 4):
            _add("cube", r, (-0.2, k * 1.1, 0.86), (0.03, 0.35, 0.002), mat=_mat("deckline", (0.95, 0.95, 0.9)))
        for k in range(4):           # jets on deck
            _add("cone", r, (-0.5 + 0.3 * (k % 2), -2.5 + k * 0.9, 0.92), (0.12, 0.12, 0.45), rot=(90, 0, 0),
                 mat=grey, radius1=1, depth=1)
    else:
        col = {"cargo": (0.6, 0.12, 0.1), "cruise": (0.92, 0.92, 0.95), "boat": (0.9, 0.9, 0.9)}.get(kind, (0.9, 0.9, 0.9))
        L = 4.0 if kind != "boat" else 1.2
        _add("cube", r, (0, 0, 0.35), (0.7 * L / 4, L, 0.35), mat=_mat("hull", col, 0.5), bevel=0.1)
        if kind == "cargo":
            rnd = random.Random(2)
            for i in range(24):
                _add("cube", r, (rnd.choice((-0.3, 0, 0.3)), -2.8 + (i // 3) * 0.7, 0.85 + (i % 3) * 0.0),
                     (0.14, 0.3, 0.12), mat=_mat(f"cont{i % 4}", [(0.7, 0.1, 0.1), (0.1, 0.3, 0.7), (0.9, 0.6, 0.1),
                                                                    (0.1, 0.5, 0.2)][i % 4]))
        else:
            for k in range(3 if kind == "cruise" else 1):
                _add("cube", r, (0, 0.3, 0.85 + k * 0.3), (0.55 * L / 4 - k * 0.05, L * 0.6 - k * 0.3, 0.15),
                     mat=_mat("decks", (0.95, 0.95, 0.97)), bevel=0.04)
    return r


def _vehicle(name, color, length=4.6, height=1.45, kind="car"):
    r = _root(name)
    paint = _mat(f"paint_{color}", _hex(color, (0.7, 0.05, 0.05)), rough=0.15, metal=0.4)
    glass = _mat("windows", (0.05, 0.07, 0.1), rough=0.05, metal=0.2)
    tyre = _mat("tyre", (0.02, 0.02, 0.02), rough=0.7)
    rim = _mat("rim", (0.7, 0.7, 0.72), rough=0.2, metal=1)
    w = 0.95
    if kind == "truck":
        _add("cube", r, (0, -length * 0.36, 1.2), (w, 0.8, 0.9), mat=paint, bevel=0.1)
        _add("cube", r, (0, -length * 0.36 - 0.81, 1.5), (w * 0.9, 0.01, 0.45), mat=glass)
        _add("cube", r, (0, length * 0.12, 1.5), (w * 1.05, length * 0.36, 1.2), mat=_mat("trailer", (0.9, 0.9, 0.92)), bevel=0.04)
    else:
        _add("cube", r, (0, 0, 0.6), (w, length / 2, 0.32), mat=paint, bevel=0.15)
        _add("cube", r, (0, 0.2, 1.05), (w * 0.85, length * 0.25, 0.25), mat=paint, bevel=0.12)
        _add("cube", r, (0, 0.2, 1.06), (w * 0.86, length * 0.23, 0.2), mat=glass, bevel=0.1)
        for x in (-0.55, 0.55):
            _add("cube", r, (x, -length / 2, 0.68), (0.18, 0.02, 0.07), mat=_mat("headlight", (1, 0.95, 0.8), emit=6))
            _add("cube", r, (x, length / 2, 0.68), (0.18, 0.02, 0.06), mat=_mat("taillight", (1, 0.05, 0.03), emit=5))
    for x in (-w, w):
        for y in ((-length * 0.32, length * 0.3) if kind != "truck" else (-length * 0.36, length * 0.05, length * 0.4)):
            t = _add("cyl", r, (x, y, 0.36), (0.36, 0.36, 0.13), rot=(0, 90, 0), mat=tyre, radius=1, depth=2)
            t["anim"] = "spin"
            _add("cyl", r, (x * 1.01, y, 0.36), (0.22, 0.22, 0.135), rot=(0, 90, 0), mat=rim, radius=1, depth=2)
    return r


def bus(p, name):
    r = _root(name)
    paint = _mat(f"bus_{p.get('color', 'blue')}", _hex(p.get("color", "blue"), (0.1, 0.3, 0.75)), rough=0.3, metal=0.2)
    glass = _mat("windows", (0.05, 0.07, 0.1), rough=0.05, metal=0.2)
    L = 12.0
    _add("cube", r, (0, 0, 1.75), (1.25, L / 2, 1.35), mat=paint, bevel=0.15)
    _add("cube", r, (0, 0, 2.15), (1.26, L / 2 - 0.4, 0.5), mat=glass)
    _add("cube", r, (0, -L / 2 - 0.005, 2.0), (1.1, 0.01, 0.75), mat=glass)
    _add("cube", r, (0, -L / 2 - 0.01, 3.0), (0.9, 0.01, 0.15), mat=_mat("bus_sign", (1.0, 0.6, 0.1), emit=4))
    tyre, rim = _mat("tyre", (0.02, 0.02, 0.02), rough=0.7), _mat("rim", (0.7, 0.7, 0.72), rough=0.2, metal=1)
    for x in (-1.2, 1.2):
        for y in (-L * 0.32, L * 0.3):
            t = _add("cyl", r, (x, y, 0.5), (0.5, 0.5, 0.16), rot=(0, 90, 0), mat=tyre, radius=1, depth=2)
            t["anim"] = "spin"
            _add("cyl", r, (x * 1.01, y, 0.5), (0.28, 0.28, 0.165), rot=(0, 90, 0), mat=rim, radius=1, depth=2)
    return r


def truck(p, name):
    return _vehicle(name, p.get("color", "red"), 7.0, kind="truck")


def car(p, name):
    return _vehicle(name, p.get("color", "red"))


def plane(p, name):
    r = _root(name)
    body = _mat("jet", _hex(p.get("color", "white"), (0.92, 0.92, 0.95)), rough=0.25, metal=0.3)
    _add("cyl", r, (0, 0, 0), (0.4, 0.4, 3.0), rot=(90, 0, 0), mat=body, radius=1, depth=2)
    _add("cone", r, (0, -3.3, 0), (0.4, 0.4, 0.6), rot=(90, 0, 0), mat=body, radius1=1, depth=1)
    _add("cube", r, (0, 0.2, -0.1), (3.2, 0.5, 0.04), mat=body)
    _add("cube", r, (0, 2.7, 0.7), (0.04, 0.4, 0.7), mat=body)
    _add("cube", r, (0, 2.8, 0.1), (1.0, 0.25, 0.03), mat=body)
    for x in (-1.2, 1.2):
        _add("cyl", r, (x, -0.1, -0.35), (0.18, 0.18, 0.45), rot=(90, 0, 0), mat=_mat("engine", (0.5, 0.5, 0.55), metal=0.6),
             radius=1, depth=2)
    for k in range(14):
        _add("cube", r, (0.4, -2.0 + k * 0.3, 0.12), (0.005, 0.06, 0.05), mat=_mat("pwin", (0.05, 0.07, 0.1)))
    r.location.z = 0.6
    return r


def rocket(p, name):
    r = _root(name)
    white = _mat("rocket", (0.92, 0.92, 0.94), rough=0.3)
    _add("cyl", r, (0, 0, 2.5), (0.45, 0.45, 2.4), mat=white, radius=1, depth=2)
    _add("cone", r, (0, 0, 5.4), (0.45, 0.45, 0.9), mat=_mat("nose", (0.8, 0.1, 0.1)), radius1=1, depth=1)
    for a in range(4):
        _add("cube", r, (math.cos(a * 1.57) * 0.55, math.sin(a * 1.57) * 0.55, 0.5), (0.3, 0.04, 0.5),
             rot=(0, 0, math.degrees(a * 1.57)), mat=_mat("fin", (0.8, 0.1, 0.1)))
    _add("cone", r, (0, 0, -0.1), (0.35, 0.35, 0.4), rot=(180, 0, 0), mat=_mat("flame", (1.0, 0.55, 0.1), emit=20), radius1=1,
         depth=1)
    return r


def house(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 1.2), (2, 1.6, 1.2), mat=_mat("walls", _hex(p.get("color", "beige"), (0.85, 0.78, 0.65)), 0.8))
    bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=2.9, depth=1.6, location=(0, 0, 3.2), rotation=(0, 0, math.radians(45)))
    roof = bpy.context.active_object
    roof.scale = (1, 0.8, 1)
    roof.data.materials.append(_mat("roof", (0.45, 0.12, 0.08), 0.8))
    roof.parent = r
    _add("cube", r, (0, -1.61, 0.7), (0.35, 0.02, 0.7), mat=_mat("door", (0.3, 0.16, 0.06)))
    for x in (-1.2, 1.2):
        _add("cube", r, (x, -1.61, 1.5), (0.35, 0.02, 0.3), mat=_mat("hwin", (0.6, 0.8, 1.0), emit=0.5))
    return r


def tree(p, name):
    r = _root(name)
    kind = p.get("kind", "oak")
    bark = _mat("bark", (0.3, 0.18, 0.08), 0.9)
    leaf = _mat(f"leaf_{kind}", (0.1, 0.4, 0.12) if kind != "palm" else (0.15, 0.5, 0.15), 0.8)
    _add("cyl", r, (0, 0, 1.5), (0.2, 0.2, 1.5), mat=bark, radius=1, depth=2)
    if kind == "pine":
        for k in range(4):
            _add("cone", r, (0, 0, 2.6 + k * 0.8), (1.6 - k * 0.3,) * 2 + (1.2,), mat=leaf, radius1=1, depth=1)
    elif kind == "palm":
        for k in range(7):
            a = k * 0.9
            _add("cube", r, (math.cos(a) * 0.9, math.sin(a) * 0.9, 3.0), (0.9, 0.18, 0.03), rot=(0, 20, math.degrees(a)),
                 mat=leaf)
    else:
        for k in range(6):
            a = k * 1.05
            _add("ico", r, (math.cos(a) * 0.8, math.sin(a) * 0.8, 3.2 + (k % 2) * 0.5), (1.1, 1.1, 1.0), mat=leaf,
                 subdivisions=2)
    return r


def scale_balance(p, name):
    r = _root(name)
    metal = _mat("brass", (0.85, 0.65, 0.25), 0.25, 1.0)
    tilt = max(-1.0, min(1.0, float(p.get("tilt", 0.6) or 0)))
    _add("cyl", r, (0, 0, 0.05), (0.6, 0.6, 0.05), mat=metal, radius=1, depth=2)
    _add("cyl", r, (0, 0, 1.0), (0.05, 0.05, 1.0), mat=metal, radius=1, depth=2)
    beam = _add("cube", r, (0, 0, 2.0), (1.6, 0.05, 0.04), rot=(0, 15 * tilt, 0), mat=metal)
    for sx in (-1, 1):
        z = 2.0 - sx * math.sin(math.radians(15 * tilt)) * 1.5
        _add("cyl", r, (sx * 1.5, 0, z - 0.6), (0.45, 0.45, 0.03), mat=metal, radius=1, depth=2)
    del beam
    return r


def pipe(p, name):
    r = _root(name)
    steel = _mat("steel", (0.55, 0.56, 0.58), 0.3, 1.0)
    if str(p.get("broken", "false")).lower() == "true":
        _add("cyl", r, (-1.3, 0, 0.5), (0.5, 0.5, 1.2), rot=(0, 80, 0), mat=steel, radius=1, depth=2)
        _add("cyl", r, (1.3, 0, 0.5), (0.5, 0.5, 1.2), rot=(0, 100, 0), mat=steel, radius=1, depth=2)
    else:
        _add("cyl", r, (0, 0, 0.5), (0.5, 0.5, 2.6), rot=(0, 90, 0), mat=steel, radius=1, depth=2)
    return r


def road(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 0.05), (2.5, 6, 0.05), mat=_mat("asphalt", (0.06, 0.06, 0.07), 0.8))
    for k in range(-5, 6, 2):
        _add("cube", r, (0, k, 0.105), (0.06, 0.5, 0.005), mat=_mat("roadline", (0.95, 0.95, 0.9)))
    if str(p.get("cracked", "false")).lower() == "true":
        rnd = random.Random(5)
        for i in range(10):
            _add("cube", r, (rnd.uniform(-2, 2), rnd.uniform(-5, 5), 0.106), (0.02, rnd.uniform(0.4, 1.2), 0.004),
                 rot=(0, 0, rnd.uniform(0, 180)), mat=_mat("crack", (0.0, 0.0, 0.0)))
    return r


def mine(p, name):
    r = _root(name)
    dirt = [_mat(f"dirt{i}", c, 0.95) for i, c in enumerate([(0.5, 0.35, 0.2), (0.6, 0.42, 0.25), (0.45, 0.3, 0.18)])]
    for k in range(6):       # terraces going down
        _add("cyl", r, (0, 0, -k * 0.35), (5 - k * 0.75, 5 - k * 0.75, 0.18), mat=dirt[k % 3], radius=1, depth=1)
    return r


def box(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 0.5), (0.6, 0.5, 0.5), mat=_mat("cardboard", _hex(p.get("color", "beige"), (0.65, 0.48, 0.3)), 0.9),
         bevel=0.02)
    _add("cube", r, (0, 0, 1.0), (0.61, 0.08, 0.005), mat=_mat("tape", (0.75, 0.62, 0.4), 0.4))
    return r


def phone(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 0.8), (0.38, 0.04, 0.8), mat=_mat("phonebody", (0.05, 0.05, 0.06), 0.2, 0.5), bevel=0.08)
    _add("cube", r, (0, -0.041, 0.8), (0.34, 0.002, 0.74), mat=_mat("screen", (0.2, 0.5, 1.0), emit=2.5))
    return r


def brain(p, name):
    r = _root(name)
    pink = _mat("brain", (0.85, 0.5, 0.55), 0.5)
    for x in (-0.42, 0.42):
        o = _add("sphere", r, (x, 0, 0.75), (0.45, 0.65, 0.5), mat=pink, radius=1)
        tex = bpy.data.textures.new("folds", "CLOUDS")
        tex.noise_scale = 0.12
        d = o.modifiers.new("disp", "DISPLACE")
        d.texture, d.strength = tex, 0.06
    return r


def heart(p, name):
    r = _root(name)
    red = _mat("heart", (0.6, 0.05, 0.08), 0.4)
    _add("sphere", r, (-0.3, 0, 1.2), (0.45, 0.4, 0.45), mat=red, radius=1)
    _add("sphere", r, (0.3, 0, 1.2), (0.45, 0.4, 0.45), mat=red, radius=1)
    _add("cone", r, (0, 0, 0.6), (0.75, 0.4, 0.75), rot=(180, 0, 0), mat=red, radius1=1, depth=1)
    return r


BUILDERS = {"person": person, "coin": coin, "coin_pile": coin_pile, "cash_stack": cash_stack, "money_bag": money_bag,
            "gold_bar": gold_bar, "planet": planet, "skyscraper": skyscraper, "city": city, "mountain": mountain,
            "volcano": volcano, "ship": ship, "truck": truck, "bus": bus, "car": car, "plane": plane, "rocket": rocket,
            "house": house, "tree": tree, "scale": scale_balance, "pipe": pipe, "road": road, "mine": mine,
            "box": box, "phone": phone, "brain": brain, "heart": heart}


# ------------------------------------------------------------------ animals
ANIMALS = {  # body length, leg height, body colour, belly/spot colour, features
    "dog": (1.0, 0.45, (0.55, 0.35, 0.18), (0.85, 0.75, 0.6), {"ears": "flop", "tail": 0.35}),
    "cat": (0.7, 0.3, (0.85, 0.5, 0.2), (0.95, 0.9, 0.85), {"ears": "point", "tail": 0.5}),
    "lion": (1.9, 0.75, (0.8, 0.6, 0.3), (0.9, 0.75, 0.5), {"ears": "round", "mane": (0.55, 0.3, 0.1), "tail": 0.8}),
    "tiger": (1.9, 0.7, (0.95, 0.5, 0.1), (0.95, 0.95, 0.9), {"ears": "round", "stripes": (0.05, 0.03, 0.02), "tail": 0.9}),
    "elephant": (3.2, 1.6, (0.45, 0.45, 0.47), (0.4, 0.4, 0.42), {"ears": "big", "trunk": True, "tail": 0.6}),
    "horse": (2.0, 1.1, (0.4, 0.22, 0.1), (0.3, 0.17, 0.08), {"ears": "point", "neck": 0.9, "tail": 0.7}),
    "cow": (2.0, 0.9, (0.95, 0.95, 0.95), (0.05, 0.05, 0.05), {"ears": "side", "spots": True, "tail": 0.7}),
    "bear": (1.8, 0.7, (0.3, 0.18, 0.08), (0.35, 0.22, 0.1), {"ears": "round", "tail": 0.1}),
    "pig": (1.1, 0.4, (0.95, 0.65, 0.65), (0.9, 0.6, 0.6), {"ears": "point", "snout": True, "tail": 0.15}),
    "sheep": (1.1, 0.5, (0.95, 0.95, 0.9), (0.1, 0.1, 0.1), {"ears": "side", "wool": True, "tail": 0.1}),
    "giraffe": (2.0, 1.8, (0.9, 0.65, 0.3), (0.5, 0.28, 0.1), {"ears": "point", "neck": 2.0, "spots": True, "tail": 0.6}),
    "zebra": (1.9, 1.0, (0.95, 0.95, 0.95), (0.03, 0.03, 0.03), {"ears": "point", "stripes": (0.03, 0.03, 0.03), "neck": 0.8, "tail": 0.6}),
    "wolf": (1.3, 0.6, (0.5, 0.5, 0.52), (0.85, 0.85, 0.85), {"ears": "point", "tail": 0.5}),
    "fox": (0.9, 0.4, (0.9, 0.4, 0.1), (0.95, 0.95, 0.95), {"ears": "point", "tail": 0.6}),
    "rabbit": (0.4, 0.15, (0.75, 0.7, 0.65), (0.95, 0.95, 0.95), {"ears": "long", "tail": 0.08}),
    "mouse": (0.25, 0.08, (0.6, 0.6, 0.62), (0.9, 0.8, 0.8), {"ears": "big_round", "tail": 0.3}),
}


def animal(p, name):
    """A four-legged animal at its real size (scaled up if tiny so it reads on screen)."""
    sp = p.get("species", "dog") if p.get("species") in ANIMALS else "dog"
    L, legh, col, col2, fx = ANIMALS[sp]
    k = max(1.0, 0.8 / L)                         # a mouse is shown bigger than life
    L, legh = L * k, legh * k
    r = _root(name)
    body, belly = _mat(f"{sp}_body", col, 0.85), _mat(f"{sp}_belly", col2, 0.85)
    dark = _mat("eye", (0.02, 0.02, 0.02), rough=0.15)
    bw, bh = L * 0.28, L * 0.3
    z = legh + bh * 0.5
    _add("sphere", r, (0, 0, z), (bw, L / 2, bh / 2 * 1.1), mat=body, radius=1)
    if fx.get("wool"):
        for i in range(10):
            a = i * 0.63
            _add("ico", r, (math.cos(a) * bw * 0.7, math.sin(a) * L * 0.35, z + bh * 0.25), (bw * 0.45,) * 3, mat=body,
                 subdivisions=2)
    for x in (-bw * 0.55, bw * 0.55):            # legs
        for y in (-L * 0.32, L * 0.32):
            _add("cyl", r, (x, y, legh / 2), (L * 0.06, L * 0.06, legh / 2 + 0.02), mat=body, radius=1, depth=2)
            _add("cyl", r, (x, y, 0.02), (L * 0.065, L * 0.065, 0.02), mat=dark if sp in ("horse", "zebra", "cow", "giraffe", "pig", "sheep") else body,
                 radius=1, depth=2)
    neck = fx.get("neck", 0.25) * k
    base = Vector((0, -L * 0.4, z + bh * 0.25))
    headp = base + Vector((0, -L * 0.12 - neck * 0.3, neck * 0.9 + L * 0.05))
    hx, hy, hz = headp
    if neck > 0.4:                       # a long neck joins the body to the head (giraffe, horse, zebra)
        d = headp - base
        nk = _add("cyl", r, tuple((base + headp) / 2), (L * 0.07, L * 0.07, d.length / 2), mat=body, radius=1, depth=2)
        nk.rotation_euler = Vector((0, 0, 1)).rotation_difference(d.normalized()).to_euler()
    hs = L * (0.17 if sp not in ("elephant", "horse", "giraffe") else 0.14)
    head = _add("sphere", r, (hx, hy, hz), (hs, hs * 1.25, hs), mat=body, radius=1)
    del head
    _add("sphere", r, (hx, hy - hs * 0.95, hz - hs * 0.25), (hs * 0.55, hs * 0.6, hs * 0.45),
         mat=belly if sp not in ("pig",) else body, radius=1)                                   # muzzle
    _add("sphere", r, (hx, hy - hs * 1.45, hz - hs * 0.15), (hs * 0.15, hs * 0.1, hs * 0.12), mat=dark, radius=1)  # nose
    for x in (-hs * 0.45, hs * 0.45):
        _add("sphere", r, (x, hy - hs * 0.85, hz + hs * 0.3), (hs * 0.14, hs * 0.1, hs * 0.14), mat=dark, radius=1)
        ears = fx.get("ears", "point")
        if ears == "long":
            _add("sphere", r, (x * 0.8, hy, hz + hs * 1.6), (hs * 0.18, hs * 0.1, hs * 0.75), mat=body, radius=1)
        elif ears == "big":
            _add("sphere", r, (x * 2.2, hy + hs * 0.2, hz), (hs * 0.1, hs * 0.75, hs * 0.85), mat=body, radius=1)
        elif ears in ("round", "big_round"):
            _add("sphere", r, (x * 1.1, hy, hz + hs * 0.85), ((hs * 0.3 if ears == "round" else hs * 0.5),) * 3, mat=body, radius=1)
        elif ears == "flop":
            _add("sphere", r, (x * 1.5, hy, hz + hs * 0.2), (hs * 0.15, hs * 0.3, hs * 0.55), mat=_mat(f"{sp}_ear", tuple(c * 0.6 for c in col)), radius=1)
        else:
            _add("cone", r, (x * 1.0, hy, hz + hs * 0.95), (hs * 0.28, hs * 0.18, hs * 0.5), mat=body, radius1=1, depth=1)
    if fx.get("mane"):
        _add("sphere", r, (hx, hy + hs * 0.3, hz), (hs * 1.6, hs * 1.0, hs * 1.6), mat=_mat("mane", fx["mane"], 0.95), radius=1)
    if fx.get("trunk"):
        _add("cone", r, (hx, hy - hs * 1.3, hz - hs * 0.9), (hs * 0.3, hs * 0.3, hs * 1.6), rot=(-15, 0, 0), mat=body,
             radius1=1, radius2=0.5, depth=1)
        for x in (-hs * 0.4, hs * 0.4):
            _add("cone", r, (x, hy - hs * 1.1, hz - hs * 0.5), (0.06 * k, 0.06 * k, hs * 0.8), rot=(-70, 0, 0),
                 mat=_mat("tusk", (0.95, 0.92, 0.85), 0.3), radius1=1, depth=1)
    if fx.get("snout"):
        _add("cyl", r, (hx, hy - hs * 1.2, hz - hs * 0.1), (hs * 0.35, hs * 0.35, hs * 0.2), rot=(90, 0, 0),
             mat=_mat("snout", (0.95, 0.55, 0.6), 0.6), radius=1, depth=2)
    if fx.get("stripes"):
        sm = _mat(f"{sp}_stripe", fx["stripes"], 0.85)
        for i in range(9):
            _add("torus", r, (0, -L * 0.36 + i * L * 0.09, z), (bw * 1.02, bh * 0.55, 1), rot=(90, 0, 0), mat=sm,
                 major_radius=1, minor_radius=0.03)
    if fx.get("spots"):
        rnd = random.Random(sp)
        sm = _mat(f"{sp}_spot", col2, 0.85)
        for i in range(14):
            a = rnd.uniform(0, 6.28)
            _add("sphere", r, (math.cos(a) * bw * 0.95, rnd.uniform(-L * 0.4, L * 0.4), z + math.sin(a) * bh * 0.5),
                 (bw * 0.25, bw * 0.3, bw * 0.08), rot=(0, math.degrees(a) - 90, 0), mat=sm, radius=1)
    tl = fx.get("tail", 0.3) * k
    tail = _add("cyl", r, (0, L * 0.5 + tl * 0.4, z + bh * 0.2), (L * 0.025, L * 0.025, tl / 2), rot=(-55, 0, 0),
                mat=body, radius=1, depth=2)
    tail["anim"] = "sway"
    return r


def fish(p, name):
    sp = p.get("species", "goldfish")
    r = _root(name)
    spec = {"goldfish": ((1.0, 0.45, 0.05), 0.6), "shark": ((0.45, 0.5, 0.58), 3.5), "whale": ((0.2, 0.25, 0.35), 8.0),
            "dolphin": ((0.5, 0.58, 0.68), 2.5), "clownfish": ((1.0, 0.45, 0.05), 0.5)}.get(sp, ((1.0, 0.45, 0.05), 0.6))
    col, L = spec
    L = max(L, 0.6)
    body = _mat(f"{sp}_skin", col, 0.35)
    _add("sphere", r, (0, 0, L * 0.4), (L * 0.17, L / 2, L * 0.2), mat=body, radius=1)
    _add("cone", r, (0, L * 0.55, L * 0.4), (L * 0.02, L * 0.25, L * 0.25), rot=(0, 90, 0), mat=body, radius1=1, depth=0.4)
    _add("cone", r, (0, 0, L * 0.6), (L * 0.03, L * 0.12, L * 0.15), mat=body, radius1=1, depth=1)
    for x in (-L * 0.1, L * 0.1):
        _add("sphere", r, (x, -L * 0.36, L * 0.45), (L * 0.035,) * 3, mat=_mat("eye", (0.02, 0.02, 0.02), 0.1), radius=1)
    if sp == "clownfish":
        for y in (-0.15, 0.1):
            _add("torus", r, (0, y * L, L * 0.4), (L * 0.17, L * 0.2, 1), rot=(90, 0, 0), mat=_mat("white", (0.95, 0.95, 0.95)),
                 major_radius=1, minor_radius=0.12)
    if sp == "shark":
        _add("sphere", r, (0, -L * 0.3, L * 0.33), (L * 0.1, L * 0.06, L * 0.04), mat=_mat("belly", (0.9, 0.9, 0.92)), radius=1)
    r.children[0]["anim"] = "wobble"
    return r


def bird(p, name):
    sp = p.get("species", "parrot")
    cols = {"eagle": ((0.3, 0.18, 0.08), (0.95, 0.95, 0.95)), "parrot": ((0.1, 0.6, 0.15), (0.9, 0.1, 0.1)),
            "penguin": ((0.05, 0.05, 0.07), (0.95, 0.95, 0.95)), "pigeon": ((0.5, 0.52, 0.58), (0.45, 0.5, 0.55)),
            "owl": ((0.45, 0.3, 0.15), (0.85, 0.75, 0.55)), "chicken": ((0.95, 0.93, 0.9), (0.85, 0.1, 0.1))}
    c1, c2 = cols.get(sp, cols["parrot"])
    r = _root(name)
    body, head_c = _mat(f"{sp}_body", c1, 0.8), _mat(f"{sp}_head", c2 if sp in ("eagle", "parrot") else c1, 0.8)
    _add("sphere", r, (0, 0, 0.45), (0.25, 0.32, 0.35), mat=body, radius=1)
    if sp in ("penguin", "owl"):
        _add("sphere", r, (0, -0.12, 0.42), (0.18, 0.2, 0.28), mat=_mat(f"{sp}_belly", c2, 0.8), radius=1)
    _add("sphere", r, (0, -0.15, 0.85), (0.17, 0.17, 0.17), mat=head_c, radius=1)
    _add("cone", r, (0, -0.33, 0.82), (0.05, 0.05, 0.12), rot=(90, 0, 0), mat=_mat("beak", (0.95, 0.7, 0.1), 0.4), radius1=1, depth=1)
    for x in (-0.07, 0.07):
        _add("sphere", r, (x, -0.29, 0.9), (0.03,) * 3, mat=_mat("eye", (0.02, 0.02, 0.02), 0.1), radius=1)
        w = _add("sphere", r, (x * 4, 0.05, 0.5), (0.05, 0.28, 0.2), mat=body, radius=1)
        w["anim"] = "flap"
        _add("cyl", r, (x * 1.3, 0, 0.08), (0.015, 0.015, 0.08), mat=_mat("legs", (0.95, 0.6, 0.1)), radius=1, depth=2)
    if sp == "chicken":
        _add("sphere", r, (0, -0.12, 1.02), (0.04, 0.08, 0.06), mat=_mat("comb", (0.9, 0.1, 0.1)), radius=1)
    return r


def insect(p, name):
    sp = p.get("species", "spider")
    r = _root(name)
    col = {"spider": (0.08, 0.06, 0.05), "ant": (0.15, 0.05, 0.03), "bee": (0.95, 0.75, 0.1), "ladybug": (0.85, 0.05, 0.05)}.get(sp, (0.1, 0.1, 0.1))
    body = _mat(f"{sp}_body", col, 0.4)
    dark = _mat("insect_dark", (0.03, 0.03, 0.03), 0.4)
    _add("sphere", r, (0, 0.25, 0.3), (0.28, 0.35, 0.25), mat=body, radius=1)
    _add("sphere", r, (0, -0.2, 0.28), (0.18, 0.18, 0.16), mat=dark if sp != "ladybug" else dark, radius=1)
    legs = 8 if sp == "spider" else 6
    for i in range(legs):
        side = -1 if i % 2 else 1
        y = -0.15 + (i // 2) * 0.12
        leg = _add("cyl", r, (side * 0.35, y, 0.2), (0.02, 0.02, 0.22), rot=(0, side * 55, 0), mat=dark, radius=1, depth=2)
        leg["anim"] = "wobble"
    if sp == "bee":
        for y in (0.15, 0.35):
            _add("torus", r, (0, y, 0.3), (0.28, 0.25, 1), rot=(90, 0, 0), mat=dark, major_radius=1, minor_radius=0.08)
    if sp == "ladybug":
        for i in range(6):
            _add("sphere", r, ((i % 2 - 0.5) * 0.25, 0.1 + (i // 2) * 0.12, 0.5), (0.05, 0.05, 0.02), mat=dark, radius=1)
    for x in (-0.07, 0.07):
        _add("sphere", r, (x, -0.35, 0.34), (0.04,) * 3, mat=_mat("bug_eye", (0.9, 0.9, 0.9), 0.1), radius=1)
    return r


# ------------------------------------------------------------------ food, drinks, things
def food(p, name):
    kind = p.get("kind", "sandwich")
    r = _root(name)
    M_ = _mat
    if kind in ("sandwich", "burger"):
        bread = M_("bread", (0.85, 0.6, 0.3), 0.8)
        layers = [("lettuce", (0.3, 0.7, 0.15), 0.03), ("tomato", (0.85, 0.12, 0.08), 0.03), ("cheese", (1.0, 0.8, 0.2), 0.02)]
        layers.insert(0, ("meat", (0.45, 0.22, 0.12) if kind == "burger" else (0.9, 0.55, 0.55), 0.05))
        z = 0.0
        if kind == "burger":
            _add("cyl", r, (0, 0, 0.04), (0.25, 0.25, 0.04), mat=bread, radius=1, depth=2)
        else:
            _add("cube", r, (0, 0, 0.03), (0.22, 0.22, 0.03), mat=bread, bevel=0.02)
        z = 0.07
        for nm, col, th in layers:
            if kind == "burger":
                _add("cyl", r, (0, 0, z + th / 2), (0.27, 0.27, th / 2), mat=M_(nm, col, 0.6), radius=1, depth=2)
            else:
                _add("cube", r, (0, 0, z + th / 2), (0.235, 0.235, th / 2), mat=M_(nm, col, 0.6), bevel=0.01)
            z += th
        if kind == "burger":
            _add("sphere", r, (0, 0, z + 0.02), (0.25, 0.25, 0.14), mat=bread, radius=1)
        else:
            _add("cube", r, (0, 0, z + 0.03), (0.22, 0.22, 0.03), mat=bread, bevel=0.02)
        r.scale = (2, 2, 2)
    elif kind == "pizza":
        _add("cyl", r, (0, 0, 0.02), (0.6, 0.6, 0.02), mat=M_("crust", (0.85, 0.6, 0.3), 0.8), radius=1, depth=2)
        _add("cyl", r, (0, 0, 0.045), (0.55, 0.55, 0.008), mat=M_("cheese", (1.0, 0.8, 0.3), 0.6), radius=1, depth=2)
        rnd = random.Random(1)
        for i in range(12):
            a, d = rnd.uniform(0, 6.28), rnd.uniform(0, 0.45)
            _add("cyl", r, (math.cos(a) * d, math.sin(a) * d, 0.055), (0.06, 0.06, 0.006), mat=M_("pepperoni", (0.7, 0.1, 0.05)),
                 radius=1, depth=2)
    elif kind == "donut":
        _add("torus", r, (0, 0, 0.12), (1, 1, 1), mat=M_("dough", (0.85, 0.55, 0.25), 0.7), major_radius=0.25, minor_radius=0.12)
        _add("torus", r, (0, 0, 0.15), (1, 1, 0.8), mat=M_("icing", (0.95, 0.45, 0.65), 0.3), major_radius=0.25, minor_radius=0.11)
        r.scale = (2, 2, 2)
    elif kind == "cake":
        for k, (rad, col) in enumerate(((0.5, (0.95, 0.85, 0.75)), (0.38, (0.95, 0.6, 0.7)), (0.26, (0.95, 0.85, 0.75)))):
            _add("cyl", r, (0, 0, 0.15 + k * 0.28), (rad, rad, 0.14), mat=M_(f"cake{k}", col, 0.6), radius=1, depth=2)
        _add("cyl", r, (0, 0, 1.0), (0.02, 0.02, 0.1), mat=M_("candle", (0.3, 0.5, 1.0)), radius=1, depth=2)
        _add("sphere", r, (0, 0, 1.13), (0.03, 0.03, 0.05), mat=M_("flame", (1.0, 0.7, 0.2), emit=20), radius=1)
    elif kind == "banana":
        for i in range(8):
            a = math.radians(-50 + i * 14)
            _add("sphere", r, (0, math.sin(a) * 0.5, 0.2 + (1 - math.cos(a)) * 0.5), (0.09, 0.1, 0.09),
                 mat=M_("banana", (1.0, 0.85, 0.2), 0.6), radius=1)
    elif kind == "ice_cream":
        _add("cone", r, (0, 0, 0.3), (0.15, 0.15, 0.6), rot=(180, 0, 0), mat=M_("wafer", (0.85, 0.6, 0.3)), radius1=1, depth=1)
        _add("sphere", r, (0, 0, 0.65), (0.17, 0.17, 0.17), mat=M_("scoop", (0.95, 0.6, 0.7), 0.5), radius=1)
        r.scale = (2, 2, 2)
    elif kind == "egg":
        _add("sphere", r, (0, 0, 0.3), (0.22, 0.22, 0.3), mat=M_("egg", (0.95, 0.9, 0.8), 0.5), radius=1)
    elif kind == "cookie":
        _add("cyl", r, (0, 0, 0.04), (0.35, 0.35, 0.04), mat=M_("cookie", (0.8, 0.55, 0.3), 0.8), radius=1, depth=2)
        rnd = random.Random(2)
        for i in range(9):
            a, d = rnd.uniform(0, 6.28), rnd.uniform(0, 0.28)
            _add("sphere", r, (math.cos(a) * d, math.sin(a) * d, 0.08), (0.035,) * 3, mat=M_("choc", (0.2, 0.1, 0.05)), radius=1)
    else:   # apple
        _add("sphere", r, (0, 0, 0.3), (0.3, 0.3, 0.28), mat=M_("apple", (0.8, 0.05, 0.05), 0.35), radius=1)
        _add("cyl", r, (0, 0, 0.6), (0.015, 0.015, 0.06), mat=M_("stem", (0.3, 0.18, 0.08)), radius=1, depth=2)
        _add("sphere", r, (0.06, 0, 0.64), (0.07, 0.03, 0.015), mat=M_("leafy", (0.2, 0.6, 0.15)), radius=1)
    return r


def drink(p, name):
    kind = p.get("kind", "soda_can")
    r = _root(name)
    if kind == "coffee_cup":
        _add("cyl", r, (0, 0, 0.25), (0.2, 0.2, 0.25), mat=_mat("cup", (0.95, 0.95, 0.95), 0.3), radius=1, depth=2)
        _add("torus", r, (0.22, 0, 0.27), (1, 1, 1), rot=(90, 0, 0), mat=_mat("cup", (0.95, 0.95, 0.95), 0.3), major_radius=0.08, minor_radius=0.02)
        _add("cyl", r, (0, 0, 0.47), (0.18, 0.18, 0.01), mat=_mat("coffee", (0.25, 0.12, 0.05), 0.1), radius=1, depth=2)
    elif kind == "water_bottle":
        _add("cyl", r, (0, 0, 0.45), (0.12, 0.12, 0.45), mat=_mat("bottle", (0.7, 0.85, 1.0), 0.05, alpha=0.4), radius=1, depth=2)
        _add("cyl", r, (0, 0, 0.95), (0.05, 0.05, 0.05), mat=_mat("cap", (0.1, 0.3, 0.9)), radius=1, depth=2)
    elif kind == "glass_of_milk":
        _add("cyl", r, (0, 0, 0.3), (0.15, 0.15, 0.3), mat=_mat("milk", (0.97, 0.97, 0.95), 0.3), radius=1, depth=2)
    else:
        _add("cyl", r, (0, 0, 0.3), (0.12, 0.12, 0.3), mat=_mat("can", (0.85, 0.05, 0.05), 0.2, 0.6), radius=1, depth=2)
        _add("cyl", r, (0, 0, 0.61), (0.11, 0.11, 0.01), mat=_mat("lid", (0.8, 0.8, 0.82), 0.2, 1.0), radius=1, depth=2)
    r.scale = (2, 2, 2)
    return r


def laptop(p, name):
    r = _root(name)
    alu = _mat("aluminium", (0.75, 0.76, 0.78), 0.25, 0.8)
    _add("cube", r, (0, 0, 0.02), (0.35, 0.24, 0.02), mat=alu, bevel=0.01)
    _add("cube", r, (0, 0.24, 0.24), (0.35, 0.01, 0.22), rot=(-15, 0, 0), mat=alu, bevel=0.01)
    _add("cube", r, (0, 0.225, 0.24), (0.32, 0.002, 0.19), rot=(-15, 0, 0), mat=_mat("lscreen", (0.2, 0.5, 1.0), emit=2))
    _add("cube", r, (0, -0.02, 0.041), (0.3, 0.14, 0.002), mat=_mat("keys", (0.1, 0.1, 0.1)))
    r.scale = (2.5, 2.5, 2.5)
    return r


def robot(p, name):
    r = _root(name)
    metal = _mat("robot", (0.75, 0.78, 0.82), 0.3, 0.8)
    _add("cube", r, (0, 0, 0.9), (0.3, 0.2, 0.35), mat=metal, bevel=0.06)
    _add("cube", r, (0, 0, 1.45), (0.22, 0.2, 0.18), mat=metal, bevel=0.05)
    for x in (-0.09, 0.09):
        _add("sphere", r, (x, -0.2, 1.48), (0.05,) * 3, mat=_mat("robot_eye", (0.2, 0.8, 1.0), emit=8), radius=1)
        _add("cyl", r, (x * 1.3, 0, 0.3), (0.07, 0.07, 0.3), mat=metal, radius=1, depth=2)
    for x in (-0.38, 0.38):
        _add("cyl", r, (x, 0, 0.9), (0.06, 0.06, 0.3), mat=metal, radius=1, depth=2)
    _add("cyl", r, (0, 0, 1.7), (0.01, 0.01, 0.08), mat=metal, radius=1, depth=2)
    _add("sphere", r, (0, 0, 1.8), (0.04,) * 3, mat=_mat("antenna", (1.0, 0.2, 0.2), emit=6), radius=1)
    return r


def clock(p, name):
    r = _root(name)
    _add("cyl", r, (0, 0, 0.8), (0.75, 0.75, 0.06), rot=(90, 0, 0), mat=_mat("clockface", (0.97, 0.97, 0.95), 0.4), radius=1, depth=2)
    _add("torus", r, (0, -0.06, 0.8), (1, 1, 1), rot=(90, 0, 0), mat=_mat("clockrim", (0.2, 0.2, 0.22), 0.3, 0.6), major_radius=0.75, minor_radius=0.05)
    try:
        hh, mm = (int(x) for x in str(p.get("time", "10:10")).split(":"))
    except ValueError:
        hh, mm = 10, 10
    dark = _mat("hands", (0.05, 0.05, 0.05))
    for ang, ln in ((-(hh % 12 + mm / 60) * 30, 0.4), (-mm * 6, 0.6)):
        h = _add("cube", r, (0, -0.08, 0.8), (0.025, 0.01, ln / 2), mat=dark)
        h.rotation_euler = (0, math.radians(ang), 0)
        h.location = (math.sin(math.radians(-ang)) * ln / 2, -0.08, 0.8 + math.cos(math.radians(-ang)) * ln / 2)
    return r


def book(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 0.1), (0.3, 0.42, 0.1), mat=_mat("cover", _hex(p.get("color", "red"), (0.6, 0.1, 0.1)), 0.6), bevel=0.01)
    _add("cube", r, (0.01, 0, 0.1), (0.295, 0.41, 0.09), mat=_mat("pages", (0.95, 0.93, 0.85), 0.9))
    r.scale = (2, 2, 2)
    return r


def bomb(p, name):
    r = _root(name)
    _add("sphere", r, (0, 0, 0.5), (0.5, 0.5, 0.5), mat=_mat("bomb", (0.05, 0.05, 0.06), 0.3, 0.3), radius=1)
    _add("cyl", r, (0, 0, 1.02), (0.12, 0.12, 0.06), mat=_mat("bombcap", (0.3, 0.3, 0.32), 0.3, 0.8), radius=1, depth=2)
    _add("cyl", r, (0.05, 0, 1.18), (0.015, 0.015, 0.12), rot=(0, 20, 0), mat=_mat("fuse", (0.7, 0.6, 0.4)), radius=1, depth=2)
    s = _add("sphere", r, (0.1, 0, 1.32), (0.05,) * 3, mat=_mat("spark", (1.0, 0.7, 0.2), emit=25), radius=1)
    s["anim"] = "flicker"
    return r


def skeleton(p, name):
    r = _root(name)
    bone = _mat("bone", (0.93, 0.9, 0.82), 0.5)
    _add("sphere", r, (0, 0, 1.68), (0.1, 0.12, 0.13), mat=bone, radius=1)
    for x in (-0.04, 0.04):
        _add("sphere", r, (x, -0.1, 1.7), (0.025,) * 3, mat=_mat("socket", (0.02, 0.02, 0.02)), radius=1)
    _add("cyl", r, (0, 0, 1.2), (0.025, 0.025, 0.35), mat=bone, radius=1, depth=2)
    for k in range(6):
        _add("torus", r, (0, 0, 1.4 - k * 0.07), (1, 0.7, 1), mat=bone, major_radius=0.16 - k * 0.008, minor_radius=0.012)
    _add("torus", r, (0, 0, 0.88), (1, 0.6, 1), mat=bone, major_radius=0.14, minor_radius=0.03)
    for x in (-0.1, 0.1):
        _add("cyl", r, (x, 0, 0.45), (0.02, 0.02, 0.42), mat=bone, radius=1, depth=2)
    for x in (-0.22, 0.22):
        _add("cyl", r, (x, 0, 1.12), (0.018, 0.018, 0.3), mat=bone, radius=1, depth=2)
    return r


def lightbulb(p, name):
    r = _root(name)
    _add("sphere", r, (0, 0, 0.75), (0.35, 0.35, 0.4), mat=_mat("bulb", (1.0, 0.9, 0.5), 0.1, emit=6, alpha=0.7), radius=1)
    _add("cyl", r, (0, 0, 0.3), (0.15, 0.15, 0.15), mat=_mat("base", (0.7, 0.7, 0.72), 0.3, 1.0), radius=1, depth=2)
    return r


def atom(p, name):
    r = _root(name)
    _add("sphere", r, (0, 0, 1.0), (0.25, 0.25, 0.25), mat=_mat("nucleus", (1.0, 0.3, 0.2), 0.3, emit=2), radius=1)
    for k, rot in enumerate(((60, 0, 0), (-60, 0, 0), (0, 90, 0))):
        _add("torus", r, (0, 0, 1.0), (1, 1, 1), rot=rot, mat=_mat("orbit", (0.4, 0.7, 1.0), emit=3), major_radius=0.9, minor_radius=0.012)
        e = _add("sphere", r, (0.9 * math.cos(k * 2), 0.9 * math.sin(k * 2) * 0.5, 1.0 + 0.4 * (k - 1)), (0.07,) * 3,
                 mat=_mat("electron", (0.3, 0.8, 1.0), emit=8), radius=1)
        e["anim"] = "bob"
    return r


def dna(p, name):
    r = _root(name)
    a_m, b_m = _mat("dna_a", (0.2, 0.5, 1.0), 0.3, emit=1), _mat("dna_b", (1.0, 0.3, 0.5), 0.3, emit=1)
    for i in range(24):
        a = i * 0.45
        z = 0.15 + i * 0.12
        p1 = (math.cos(a) * 0.45, math.sin(a) * 0.45, z)
        p2 = (-p1[0], -p1[1], z)
        _add("sphere", r, p1, (0.07,) * 3, mat=a_m, radius=1)
        _add("sphere", r, p2, (0.07,) * 3, mat=b_m, radius=1)
        _add("cyl", r, (0, 0, z), (0.018, 0.018, 0.45), rot=(90, 0, math.degrees(a) + 90), mat=_mat("rung", (0.9, 0.9, 0.9)),
             radius=1, depth=2)
    return r


def virus(p, name):
    r = _root(name)
    _add("sphere", r, (0, 0, 0.8), (0.6, 0.6, 0.6), mat=_mat("virus", (0.6, 0.2, 0.25), 0.5), radius=1)
    for i in range(26):
        th, ph = math.acos(1 - 2 * (i + 0.5) / 26), math.pi * (1 + 5 ** 0.5) * i
        d = Vector((math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)))
        s = _add("cone", r, tuple(Vector((0, 0, 0.8)) + d * 0.72), (0.08, 0.08, 0.25), mat=_mat("spike", (0.9, 0.3, 0.2), 0.4),
                 radius1=1, depth=1)
        s.rotation_euler = Vector((0, 0, 1)).rotation_difference(d).to_euler()
    return r


def trophy(p, name):
    r = _root(name)
    gold = _mat("gold", (1.0, 0.7, 0.2), 0.2, 1.0)
    _add("cube", r, (0, 0, 0.1), (0.25, 0.25, 0.1), mat=_mat("plinth", (0.15, 0.1, 0.08), 0.4))
    _add("cyl", r, (0, 0, 0.4), (0.05, 0.05, 0.2), mat=gold, radius=1, depth=2)
    _add("cone", r, (0, 0, 0.85), (0.35, 0.35, 0.45), rot=(180, 0, 0), mat=gold, radius1=1, depth=1)
    for x in (-0.38, 0.38):
        _add("torus", r, (x, 0, 0.85), (1, 1, 1), rot=(90, 0, 0), mat=gold, major_radius=0.12, minor_radius=0.025)
    return r


def crown(p, name):
    r = _root(name)
    gold = _mat("gold", (1.0, 0.7, 0.2), 0.2, 1.0)
    _add("cyl", r, (0, 0, 0.2), (0.5, 0.5, 0.2), mat=gold, radius=1, depth=2)
    for i in range(8):
        a = i * math.pi / 4
        _add("cone", r, (math.cos(a) * 0.45, math.sin(a) * 0.45, 0.55), (0.12, 0.12, 0.3), mat=gold, radius1=1, depth=1)
        _add("sphere", r, (math.cos(a) * 0.5, math.sin(a) * 0.5, 0.25), (0.05,) * 3,
             mat=_mat(f"gem{i % 3}", [(0.9, 0.05, 0.1), (0.1, 0.3, 0.95), (0.1, 0.8, 0.3)][i % 3], 0.1), radius=1)
    return r


BUILDERS.update({"animal": animal, "fish": fish, "bird": bird, "insect": insect, "food": food, "drink": drink,
                 "laptop": laptop, "robot": robot, "clock": clock, "book": book, "bomb": bomb, "skeleton": skeleton,
                 "lightbulb": lightbulb, "atom": atom, "dna": dna, "virus": virus, "trophy": trophy, "crown": crown})


# ------------------------------------------------------------------ physics & tech props
def wall(p, name):
    r = _root(name)
    matk = p.get("material", "brick")
    w = max(1.0, min(6.0, float(p.get("width", 3) or 3)))
    if matk == "brick":
        mortar = _mat("mortar", (0.75, 0.72, 0.68), 0.9)
        _add("cube", r, (0, 0, 1.2), (w / 2, 0.1, 1.2), mat=mortar)
        rnd = random.Random(3)
        for row in range(16):
            off = 0.13 if row % 2 else 0
            x = -w / 2 + off
            while x < w / 2 - 0.05:
                bw = min(0.25, w / 2 - x)
                c = (0.55 + rnd.uniform(-0.06, 0.06), 0.22 + rnd.uniform(-0.04, 0.04), 0.14)
                _add("cube", r, (x + bw / 2, -0.005, 0.08 + row * 0.15), (bw / 2 - 0.006, 0.11, 0.07),
                     mat=_mat(f"brick{int(c[0] * 100)}", c, 0.9))
                x += bw
    else:
        col = {"concrete": (0.55, 0.55, 0.55), "wood": (0.5, 0.32, 0.16), "glass": (0.7, 0.85, 0.95),
               "metal": (0.6, 0.62, 0.65)}.get(matk, (0.55, 0.55, 0.55))
        _add("cube", r, (0, 0, 1.2), (w / 2, 0.1, 1.2), mat=_mat(f"wall_{matk}", col, 0.1 if matk == "glass" else 0.8,
                                                                  0.8 if matk == "metal" else 0, alpha=0.35 if matk == "glass" else 1))
    return r


def antenna(p, name):
    r = _root(name)
    steel = _mat("mast", (0.75, 0.2, 0.15), 0.5, 0.4)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        leg = _add("cyl", r, (math.cos(a) * 0.35, math.sin(a) * 0.35, 2.0), (0.03, 0.03, 2.05), rot=(0, 0, 0), mat=steel,
                   radius=1, depth=2)
        leg.rotation_euler = (math.radians(4.5) * math.sin(a), -math.radians(4.5) * math.cos(a), 0)
    for z in range(1, 8):
        _add("torus", r, (0, 0, z * 0.55), (1, 1, 1), mat=steel, major_radius=0.35 - z * 0.035, minor_radius=0.015)
    for a in (0, 2.1, 4.2):
        _add("cube", r, (math.cos(a) * 0.15, math.sin(a) * 0.15, 3.6), (0.05, 0.12, 0.35), rot=(0, 0, math.degrees(a)),
             mat=_mat("panel", (0.9, 0.9, 0.9), 0.4))
    s = _add("sphere", r, (0, 0, 4.15), (0.08,) * 3, mat=_mat("beacon", (1.0, 0.1, 0.05), emit=20), radius=1)
    s["anim"] = "flicker"
    return r


def speaker(p, name):
    r = _root(name)
    _add("cube", r, (0, 0, 0.6), (0.35, 0.3, 0.6), mat=_mat("cabinet", (0.08, 0.08, 0.09), 0.5), bevel=0.03)
    for z, rad in ((0.85, 0.25), (0.35, 0.13)):
        c = _add("cyl", r, (0, -0.3, z), (rad, rad, 0.03), rot=(90, 0, 0), mat=_mat("cone", (0.15, 0.15, 0.16), 0.7),
                 radius=1, depth=2)
        c["anim"] = "pulse"
    return r


def satellite(p, name):
    r = _root(name)
    gold = _mat("foil", (0.95, 0.7, 0.25), 0.3, 1.0)
    panel = _mat("solar", (0.05, 0.1, 0.35), 0.15, 0.6)
    _add("cube", r, (0, 0, 1.0), (0.3, 0.3, 0.35), mat=gold, bevel=0.02)
    for x in (-1.0, 1.0):
        _add("cube", r, (x, 0, 1.0), (0.6, 0.25, 0.01), mat=panel)
        _add("cyl", r, (x * 0.4, 0, 1.0), (0.015, 0.015, 0.1), rot=(0, 90, 0), mat=gold, radius=1, depth=2)
    _add("cone", r, (0, -0.4, 1.0), (0.3, 0.3, 0.12), rot=(-90, 0, 0), mat=_mat("dish", (0.92, 0.92, 0.92), 0.3),
         radius1=1, depth=1)
    return r


def magnet(p, name):
    r = _root(name)
    red, steel = _mat("magnet_red", (0.85, 0.08, 0.06), 0.4), _mat("magnet_tip", (0.8, 0.8, 0.82), 0.3, 1.0)
    bpy.ops.mesh.primitive_torus_add(major_radius=0.4, minor_radius=0.12, location=(0, 0, 0.9), rotation=(math.radians(90), 0, 0))
    t = bpy.context.active_object
    t.data.materials.append(red)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="DESELECT")
    bpy.ops.object.mode_set(mode="OBJECT")
    for v in t.data.vertices:
        v.select = v.co.y < -0.05            # open the ring at the bottom: a horseshoe
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")
    t.parent = r
    for x in (-0.4, 0.4):
        _add("cyl", r, (x, 0, 0.6), (0.12, 0.12, 0.3), mat=red, radius=1, depth=2)
        _add("cyl", r, (x, 0, 0.22), (0.125, 0.125, 0.08), mat=steel, radius=1, depth=2)
    return r


def battery(p, name):
    r = _root(name)
    _add("cyl", r, (0, 0, 0.5), (0.22, 0.22, 0.5), mat=_mat("batt", (0.1, 0.1, 0.1), 0.3), radius=1, depth=2)
    _add("cyl", r, (0, 0, 0.75), (0.225, 0.225, 0.25), mat=_mat("batt_top", (0.95, 0.6, 0.1), 0.3, 0.3), radius=1, depth=2)
    _add("cyl", r, (0, 0, 1.03), (0.07, 0.07, 0.03), mat=_mat("terminal", (0.8, 0.8, 0.82), 0.2, 1.0), radius=1, depth=2)
    return r


def sun_disc(p, name):
    r = _root(name)
    # high in the sky behind the scene, not in front of it
    _add("sphere", r, (0, 4.0, 6.5), (1.1, 1.1, 1.1), mat=_mat("sunball", (1.0, 0.75, 0.25), emit=25), radius=1)
    _add("sphere", r, (0, 4.0, 6.5), (1.5, 1.5, 1.5), mat=_mat("corona", (1.0, 0.55, 0.15), emit=4, alpha=0.25), radius=1)
    bpy.ops.object.light_add(type="POINT", location=(0, 2, 6))
    lt = bpy.context.active_object
    lt.data.energy, lt.data.color, lt.parent = 3000, (1.0, 0.85, 0.6), r
    return r


BUILDERS.update({"wall": wall, "antenna": antenna, "speaker": speaker, "satellite": satellite, "magnet": magnet,
                 "battery": battery, "sun_disc": sun_disc})


def build(kind: str, params: dict | None = None, name: str | None = None):
    """The object, or None when this catalogue has no such thing."""
    fn = BUILDERS.get(kind)
    if not fn:
        return None
    return fn(dict(params or {}), name or kind)

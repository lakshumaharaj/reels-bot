"""3D shot blocks: each script line becomes one Blender shot that SHOWS what the line says.

    python scripts/blender/shots3d.py plan.json SHOT_INDEX OUT_DIR [--samples 32] [--size 720x1280] [--only FRAME]

plan.json: {"fps": 24, "shots": [{"template": "freefall", "frames": 96, "params": {...}}, ...]}
Templates (params in brackets):
  ship_slip      Synaptic stands on a spaceship above Saturn, slips and falls off  [-]
  freefall       falling through Saturn's cloud bands: gas particles stream past  [density 0-1, heat 0-1, wind 0-1,
                 clouds 0-1, pose flail|skydive|scared|arms_up]
  diamond_rain   falling with sparkling diamonds raining all around  [heat 0-1]
  metal_sea      splashing into a shining sea of liquid metal  [heat 0-1]
  core_glow      sinking towards a blinding white-orange core  [-]
  planet_view    Saturn from space, Synaptic a tiny speck falling towards it  [wind 0-1]
  float_tub      Saturn floating in a giant bathtub, Synaptic sinking  [-]
  scene          ANY topic: a 3D set (space|city|lab|ocean|desert|kitchen|studio|forest|sky|body) + Synaptic acting a
                 list of poses + up to 3 drawn objects as cut-outs [objects: [{name, size, place, action}], poses,
                 camera wide|close|low|top|orbit, host true|false]
Every shot keyframes its own motion; renders portrait frames f_NNNN.jpg (Cycles, CPU, denoised).
"""
import json
import math
import os
import random
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import model3d as M  # noqa: E402
import synaptic3d as S  # noqa: E402


# ---------------------------------------------------------------- helpers
def mat(name, color, rough=0.5, emit=0.0, metal=0.0, alpha=1.0, transmission=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color[:3], 1)
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    return m


def emission_mat(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color[:3], 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def cloud_mat(name, color, opacity, scale=3.0, seed=0.0):
    """A soft, see-through cloud sheet: noise -> alpha, so layers of it read as gas bands."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Location"].default_value = (seed, seed * 1.7, 0)
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.45, 0.75
    mult = nt.nodes.new("ShaderNodeMath")
    mult.operation = "MULTIPLY"
    mult.inputs[1].default_value = opacity
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1)
    em.inputs["Strength"].default_value = 0.9
    df = nt.nodes.new("ShaderNodeBsdfDiffuse")
    df.inputs["Color"].default_value = (*color[:3], 1)
    add = nt.nodes.new("ShaderNodeAddShader")
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix = nt.nodes.new("ShaderNodeMixShader")
    L = nt.links.new
    L(tc.outputs["Object"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], nz.inputs["Vector"])
    L(nz.outputs["Fac"], ramp.inputs["Fac"])
    L(ramp.outputs["Color"], mult.inputs[0])
    L(mult.outputs[0], mix.inputs["Fac"])
    L(em.outputs[0], add.inputs[0])
    L(df.outputs[0], add.inputs[1])
    L(tr.outputs[0], mix.inputs[1])
    L(add.outputs[0], mix.inputs[2])
    L(mix.outputs[0], o.inputs["Surface"])
    m.blend_method = "BLEND" if hasattr(m, "blend_method") else None
    return m


def world(top, bottom, strength=1.0, stars=False):
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.0, (*bottom, 1)
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 1.0, (*top, 1)
    mr = nt.nodes.new("ShaderNodeMapRange")
    mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = -1, 1
    L = nt.links.new
    L(tc.outputs["Generated"], sep.inputs[0])
    L(sep.outputs["Z"], mr.inputs["Value"])
    L(mr.outputs["Result"], ramp.inputs["Fac"])
    col = ramp.outputs["Color"]
    if stars:
        vor = nt.nodes.new("ShaderNodeTexVoronoi")
        vor.inputs["Scale"].default_value = 260
        sr = nt.nodes.new("ShaderNodeValToRGB")
        sr.color_ramp.elements[0].color = (1, 1, 1, 1)
        sr.color_ramp.elements[1].position, sr.color_ramp.elements[1].color = 0.05, (0, 0, 0, 1)
        add = nt.nodes.new("ShaderNodeMix")
        add.data_type, add.blend_type = "RGBA", "ADD"
        add.inputs[0].default_value = 1
        L(tc.outputs["Generated"], vor.inputs["Vector"])
        L(vor.outputs["Distance"], sr.inputs["Fac"])
        L(col, add.inputs[6])
        L(sr.outputs["Color"], add.inputs[7])
        col = add.outputs[2]
    L(col, bg.inputs["Color"])
    L(bg.outputs[0], o.inputs["Surface"])


def light(kind, energy, color, rot, loc=(0, 0, 0), size=1.0):
    bpy.ops.object.light_add(type=kind, location=loc)
    lt = bpy.context.active_object
    lt.data.energy = energy
    lt.data.color = color
    lt.rotation_euler = tuple(math.radians(a) for a in rot)
    if kind == "AREA":
        lt.data.size = size
    return lt


def camera(loc, target, lens=35):
    bpy.ops.object.camera_add(location=loc)
    cam = bpy.context.active_object
    bpy.context.scene.camera = cam
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    tgt = bpy.data.objects.new("cam_target", None)
    bpy.context.scene.collection.objects.link(tgt)
    tgt.location = target
    c = cam.constraints.new("TRACK_TO")
    c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    return cam, tgt


def saturn(radius=6.0, loc=(0, 0, 0), tilt=(4, 16, 0)):
    """Banded gas giant + glowing rim + rings (same look as the planet_3d background)."""
    bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=radius, location=loc)
    p = bpy.context.active_object
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("saturn")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    wv = nt.nodes.new("ShaderNodeTexWave")
    wv.wave_type, wv.bands_direction = "BANDS", "Z"
    wv.inputs["Scale"].default_value = 0.9 * 3 / radius
    wv.inputs["Distortion"].default_value = 4
    wv.inputs["Detail"].default_value = 3
    r = nt.nodes.new("ShaderNodeValToRGB")
    pal = [(0.0, (0.45, 0.22, 0.08)), (0.3, (0.85, 0.55, 0.28)), (0.55, (0.95, 0.85, 0.65)), (0.8, (0.6, 0.3, 0.12)),
           (1.0, (0.3, 0.12, 0.05))]
    r.color_ramp.elements[0].position, r.color_ramp.elements[0].color = 0, (*pal[0][1], 1)
    r.color_ramp.elements[1].position, r.color_ramp.elements[1].color = 1, (*pal[-1][1], 1)
    for pos, c in pal[1:-1]:
        r.color_ramp.elements.new(pos).color = (*c, 1)
    nt.links.new(tc.outputs["Object"], wv.inputs["Vector"])
    nt.links.new(wv.outputs["Fac"], r.inputs["Fac"])
    nt.links.new(r.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.7
    p.data.materials.append(m)
    bpy.ops.mesh.primitive_circle_add(vertices=256, radius=radius * 2.05, fill_type="NGON", location=loc)
    ring = bpy.context.active_object
    rm = bpy.data.materials.new("rings")
    rm.use_nodes = True
    rn = rm.node_tree
    rn.nodes.clear()
    ro = rn.nodes.new("ShaderNodeOutputMaterial")
    rtc = rn.nodes.new("ShaderNodeTexCoord")
    mp = rn.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / (radius * 2.05),) * 3
    gr = rn.nodes.new("ShaderNodeTexGradient")
    gr.gradient_type = "SPHERICAL"
    rr = rn.nodes.new("ShaderNodeValToRGB")
    rr.color_ramp.elements[0].color = (0, 0, 0, 1)
    rr.color_ramp.elements[1].color = (0, 0, 0, 1)
    for pos, a in [(0.02, 0), (0.05, 0.9), (0.12, 0.6), (0.16, 0.0), (0.19, 0.85), (0.33, 0.7), (0.36, 0.0)]:
        rr.color_ramp.elements.new(pos).color = (a, a, a, 1)
    pb = rn.nodes.new("ShaderNodeBsdfPrincipled")
    pb.inputs["Base Color"].default_value = (0.9, 0.78, 0.6, 1)
    tr = rn.nodes.new("ShaderNodeBsdfTransparent")
    mx = rn.nodes.new("ShaderNodeMixShader")
    L = rn.links.new
    L(rtc.outputs["Object"], mp.inputs["Vector"])
    L(mp.outputs["Vector"], gr.inputs["Vector"])
    L(gr.outputs["Fac"], rr.inputs["Fac"])
    L(rr.outputs["Color"], mx.inputs["Fac"])
    L(tr.outputs[0], mx.inputs[1])
    L(pb.outputs[0], mx.inputs[2])
    L(mx.outputs[0], ro.inputs["Surface"])
    ring.data.materials.append(rm)
    for o in (p, ring):
        o.rotation_euler = tuple(math.radians(a) for a in tilt)
    return p, ring


def streaks(n, color, strength, area=8.0, length=1.6, speed=0.6, frames=96, seed=1, thick=0.012, center=(0, 0, 0)):
    """Thin glowing streaks rushing UP past the camera = the feeling of falling fast through gas."""
    rnd = random.Random(seed)
    m = emission_mat(f"streak{seed}", color, strength)
    objs = []
    for i in range(n):
        x, y = rnd.uniform(-area, area), rnd.uniform(-area * 0.6, area * 0.6)
        if abs(x) < 0.6 and abs(y) < 0.6:
            x += 1.2
        bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=thick * rnd.uniform(0.6, 1.6),
                                            depth=length * rnd.uniform(0.5, 1.5),
                                            location=(center[0] + x, center[1] + y, 0))
        o = bpy.context.active_object
        o.data.materials.append(m)
        z0 = rnd.uniform(-14, 6)
        o.location.z = center[2] + z0
        o.keyframe_insert("location", index=2, frame=0)
        o.location.z = center[2] + z0 + speed * frames
        o.keyframe_insert("location", index=2, frame=frames)
        objs.append(o)
    return objs


def particles(n, color, size, area, frames, speed, seed, emit=0.0, rough=0.6, center=(0, 0, 0), shape="ico"):
    """Gas / dust particles drifting up past the falling camera; more of them = thicker air."""
    rnd = random.Random(seed)
    m = mat(f"part{seed}", color, rough=rough, emit=emit)
    for i in range(n):
        if shape == "ico":
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=size * rnd.uniform(0.5, 1.6))
        else:
            bpy.ops.mesh.primitive_uv_sphere_add(segments=10, ring_count=6, radius=size * rnd.uniform(0.5, 1.6))
        o = bpy.context.active_object
        o.data.materials.append(m)
        x, y = rnd.uniform(-area, area), rnd.uniform(-area * 0.7, area * 0.7)
        z = rnd.uniform(-10, 4)
        o.location = (center[0] + x, center[1] + y, center[2] + z)
        o.keyframe_insert("location", frame=0)
        o.location.z += speed * frames
        o.location.x += rnd.uniform(-0.4, 0.4)
        o.keyframe_insert("location", frame=frames)
        o.rotation_euler = (rnd.random() * 6, rnd.random() * 6, 0)
        o.keyframe_insert("rotation_euler", frame=0)
        o.rotation_euler = (rnd.random() * 6, rnd.random() * 6, 3)
        o.keyframe_insert("rotation_euler", frame=frames)


def puff_mat(name, color, opacity):
    """A soft cloud ball: bright in the middle, see-through at the edges (layer weight), no volumes (fast)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.6
    inv = nt.nodes.new("ShaderNodeMath")
    inv.operation = "SUBTRACT"
    inv.inputs[0].default_value = 1.0
    pw = nt.nodes.new("ShaderNodeMath")
    pw.operation = "POWER"
    pw.inputs[1].default_value = 2.5
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    mul.inputs[1].default_value = opacity
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color[:3], 1)
    em.inputs["Strength"].default_value = 1.2
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mx = nt.nodes.new("ShaderNodeMixShader")
    L = nt.links.new
    L(lw.outputs["Facing"], inv.inputs[1])
    L(inv.outputs[0], pw.inputs[0])
    L(pw.outputs[0], mul.inputs[0])
    L(mul.outputs[0], mx.inputs["Fac"])
    L(tr.outputs[0], mx.inputs[1])
    L(em.outputs[0], mx.inputs[2])
    L(mx.outputs[0], o.inputs["Surface"])
    return m


def cloud_puffs(n, color, opacity, frames, speed, seed=0, spread=7.0):
    """Clouds rushing UP past the faller at different depths: near ones fly by big and fast."""
    rnd = random.Random(seed)
    m = puff_mat(f"puff{seed}", color, opacity)
    for i in range(n):
        r = rnd.uniform(0.8, 2.6)
        x = rnd.choice([-1, 1]) * rnd.uniform(1.2, spread)
        y = rnd.uniform(-2.5, spread)
        z0 = rnd.uniform(-16, -2)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r, location=(x, y, z0))
        o = bpy.context.active_object
        o.scale = (1.6, 1.2, 0.7)
        o.data.materials.append(m)
        bpy.ops.object.shade_smooth()
        o.keyframe_insert("location", frame=0)
        o.location.z = z0 + speed * frames * (1.4 if y < 0 else 1.0)
        o.keyframe_insert("location", frame=frames)


def cloud_layers(count, color, opacity, frames, speed, seed=0, gap=4.0, size=40):
    """Big horizontal cloud sheets the faller drops through (they rise past the camera)."""
    for i in range(count):
        bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, -6 - i * gap))
        o = bpy.context.active_object
        o.data.materials.append(cloud_mat(f"cl{seed}_{i}", color, opacity, scale=2.5 + i * 0.4, seed=seed * 10 + i))
        o.keyframe_insert("location", frame=0)
        o.location.z += speed * frames
        o.keyframe_insert("location", frame=frames)


def tumble(rig, frames, pose="flail", wobble=12, spin=25, z=0.0):
    """The falling host: centred, slowly turning, arms and legs flapping in the wind."""
    root = rig["root"]
    for f in range(0, frames + 1, 8):
        a = f / max(1, frames)
        root.location = (0.15 * math.sin(f * 0.21), 0.1 * math.cos(f * 0.17), z + 0.12 * math.sin(f * 0.3))
        root.rotation_euler = (math.radians(8 * math.sin(f * 0.15)), math.radians(spin * (a - 0.5)),
                               math.radians(10 * math.sin(f * 0.11)))
        root.keyframe_insert("location", frame=f)
        root.keyframe_insert("rotation_euler", frame=f)
        S.pose(rig, pose, frame=f, mirror_wobble=wobble * math.sin(f * 0.45))


# ---------------------------------------------------------------- templates
def t_ship_slip(n, p):
    world((0.02, 0.03, 0.08), (0.0, 0.0, 0.01), stars=True)
    saturn(radius=22, loc=(4, 40, -16))
    hull = mat("hull", (0.82, 0.84, 0.88), rough=0.25, metal=0.7)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.6, depth=9, location=(-1.0, 1.5, -1.6),
                                        rotation=(0, math.radians(90), math.radians(15)))
    ship = bpy.context.active_object
    ship.data.materials.append(hull)
    bpy.ops.object.shade_smooth()
    win = emission_mat("win", (0.5, 0.8, 1.0), 1.5)
    for k in range(4):
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.18, depth=0.1,
                                            location=(-4.2 + k * 1.2, -0.1, -1.0), rotation=(math.radians(90), 0, 0))
        bpy.context.active_object.data.materials.append(win)
    rig = S.build(helmet=True, location=(0.2, 0.6, 0.0))
    root = rig["root"]
    slip = int(n * 0.35)
    S.pose(rig, "stand", frame=0)
    S.pose(rig, "stand", frame=slip - 6)
    S.pose(rig, "arms_up", frame=slip + 4)
    S.pose(rig, "flail", frame=n)
    root.keyframe_insert("location", frame=0)
    root.keyframe_insert("location", frame=slip)
    root.location = (1.8, -0.5, -9.0)
    root.rotation_euler = (math.radians(-40), math.radians(30), math.radians(25))
    root.keyframe_insert("location", frame=n)
    root.keyframe_insert("rotation_euler", frame=n)
    root.rotation_euler = (0, 0, 0)
    root.keyframe_insert("rotation_euler", frame=slip)
    light("SUN", 4.5, (1.0, 0.93, 0.85), (55, -30, -50))
    light("AREA", 250, (0.4, 0.6, 1.0), (-60, 0, -150), loc=(-3, 3, 3), size=4)
    cam, tgt = camera((3.0, -6.5, 1.0), (0.3, 0.6, 0.2), lens=28)
    tgt.keyframe_insert("location", frame=slip)
    tgt.location = (1.2, -0.2, -5.5)
    tgt.keyframe_insert("location", frame=n)


def t_freefall(n, p):
    dens, heat, wind = float(p.get("density", 0.3)), float(p.get("heat", 0.2)), float(p.get("wind", 0.3))
    top = (0.55 - 0.35 * heat, 0.42 - 0.3 * heat, 0.25 - 0.2 * heat)
    bottom = (0.35 + 0.4 * heat, 0.18 + 0.05 * heat, 0.06)
    shade = 1.0 - 0.55 * dens   # thicker air = darker
    world(tuple(c * shade for c in top), tuple(c * shade for c in bottom), strength=1.0)
    rig = S.build(helmet=True)
    tumble(rig, n, pose=p.get("pose", "skydive"), wobble=10 + 20 * wind)
    gas = (0.95, 0.8 - 0.35 * heat, 0.55 - 0.4 * heat)
    # thin air: a few lone specks; thick air: a crowded swarm of glowing gas specks packed around him
    particles(int(15 + 520 * dens * dens), gas, 0.025 + 0.03 * dens, 3.2, n, speed=0.12 + 0.12 * (1 - dens), seed=3,
              emit=2.0 + 4.0 * heat, center=(0, 0, 0.8))
    streaks(int(12 + 70 * wind), (1.0, 0.95, 0.85), 4.0, area=3.5, frames=n, speed=0.35 + 0.45 * wind, seed=5,
            thick=0.008)
    if float(p.get("clouds", 0.6)) > 0:
        cloud_puffs(int(8 + 14 * dens), (0.98, 0.85 - 0.3 * heat, 0.62 - 0.35 * heat), 0.55 + 0.35 * dens, n,
                    speed=0.28, seed=7)
    # depth for thin air: far-off wisps drifting by and a glowing cloud deck far below (where he is heading)
    cloud_puffs(10, (1.0, 0.9 - 0.3 * heat, 0.7 - 0.4 * heat), 0.35, n, speed=0.12, seed=17, spread=16)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=60, location=(0, 0, -68))
    deck = bpy.context.active_object
    deck.scale = (1.4, 1.4, 0.35)
    deck.data.materials.append(puff_mat("deck", (1.0, 0.72 - 0.25 * heat, 0.4 - 0.25 * heat), 0.9))
    light("SUN", 3.5 - 2.0 * dens, (1.0, 0.85 - 0.3 * heat, 0.6 - 0.4 * heat), (40, -20, 30))
    light("AREA", 300 + 600 * heat, (1.0, 0.45, 0.15), (180, 0, 0), loc=(0, 0, -4), size=8)   # glow from below
    cam, tgt = camera((0.6, -4.4, 1.2), (0, 0, 0.8), lens=30)   # level with him: clouds pass above and below
    cam.keyframe_insert("location", frame=0)
    cam.location = (1.1, -3.7, 1.0)
    cam.keyframe_insert("location", frame=n)


def t_diamond_rain(n, p):
    t_freefall(n, {"density": 0.6, "heat": float(p.get("heat", 0.5)), "wind": 0.2, "clouds": 0.0, "pose": "arms_up"})
    rnd = random.Random(11)
    dm = mat("diamond", (0.9, 0.97, 1.0), rough=0.0, transmission=1.0, emit=0.6)
    for i in range(70):
        bpy.ops.mesh.primitive_cone_add(vertices=8, radius1=0.12, radius2=0.0, depth=0.18,
                                        location=(rnd.uniform(-3, 3), rnd.uniform(-1.5, 2.5), rnd.uniform(-2, 7)))
        o = bpy.context.active_object
        o.data.materials.append(dm)
        o.keyframe_insert("location", frame=0)
        o.location.z -= rnd.uniform(4, 9)
        o.rotation_euler = (rnd.random() * 6, rnd.random() * 6, rnd.random() * 6)
        o.keyframe_insert("location", frame=n)
        o.keyframe_insert("rotation_euler", frame=n)


def t_metal_sea(n, p):
    world((0.10, 0.025, 0.01), (0.75, 0.75, 0.8), strength=1.3)   # dark red sky, pale horizon: mercury-like sea
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 0, -0.2))
    sea = bpy.context.active_object
    oc = sea.modifiers.new("ocean", "OCEAN")
    oc.size, oc.spatial_size, oc.resolution, oc.wave_scale = 1.0, 30, 10, 0.6
    oc.keyframe_insert("time", frame=0)
    oc.time = 3.0
    oc.keyframe_insert("time", frame=n)
    sea.data.materials.append(mat("metal", (0.95, 0.95, 0.98), rough=0.03, metal=1.0))
    rig = S.build(helmet=True, location=(0, 0, 2.6))
    root = rig["root"]
    hit = int(n * 0.35)
    S.pose(rig, "flail", frame=0)
    S.pose(rig, "scared", frame=hit)
    S.pose(rig, "swim", frame=n)
    root.keyframe_insert("location", frame=0)
    root.location = (0, 0, -0.9)
    root.keyframe_insert("location", frame=hit)
    root.location = (0.2, 0, -1.05)
    root.keyframe_insert("location", frame=n)
    rnd = random.Random(2)   # metal splash droplets
    dm = mat("drop", (0.95, 0.95, 1.0), rough=0.05, metal=1.0)
    for i in range(40):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=8, radius=rnd.uniform(0.03, 0.09), location=(0, 0, -0.2))
        o = bpy.context.active_object
        o.data.materials.append(dm)
        o.scale = (0.01, 0.01, 0.01)
        o.keyframe_insert("scale", frame=hit - 1)
        o.keyframe_insert("location", frame=hit - 1)
        o.scale = (1, 1, 1)
        a, r = rnd.uniform(0, 6.28), rnd.uniform(0.4, 1.6)
        o.location = (r * math.cos(a), r * math.sin(a), rnd.uniform(0.6, 1.8))
        o.keyframe_insert("scale", frame=hit)
        o.keyframe_insert("location", frame=hit + 8)
        o.location.z = -0.3
        o.keyframe_insert("location", frame=min(n, hit + 22))
    light("SUN", 3, (1.0, 0.7, 0.4), (35, 0, 40))
    light("AREA", 800, (1.0, 0.5, 0.2), (180, 0, 0), loc=(0, 0, -3), size=10)
    camera((2.0, -6.0, 0.7), (0, 0, 0.2), lens=30)


def t_core_glow(n, p):
    world((0.4, 0.12, 0.03), (1.0, 0.75, 0.4), strength=1.2)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=6, location=(0, 0, -10))
    core = bpy.context.active_object
    core.data.materials.append(emission_mat("core", (1.0, 0.8, 0.5), 8))
    rig = S.build(helmet=True)
    tumble(rig, n, pose="scared", wobble=6, spin=10)
    particles(220, (1.0, 0.6, 0.2), 0.05, 6, n, speed=0.25, seed=9, emit=6)
    light("AREA", 2500, (1.0, 0.7, 0.35), (180, 0, 0), loc=(0, 0, -3), size=6)
    light("AREA", 150, (0.3, 0.5, 1.0), (60, 0, 160), loc=(0, 3, 3), size=3)
    cam, _ = camera((0.8, -4.2, 2.2), (0, 0, 0.3), lens=26)


def t_planet_view(n, p):
    world((0.02, 0.03, 0.08), (0.0, 0.0, 0.01), stars=True)
    saturn(radius=6, loc=(0, 6, -9))
    rig = S.build(helmet=True, location=(0, -6, 3))
    for k in ("root",):
        rig[k].scale = (0.35, 0.35, 0.35)
    root = rig["root"]
    root.keyframe_insert("location", frame=0)
    root.location = (0.4, -2.5, -0.5)
    root.keyframe_insert("location", frame=n)
    S.pose(rig, "skydive", frame=0)
    streaks(int(30 * float(p.get("wind", 0.4))), (0.9, 0.85, 0.7), 2.0, area=10, frames=n, speed=0.4, seed=4,
            center=(0, -2, 0))
    light("SUN", 4.5, (1.0, 0.93, 0.85), (60, -35, -60))
    camera((0, -18, 4), (0, 0, -3), lens=32)


def t_float_tub(n, p):
    world((0.12, 0.16, 0.28), (0.03, 0.04, 0.08), stars=True)
    tub = mat("tub", (0.95, 0.95, 0.97), rough=0.15)
    bpy.ops.mesh.primitive_cube_add(size=2, location=(0, 0, -2))
    t = bpy.context.active_object
    t.scale = (11, 6, 2.2)
    sol = t.modifiers.new("shell", "SOLIDIFY")
    sol.thickness = 0.15
    sub = t.modifiers.new("soft", "SUBSURF")
    sub.levels = sub.render_levels = 2
    t.data.materials.append(tub)
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, -0.6))
    w = bpy.context.active_object
    w.scale = (10.6, 5.6, 1)
    oc = w.modifiers.new("ripple", "OCEAN")
    oc.size, oc.spatial_size, oc.resolution, oc.wave_scale = 0.4, 20, 8, 0.15
    w.data.materials.append(mat("water", (0.35, 0.65, 0.95), rough=0.02, transmission=0.85))
    pl, ring = saturn(radius=2.6, loc=(1.2, 0.5, -0.2))
    for o in (pl, ring):
        o.keyframe_insert("location", frame=0)
        o.location.z += 0.25
        o.keyframe_insert("location", frame=n)
    rig = S.build(helmet=True, location=(-3.5, -1.2, 0.2))
    rig["root"].scale = (0.5, 0.5, 0.5)
    S.pose(rig, "arms_up", frame=0)
    S.pose(rig, "scared", frame=n)
    rig["root"].keyframe_insert("location", frame=0)
    rig["root"].location.z = -1.1
    rig["root"].keyframe_insert("location", frame=n)
    light("SUN", 3, (1.0, 0.95, 0.88), (50, -20, -40))
    light("AREA", 300, (0.5, 0.7, 1.0), (-60, 0, -150), loc=(-4, 4, 5), size=6)
    camera((0, -16, 6), (0, 0, -0.8), lens=30)


TEMPLATES = {"ship_slip": t_ship_slip, "freefall": t_freefall, "diamond_rain": t_diamond_rain,
             "metal_sea": t_metal_sea, "core_glow": t_core_glow, "planet_view": t_planet_view,
             "float_tub": t_float_tub}


def main():
    a = sys.argv[1:]
    plan, idx, out = json.load(open(a[0])), int(a[1]), a[2]
    opt = {a[i].lstrip("-"): a[i + 1] for i in range(3, len(a) - 1, 2)}
    shot = plan["shots"][idx]
    n = int(shot["frames"])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"   # steady falls; poses ease via tumble
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = int(opt.get("samples", 32))
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 6
    W, H = (int(x) for x in opt.get("size", "720x1280").split("x"))
    sc.render.resolution_x, sc.render.resolution_y = W, H
    sc.render.fps = int(plan.get("fps", 24))
    sc.render.image_settings.file_format = "JPEG"
    sc.render.image_settings.quality = 92
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"
    sc.render.use_motion_blur = opt.get("blur", "1") == "1"
    sc.render.motion_blur_shutter = 0.4
    params = dict(shot.get("params") or {})
    params["_cutouts"] = os.path.join(os.path.dirname(os.path.abspath(a[0])), "cutouts")
    params["_models"] = plan.get("models") or {}
    TEMPLATES[shot["template"]](n, params)
    os.makedirs(out, exist_ok=True)
    frames = [int(opt["only"])] if "only" in opt else range(int(opt.get("start", 0)), int(opt.get("end", n)))
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = f"{out}/f_{f:04d}.jpg"
        bpy.ops.render.render(write_still=True)
    print(f"[shots3d] shot {idx} ({shot['template']}): rendered {len(list(frames))} frame(s)")



# ---------------------------------------------------------------- generic sets + cut-out objects (any topic)
def _ground(color, rough=0.8, size=200, z=0.0, noise=0.0):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(0, 0, z))
    g = bpy.context.active_object
    if noise:
        sub = g.modifiers.new("sub", "SUBSURF")
        sub.subdivision_type, sub.levels, sub.render_levels = "SIMPLE", 6, 6
        tex = bpy.data.textures.new("dunes", "CLOUDS")
        tex.noise_scale = 6
        d = g.modifiers.new("disp", "DISPLACE")
        d.texture, d.strength = tex, noise
    g.data.materials.append(mat("ground", color, rough=rough))
    return g


def _box(loc, scale, m):
    bpy.ops.mesh.primitive_cube_add(size=2, location=loc)
    b = bpy.context.active_object
    b.scale = scale
    b.data.materials.append(m)
    return b


def set_space(rnd):
    world((0.03, 0.03, 0.09), (0.0, 0.0, 0.02), stars=True)
    saturn(radius=9, loc=(-6, 40, 4))
    light("SUN", 4, (1.0, 0.93, 0.85), (55, -30, -50))


def set_city(rnd):
    world((0.02, 0.03, 0.10), (0.25, 0.12, 0.30), strength=0.9, stars=True)
    _ground((0.05, 0.05, 0.07), rough=0.3)
    wall = mat("bldg", (0.08, 0.09, 0.13), rough=0.6)
    win = emission_mat("cwin", (1.0, 0.8, 0.45), 3.0)
    for i in range(26):
        x, y = rnd.uniform(-22, 22), rnd.uniform(8, 40)
        h = rnd.uniform(3, 14)
        _box((x, y, h), (rnd.uniform(1, 2.2), rnd.uniform(1, 2.2), h), wall)
        for k in range(int(h)):
            if rnd.random() < 0.55:
                _box((x + rnd.uniform(-0.6, 0.6), y - 2.25, 1 + k * 1.8), (0.25, 0.05, 0.35), win)
    light("AREA", 600, (0.6, 0.4, 1.0), (60, 0, 180), loc=(0, 10, 12), size=20)


def set_lab(rnd):
    world((0.04, 0.08, 0.12), (0.02, 0.03, 0.05), strength=0.6)
    _ground((0.12, 0.14, 0.18), rough=0.25)
    _box((0, 9, 6), (20, 0.2, 6), mat("wall", (0.07, 0.1, 0.14), rough=0.6))
    glow = emission_mat("labglow", (0.3, 0.9, 1.0), 6)
    for x in range(-12, 13, 3):
        _box((x, 8.7, 6), (0.03, 0.03, 6), glow)
    desk = mat("desk", (0.85, 0.87, 0.9), rough=0.3, metal=0.3)
    _box((-4.5, 3, 0.9), (1.6, 0.8, 0.05), desk)
    for i in range(5):
        bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=0.6, location=(-5.5 + i * 0.5, 3, 1.25))
        bpy.context.active_object.data.materials.append(
            emission_mat(f"tube{i}", [(0.2, 1, 0.4), (1, 0.3, 0.6), (0.3, 0.6, 1), (1, 0.8, 0.2), (0.6, 0.3, 1)][i], 4))


def set_ocean(rnd):
    world((0.15, 0.45, 0.85), (0.75, 0.88, 1.0), strength=1.1)
    bpy.ops.mesh.primitive_plane_add(size=120, location=(0, 0, -0.1))
    sea = bpy.context.active_object
    oc = sea.modifiers.new("ocean", "OCEAN")
    oc.size, oc.spatial_size, oc.resolution, oc.wave_scale = 1.0, 40, 10, 0.5
    sea.data.materials.append(mat("sea", (0.05, 0.3, 0.5), rough=0.05, transmission=0.3))
    light("SUN", 4, (1.0, 0.95, 0.85), (50, 0, 30))


def set_desert(rnd):
    world((0.15, 0.45, 0.95), (1.0, 0.7, 0.4), strength=1.2)
    _ground((0.85, 0.62, 0.35), rough=0.95, noise=1.5)
    light("SUN", 5, (1.0, 0.9, 0.75), (60, 0, 40))


def set_kitchen(rnd):
    world((0.9, 0.88, 0.85), (0.6, 0.58, 0.55), strength=0.8)
    _ground((0.85, 0.85, 0.82), rough=0.3)
    _box((0, 6, 5), (14, 0.2, 5), mat("tiles", (0.75, 0.88, 0.9), rough=0.2))
    _box((0, 4.6, 0.95), (8, 1.2, 0.95), mat("counter", (0.9, 0.9, 0.92), rough=0.15))
    _box((0, 4.6, 1.95), (8.1, 1.25, 0.06), mat("top", (0.25, 0.2, 0.18), rough=0.2))
    light("AREA", 800, (1.0, 0.95, 0.9), (0, 0, 0), loc=(0, 0, 7), size=8)


def set_studio(rnd, color=(0.10, 0.12, 0.30)):
    """An endless curved backdrop with coloured rim lights: works for ANY line (the premium default)."""
    world((0.02, 0.02, 0.04), (0.02, 0.02, 0.04), strength=0.3)
    bpy.ops.mesh.primitive_plane_add(size=60, location=(0, 6, 0))
    bd = bpy.context.active_object
    bd.data.materials.append(mat("cyc", color, rough=0.7))
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.object.mode_set(mode="OBJECT")
    _ground(color, rough=0.6)
    _box((0, 14, 15), (40, 0.2, 15), mat("cycwall", color, rough=0.7))
    light("AREA", 900, (1.0, 0.6, 0.3), (60, 0, 140), loc=(5, 4, 5), size=4)
    light("AREA", 900, (0.3, 0.6, 1.0), (60, 0, -140), loc=(-5, 4, 5), size=4)


def set_forest(rnd):
    world((0.45, 0.7, 0.95), (0.9, 0.95, 1.0), strength=1.0)
    _ground((0.18, 0.4, 0.12), rough=0.9, noise=0.6)
    leaf, bark = mat("leaf", (0.12, 0.45, 0.15), rough=0.8), mat("bark", (0.3, 0.18, 0.08))
    for i in range(30):
        x, y = rnd.uniform(-18, 18), rnd.uniform(4, 35)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.25, depth=2, location=(x, y, 1))
        bpy.context.active_object.data.materials.append(bark)
        h = rnd.uniform(3, 6)
        bpy.ops.mesh.primitive_cone_add(radius1=rnd.uniform(1.2, 2), depth=h, location=(x, y, 2 + h / 2))
        bpy.context.active_object.data.materials.append(leaf)
    light("SUN", 4, (1.0, 0.95, 0.85), (50, 0, 40))


def set_sky(rnd):
    world((0.25, 0.55, 0.95), (0.85, 0.92, 1.0), strength=1.1)
    cloud_puffs(18, (1.0, 1.0, 1.0), 0.8, 96, speed=0.05, seed=rnd.randint(0, 99), spread=14)
    light("SUN", 4, (1.0, 0.96, 0.9), (50, 0, 30))


def set_body(rnd):
    """Inside the human body: a glowing pink-red tunnel."""
    world((0.3, 0.02, 0.05), (0.1, 0.0, 0.02), strength=0.5)
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=4, depth=80, location=(0, 20, 2), rotation=(math.radians(90), 0, 0))
    t = bpy.context.active_object
    sub = t.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = 2
    tex = bpy.data.textures.new("flesh", "CLOUDS")
    tex.noise_scale = 1.5
    d = t.modifiers.new("disp", "DISPLACE")
    d.texture, d.strength = tex, 0.6
    t.data.materials.append(mat("flesh", (0.75, 0.15, 0.2), rough=0.35, emit=0.15))
    for i in range(14):
        bpy.ops.mesh.primitive_torus_add(major_radius=0.35, minor_radius=0.14,
                                         location=(rnd.uniform(-2.5, 2.5), rnd.uniform(2, 30), rnd.uniform(0, 4)))
        bpy.context.active_object.data.materials.append(mat(f"cell{i}", (0.85, 0.1, 0.12), rough=0.3))
    light("POINT", 800, (1.0, 0.6, 0.6), (0, 0, 0), loc=(0, -2, 3))


SETS = {"space": set_space, "city": set_city, "lab": set_lab, "ocean": set_ocean, "desert": set_desert,
        "kitchen": set_kitchen, "studio": set_studio, "forest": set_forest, "sky": set_sky, "body": set_body}
# portrait frame: things are arranged in DEPTH (front / middle / back), not spread sideways
PLACES = {"left": (-0.75, 0.9), "right": (0.75, 0.7), "center": (0.05, 1.6), "behind": (0.25, 4.5), "above": (0.3, 1.4)}


def cutout(path, height, loc, cam):
    """A drawn object as a standing paper cut-out in 3D (alpha image, lit, always turned to the camera)."""
    img = bpy.data.images.load(path)
    w, h = img.size
    bpy.ops.mesh.primitive_plane_add(size=1, location=loc)
    o = bpy.context.active_object
    o.scale = (height * w / max(1, h), height, 1)
    o.rotation_euler = (math.radians(90), 0, 0)
    m = bpy.data.materials.new(os.path.basename(path))
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    tx = nt.nodes.new("ShaderNodeTexImage")
    tx.image = img
    nt.links.new(tx.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(tx.outputs["Alpha"], b.inputs["Alpha"])
    nt.links.new(tx.outputs["Color"], b.inputs["Emission Color"])
    b.inputs["Emission Strength"].default_value = 0.35
    b.inputs["Roughness"].default_value = 0.6
    o.data.materials.append(m)
    c = o.constraints.new("TRACK_TO")      # billboard: faces the camera
    c.target, c.track_axis, c.up_axis = cam, "TRACK_Z", "UP_Y"
    return o


def t_scene(n, p):
    """Generic shot: a 3D set + Synaptic acting + up to 3 drawn objects doing what the line says."""
    rnd = random.Random(hash(json.dumps(p, sort_keys=True)) % 9999)
    SETS.get(p.get("set"), set_studio)(rnd)
    host = p.get("host", True)
    hx = -0.55 if p.get("objects") else 0.0
    rig = None
    if host:
        rig = S.build(helmet=p.get("set") == "space", location=(hx, 0, 0))
        S.act(rig, [x for x in (p.get("poses") or ["stand", "present"]) if x in S.POSES], n, wobble=4)
    shot = p.get("camera", "wide")
    cams = {"wide": ((0.7, -6.8, 1.9), (0.1, 1.2, 1.2), 28), "close": ((0.4, -3.2, 1.5), (hx, 0, 1.25), 38),
            "low": ((0.6, -5.2, 0.35), (0.1, 1.0, 1.6), 24), "top": ((0.3, -4.2, 6.0), (0.1, 1.0, 0.5), 28),
            "orbit": ((3.8, -5.8, 2.2), (0.1, 1.0, 1.1), 28)}
    loc, tgt, lens = cams.get(shot, cams["wide"])
    cam, t = camera(loc, tgt, lens=lens)
    cam.keyframe_insert("location", frame=0)            # every shot moves: a slow push-in (orbit: a half circle)
    if shot == "orbit":
        cam.location = (-4.5, -5.5, 2.4)
    else:
        cam.location = (loc[0] * 0.85, loc[1] * 0.86, loc[2])
    cam.keyframe_insert("location", frame=n)
    light("AREA", 400, (1.0, 0.95, 0.9), (55, 0, 25), loc=(3, -4, 5), size=4)   # key light on the host
    light("AREA", 300, (0.5, 0.7, 1.0), (-60, 0, -150), loc=(-3, 3, 3), size=3)  # rim light
    cut_dir, models = p.get("_cutouts", ""), p.get("_models") or {}
    for k, ob in enumerate((p.get("objects") or [])[:3]):
        name = ob.get("name")
        px, py = PLACES.get(ob.get("place", "right"), PLACES["right"])
        size = max(0.3, min(6.0, float(ob.get("size", 1.2))))
        real = name in models and models[name].get("real")
        o = None
        if real:             # a real 3D scan (Poly Haven / NASA)
            import assets3d
            o = assets3d.import_model(real["source"], real["id"], size, name)
        if o is not None or (name in models and not real):   # a 3D model from the 3D object library
            if o is None:
                o = M.build(models[name], name)
                k3 = size / M.bounds(models[name])
                o.scale = (k3, k3, k3)
            base = (px + k * 0.3, py + k * 0.4, 1.6 if ob.get("place") == "above" else 0)
            o.location = base
            o.rotation_euler = (0, 0, math.radians(-20))
            M.animate(o, n)
            bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
            o.keyframe_insert("rotation_euler", frame=0)       # a slow turn so its 3D shape reads
            o.rotation_euler = (0, 0, math.radians(15 if ob.get("action") != "spin" else 340))
            o.keyframe_insert("rotation_euler", frame=n)
            if ob.get("action") in ("hold", "eat") and rig:   # in his hand: it moves with his arm
                o.location = (0, 0, 0)
                if real:      # imported at `size`: shrink to a hand-held 0.35 m
                    o.scale = tuple(x * min(1.0, 0.35 / size) for x in o.scale)
                else:
                    o.scale = tuple(min(x, 0.35 / M.bounds(models[name])) for x in o.scale)
                o.parent = rig["grip_r"]
                S.act(rig, ["hold", "eat" if ob["action"] == "eat" else "hold"], n)
                if ob["action"] == "eat":   # bites: it gets smaller with every bite
                    o.keyframe_insert("scale", frame=int(n * 0.4))
                    o.scale = tuple(x * 0.6 for x in o.scale)
                    o.keyframe_insert("scale", frame=n)
            elif ob.get("action") == "stack":   # drops onto the pile in the middle (a sandwich layer by layer)
                o.location = (0.1, 1.0, 3 + k * 0.5)
                o.keyframe_insert("location", frame=int(n * k / 4))
                o.location = (0.1, 1.0, 0.75 + k * size * 0.25)
                o.keyframe_insert("location", frame=min(n, int(n * k / 4) + 12))
            else:
                _act3d(o, ob.get("action", "appear"), base, n)
            bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"
            continue
        path = os.path.join(cut_dir, f"{name}.png")
        if not os.path.exists(path):
            continue
        base = (px + k * 0.3, py + k * 0.4, size / 2 + (1.6 if ob.get("place") == "above" else 0))
        o = cutout(path, size, base, cam)
        act = ob.get("action", "appear")
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "BEZIER"
        if act in ("appear", "grow"):
            o.scale = (o.scale[0] * (0.01 if act == "appear" else 0.3), o.scale[1] * (0.01 if act == "appear" else 0.3), 1)
            o.keyframe_insert("scale", frame=0)
            o.scale = (size * o.scale[0] / max(1e-6, o.scale[1]), size, 1)
            o.keyframe_insert("scale", frame=min(n, 14 if act == "appear" else n))
        elif act == "shrink":
            o.keyframe_insert("scale", frame=0)
            o.scale = (o.scale[0] * 0.25, o.scale[1] * 0.25, 1)
            o.keyframe_insert("scale", frame=n)
        elif act == "fall":
            o.location.z = base[2] + 6
            o.keyframe_insert("location", frame=0)
            o.location.z = base[2]
            o.keyframe_insert("location", frame=min(n, 18))
        elif act in ("float", "spin"):
            for f in range(0, n + 1, 12):
                o.location.z = base[2] + 0.15 * math.sin(f * 0.2)
                o.keyframe_insert("location", index=2, frame=f)
        elif act == "approach":
            o.location.y = base[1] + 8
            o.keyframe_insert("location", frame=0)
            o.location.y = base[1]
            o.keyframe_insert("location", frame=n)
        bpy.context.preferences.edit.keyframe_new_interpolation_type = "LINEAR"


def _act3d(o, act, base, n):
    """What a 3D object does during the line: appear (pops in), grow, shrink, fall, float, approach, spin."""
    s0 = tuple(o.scale)
    if act in ("appear", "grow"):
        o.scale = tuple(x * (0.01 if act == "appear" else 0.35) for x in s0)
        o.keyframe_insert("scale", frame=0)
        o.scale = s0
        o.keyframe_insert("scale", frame=min(n, 12) if act == "appear" else n)
    elif act == "shrink":
        o.keyframe_insert("scale", frame=0)
        o.scale = tuple(x * 0.25 for x in s0)
        o.keyframe_insert("scale", frame=n)
    elif act == "fall":
        o.location.z = base[2] + 6
        o.keyframe_insert("location", frame=0)
        o.location.z = base[2]
        o.keyframe_insert("location", frame=min(n, 16))
    elif act == "float":
        for f in range(0, n + 1, 12):
            o.location.z = base[2] + 0.5 + 0.2 * math.sin(f * 0.2)
            o.keyframe_insert("location", index=2, frame=f)
    elif act == "approach":
        o.location.y = base[1] + 9
        o.keyframe_insert("location", frame=0)
        o.location.y = base[1]
        o.keyframe_insert("location", frame=n)


TEMPLATES["scene"] = t_scene


def t_world(n, p):
    """The 3D maker: any line as a realistic scene (real-photo places, scanned or library objects, actions,
    force arrows and effects, follow camera). See maker3d.py."""
    import maker3d
    maker3d.build_world(n, p)


TEMPLATES["world"] = t_world


if __name__ == "__main__":
    main()

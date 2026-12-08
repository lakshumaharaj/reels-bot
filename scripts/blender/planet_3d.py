"""Blender scene for a looping 3D background: a ringed gas giant with a glowing atmosphere in a nebula.

    python scripts/blender/planet_3d.py OUT_DIR [--frames N] [--size 720x1280] [--samples 24] [--only K]

Renders OUT_DIR/f_0000.jpg ... as a SEAMLESS loop (every motion is a full sine period over the loop), portrait 9:16.
Runs with Blender as a Python module (pip install bpy). Cycles on the CPU, denoised, so it works without a GPU.
"""
import math
import sys

import bpy

args = sys.argv[1:]
OUT = args[0]
opt = {args[i].lstrip("-"): args[i + 1] for i in range(1, len(args) - 1, 2)}
N = int(opt.get("frames", 180))
W, H = (int(x) for x in opt.get("size", "720x1280").split("x"))
ONLY = int(opt["only"]) if "only" in opt else None

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = int(opt.get("samples", 24))
sc.cycles.use_denoising = True
sc.render.resolution_x, sc.render.resolution_y = W, H
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 90
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = "AgX - Punchy"
sc.frame_start, sc.frame_end = 0, N - 1


def node_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    return m, nt


def link(nt, a, b):
    nt.links.new(a, b)


# ---------- world: deep nebula + stars ----------
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
wn = world.node_tree
wn.nodes.clear()
out = wn.nodes.new("ShaderNodeOutputWorld")
coord = wn.nodes.new("ShaderNodeTexCoord")
noise = wn.nodes.new("ShaderNodeTexNoise")
noise.inputs["Scale"].default_value = 1.6
noise.inputs["Detail"].default_value = 8
noise.inputs["Roughness"].default_value = 0.62
ramp = wn.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position = 0.45
ramp.color_ramp.elements[0].color = (0.004, 0.003, 0.012, 1)
ramp.color_ramp.elements[1].position = 0.78
ramp.color_ramp.elements[1].color = (0.20, 0.05, 0.32, 1)
e = ramp.color_ramp.elements.new(0.62)
e.color = (0.02, 0.06, 0.16, 1)
vor = wn.nodes.new("ShaderNodeTexVoronoi")
vor.feature = "DISTANCE_TO_EDGE" if False else "F1"
vor.inputs["Scale"].default_value = 260
star_ramp = wn.nodes.new("ShaderNodeValToRGB")
star_ramp.color_ramp.elements[0].position = 0.0
star_ramp.color_ramp.elements[0].color = (1, 1, 1, 1)
star_ramp.color_ramp.elements[1].position = 0.055
star_ramp.color_ramp.elements[1].color = (0, 0, 0, 1)
add = wn.nodes.new("ShaderNodeMix")
add.data_type = "RGBA"
add.blend_type = "ADD"
add.inputs[0].default_value = 1.0
bg = wn.nodes.new("ShaderNodeBackground")
bg.inputs["Strength"].default_value = 1.0
link(wn, coord.outputs["Generated"], noise.inputs["Vector"])
link(wn, noise.outputs["Fac"], ramp.inputs["Fac"])
link(wn, coord.outputs["Generated"], vor.inputs["Vector"])
link(wn, vor.outputs["Distance"], star_ramp.inputs["Fac"])
link(wn, ramp.outputs["Color"], add.inputs[6])
link(wn, star_ramp.outputs["Color"], add.inputs[7])
add2 = wn.nodes.new("ShaderNodeMix")   # stars twice as bright
add2.data_type = "RGBA"
add2.blend_type = "ADD"
add2.inputs[0].default_value = 1.0
link(wn, add.outputs[2], add2.inputs[6])
link(wn, star_ramp.outputs["Color"], add2.inputs[7])
link(wn, add2.outputs[2], bg.inputs["Color"])
link(wn, bg.outputs["Background"], out.inputs["Surface"])

# ---------- planet ----------
bpy.ops.mesh.primitive_uv_sphere_add(segments=128, ring_count=64, radius=3.0, location=(0, 0, 0))
planet = bpy.context.active_object
bpy.ops.object.shade_smooth()
pm, pn = node_mat("planet")
po = pn.nodes.new("ShaderNodeOutputMaterial")
bsdf = pn.nodes.new("ShaderNodeBsdfPrincipled")
tc = pn.nodes.new("ShaderNodeTexCoord")
sep = pn.nodes.new("ShaderNodeSeparateXYZ")
wave = pn.nodes.new("ShaderNodeTexWave")
wave.wave_type = "BANDS"
wave.bands_direction = "Z"
wave.inputs["Scale"].default_value = 0.9
wave.inputs["Distortion"].default_value = 4.0
wave.inputs["Detail"].default_value = 3
pr = pn.nodes.new("ShaderNodeValToRGB")
cols = [(0.0, (0.45, 0.22, 0.08)), (0.3, (0.85, 0.55, 0.28)), (0.55, (0.95, 0.85, 0.65)), (0.8, (0.6, 0.3, 0.12)),
        (1.0, (0.3, 0.12, 0.05))]
pr.color_ramp.elements[0].position, pr.color_ramp.elements[0].color = cols[0][0], (*cols[0][1], 1)
pr.color_ramp.elements[1].position, pr.color_ramp.elements[1].color = cols[-1][0], (*cols[-1][1], 1)
for pos, c in cols[1:-1]:
    el = pr.color_ramp.elements.new(pos)
    el.color = (*c, 1)
link(pn, tc.outputs["Object"], wave.inputs["Vector"])
link(pn, wave.outputs["Fac"], pr.inputs["Fac"])
link(pn, pr.outputs["Color"], bsdf.inputs["Base Color"])
bsdf.inputs["Roughness"].default_value = 0.7
link(pn, bsdf.outputs["BSDF"], po.inputs["Surface"])
planet.data.materials.append(pm)

# atmosphere: a slightly bigger sphere that glows at the rim (fresnel)
bpy.ops.mesh.primitive_uv_sphere_add(segments=96, ring_count=48, radius=3.12, location=(0, 0, 0))
atm = bpy.context.active_object
bpy.ops.object.shade_smooth()
am, an = node_mat("atmo")
ao = an.nodes.new("ShaderNodeOutputMaterial")
lw = an.nodes.new("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.35
pw = an.nodes.new("ShaderNodeMath")
pw.operation = "POWER"
pw.inputs[1].default_value = 4.0
em = an.nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (0.35, 0.65, 1.0, 1)
em.inputs["Strength"].default_value = 1.8
tr = an.nodes.new("ShaderNodeBsdfTransparent")
mix = an.nodes.new("ShaderNodeMixShader")
link(an, lw.outputs["Facing"], pw.inputs[0])
link(an, pw.outputs[0], mix.inputs["Fac"])
link(an, tr.outputs["BSDF"], mix.inputs[1])
link(an, em.outputs["Emission"], mix.inputs[2])
link(an, mix.outputs["Shader"], ao.inputs["Surface"])
atm.data.materials.append(am)

# rings: a flat disc with a banded, see-through ring texture
bpy.ops.mesh.primitive_circle_add(vertices=256, radius=6.2, fill_type="NGON", location=(0, 0, 0))
ring = bpy.context.active_object
rm, rn = node_mat("ring")
ro = rn.nodes.new("ShaderNodeOutputMaterial")
rtc = rn.nodes.new("ShaderNodeTexCoord")
grad = rn.nodes.new("ShaderNodeTexGradient")
grad.gradient_type = "SPHERICAL"
mapn = rn.nodes.new("ShaderNodeMapping")
mapn.inputs["Scale"].default_value = (0.161, 0.161, 0.161)
rnoise = rn.nodes.new("ShaderNodeTexNoise")
rnoise.inputs["Scale"].default_value = 60
rramp = rn.nodes.new("ShaderNodeValToRGB")
rramp.color_ramp.elements[0].position, rramp.color_ramp.elements[0].color = 0.0, (0, 0, 0, 1)
rramp.color_ramp.elements[1].position, rramp.color_ramp.elements[1].color = 1.0, (0, 0, 0, 1)
for pos, a in [(0.02, 0), (0.05, 0.9), (0.12, 0.6), (0.16, 0.0), (0.19, 0.85), (0.33, 0.7), (0.36, 0.0), (0.5, 0.0)]:
    el = rramp.color_ramp.elements.new(pos)
    el.color = (a, a, a, 1)
rcol = rn.nodes.new("ShaderNodeBsdfPrincipled")
rcol.inputs["Base Color"].default_value = (0.9, 0.78, 0.6, 1)
rcol.inputs["Roughness"].default_value = 0.8
rtr = rn.nodes.new("ShaderNodeBsdfTransparent")
rmix = rn.nodes.new("ShaderNodeMixShader")
link(rn, rtc.outputs["Object"], mapn.inputs["Vector"])
link(rn, mapn.outputs["Vector"], grad.inputs["Vector"])
link(rn, grad.outputs["Fac"], rramp.inputs["Fac"])
link(rn, rramp.outputs["Color"], rmix.inputs["Fac"])
link(rn, rtr.outputs["BSDF"], rmix.inputs[1])
link(rn, rcol.outputs["BSDF"], rmix.inputs[2])
link(rn, rmix.outputs["Shader"], ro.inputs["Surface"])
ring.data.materials.append(rm)
for ob in (planet, atm, ring):
    ob.rotation_euler = (math.radians(4), math.radians(16), 0)

# a small moon for depth
bpy.ops.mesh.primitive_uv_sphere_add(segments=64, ring_count=32, radius=0.45, location=(-4.6, -6.0, 5.4))
moon = bpy.context.active_object  # upper left, in front of the nebula
bpy.ops.object.shade_smooth()
mm, mn = node_mat("moon")
mo = mn.nodes.new("ShaderNodeOutputMaterial")
mb = mn.nodes.new("ShaderNodeBsdfPrincipled")
mnoise = mn.nodes.new("ShaderNodeTexNoise")
mnoise.inputs["Scale"].default_value = 8
mr = mn.nodes.new("ShaderNodeValToRGB")
mr.color_ramp.elements[0].color = (0.18, 0.18, 0.2, 1)
mr.color_ramp.elements[1].color = (0.7, 0.7, 0.72, 1)
link(mn, mnoise.outputs["Fac"], mr.inputs["Fac"])
link(mn, mr.outputs["Color"], mb.inputs["Base Color"])
link(mn, mb.outputs["BSDF"], mo.inputs["Surface"])
moon.data.materials.append(mm)

# ---------- light: a hard sun from the side (crescent lighting) + a faint blue fill ----------
bpy.ops.object.light_add(type="SUN", location=(10, -6, 4))
sun = bpy.context.active_object
sun.data.energy = 5.5
sun.data.color = (1.0, 0.92, 0.82)
sun.rotation_euler = (math.radians(60), math.radians(-35), math.radians(-60))
bpy.ops.object.light_add(type="SUN")
fill = bpy.context.active_object
fill.data.energy = 0.25
fill.data.color = (0.4, 0.55, 1.0)
fill.rotation_euler = (math.radians(-60), math.radians(30), math.radians(120))

# ---------- camera: portrait, slow seamless drift (full sine periods over the loop) ----------
bpy.ops.object.camera_add()
cam = bpy.context.active_object
sc.camera = cam
cam.data.lens = 50
cam.data.sensor_fit = "VERTICAL"
target = bpy.data.objects.new("target", None)
sc.collection.objects.link(target)
target.location = (0, 0, -3.8)
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis = "TRACK_NEGATIVE_Z"
con.up_axis = "UP_Y"
for f in range(N):
    a = 2 * math.pi * f / N
    cam.location = (2.4 * math.sin(a), -30 + 1.2 * math.cos(a), 5.0 + 0.8 * math.sin(a))
    cam.keyframe_insert("location", frame=f)
    planet.rotation_euler[2] = math.radians(6 * math.sin(a))      # gentle sway (seamless)
    planet.keyframe_insert("rotation_euler", frame=f)
    moon.location = (-4.6 + 0.6 * math.cos(a), -6.0 + 0.6 * math.sin(a), 5.4 + 0.2 * math.sin(a))
    moon.keyframe_insert("location", frame=f)

frames = [ONLY] if ONLY is not None else range(N)
for f in frames:
    sc.frame_set(f)
    sc.render.filepath = f"{OUT}/f_{f:04d}.jpg"
    bpy.ops.render.render(write_still=True)
print(f"[blender] rendered {len(frames)} frame(s) into {OUT}")

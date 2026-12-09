"""3D Synaptic: the host as a stylised 3D character, built procedurally (no downloaded assets).

Same identity as the 2D host: big round dark-navy head, round white glasses, a small mouth, yellow hoodie with a
hood, thin dark limbs, white sneakers. Optional astronaut helmet. Every limb hangs from a pivot empty, so poses
are plain rotations that can be keyframed: build() returns {"root", "head", "arm_l", "arm_r", "fore_l", ...}.

    import synaptic3d; rig = synaptic3d.build(helmet=True); synaptic3d.pose(rig, "flail", frame=10)
"""
import math

import bpy

NAVY, YELLOW, LIMB, WHITE, RED = (0.035, 0.04, 0.09, 1), (1.0, 0.68, 0.06, 1), (0.03, 0.03, 0.05, 1), \
    (0.95, 0.95, 0.97, 1), (0.75, 0.08, 0.1, 1)


def _mat(name, color, rough=0.5, emit=0.0, metal=0.0, alpha=1.0, coat=0.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = color
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if coat:
        b.inputs["Coat Weight"].default_value = coat
    if emit:
        b.inputs["Emission Color"].default_value = color
        b.inputs["Emission Strength"].default_value = emit
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        b.inputs["Transmission Weight"].default_value = 0.9
        b.inputs["IOR"].default_value = 1.05
    return m


def _obj(name, mesh_fn, mat, parent=None, loc=(0, 0, 0), scale=(1, 1, 1), rot=(0, 0, 0), smooth=True, **kw):
    mesh_fn(location=(0, 0, 0), **kw)
    o = bpy.context.active_object
    o.name = name
    o.scale, o.rotation_euler = scale, rot
    if smooth and hasattr(o.data, "polygons"):
        bpy.ops.object.shade_smooth()
    if mat:
        o.data.materials.append(mat)
    if parent:
        o.parent = parent
    o.location = loc
    return o


def _pivot(name, parent, loc):
    e = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(e)
    e.empty_display_size = 0.1
    e.parent = parent
    e.location = loc
    return e


def _limb(name, parent, length, radius, mat):
    """A capsule hanging DOWN from its parent pivot (-Z), length in metres."""
    return _obj(name, bpy.ops.mesh.primitive_cylinder_add, mat, parent, loc=(0, 0, -length / 2),
                scale=(radius, radius, length / 2), vertices=24, radius=1, depth=2)


def build(helmet: bool = False, location=(0, 0, 0)) -> dict:
    """Builds Synaptic standing at `location` (feet at z=0), about 1.6 m tall, facing -Y (towards the camera)."""
    navy = _mat("syn_navy", NAVY, rough=0.35, coat=0.6)
    yellow = _mat("syn_yellow", YELLOW, rough=0.6)
    limb = _mat("syn_limb", LIMB, rough=0.5)
    white = _mat("syn_white", WHITE, rough=0.2, emit=0.6)
    lens = _mat("syn_lens", (0.95, 0.97, 1.0, 1), rough=0.05, emit=1.2)
    frame = _mat("syn_frame", (0.85, 0.85, 0.9, 1), rough=0.2, metal=0.8)
    red = _mat("syn_red", RED, rough=0.4)
    shoe = _mat("syn_shoe", (0.92, 0.92, 0.95, 1), rough=0.4)

    root = _pivot("syn_root", None, location)
    hips = _pivot("syn_hips", root, (0, 0, 0.78))
    # hoodie: a soft rounded box (subdivided cube), a kangaroo pocket, a drawstring collar
    torso = _obj("syn_torso", bpy.ops.mesh.primitive_cube_add, yellow, hips, loc=(0, 0, 0.29),
                 scale=(0.25, 0.17, 0.31), size=2)
    sub = torso.modifiers.new("soft", "SUBSURF")
    sub.levels = sub.render_levels = 3
    bev = torso.modifiers.new("bevel", "BEVEL")
    bev.width, bev.segments = 0.08, 4
    torso.modifiers.move(1, 0)
    _obj("syn_pocket", bpy.ops.mesh.primitive_cube_add, _mat("syn_yellow_dark", (0.88, 0.55, 0.04, 1), rough=0.7),
         hips, loc=(0, -0.165, 0.12), scale=(0.15, 0.015, 0.07), size=2)
    _obj("syn_collar_y", bpy.ops.mesh.primitive_torus_add, yellow, hips, loc=(0, 0.0, 0.6),
         major_radius=0.13, minor_radius=0.05)
    for side in (-1, 1):
        _obj(f"syn_string_{side}", bpy.ops.mesh.primitive_cylinder_add, _mat("syn_string", (0.95, 0.95, 0.95, 1)),
             hips, loc=(side * 0.05, -0.17, 0.48), scale=(0.008, 0.008, 0.07), vertices=8, radius=1, depth=2)
    neck = _pivot("syn_neck", hips, (0, 0, 0.6))
    head = _obj("syn_head", bpy.ops.mesh.primitive_uv_sphere_add, navy, neck, loc=(0, 0, 0.32),
                scale=(0.34, 0.31, 0.32), segments=64, ring_count=32, radius=1)
    # glasses: two round lenses with metal rims and a bridge, eyes as dark dots behind
    for side in (-1, 1):
        x = side * 0.36
        _obj(f"syn_lens_{side}", bpy.ops.mesh.primitive_cylinder_add, lens, head, loc=(x, -1.0, 0.12),
             rot=(math.radians(90), 0, 0), scale=(0.26, 0.26, 0.03), vertices=48, radius=1, depth=2)
        _obj(f"syn_rim_{side}", bpy.ops.mesh.primitive_torus_add, frame, head, loc=(x, -1.03, 0.12),
             rot=(math.radians(90), 0, 0), major_radius=0.27, minor_radius=0.035)
        _obj(f"syn_pupil_{side}", bpy.ops.mesh.primitive_uv_sphere_add, limb, head, loc=(x + side * 0.02, -1.06, 0.1),
             scale=(0.09, 0.04, 0.11), segments=24, ring_count=12, radius=1)
    _obj("syn_bridge", bpy.ops.mesh.primitive_cylinder_add, frame, head, loc=(0, -1.04, 0.16),
         rot=(0, math.radians(90), 0), scale=(0.025, 0.025, 0.1), vertices=12, radius=1, depth=2)
    mouth = _obj("syn_mouth", bpy.ops.mesh.primitive_uv_sphere_add, red, head, loc=(0, -0.93, -0.45),
                 scale=(0.1, 0.05, 0.045), segments=24, ring_count=12, radius=1)
    # arms: shoulder pivot -> upper arm, elbow pivot -> forearm + hand
    rig = {"root": root, "hips": hips, "neck": neck, "head": head, "mouth": mouth}
    for side, tag in ((-1, "l"), (1, "r")):
        sh = _pivot(f"syn_shoulder_{tag}", hips, (side * 0.25, 0, 0.5))
        _obj(f"syn_shoulderball_{tag}", bpy.ops.mesh.primitive_uv_sphere_add, yellow, sh, loc=(0, 0, 0),
             scale=(0.075, 0.075, 0.075), segments=24, ring_count=12, radius=1)
        _limb(f"syn_upper_{tag}", sh, 0.3, 0.06, yellow)   # hoodie sleeve
        _obj(f"syn_cuff_{tag}", bpy.ops.mesh.primitive_torus_add, yellow, sh, loc=(0, 0, -0.3),
             major_radius=0.05, minor_radius=0.025)
        el = _pivot(f"syn_elbow_{tag}", sh, (0, 0, -0.3))
        _limb(f"syn_fore_{tag}", el, 0.26, 0.032, limb)
        hand = _obj(f"syn_hand_{tag}", bpy.ops.mesh.primitive_uv_sphere_add, limb, el, loc=(0, 0, -0.29),
                    scale=(0.055, 0.055, 0.055), segments=24, ring_count=12, radius=1)
        grip = _pivot(f"syn_grip_{tag}", el, (0, -0.04, -0.33))   # where held objects attach
        rig[f"hand_{tag}"], rig[f"grip_{tag}"] = hand, grip
        hp = _pivot(f"syn_hip_{tag}", hips, (side * 0.11, 0, -0.02))
        _limb(f"syn_thigh_{tag}", hp, 0.38, 0.045, limb)
        kn = _pivot(f"syn_knee_{tag}", hp, (0, 0, -0.38))
        _limb(f"syn_shin_{tag}", kn, 0.36, 0.04, limb)
        _obj(f"syn_shoe_{tag}", bpy.ops.mesh.primitive_uv_sphere_add, shoe, kn, loc=(0, -0.05, -0.39),
             scale=(0.07, 0.12, 0.05), segments=24, ring_count=12, radius=1)
        rig[f"arm_{tag}"], rig[f"fore_{tag}"], rig[f"leg_{tag}"], rig[f"shin_{tag}"] = sh, el, hp, kn
    if helmet:
        glass = _mat("syn_glass", (0.75, 0.9, 1.0, 1), rough=0.02, alpha=0.15)
        _obj("syn_helmet", bpy.ops.mesh.primitive_uv_sphere_add, glass, neck, loc=(0, 0, 0.32),
             scale=(0.46, 0.46, 0.46), segments=64, ring_count=32, radius=1)
        _obj("syn_collar", bpy.ops.mesh.primitive_torus_add, _mat("syn_collar", (0.9, 0.9, 0.92, 1), rough=0.3),
             neck, loc=(0, 0, 0.0), major_radius=0.3, minor_radius=0.06)
    return rig


POSES = {   # (shoulder x, shoulder y) per side in degrees, elbows, legs, knees, head tilt
    "stand":  {"arm": (0, 8), "fore": (0, 0), "leg": (0, 0), "shin": (0, 0), "head": (0, 0)},
    "flail":  {"arm": (-20, 150), "fore": (40, 0), "leg": (25, 10), "shin": (-50, 0), "head": (12, 0)},
    "arms_up": {"arm": (0, 165), "fore": (0, 0), "leg": (10, 0), "shin": (-20, 0), "head": (-10, 0)},
    "skydive": {"arm": (-70, 70), "fore": (60, 0), "leg": (40, 15), "shin": (-70, 0), "head": (-25, 0)},
    "point":  {"arm": (-80, 10), "fore": (0, 0), "leg": (0, 0), "shin": (0, 0), "head": (0, 0)},
    "shrug":  {"arm": (0, 30), "fore": (-90, 0), "leg": (0, 0), "shin": (0, 0), "head": (8, 0)},
    "swim":   {"arm": (-160, 30), "fore": (20, 0), "leg": (30, 5), "shin": (-40, 0), "head": (-15, 0)},
    "scared": {"arm": (-60, 40), "fore": (-110, 0), "leg": (-10, 5), "shin": (-30, 0), "head": (10, 0)},
    "think":  {"arm": (-40, 15), "fore": (-120, 20), "leg": (0, 0), "shin": (0, 0), "head": (-8, 12)},
    "cheer":  {"arm": (-10, 150), "fore": (-30, 0), "leg": (0, 6), "shin": (-10, 0), "head": (-12, 0)},
    "wave":   {"arm": (0, 8), "fore": (0, 0), "leg": (0, 0), "shin": (0, 0), "head": (0, 6)},
    "present": {"arm": (-50, 45), "fore": (-20, 0), "leg": (0, 4), "shin": (0, 0), "head": (-4, 0)},
    "facepalm": {"arm": (-130, 10), "fore": (-100, 0), "leg": (0, 0), "shin": (0, 0), "head": (18, 0)},
    "hold":   {"arm": (-55, 12), "fore": (-60, 0), "leg": (0, 0), "shin": (0, 0), "head": (6, 0)},
    "eat":    {"arm": (-70, 12), "fore": (-115, 10), "leg": (0, 0), "shin": (0, 0), "head": (4, 0)},
}


def act(rig: dict, poses: list[str], frames: int, base_frame: int = 0, wobble: float = 0.0) -> None:
    """Acts a sequence of poses over a shot (eased in and out) with breathing and a little head motion, so he
    never freezes: poses=["stand", "point"] moves from standing to pointing across the shot."""
    poses = poses or ["stand"]
    step = max(1, frames // max(1, len(poses)))
    for i, name in enumerate(poses):
        f = base_frame + min(frames, i * step + (6 if i else 0))
        pose(rig, name, frame=f, mirror_wobble=wobble)
        pose(rig, name, frame=min(base_frame + frames, f + step - 4), mirror_wobble=-wobble * 0.6)
    neck, hips = rig["neck"], rig["hips"]
    z0 = hips.location.z
    prefs = bpy.context.preferences.edit
    old, prefs.keyframe_new_interpolation_type = prefs.keyframe_new_interpolation_type, "BEZIER"
    for f in range(base_frame, base_frame + frames + 1, 12):   # breathing + small nods
        hips.location.z = z0 + 0.012 * math.sin(f * 0.26)
        hips.keyframe_insert("location", index=2, frame=f)
    prefs.keyframe_new_interpolation_type = old


def pose(rig: dict, name: str, frame: int | None = None, mirror_wobble: float = 0.0) -> None:
    """Sets (and keyframes, if frame is given) a named pose; mirror_wobble adds a left/right offset in degrees."""
    p = POSES[name]
    for side, tag in ((-1, "l"), (1, "r")):
        ax, ay = p["arm"]
        rig[f"arm_{tag}"].rotation_euler = (math.radians(ax + side * mirror_wobble), math.radians(-side * ay), 0)
        fx, fy = p["fore"]
        rig[f"fore_{tag}"].rotation_euler = (math.radians(fx), math.radians(-side * fy), 0)
        lx, ly = p["leg"]
        rig[f"leg_{tag}"].rotation_euler = (math.radians(lx - side * mirror_wobble), math.radians(-side * ly), 0)
        sx, _ = p["shin"]
        rig[f"shin_{tag}"].rotation_euler = (math.radians(-sx), 0, 0)
    hx, hy = p["head"]
    rig["neck"].rotation_euler = (math.radians(hx), math.radians(hy), 0)
    if frame is not None:
        prefs = bpy.context.preferences.edit
        old, prefs.keyframe_new_interpolation_type = prefs.keyframe_new_interpolation_type, "BEZIER"   # eased poses
        for k in ("arm_l", "arm_r", "fore_l", "fore_r", "leg_l", "leg_r", "shin_l", "shin_r", "neck"):
            rig[k].keyframe_insert("rotation_euler", frame=frame)
        prefs.keyframe_new_interpolation_type = old

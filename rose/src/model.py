"""The rose in 3D. Builds it in Blender from code and renders one looping animation per mood.

    blender -b -P model.py -- --out frames                  # every mood, every frame
    blender -b -P model.py -- --out test --mood focused --only 0

Each mood is a loop of FRAMES pictures (transparent PNG, with a soft shadow under the pot of soil).
card.py packs them into the SVG cards.
"""
import argparse
import math
import os
import sys

import json

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Matrix, Vector

TAU = 2 * math.pi
FW, FH = 440, 520          # one frame
FRAMES = 32                # frames per loop
SECONDS = {"napping": 6.4, "daydreaming": 5.6, "curious": 4.0, "focused": 4.8, "thrilled": 2.4}
GOLDEN = math.radians(137.508)


def lerp(a, b, t):
    return a + (b - a) * t


# ----------------------------------------------------------------------------- moods
def pose(mood, i):
    """Everything that moves, for frame i of a mood's loop."""
    p = TAU * i / FRAMES
    s, s2 = math.sin(p), math.sin(2 * p)
    if mood == "napping":     # closed up and hanging its head, breathing slowly
        return dict(open=0.18 + 0.03 * s, droop=78 + 3 * s, sway=1.2 * s, spin=0, bounce=1.0)
    if mood == "daydreaming":  # half open, leaning, drifting
        return dict(open=0.55 + 0.03 * s, droop=28 + 4 * s, sway=3.5 * math.sin(p + 0.6), spin=8 * s, bounce=1.0)
    if mood == "curious":     # tilts to one side and looks around
        return dict(open=0.78, droop=-16 + 3 * s2, sway=2 * s, spin=28 * s, bounce=1.0)
    if mood == "focused":     # upright, steady, breathing
        return dict(open=0.85 + 0.025 * s, droop=0, sway=1.4 * s, spin=4 * s, bounce=1 + 0.012 * s)
    if mood == "thrilled":    # wide open, bouncing and swaying
        return dict(open=1.0 + 0.08 * abs(s), droop=0, sway=6.5 * s, spin=10 * s2, bounce=1 + 0.05 * abs(s))
    raise ValueError(mood)


# ----------------------------------------------------------------------------- scene setup
def setup():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
            if any(d.type == kind for d in prefs.devices):
                for d in prefs.devices:
                    d.use = d.type == kind
                sc.cycles.device = "GPU"
                break
        except TypeError:
            continue
    sc.cycles.samples = 96
    sc.cycles.use_denoising = True
    sc.cycles.max_bounces = 8
    sc.render.film_transparent = True
    sc.render.resolution_x, sc.render.resolution_y = FW, FH
    sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "AgX"
    for look in ("AgX - Punchy", "Punchy"):
        try:
            sc.view_settings.look = look
            break
        except TypeError:
            pass

    world = bpy.data.worlds.new("world")
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.035, 0.03, 0.035, 1)
    bg.inputs["Strength"].default_value = 1.0
    sc.world = world

    cam_data = bpy.data.cameras.new("cam")
    cam_data.type = "ORTHO"
    cam_data.ortho_scale = 4.6
    cam = bpy.data.objects.new("cam", cam_data)
    sc.collection.objects.link(cam)
    tilt = math.radians(20)
    target = Vector((0, 0, -0.75))
    cam.location = target + Vector((0, -12 * math.cos(tilt), 12 * math.sin(tilt)))
    cam.rotation_euler = (math.pi / 2 - tilt, 0, 0)
    sc.camera = cam

    def light(name, loc, energy, size, color=(1, 1, 1)):
        d = bpy.data.lights.new(name, "AREA")
        d.energy, d.size, d.color = energy, size, color
        o = bpy.data.objects.new(name, d)
        o.location = loc
        sc.collection.objects.link(o)
        direction = Vector((0, 0, -0.3)) - Vector(loc)
        o.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()

    light("key", (-3.5, -4.5, 4.5), 900, 3.0, (1.0, 0.96, 0.92))
    light("rim", (3.5, 3.0, 3.0), 700, 2.0, (1.0, 0.85, 0.85))
    light("fill", (4.0, -5.0, 0.5), 180, 4.0, (0.85, 0.9, 1.0))
    light("top", (0, 0, 6), 250, 2.0)

    # shadow catcher under the plant
    bpy.ops.mesh.primitive_circle_add(vertices=64, radius=1.2, fill_type="NGON", location=(0, 0, BASE_Z))
    ground = bpy.context.active_object
    ground.name = "ground"
    ground.is_shadow_catcher = True
    return sc


# ----------------------------------------------------------------------------- materials
def mat_petal(name, dark, mid, tip):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    nt.links.new(uv.outputs["UV"], sep.inputs[0])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])
    els = ramp.color_ramp.elements
    els[0].position, els[0].color = 0.0, (*dark, 1)
    els[1].position, els[1].color = 1.0, (*tip, 1)
    e = els.new(0.45)
    e.color = (*mid, 1)
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Subsurface Weight"].default_value = 0.35
    bsdf.inputs["Subsurface Radius"].default_value = (1.0, 0.12, 0.08)
    bsdf.inputs["Subsurface Scale"].default_value = 0.04
    bsdf.inputs["Sheen Weight"].default_value = 0.8
    bsdf.inputs["Sheen Roughness"].default_value = 0.35
    bsdf.inputs["Sheen Tint"].default_value = (1.0, 0.2, 0.25, 1)
    m.use_backface_culling = False
    return m


def mat_plain(name, color, rough=0.55, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if sss:
        b.inputs["Subsurface Weight"].default_value = sss
        b.inputs["Subsurface Radius"].default_value = (0.3, 1.0, 0.3)
        b.inputs["Subsurface Scale"].default_value = 0.03
    return m


# ----------------------------------------------------------------------------- geometry helpers
def mesh_object(name, verts, faces, uvs, mat, smooth=True, thick=0.012, subsurf=1):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            uvl.data[li].uv = uvs[me.loops[li].vertex_index]
    me.materials.append(mat)
    if smooth:
        me.shade_smooth()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if thick:
        mod = ob.modifiers.new("solid", "SOLIDIFY")
        mod.thickness = thick
        mod.offset = 0
    if subsurf:
        mod = ob.modifiers.new("sub", "SUBSURF")
        mod.levels = mod.render_levels = subsurf
    return ob


def grid(nu, nv, point):
    """A (nu+1)x(nv+1) quad grid; point(u in [-1,1], v in [0,1]) -> xyz."""
    verts, uvs, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu + 1):
            u, v = -1 + 2 * i / nu, j / nv
            verts.append(point(u, v))
            uvs.append(((u + 1) / 2, v))
    row = nu + 1
    for j in range(nv):
        for i in range(nu):
            a = j * row + i
            faces.append((a, a + 1, a + row + 1, a + row))
    return verts, faces, uvs


def petal(name, mat, phi, L, W, r0, z0, a0, a1, cup, curl, roll, wrap):
    """One petal, rising from radius r0 at azimuth phi. a0/a1: lean from vertical at base/tip (radians)."""
    nv = 20
    # centreline in (radial, up) by integrating the leaning direction
    line = [(0.0, 0.0, a0)]
    for j in range(1, nv + 1):
        v = j / nv
        a = a0 + a1 * v ** 1.6
        rr, uu, _ = line[-1]
        line.append((rr + math.sin(a) * L / nv, uu + math.cos(a) * L / nv, a))

    def halfwidth(v):
        return W * (0.28 + 0.72 * math.sin(min(v / 0.68, 1) * math.pi / 2)) * max(0.0, 1 - v ** 5) ** 0.5 + 1e-4

    def point(u, v):
        j = min(int(v * nv + 1e-6), nv - 1)
        f = v * nv - j
        rr = lerp(line[j][0], line[j + 1][0], f)
        uu = lerp(line[j][1], line[j + 1][1], f)
        a = lerp(line[j][2], line[j + 1][2], f)
        hw = halfwidth(v)
        x = u * hw
        off = (-cup * u * u * hw
               + roll * abs(u) ** 3 * max(0.0, v - 0.45) ** 1.4 * L
               + curl * max(0.0, v - 0.5) ** 2 * L)
        R = r0 + rr + math.cos(a) * off
        up = z0 + uu - math.sin(a) * off
        Rw = max(R, hw * 0.9) / wrap
        ang = phi + x / Rw
        return (R * math.cos(ang), R * math.sin(ang), up)

    verts, faces, uvs = grid(12, nv, point)
    return mesh_object(name, verts, faces, uvs, mat, thick=0.012)


def sepal(name, mat, phi, L, W, z0, a0):
    def point(u, v):
        hw = W * math.sin(min(v / 0.25, 1) * math.pi / 2) * (1 - v) ** 1.2 + 1e-4
        a = a0 + 0.9 * v
        R = 0.12 + math.sin(a) * L * v
        up = z0 + math.cos(a) * L * v
        ang = phi + u * hw / max(R, 0.1)
        return (R * math.cos(ang), R * math.sin(ang), up - 0.04 * u * u)
    verts, faces, uvs = grid(6, 10, point)
    return mesh_object(name, verts, faces, uvs, mat, thick=0.01)


def leaf(name, mat, L, W):
    """A leaf lying along +X from the origin, folded along its midrib and arching down."""
    def point(u, v):
        serr = 1 + 0.05 * math.sin(v * 46)
        hw = W * math.sin(math.pi * min(v, 0.999) ** 0.8) * serr + 1e-4
        x = v * L
        y = u * hw
        z = 0.22 * abs(u) * hw - 0.35 * v * v * L
        return (x, y, z)
    verts, faces, uvs = grid(8, 16, point)
    return mesh_object(name, verts, faces, uvs, mat, thick=0.01)


# ----------------------------------------------------------------------------- the plant
BASE_Z = -2.35     # where the stem meets the ground
STEM_L = 2.0
HEAD_SIZE = 1.0
HEAD_TILT = math.radians(30)   # bloom leans toward the camera so you see into it


def build(mood, i, mats):
    for ob in list(bpy.data.objects):
        if ob.get("plant"):
            bpy.data.objects.remove(ob, do_unlink=True)
    for me in list(bpy.data.meshes):
        if me.users == 0:
            bpy.data.meshes.remove(me)
    for cu in list(bpy.data.curves):
        if cu.users == 0:
            bpy.data.curves.remove(cu)

    ps = pose(mood, i)
    o = ps["open"]
    made = []

    # --- bloom, built upright around the origin
    n = 30
    for k in range(n):
        t = k / (n - 1)
        mat = mats["inner"] if t < 0.3 else mats["mid"] if t < 0.65 else mats["outer"]
        a0 = lerp(-0.08, 0.2, t) + o * lerp(0.0, 1.0, t ** 1.3)
        a1 = lerp(-0.4, 0.0, t) + o * lerp(0.2, 1.0, t)
        made.append(petal(f"petal{k}", mat, k * GOLDEN,
                          L=lerp(0.55, 1.0, t), W=lerp(0.2, 0.52, t),
                          r0=lerp(0.03, 0.2, t), z0=lerp(0.0, -0.1, t),
                          a0=a0, a1=a1, cup=0.35,
                          curl=o * lerp(0.2, 1.5, t ** 1.2), roll=0.15 + o * lerp(0.2, 0.55, t),
                          wrap=lerp(1.25, 0.8, t)))
    for k in range(5):
        made.append(sepal(f"sepal{k}", mats["leaf"], k * TAU / 5 + 0.3, 0.35, 0.1, -0.16,
                          lerp(2.2, 1.6, o / 1.1)))
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.17, location=(0, 0, -0.17), segments=24, ring_count=12)
    hip = bpy.context.active_object
    hip.scale = (1, 1, 0.8)
    hip.data.materials.append(mats["stem"])
    bpy.ops.object.shade_smooth()
    made.append(hip)

    head = bpy.data.objects.new("head", None)
    bpy.context.scene.collection.objects.link(head)
    for ob in made:
        ob.parent = head
        ob["plant"] = 1
    head["plant"] = 1

    # --- stem: bends more and more toward the top, by `droop` degrees in the picture plane
    droop = math.radians(ps["droop"])
    x0 = -0.75 * math.sin(math.radians(max(ps["droop"], 0)))   # lean the other way so a droop stays in frame
    bpy.data.objects["ground"].location.x = x0
    pts, x, z, steps = [], x0, BASE_Z, 40
    for j in range(steps + 1):
        s = j / steps
        ang = droop * s ** 2.2
        pts.append((x, 0.0, z, ang))
        x += math.sin(ang) * STEM_L / steps
        z += math.cos(ang) * STEM_L / steps
    cu = bpy.data.curves.new("stem", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.055
    cu.bevel_resolution = 4
    spl = cu.splines.new("POLY")
    spl.points.add(len(pts) - 1)
    for p, (px, py, pz, _) in zip(spl.points, pts):
        p.co = (px, py, pz, 1)
    stem = bpy.data.objects.new("stem", cu)
    stem.data.materials.append(mats["stem"])
    bpy.context.scene.collection.objects.link(stem)
    stem["plant"] = 1
    tip = pts[-1]
    loc = Vector((tip[0] + math.sin(tip[3]) * 0.12, 0, tip[2] + math.cos(tip[3]) * 0.12))
    turn = (Matrix.Rotation(tip[3], 4, "Y") @ Matrix.Rotation(HEAD_TILT, 4, "X")
            @ Matrix.Rotation(math.radians(ps["spin"]), 4, "Z"))
    head.matrix_basis = Matrix.Translation(loc) @ turn @ Matrix.Scale(ps["bounce"] * HEAD_SIZE, 4)

    # --- two leaves on the stem
    leaves = []
    for frac, side, size in ((0.32, 1, 1.0), (0.55, -1, 0.85)):
        px, py, pz, ang = pts[int(frac * steps)]
        lf = leaf(f"leaf{side}", mats["leaf"], 0.8 * size, 0.32 * size)
        lf.location = (px, 0.02, pz)
        lf.rotation_euler = (-0.6 if side > 0 else 0.6, -ang + (0.35 if side > 0 else -0.35), 0 if side > 0 else math.pi)
        lf.rotation_mode = "XYZ"
        lf["plant"] = 1
        leaves.append(lf)

    # --- whole plant sways from the base
    root = bpy.data.objects.new("root", None)
    bpy.context.scene.collection.objects.link(root)
    root.location = (-0.75 * math.sin(math.radians(max(ps["droop"], 0))), 0, BASE_Z)
    root["plant"] = 1
    bpy.context.view_layer.update()
    for ob in [head, stem, *leaves]:
        ob.parent = root
        ob.matrix_parent_inverse = root.matrix_world.inverted()
    root.rotation_euler = (0, math.radians(ps["sway"]), 0)
    # a slight turn toward the camera reads better than straight-on
    root.rotation_euler.z = math.radians(-12)


def materials():
    return dict(
        inner=mat_petal("inner", (0.012, 0.0, 0.002), (0.07, 0.001, 0.005), (0.14, 0.002, 0.008)),
        mid=mat_petal("mid", (0.02, 0.0, 0.003), (0.13, 0.002, 0.007), (0.24, 0.004, 0.012)),
        outer=mat_petal("outer", (0.03, 0.001, 0.004), (0.18, 0.003, 0.009), (0.32, 0.006, 0.016)),
        leaf=mat_plain("leaf", (0.03, 0.12, 0.025), 0.5, 0.2),
        stem=mat_plain("stem", (0.035, 0.11, 0.03), 0.55),
    )


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="frames")
    ap.add_argument("--mood", choices=list(SECONDS))
    ap.add_argument("--only", type=int)
    ap.add_argument("--samples", type=int)
    a = ap.parse_args(argv)
    sc = setup()
    if a.samples:
        sc.cycles.samples = a.samples
    mats = materials()
    for mood in [a.mood] if a.mood else list(SECONDS):
        os.makedirs(os.path.join(a.out, mood), exist_ok=True)
        for i in ([a.only] if a.only is not None else range(FRAMES)):
            build(mood, i, mats)
            sc.render.filepath = os.path.abspath(os.path.join(a.out, mood, f"{i:03d}.png"))
            bpy.ops.render.render(write_still=True)
            if i == 0 or a.only is not None:   # where the base of the stem lands in the frame, for card.py
                g = bpy.data.objects["ground"]
                c = world_to_camera_view(sc, sc.camera, g.location)
                e = world_to_camera_view(sc, sc.camera, g.location + Vector((1.2, 0, 0)))
                with open(os.path.join(a.out, mood, "base.json"), "w") as fh:
                    json.dump({"x": c.x * FW, "y": (1 - c.y) * FH, "rx": abs(e.x - c.x) * FW,
                               "ry": abs(e.x - c.x) * FW * math.sin(math.radians(20))}, fh)
            print(f"rendered {mood} {i}", flush=True)


if __name__ == "__main__":
    main()

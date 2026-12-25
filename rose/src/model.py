#!/usr/bin/env python3
"""Rosie in 3D: models the profile picture's rose, in a little pot with a face, and renders one loop per mood.
sway.py works out how she moves and how her stem, petals and leaves follow; this draws it.

    blender -b --python model.py -- full-bloom --out frames        # every frame of one mood
    blender -b --python model.py -- blooming --out frames --only 0 # a single frame
    blender -b --python model.py -- blooming --face locked         # one of her changing expressions, on its own

(or `pip install bpy` and run it with python.) When she is blooming her face keeps changing, so the pot is
rendered without one and each face in FACES is a separate see-through layer, which card.py lays on top.
Everything else is a holdout in those layers, so a leaf or headphone that goes behind her is hidden there too.
"""
import argparse, math, os, sys

import bpy
import numpy as np
from mathutils import Matrix, Vector

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sway import LEAF_AT, LIP, POT_H, SECONDS, SOIL, STEM, motion, pot_r, simulate, stem_path, times

TAU = 2 * math.pi
W, H = 480, 560                      # one frame, twice its size on the card
GOLDEN = math.radians(137.508)


def rgb(code):
    """#hex to the linear color Blender works in."""
    c = [int(code[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return (*[v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c], 1)


# ------------------------------------------------------------------ materials
def material(name, color, rough=0.35, **more):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = rgb(color)
    p.inputs["Roughness"].default_value = rough
    for key, value in more.items():
        p.inputs[key.replace("_", " ")].default_value = value
    return m


def ramp_by(m, attribute, stops, into=("Base Color",)):
    """Color a material along a float attribute stored on the mesh."""
    t = m.node_tree
    at, ramp = t.nodes.new("ShaderNodeAttribute"), t.nodes.new("ShaderNodeValToRGB")
    at.attribute_name = attribute
    ramp.color_ramp.interpolation = "EASE"
    while len(ramp.color_ramp.elements) < len(stops):
        ramp.color_ramp.elements.new(0.5)
    for e, (x, c) in zip(ramp.color_ramp.elements, stops):
        e.position, e.color = x, rgb(c)
    t.links.new(at.outputs["Fac"], ramp.inputs[0])
    for name in into:
        t.links.new(ramp.outputs[0], t.nodes["Principled BSDF"].inputs[name])
    return m


def velvet():
    """Rose petals: deep red, darker where they grow from, soft and a little see-through."""
    m = material("petal", "#9c0a1c", 0.55, Sheen_Weight=0.35, Sheen_Roughness=0.4, Sheen_Tint=rgb("#e0303f"),
                 Subsurface_Weight=0.2, Subsurface_Scale=0.04, Subsurface_Radius=(1.0, 0.1, 0.08))
    return ramp_by(m, "along", [(0.0, "#25000a"), (0.3, "#650312"), (0.7, "#a80c1f"), (1.0, "#c01828")])


def glaze():
    """The pot: cream glaze, with a few darker speckles in it like stoneware."""
    m = material("glaze", "#f4ebdf", 0.22, Coat_Weight=0.5, Coat_Roughness=0.08, Subsurface_Weight=0.05)
    t = m.node_tree
    noise, ramp = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeValToRGB")
    noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = 38, 2
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.68, rgb("#f4ebdf")
    ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.74, rgb("#b8a48c")
    t.links.new(noise.outputs["Fac"], ramp.inputs[0])
    t.links.new(ramp.outputs[0], t.nodes["Principled BSDF"].inputs["Base Color"])
    return m


# ------------------------------------------------------------------ shapes
def mesh(name, verts, faces, mat, parent, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    if smooth:
        me.shade_smooth()
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    ob.parent = parent
    bpy.context.collection.objects.link(ob)
    return ob


def grid(nv, nu):
    return [(j * nu + i, j * nu + i + 1, (j + 1) * nu + i + 1, (j + 1) * nu + i) for j in range(nv - 1) for i in range(nu - 1)]


def lathe(name, profile, mat, parent, n=128):
    """Spin (radius, height) points around the middle."""
    verts = [(r * math.cos(i / n * TAU), r * math.sin(i / n * TAU), z) for r, z in profile for i in range(n)]
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
             for j in range(len(profile) - 1) for i in range(n)]
    return mesh(name, verts, faces, mat, parent)


def ball(name, at, r, mat, parent, squash=1):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=r)
    ob = bpy.context.object
    ob.name, ob.parent, ob.location, ob.scale = name, parent, at, (1, 1, squash)
    ob.data.shade_smooth()
    ob.data.materials.append(mat)
    return ob


def empty(name, parent=None, at=(0, 0, 0)):
    ob = bpy.data.objects.new(name, None)
    ob.parent, ob.location = parent, at
    bpy.context.collection.objects.link(ob)
    return ob


def thicken(ob, by, bevel=0.0):
    k = ob.modifiers.new("thick", "SOLIDIFY")
    k.thickness, k.offset = by, 0
    if bevel:
        b = ob.modifiers.new("soft", "BEVEL")
        b.width, b.segments, b.limit_method = bevel, 2, "ANGLE"
    return ob


def outside(z):
    """The pot's outer radius at height z: a tapered body under a rolled lip."""
    if z < POT_H - LIP:
        return pot_r(z)
    q = (z - (POT_H - LIP)) / LIP
    return pot_r(POT_H - LIP) + 0.075 * math.sin(math.pi * min(q * 1.15, 1)) ** 0.5 + 0.02


def pot(parent):
    curve = 0.12
    foot = [(pot_r(0) - curve + curve * math.sin(a), curve - curve * math.cos(a)) for a in (i / 10 * math.pi / 2 for i in range(11))]
    body = [(pot_r(z), z) for z in (curve + (POT_H - LIP - curve) * i / 14 for i in range(1, 15))]
    lip = [(outside(POT_H - LIP + LIP * i / 12), POT_H - LIP + LIP * i / 12) for i in range(1, 12)]
    lip += [(pot_r(POT_H - LIP) + 0.055 * math.cos(a), POT_H - 0.035 + 0.035 * math.sin(a)) for a in (i / 8 * math.pi / 2 for i in range(9))]
    inside = [(pot_r(POT_H - LIP) - 0.035, POT_H - 0.03), (pot_r(SOIL) - 0.05, SOIL - 0.05)]
    lathe("pot", [(0.001, 0)] + foot + body + lip + inside, glaze(), parent)
    dirt = material("soil", "#3a2418", 0.95)
    t = dirt.node_tree
    noise, bump = t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeBump")
    noise.inputs["Scale"].default_value, bump.inputs["Strength"].default_value = 30, 0.6
    t.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    t.links.new(bump.outputs["Normal"], t.nodes["Principled BSDF"].inputs["Normal"])
    r = pot_r(SOIL) - 0.04
    lathe("soil", [(r * i / 6, SOIL + 0.025 * (1 - (i / 6) ** 2)) for i in range(7)], dirt, parent)


def on_pot(x, z, out=0.0):
    r = outside(z) + out
    return (x, -math.sqrt(r * r - x * x), z)


def stroke(points, r, mat, parent, out=0.0):
    """A brush stroke laid on the front of the pot: x across, z up."""
    cu = bpy.data.curves.new("stroke", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", r, 6
    line = cu.splines.new("POLY")
    line.points.add(len(points) - 1)
    spots = [on_pot(x, z, out) for x, z in points]
    for p, at in zip(line.points, spots):
        p.co = (*at, 1)
    cu.materials.append(mat)
    ob = bpy.data.objects.new("stroke", cu)
    ob.parent = parent
    bpy.context.collection.objects.link(ob)
    for at in (spots[0], spots[-1]):
        ball("cap", at, r, mat, parent)
    return ob


def arc(cx, cz, w, h, n=16):
    """A shallow curve, w to each side; h above 0 is a smile, below 0 a frown."""
    return [(cx + w * t, cz - h * (1 - t * t)) for t in (i / n * 2 - 1 for i in range(n + 1))]


def patch(points, mat, parent, out=0.012):
    """A filled shape laid on the pot, drawn around its middle."""
    n, rings = len(points), 6
    cx, cz = (sum(p[k] for p in points) / n for k in (0, 1))
    verts = [on_pot(cx + (x - cx) * j / rings, cz + (z - cz) * j / rings, out) for j in range(1, rings + 1) for x, z in points]
    verts.append(on_pot(cx, cz, out))
    faces = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(rings - 1) for i in range(n)]
    faces += [(len(verts) - 1, (i + 1) % n, i) for i in range(n)]
    return mesh("patch", verts, faces, mat, parent)


def oval(cx, cz, w, h, n=48, power=2):
    """An ellipse; a higher power makes it squarer."""
    bend = lambda v: math.copysign(abs(v) ** (2 / power), v)
    return [(cx + w * bend(math.cos(i / n * TAU)), cz + h * bend(math.sin(i / n * TAU))) for i in range(n)]


# ------------------------------------------------------------------ faces
EYE_X, EYE_Z, MOUTH_Z = 0.235, 0.64, 0.44


def cheeks(parent):
    blush = material("blush", "#ff8f9c", 0.6)
    for side in (-1, 1):
        patch(oval(side * 0.36, MOUTH_Z + 0.05, 0.075, 0.045), blush, parent, 0.006)


def happy_eyes(parent, ink):
    for side in (-1, 1):
        x = side * EYE_X
        stroke([(x - 0.1, EYE_Z - 0.06), (x - 0.05, EYE_Z + 0.01), (x, EYE_Z + 0.06), (x + 0.05, EYE_Z + 0.01),
                (x + 0.1, EYE_Z - 0.06)], 0.026, ink, parent)


def locked(parent, ink, glint):
    """Brows down, staring straight ahead."""
    for side in (-1, 1):
        x = side * EYE_X
        patch(oval(x, EYE_Z - 0.01, 0.062, 0.078), ink, parent, 0.02)
        ball("glint", on_pot(x + 0.022, EYE_Z + 0.022, 0.03), 0.02, glint, parent)
        stroke([(side * 0.11, EYE_Z + 0.085), (side * 0.36, EYE_Z + 0.165)], 0.03, ink, parent, 0.02)
    stroke([(-0.085, MOUTH_Z + 0.02), (0.085, MOUTH_Z + 0.02)], 0.025, ink, parent)
    cheeks(parent)


def coding(parent, ink, glint):
    """Square glasses lit by a screen, eyes running along the lines. The eyes are what moves."""
    lens = material("lens", "#c9f7d9", 0.1, Emission_Color=rgb("#7dffb0"), Emission_Strength=0.45)
    eyes = empty("eyes", parent)
    for side in (-1, 1):
        x = side * EYE_X
        rim = oval(x, EYE_Z, 0.155, 0.125, power=4)
        patch(rim, lens, parent, 0.02)
        stroke(rim + rim[:1], 0.022, ink, parent, 0.03)
        patch(oval(x, EYE_Z, 0.045, 0.062), ink, eyes, 0.03)
        stroke([(side * 0.39, EYE_Z + 0.03), (side * 0.52, EYE_Z + 0.06)], 0.019, ink, parent, 0.02)
    stroke([(-0.08, EYE_Z + 0.02), (0, EYE_Z + 0.04), (0.08, EYE_Z + 0.02)], 0.02, ink, parent, 0.03)
    stroke(arc(0.015, MOUTH_Z + 0.015, 0.06, 0.025), 0.023, ink, parent)
    return eyes


def music(parent, ink, glint):
    """Eyes shut, singing along, with notes floating off her."""
    happy_eyes(parent, ink)
    mouth = [(0.075 * math.cos(a), MOUTH_Z + 0.02 + (0.09 if math.sin(a) < 0 else 0.012) * math.sin(a)) for a in (i / 32 * TAU for i in range(32))]
    patch(mouth, material("inside", "#7d2226", 0.5), parent)
    stroke(mouth + mouth[:1], 0.02, ink, parent, 0.012)
    red = material("note", "#c8102e", 0.35, Coat_Weight=0.6)
    for x, z, size, beamed in ((0.44, EYE_Z + 0.1, 1.0, False), (-0.47, EYE_Z + 0.02, 0.85, True)):
        heads = [(x, z)] + ([(x + 0.11 * size, z + 0.03 * size)] if beamed else [])
        for hx, hz in heads:
            patch([(hx + 0.042 * size * math.cos(a) * 1.25, hz + 0.03 * size * math.sin(a)) for a in (i / 24 * TAU for i in range(24))], red, parent, 0.02)
            stroke([(hx + 0.05 * size, hz + 0.005), (hx + 0.05 * size, hz + 0.19 * size)], 0.013, red, parent, 0.02)
        top = [(hx + 0.05 * size, hz + 0.19 * size) for hx, hz in heads]
        stroke(top if beamed else [top[0], (top[0][0] + 0.06 * size, top[0][1] - 0.06 * size)], 0.016, red, parent, 0.02)
    cheeks(parent)


FACES = {"locked": locked, "coding": coding, "music": music}


def face(mood, parent):
    ink = material("ink", "#160a0c", 0.3)
    glint = material("glint", "#ffffff", 0.2, Emission_Color=(1, 1, 1, 1), Emission_Strength=0.6)
    for side in (-1, 1):
        x = side * EYE_X
        if mood == "dormant":
            stroke(arc(x, EYE_Z, 0.1, 0.055), 0.024, ink, parent)
            continue
        r = {"thirsty": 0.07, "budding": 0.085, "full-bloom": 0.1}[mood]   # open eyes
        eye = ball("eye", on_pot(x, EYE_Z, -0.015), r, ink, parent, 1.15)
        eye.scale[1] = 0.35
        eye.rotation_euler[2] = math.asin(x / outside(EYE_Z))
        ball("glint", on_pot(x - side * 0.02 + 0.006, EYE_Z + 0.036, 0.022), r * 0.3, glint, parent)
        if mood == "full-bloom":                     # sparkling: a second, smaller glint
            ball("glint", on_pot(x + side * 0.03, EYE_Z - 0.03, 0.022), r * 0.16, glint, parent)
        if mood == "thirsty":                        # heavy lids
            stroke([(x - side * 0.1, EYE_Z + 0.105), (x + side * 0.08, EYE_Z + 0.06)], 0.02, ink, parent, 0.02)
    if mood == "full-bloom":
        mouth = [(0.12 * math.cos(a), MOUTH_Z + 0.04 + (0.14 if math.sin(a) < 0 else 0.0) * math.sin(a)) for a in (i / 40 * TAU for i in range(40))]
        patch(mouth, material("inside", "#7d2226", 0.5), parent)
        patch(oval(0, MOUTH_Z - 0.055, 0.06, 0.03), material("tongue", "#ff8d94", 0.4), parent, 0.02)
        stroke(mouth + mouth[:1], 0.021, ink, parent)
    elif mood == "thirsty":                          # a wobbly, parched little mouth, and a bead of sweat
        stroke([(-0.07 + 0.14 * i / 16, MOUTH_Z + 0.02 + 0.012 * math.sin(i / 16 * 3 * TAU)) for i in range(17)], 0.02, ink, parent)
        drop = [(0.43 + 0.04 * math.cos(a) * (1 - max(math.sin(a), 0) * 0.85), EYE_Z + 0.08 + 0.05 * math.sin(a) + 0.03 * max(math.sin(a), 0))
                for a in (i / 32 * TAU for i in range(32))]
        patch(drop, material("sweat", "#8fd3ff", 0.1, Emission_Color=rgb("#bfe8ff"), Emission_Strength=0.2), parent, 0.02)
    elif mood == "budding":
        stroke(arc(0, MOUTH_Z + 0.02, 0.05, 0.03), 0.022, ink, parent)
    else:
        stroke(arc(0, MOUTH_Z + 0.025, 0.065, 0.04), 0.024, ink, parent)
    cheeks(parent)


# ------------------------------------------------------------------ the rose
PETALS = 18
BLOOM = 1.4                          # how big the flower is, against the pot


def petal_shape(k, bloom, nv=15, nu=13):
    """One petal, k from the innermost (0) to the outermost (1), in the bloom's frame facing +x.
    Returns its points and how far along it each is."""
    open_ = min(max(bloom, 0), 1.25)
    length = 0.22 + 0.4 * k ** 0.7
    wide = 0.12 + 0.3 * k ** 0.9
    r0 = 0.025 + 0.1 * k
    z0 = 0.06 * (1 - k)
    tilt = -0.15 + (0.12 + 0.5 * open_) * k ** 1.2
    curl = 0.15 + (0.25 + 0.95 * open_) * k ** 1.6
    roll = 0.3 + 1.5 * open_ * k ** 1.3              # the top corners roll back to points
    v = np.linspace(0, 1, nv)[:, None]
    u = np.linspace(-1, 1, nu)[None, :]
    lean = tilt + curl * v ** 2.2 + roll * u ** 2 * v ** 3
    step = length / (nv - 1)
    mid = (lean[1:] + lean[:-1]) / 2
    r = r0 + np.concatenate([np.zeros((1, nu)), np.cumsum(np.sin(mid) * step, 0)])
    z = z0 + np.concatenate([np.zeros((1, nu)), np.cumsum(np.cos(mid) * step, 0)])
    shape = (0.35 + 0.65 * np.sin(np.minimum(v / 0.72, 1) * math.pi / 2)) * np.sqrt(np.clip(1 - (np.maximum(v - 0.72, 0) / 0.3) ** 2, 0.04, 1))
    half = np.minimum(wide * shape / np.maximum(r, 0.03), 1.75)
    r = r - 0.03 * (1 - u ** 2) * v * (1 - k * 0.5)  # each petal cups a little in the middle
    a = u * half
    pts = np.stack([r * np.cos(a), r * np.sin(a), z + 0 * a], -1).reshape(-1, 3)
    return pts, np.broadcast_to(v, (nv, nu)).reshape(-1)


class Bloom:
    """The flower: petals in a spiral, re-shaped every frame for how open it is, over a ring of sepals."""

    def __init__(self, parent):
        self.root = empty("bloom", parent)
        skin, self.petals = velvet(), []
        for i in range(PETALS):
            pts, along = petal_shape(i / (PETALS - 1), 0.7)
            ob = mesh("petal", pts.tolist(), grid(15, 13), skin, self.root)
            ob.rotation_euler[2] = i * GOLDEN
            ob.data.attributes.new("along", "FLOAT", "POINT").data.foreach_set("value", along.astype("f"))
            thicken(ob, 0.012)
            self.petals.append(ob)
        green = material("sepal", "#3c7a2e", 0.45, Subsurface_Weight=0.1)
        for i in range(5):                           # sepals, curling down under the petals
            v = np.linspace(0, 1, 10)[:, None]
            u = np.linspace(-1, 1, 5)[None, :]
            bend = 0.9 + 1.4 * v
            r = 0.06 + np.cumsum(np.sin(bend) * 0.03, 0)
            z = 0.02 + np.cumsum(np.cos(bend) * 0.03, 0)
            half = 0.06 * (1 - v) ** 0.8 / r
            pts = np.stack([r * np.cos(u * half), r * np.sin(u * half), z + 0 * u], -1).reshape(-1, 3)
            ob = mesh("sepal", pts.tolist(), grid(10, 5), green, self.root)
            ob.rotation_euler[2] = i * TAU / 5 + 0.3
            thicken(ob, 0.012)
        ball("hip", (0, 0, 0.0), 0.075, green, self.root, 0.8)

    def shape(self, bloom):
        for i, ob in enumerate(self.petals):
            pts, _ = petal_shape(i / (PETALS - 1), bloom)
            ob.data.vertices.foreach_set("co", pts.astype("f").ravel())
            ob.data.update()


def leaf(parent, mat):
    """A rose leaf on a short stalk, folded along its middle and dipping at the tip, pointing along +x."""
    nv, nu, stalk, length, wide = 24, 9, 0.1, 0.6, 0.21
    v = np.linspace(0, 1, nv)[:, None]
    u = np.linspace(-1, 1, nu)[None, :]
    teeth = 1 + 0.06 * np.sin(v * 46) * (v > 0.1)
    w = wide * np.sin(np.clip(v, 0, 1) ** 0.75 * math.pi) * teeth
    x = stalk + v * length
    y = u * w
    z = 0.06 * np.abs(u) * (w / wide) - 0.12 * v ** 2   # folded up along the middle, dipping at the tip
    pts = np.stack([x + 0 * u, y, z], -1).reshape(-1, 3)
    hold = empty("leaf", parent)
    ob = mesh("leaf", pts.tolist(), grid(nv, nu), mat, hold)
    thicken(ob, 0.014)
    cu = bpy.data.curves.new("stalk", "CURVE")
    cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.02, 4
    line = cu.splines.new("POLY")
    line.points.add(1)
    line.points[0].co, line.points[1].co = (0, 0, 0, 1), (stalk + 0.03, 0, 0, 1)
    cu.materials.append(mat)
    st = bpy.data.objects.new("stalk", cu)
    st.parent = hold
    bpy.context.collection.objects.link(st)
    return hold


class Stem:
    """The stem, re-bent every frame: a tube along stem_path(), with two thorns."""

    def __init__(self, parent, mat):
        cu = bpy.data.curves.new("stem", "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution = "3D", 0.045, 6
        cu.use_fill_caps = True
        self.line = cu.splines.new("POLY")
        self.line.points.add(27)
        cu.materials.append(mat)
        self.ob = bpy.data.objects.new("stem", cu)
        self.ob.parent = parent
        bpy.context.collection.objects.link(self.ob)
        thorn = material("thorn", "#6b3d25", 0.4)
        self.thorns = []
        for at, turn in ((0.55, 2.2), (0.75, -0.7)):
            bpy.ops.mesh.primitive_cone_add(vertices=16, radius1=0.035, depth=0.09)
            ob = bpy.context.object
            ob.parent = parent
            ob.data.materials.append(thorn)
            self.thorns.append((ob, at, turn))

    def shape(self, bend, yaw):
        pts, tip = stem_path(bend)
        for p, at in zip(self.line.points, pts):
            p.co = (*at, 1)
        for ob, at, turn in self.thorns:
            i = at * (len(pts) - 1)
            j = int(i)
            here = pts[j] + (pts[j + 1] - pts[j]) * (i - j)
            along = Vector(pts[j + 1] - pts[j]).normalized()
            out = Vector((math.cos(turn + yaw), math.sin(turn + yaw), 0))
            out = (out - along * out.dot(along)).normalized()
            ob.location = Vector(here) + out * 0.05
            ob.rotation_euler = (out + along * 0.5).to_track_quat("Z", "Y").to_euler()
        return pts, tip


# ------------------------------------------------------------------ the scene
def light(name, at, size, power, color="#ffffff", aim=(0, 0, 1.3)):
    data = bpy.data.lights.new(name, "AREA")
    data.shape, data.size, data.size_y, data.energy = "RECTANGLE", size[0], size[1], power
    data.color = rgb(color)[:3]
    ob = bpy.data.objects.new(name, data)
    ob.location = at
    ob.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.collection.objects.link(ob)


def gpu(s):
    """Render on the graphics card if there is one."""
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for kind in ("CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            prefs.compute_device_type = kind
            prefs.get_devices()
        except (TypeError, ValueError):
            continue
        cards = [d for d in prefs.devices if d.type == kind]
        if cards:
            for d in prefs.devices:
                d.use = d.type == kind
            s.cycles.device = "GPU"
            return kind
    s.cycles.device = "CPU"
    return "CPU"


def build(mood, samples, scale, only_face=None):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine, s.cycles.samples = "CYCLES", samples
    print("rendering on", gpu(s))
    s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.transparent_max_bounces = True, 6, 8
    s.render.use_persistent_data = True
    s.render.film_transparent = True
    s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, H, scale
    s.render.image_settings.file_format, s.render.image_settings.color_mode = "PNG", "RGBA"
    s.view_settings.view_transform = "Standard"
    s.world = bpy.data.worlds.new("sky")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[0].default_value = rgb("#f5e6e4")
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0.55

    root = empty("root")
    lean = empty("lean", root)
    body = empty("body", lean)
    pot(body)
    green = material("stem", "#2f6b27", 0.42, Subsurface_Weight=0.1, Coat_Weight=0.3)
    stem = Stem(lean, green)                         # bent in her frame, so it is not fixed to her turn
    bloom = Bloom(lean)
    leaves = [leaf(lean, material("leaf", "#2e7a2c", 0.62, Specular_IOR_Level=0.3, Subsurface_Weight=0.15)) for _ in (-1, 1)]
    looks, eyes = empty("looks", body), None
    if only_face:
        eyes = FACES[only_face](looks, material("ink", "#160a0c", 0.3), material("glint", "#ffffff", 0.2, Emission_Color=(1, 1, 1, 1), Emission_Strength=0.6))
    elif mood != "blooming":
        face(mood, looks)

    bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, 0))
    floor = bpy.context.object
    floor.is_shadow_catcher = True

    if only_face:                                    # the rest of her still hides the face where it is in front
        worn = set(looks.children_recursive)
        for ob in s.objects:
            if ob not in worn and ob.type in ("MESH", "CURVE"):
                ob.is_holdout = True
        floor.hide_render = True

    light("key", (-3.2, -4.2, 5.2), (2.6, 2.6), 330, "#fff1e6")
    light("front", (0.6, -7, 1.2), (3, 2), 110, "#fff4ee", (0, 0, 0.9))
    light("strip", (3.4, -3.4, 2.4), (0.5, 3.4), 95)
    light("rim", (1.5, 4.2, 4.2), (3, 1.5), 300, "#ffd6dc")

    cam = bpy.data.cameras.new("cam")
    cam.lens, cam.sensor_fit = 100, "VERTICAL"
    ob = bpy.data.objects.new("cam", cam)
    ob.location, ob.rotation_euler = (0, -15.4, 3.95), (math.radians(81.5), 0, 0)
    bpy.context.collection.objects.link(ob)
    s.camera = ob
    return (root, lean, body, stem, bloom, leaves), eyes


def pose(p, state, rig):
    """Put her where motion() says, with the stem, bloom and leaves where simulate() says."""
    root, lean, body, stem, bloom, leaves = rig
    r = math.radians
    root.location[0] = p["x"]
    lean.location[2], lean.rotation_euler = p["lift"], (r(p["pitch"]), r(p["roll"]), 0)
    wide = 1 / math.sqrt(p["stretch"])
    lean.scale = (wide, wide, p["stretch"])
    yaw = r(p["yaw"])
    body.rotation_euler[2] = yaw
    pts, tip = stem.shape(state["bend"], yaw)
    # the bloom sits on the stem's tip, pointing along it, turned with her
    up = Vector(tip)
    tilt = Vector((0, 0, 1)).rotation_difference(up).to_matrix().to_4x4()
    bloom.root.matrix_basis = Matrix.Translation(Vector(pts[-1])) @ tilt @ Matrix.Rotation(yaw, 4, "Z") @ Matrix.Diagonal((BLOOM,) * 3 + (1,))
    bloom.shape(state["bloom"])
    # the leaves grow from the stem, one each side, and turn with her, trailing behind when she spins
    i = LEAF_AT * (len(pts) - 1)
    j = int(i)
    base = Vector(pts[j] + (pts[j + 1] - pts[j]) * (i - j))
    for k, (side, hold) in enumerate(zip((-1, 1), leaves)):
        hold.location = base
        hold.rotation_euler = (0, -state["lift"][k], yaw + state["swing"][k] + (math.pi if side < 0 else 0) + side * 0.18)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("mood", choices=SECONDS)
    p.add_argument("--out", default="frames")
    p.add_argument("--face", choices=FACES, help="just this face, for blooming")
    p.add_argument("--only", type=int, nargs="*", help="just these frames")
    p.add_argument("--samples", type=int, default=32)
    p.add_argument("--scale", type=int, default=100, help="percent of full size")
    a = p.parse_args(argv)
    track, _ = simulate(a.mood)
    rig, eyes = build(a.mood, a.samples, a.scale, a.face)
    folder = a.mood + ("-" + a.face if a.face else "")
    for i in range(len(track)) if a.only is None else a.only:
        pose(motion(a.mood, times(a.mood)[i]), track[i], rig)
        if eyes:                                     # along a line, back, and along the next, three times a loop
            line = i / len(track) * 3 % 1
            eyes.location[0] = 0.028 * (-1 + 2 * (line / 0.8 if line < 0.8 else (1 - line) / 0.2))
        bpy.context.scene.render.filepath = os.path.abspath(os.path.join(a.out, folder, "%02d.png" % i))
        bpy.ops.render.render(write_still=True)


if __name__ == "__main__":
    main()

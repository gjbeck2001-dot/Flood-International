"""Flood OS curriculum video — Blender stills.

Renders one 1920x1080 still per scene in the Flood palette and writes the
screen position of each labelled object to anchors.json, so the HyperFrames
overlay can pin its labels to the 3D objects.

Run:  python scenes.py [scene ...]      (needs the `bpy` module, Blender 5.x)
"""
import json
import math
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.environ.get("OUTDIR") or os.path.join(HERE, "..", "assets", "renders")
SAMPLES = int(os.environ.get("SAMPLES", "96"))
RES = (1920, 1080)

# Flood palette (site CSS): warm black, cream, amber, crimson, sienna
def srgb(hexstr):
    h = hexstr.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c) + (1.0,)

BLACK, BROWN, CREAM = srgb("#1A1410"), srgb("#2E1F0F"), srgb("#F5F0E8")
AMBER, CRIMSON, SIENNA, TAUPE = srgb("#C4922A"), srgb("#8B1A1A"), srgb("#8B4513"), srgb("#8B7355")


# ---------------------------------------------------------------- setup
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.cycles.samples = SAMPLES
    s.cycles.use_denoising = True
    s.cycles.max_bounces = 6
    s.render.resolution_x, s.render.resolution_y = RES
    s.render.resolution_percentage = int(os.environ.get("PCT", "100"))
    s.render.image_settings.file_format = "PNG"
    try:
        s.view_settings.view_transform = "AgX"
        s.view_settings.look = "AgX - Medium High Contrast"
    except Exception:
        pass
    world = bpy.data.worlds.new("World")
    s.world = world
    world.use_nodes = True
    bg = world.node_tree.nodes["Background"]
    bg.inputs[0].default_value = srgb("#140F0B")
    bg.inputs[1].default_value = 0.35
    return s


def mat(name, color, metal=0.0, rough=0.4, emit=None, strength=0.0, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = color
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
    if emit:
        p.inputs["Emission Color"].default_value = emit
        p.inputs["Emission Strength"].default_value = strength
    return m


def materials():
    return {
        "gold": mat("gold", AMBER, metal=1.0, rough=0.28),
        "brushed": mat("brushed", srgb("#B8862A"), metal=1.0, rough=0.45),
        "cream": mat("cream", CREAM, rough=0.35, coat=0.6),
        "ink": mat("ink", srgb("#231A13"), rough=0.3, coat=0.8),
        "crimson": mat("crimson", CRIMSON, rough=0.3, coat=0.7),
        "glow": mat("glow", AMBER, emit=srgb("#FFB347"), strength=9.0),
        "glow_soft": mat("glow_soft", AMBER, emit=srgb("#E0A040"), strength=3.0),
        "glow_red": mat("glow_red", CRIMSON, emit=srgb("#C0392B"), strength=5.0),
        "floor": mat("floor", srgb("#17110D"), rough=0.22, coat=0.4),
        "dim": mat("dim", srgb("#3A2C20"), rough=0.5),
    }


def floor(m, z=0.0):
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 0, z))
    bpy.context.object.data.materials.append(m["floor"])


def box(loc, size, material, bevel=0.06, rot=(0, 0, 0), name=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.scale = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments = bevel, 4
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    if name:
        o.name = name
    return o


def sphere(loc, r, material, name=None):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=48, ring_count=24)
    o = bpy.context.object
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    if name:
        o.name = name
    return o


def torus(loc, major, minor, material, rot=(0, 0, 0), name=None):
    bpy.ops.mesh.primitive_torus_add(location=loc, rotation=rot, major_radius=major,
                                     minor_radius=minor, major_segments=96, minor_segments=24)
    o = bpy.context.object
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    if name:
        o.name = name
    return o


def cylinder(loc, r, depth, material, rot=(0, 0, 0), name=None, verts=64):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, location=loc, rotation=rot, vertices=verts)
    o = bpy.context.object
    o.data.materials.append(material)
    bpy.ops.object.shade_smooth()
    if name:
        o.name = name
    return o


def tube(a, b, r, material):
    a, b = Vector(a), Vector(b)
    d = b - a
    o = cylinder((a + b) / 2, r, d.length, material)
    o.rotation_mode = "QUATERNION"
    o.rotation_quaternion = Vector((0, 0, 1)).rotation_difference(d.normalized())
    return o


def area(loc, target, energy, size, color=(1.0, 0.85, 0.65)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    l = bpy.context.object
    l.data.energy, l.data.size, l.data.color = energy, size, color
    look_at(l, target)
    return l


def look_at(o, target):
    d = Vector(target) - o.location
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def camera(loc, target, lens=50, shift_x=0.0, dof=None, fstop=2.8):
    bpy.ops.object.camera_add(location=loc)
    c = bpy.context.object
    c.data.lens = lens
    c.data.shift_x = shift_x
    look_at(c, target)
    if dof:
        c.data.dof.use_dof = True
        c.data.dof.focus_distance = (Vector(dof) - Vector(loc)).length
        c.data.dof.aperture_fstop = fstop
    bpy.context.scene.camera = c
    return c


def studio(key=(6, -6, 7), target=(0, 0, 1), k=900, rim=700, fill=150):
    area(key, target, k, 5)
    area((-7, 5, 5), target, rim, 4, (1.0, 0.7, 0.45))
    area((-6, -7, 3), target, fill, 6, (0.95, 0.9, 0.85))


def anchors_of(names):
    s = bpy.context.scene
    bpy.context.view_layer.update()
    out = {}
    for n in names:
        o = bpy.data.objects[n]
        p = world_to_camera_view(s, s.camera, o.matrix_world.translation)
        out[n] = [round(p.x * RES[0]), round((1 - p.y) * RES[1])]
    return out


# ---------------------------------------------------------------- scenes
# Camera shift puts the subject on the right ~55% of frame; text lives left.

def s01_hero(m):
    floor(m)
    layers = [m["ink"], m["cream"], m["gold"], m["cream"], m["ink"]]
    for i, mm in enumerate(layers):
        box((0, 0, 0.32 + i * 0.62), (2.6, 2.6, 0.5), mm, bevel=0.08)
        box((0, 0, 0.62 + i * 0.62), (2.5, 2.5, 0.06), m["glow"], bevel=0.02)
    box((0, 0, 3.6), (1.2, 1.2, 0.12), m["crimson"], bevel=0.04)
    studio(target=(0, 0, 1.8), k=1100)
    camera((7.5, -8.2, 4.2), (0, 0, 1.75), lens=42, shift_x=-0.2, dof=(0, 0, 1.6), fstop=4)
    return []


def s02_scattered(m):
    import random
    random.seed(7)
    floor(m)
    mats = [m["cream"], m["ink"], m["brushed"], m["dim"], m["crimson"]]
    for _ in range(34):
        x, y = random.uniform(-3.2, 3.4), random.uniform(-2.6, 3.0)
        sz = random.uniform(0.25, 0.75)
        z = sz / 2 + random.choice([0, 0, 0, random.uniform(0.3, 1.6)])
        box((x, y, z), (sz, sz * random.uniform(0.6, 1.3), sz * random.uniform(0.3, 1)),
            random.choice(mats), bevel=0.03,
            rot=(random.uniform(-0.5, 0.5), random.uniform(-0.5, 0.5), random.uniform(0, 3.1)))
    studio(target=(0, 0, 0.5), k=700, rim=500)
    camera((7, -8, 5.2), (0.2, 0.2, 0.4), lens=45, shift_x=-0.18, dof=(0, 0, 0.5), fstop=3.2)
    return []


def s03_stack(m):
    floor(m, z=-0.2)
    mats = [m["ink"], m["cream"], m["brushed"], m["cream"], m["gold"]]
    names = []
    for i, mm in enumerate(mats):
        z = 0.3 + i * 1.05
        box((0, 0, z), (3.0, 2.0, 0.42), mm, bevel=0.07, name=f"L{i + 1}")
        box((1.56, 0, z), (0.06, 1.7, 0.1), m["glow"], bevel=0.0)
        names.append(f"L{i + 1}")
    studio(target=(0, 0, 2.3), k=1100, rim=800)
    camera((8.0, -7.2, 4.6), (0, 0, 2.3), lens=36, shift_x=-0.17)
    return names


def s04_file(m):
    floor(m)
    box((0, 0, 0.25), (3.4, 2.4, 0.5), m["ink"], bevel=0.06)
    card = box((0, 0.2, 2.05), (2.3, 0.12, 3.0), m["cream"], bevel=0.05, rot=(math.radians(-8), 0, 0))
    def on_card(o, x, z):
        o.parent = card
        o.location = (x, -0.072, z)
        o.rotation_euler = (0, 0, 0)
    on_card(box((0, 0, 0), (1.9, 0.02, 0.07), m["glow"], bevel=0), 0, 1.25)
    for i, w in enumerate([1.1, 1.8, 1.5, 1.7, 1.2, 1.6, 0.9, 1.4]):
        o = box((0, 0, 0), (w, 0.02, 0.07), m["gold"] if i == 0 else m["dim"], bevel=0.01)
        on_card(o, -0.95 + w / 2, 0.9 - i * 0.26 - (0.12 if i else 0))
    studio(target=(0, 0, 1.8), k=1200, rim=900)
    camera((5.2, -8.5, 3.2), (0, 0, 1.8), lens=55, shift_x=-0.18, dof=(0, 0, 1.9), fstop=4)
    return []


def s05_filter(m):
    floor(m)
    names = []
    for i, (r, z) in enumerate([(2.4, 3.9), (1.9, 3.0), (1.4, 2.1), (0.9, 1.2)]):
        torus((0, 0, z), r, 0.09, m["gold"] if i % 2 == 0 else m["cream"], name=f"R{i + 1}")
        torus((0, 0, z), r, 0.025, m["glow_soft"])
        names.append(f"R{i + 1}")
    cylinder((0, 0, 0.3), 0.55, 0.6, m["ink"])
    for i in range(3):  # what passes
        sphere((0, 0, 0.72 + i * 0.0) if i == 0 else (0.15 * i, -0.1, 1.6 + i * 0.9), 0.16, m["glow"])
    for x, y in [(2.8, -1.2), (3.3, 0.6), (-2.9, -0.7), (2.4, 1.9), (-2.2, 1.6)]:  # what gets cut
        sphere((x, y, 0.2), 0.2, m["dim"])
    studio(target=(0, 0, 2), k=1000)
    camera((7.2, -8.0, 5.0), (0, 0, 2.1), lens=38, shift_x=-0.18)
    return names


def s06_workflow(m):
    floor(m)
    pts = [(-4.2, 1.8), (-2.1, 0.6), (0, 0), (2.1, -0.6), (4.2, -1.8)]
    names = []
    for i, (x, y) in enumerate(pts):
        mm = m["gold"] if i == 2 else (m["cream"] if i % 2 == 0 else m["ink"])
        box((x, y, 0.55), (1.1, 1.1, 1.1), mm, bevel=0.12, name=f"N{i + 1}")
        box((x, y, 1.13), (0.7, 0.7, 0.04), m["glow"], bevel=0.01)
        names.append(f"N{i + 1}")
        if i:
            px, py = pts[i - 1]
            tube((px, py, 0.55), (x, y, 0.55), 0.07, m["glow_soft"])
    studio(target=(0, 0, 0.6), k=1100)
    camera((6.5, -9.5, 6.0), (0.1, 0, 0.4), lens=33, shift_x=-0.16)
    return names


def s07_skill(m):
    floor(m)
    torus((0, 0, 2.3), 2.0, 0.06, m["glow_soft"], rot=(math.radians(90), 0, 0))
    names = []
    for i in range(6):
        a = math.radians(90 - i * 60)
        p = (2.0 * math.cos(a), 0, 2.3 + 2.0 * math.sin(a))
        sphere(p, 0.36, m["gold"] if i == 5 else (m["cream"] if i % 2 == 0 else m["crimson"]), name=f"B{i + 1}")
        names.append(f"B{i + 1}")
    box((0, 0, 2.3), (0.9, 0.9, 0.9), m["ink"], bevel=0.1, rot=(0.6, 0.5, 0.7))
    cylinder((0, 0, 0.1), 1.6, 0.2, m["ink"])
    studio(target=(0, 0, 2.3), key=(5, -8, 6), k=1100)
    camera((2.6, -10.5, 2.9), (0, 0, 2.3), lens=38, shift_x=-0.2)
    return names


def s08_registry(m):
    import random
    random.seed(3)
    floor(m)
    lit = {(1, 2), (3, 0), (4, 3), (0, 4), (2, 5), (5, 1)}
    for i in range(6):
        for j in range(7):
            on = (i, j) in lit
            h = 0.35 + (0.25 if on else random.uniform(0, 0.12))
            box((i * 0.95 - 2.4, j * 0.95 - 2.8, h / 2), (0.8, 0.8, h),
                m["gold"] if on else (m["cream"] if (i + j) % 3 == 0 else m["ink"]), bevel=0.05)
            if on:
                box((i * 0.95 - 2.4, j * 0.95 - 2.8, h + 0.01), (0.55, 0.55, 0.02), m["glow"], bevel=0)
    studio(target=(0, 0, 0.3), k=900, rim=700)
    camera((6.8, -7.8, 7.0), (0.0, 0.3, 0.0), lens=42, shift_x=-0.17, dof=(0, 0, 0.3), fstop=5)
    return []


def s09_steps(m):
    floor(m)
    names = []
    for i in range(4):
        h = 0.5 + i * 0.6
        box((i * 1.6 - 2.4, 0, h / 2), (1.45, 2.2, h), [m["ink"], m["cream"], m["ink"], m["gold"]][i],
            bevel=0.06, name=f"S{i + 1}")
        box((i * 1.6 - 2.4, -1.11, h - 0.08), (1.2, 0.02, 0.05), m["glow"], bevel=0)
        names.append(f"S{i + 1}")
    sphere((2.4, 0, 2.6), 0.22, m["glow"])
    studio(target=(0, 0, 1), k=1100)
    camera((5.0, -9.6, 4.0), (0.0, 0, 1.2), lens=34, shift_x=-0.17)
    return names


def s10_outcomes(m):
    floor(m)
    names = []
    xs = [-3.3, -1.1, 1.1, 3.3]
    for i, x in enumerate(xs):
        cylinder((x, 0, 0.45), 0.8, 0.9, m["ink"], name=f"P{i + 1}")
        cylinder((x, 0, 0.92), 0.82, 0.04, m["glow_soft"])
        names.append(f"P{i + 1}")
    # 1 operating file
    box((xs[0], 0, 1.6), (0.9, 0.08, 1.2), m["cream"], bevel=0.03, rot=(0, 0, 0.25))
    # 2 workflow: three linked nodes
    for k in range(3):
        box((xs[1] - 0.4 + k * 0.4, 0, 1.2 + k * 0.28), (0.3, 0.3, 0.3), m["gold"] if k == 1 else m["cream"], bevel=0.05)
    # 3 skill ring
    torus((xs[2], 0, 1.65), 0.5, 0.09, m["gold"], rot=(math.radians(90), 0, 0.3))
    # 4 log: stacked thin slabs
    for k in range(5):
        box((xs[3], 0, 1.05 + k * 0.13), (0.9, 0.7, 0.09), m["cream"] if k % 2 else m["brushed"], bevel=0.02, rot=(0, 0, k * 0.08))
    studio(target=(0, 0, 1.2), k=1200, rim=800)
    camera((2.6, -10.5, 3.6), (0.0, 0, 1.2), lens=35, shift_x=-0.12)
    return names


SCENES = {f.__name__: f for f in [s01_hero, s02_scattered, s03_stack, s04_file, s05_filter,
                                    s06_workflow, s07_skill, s08_registry, s09_steps, s10_outcomes]}


def main(which):
    os.makedirs(OUT, exist_ok=True)
    apath = os.path.join(OUT, "anchors.json")
    anchors = json.load(open(apath)) if os.path.exists(apath) else {}
    for name in which:
        reset()
        labels = SCENES[name](materials())
        bpy.context.scene.render.filepath = os.path.join(OUT, f"{name}.png")
        bpy.ops.render.render(write_still=True)
        anchors[name] = anchors_of(labels)
        json.dump(anchors, open(apath, "w"), indent=1)
        print("rendered", name, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:] or list(SCENES))

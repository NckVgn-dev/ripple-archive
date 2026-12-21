"""
Pop Pop Bubbles! - standalone 10-second 3D sample, rendered on YOUR graphics card.

Self-contained: it builds the whole scene from scratch, needs no internet, uploads
nothing, and only writes into its own output folder. It doesn't touch your other
videos, your channel or your shorts pipeline.

Needs Blender 4.2 or newer (free from blender.org).

  Quick look (540x960, fast):
      blender -b -P pip_sample.py -- --preview
  Full quality (1080x1920):
      blender -b -P pip_sample.py
  Single still frame to check the look:
      blender -b -P pip_sample.py -- --preview --still 230

Options (after the "--"):
  --out DIR        output folder (default: pip_sample_output next to this file)
  --preview        half resolution, fewer samples
  --engine NAME    eevee (default, fastest on a GPU) or cycles (slower, path traced)
  --frames A-B     render only part of the 300 frames, such as 1-60
  --still N        render frame N as a PNG instead of a video
  --samples N      override the render samples (lower = faster, noisier)
"""

import argparse
import math
import os
import random
import sys
import wave

import bpy
from mathutils import Vector

FPS = 30
SECONDS = 10
FRAMES = FPS * SECONDS
BEAT = 15  # frames per beat at 120 BPM

# ---------------------------------------------------------------- arguments
argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
ap = argparse.ArgumentParser()
here = os.path.dirname(os.path.abspath(__file__))
ap.add_argument("--out", default=os.path.join(here, "pip_sample_output"))
ap.add_argument("--preview", action="store_true")
ap.add_argument("--engine", default="eevee", choices=["eevee", "cycles"])
ap.add_argument("--frames", default=None)
ap.add_argument("--still", type=int, default=None)
ap.add_argument("--samples", type=int, default=None)
args = ap.parse_args(argv)
OUT = os.path.abspath(args.out)
os.makedirs(OUT, exist_ok=True)

random.seed(7)

# ---------------------------------------------------------------- reset scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.fps = FPS
scene.frame_start, scene.frame_end = 1, FRAMES
prefs_edit = bpy.context.preferences.edit


# ---------------------------------------------------------------- helpers
def set_input(node, names, value):
    for n in names if isinstance(names, (list, tuple)) else [names]:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return


def material(name, color, rough=0.35, emit=0.0, alpha=1.0, coat=0.0, sss=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    set_input(p, "Base Color", (*color, 1))
    set_input(p, "Roughness", rough)
    set_input(p, ["Coat Weight", "Clearcoat"], coat)
    set_input(p, ["Subsurface Weight", "Subsurface"], sss)
    if emit:
        set_input(p, ["Emission Color", "Emission"], (*color, 1))
        set_input(p, "Emission Strength", emit)
    if alpha < 1:
        set_input(p, "Alpha", alpha)
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
        elif hasattr(m, "blend_method"):
            m.blend_method = "BLEND"
    return m


def bubble_material(name):
    """Soap-film look: a rainbow ramp across the facing angle, mostly see-through."""
    m = material(name, (1, 1, 1), rough=0.05, alpha=0.45, coat=1.0)
    nt = m.node_tree
    p = nt.nodes.get("Principled BSDF")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    stops = [(0.0, (0.75, 0.95, 1.0)), (0.3, (1.0, 0.55, 0.85)), (0.55, (1.0, 0.95, 0.4)),
             (0.8, (0.45, 1.0, 0.6)), (1.0, (0.45, 0.6, 1.0))]
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for pos, col in stops[1:-1]:
        e = cr.elements.new(pos)
        e.color = (*col, 1)
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])
    em = "Emission Color" if "Emission Color" in p.inputs else "Emission"
    nt.links.new(ramp.outputs["Color"], p.inputs[em])
    set_input(p, "Emission Strength", 0.35)
    nt.links.new(lw.outputs["Facing"], p.inputs["Alpha"])
    return m


def smooth(obj, levels=2):
    for poly in obj.data.polygons:
        poly.use_smooth = True
    mod = obj.modifiers.new("subd", "SUBSURF")
    mod.levels = mod.render_levels = levels


def sphere(name, r, loc, mat, scale=(1, 1, 1), parent=None, subd=1):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=32, ring_count=16)
    o = bpy.context.active_object
    o.name = name
    o.scale = scale
    o.data.materials.append(mat)
    smooth(o, subd)
    if parent:
        o.parent = parent
    return o


def empty(name, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, None)
    scene.collection.objects.link(o)
    o.location = loc
    if parent:
        o.parent = parent
    return o


def kf(obj, frame, interp="BEZIER", **props):
    """Set properties and keyframe them. interp: BEZIER, LINEAR, CONSTANT, BACK, ELASTIC, BOUNCE..."""
    prefs_edit.keyframe_new_interpolation_type = interp
    for path, val in props.items():
        setattr(obj, path, val)
        obj.keyframe_insert(path, frame=frame)


S = lambda s: (s, s, s)  # uniform scale

# ---------------------------------------------------------------- materials
M = {
    "yellow": material("Pip Yellow", (1.0, 0.78, 0.12), rough=0.55, sss=0.15),
    "orange": material("Beak", (1.0, 0.42, 0.05), rough=0.3, coat=0.6),
    "white": material("Eye White", (1, 1, 1), rough=0.15, coat=1),
    "iris": material("Iris", (0.05, 0.35, 1.0), rough=0.1, coat=1),
    "pupil": material("Pupil", (0.01, 0.01, 0.03), rough=0.05, coat=1),
    "shine": material("Shine", (1, 1, 1), emit=6),
    "cheek": material("Cheek", (1.0, 0.35, 0.45), rough=0.6),
    "ring": material("Swim Ring", (0.1, 0.55, 1.0), rough=0.2, coat=1),
    "foam": material("Foam", (0.85, 0.9, 0.97), rough=0.45, sss=0.3),
    "water": material("Water", (0.35, 0.8, 1.0), rough=0.05, coat=1),
    "red": material("Red Bubble", (1.0, 0.1, 0.18), rough=0.05, coat=1),
    "blue": material("Blue Bubble", (0.1, 0.4, 1.0), rough=0.05, coat=1),
    "bubble": bubble_material("Soap Film"),
}
caption_mats = [material("Cap Pink", (1.0, 0.2, 0.55), emit=0.6, coat=1),
                material("Cap Blue", (0.1, 0.55, 1.0), emit=0.6, coat=1),
                material("Cap Yellow", (1.0, 0.8, 0.05), emit=0.6, coat=1),
                material("Cap Green", (0.2, 0.85, 0.3), emit=0.6, coat=1)]

# ---------------------------------------------------------------- world and set
world = bpy.data.worlds.new("Sky")
scene.world = world
world.use_nodes = True
world.node_tree.nodes["Background"].inputs[0].default_value = (0.75, 0.9, 1.0, 1)
world.node_tree.nodes["Background"].inputs[1].default_value = 0.35

# Pastel tile wall with a procedural checker.
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 6, 6), rotation=(math.pi / 2, 0, 0))
wall = bpy.context.active_object
wm = bpy.data.materials.new("Tiles")
wm.use_nodes = True
chk = wm.node_tree.nodes.new("ShaderNodeTexChecker")
chk.inputs["Color1"].default_value = (0.65, 0.88, 1.0, 1)
chk.inputs["Color2"].default_value = (1.0, 0.82, 0.92, 1)
chk.inputs["Scale"].default_value = 12
wm.node_tree.links.new(chk.outputs["Color"], wm.node_tree.nodes["Principled BSDF"].inputs["Base Color"])
set_input(wm.node_tree.nodes["Principled BSDF"], "Roughness", 0.25)
wall.data.materials.append(wm)

bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, -0.15))
bpy.context.active_object.data.materials.append(M["water"])

# Foam bank: linked copies of one sphere, so it stays light on memory.
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=3, radius=1)
foam_proto = bpy.context.active_object
foam_proto.data.materials.append(M["foam"])
for poly in foam_proto.data.polygons:
    poly.use_smooth = True
foam_mesh = foam_proto.data
bpy.data.objects.remove(foam_proto)
foam_col = bpy.data.collections.new("Foam")
scene.collection.children.link(foam_col)


def foam_ball(loc, r):
    o = bpy.data.objects.new("foam", foam_mesh)
    foam_col.objects.link(o)
    o.location = loc
    o.scale = (r, r, r * 0.85)
    return o


for _ in range(260):
    x = random.uniform(-6, 6)
    y = random.uniform(-3.2, 5)
    foam_ball((x, y, random.uniform(-0.1, 0.35) + 0.04 * abs(x)), random.uniform(0.3, 0.85))

# Burst cluster: fills the frame on the first and last frames (the loop point).
burst = []
for _ in range(34):
    home = Vector((random.uniform(-1.3, 1.3), random.uniform(-2.4, -0.6), random.uniform(0.0, 1.7)))
    r = random.uniform(0.35, 0.7)
    o = foam_ball(home, r)
    away = home + Vector((home.x * 4 + random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(1, 3)))
    burst.append((o, home.copy(), away, r))

for o, home, away, r in burst:
    kf(o, 1, location=home, scale=S(r))
    kf(o, 6, location=home, scale=S(r))
    kf(o, 16, "LINEAR", location=away, scale=S(0.001))
    kf(o, 266, location=away, scale=S(0.001))
    kf(o, 284, "BACK", location=home, scale=S(r))
    kf(o, FRAMES, location=home, scale=S(r))

# ---------------------------------------------------------------- Pip the duckling
pip = empty("Pip")
body = empty("Pip Body", parent=pip)  # squash and stretch happens here
sphere("Body", 0.95, (0, 0, 1.0), M["yellow"], scale=(1, 0.95, 0.92), parent=body)
sphere("Head", 0.8, (0, 0, 2.05), M["yellow"], parent=body)
bpy.ops.mesh.primitive_cone_add(radius1=0.09, depth=0.35, location=(0, 0.05, 2.9), rotation=(0.3, 0, 0))
tuft = bpy.context.active_object
tuft.data.materials.append(M["yellow"])
smooth(tuft, 1)
tuft.parent = body

bpy.ops.mesh.primitive_cone_add(radius1=0.22, depth=0.42, location=(0, -0.86, 1.93), rotation=(math.pi / 2, 0, 0))
beak = bpy.context.active_object
beak.scale = (1.35, 1, 0.6)
beak.data.materials.append(M["orange"])
smooth(beak, 2)
beak.parent = body

bpy.ops.mesh.primitive_torus_add(major_radius=0.98, minor_radius=0.24, location=(0, 0, 0.75))
ring = bpy.context.active_object
ring.data.materials.append(M["ring"])
smooth(ring, 1)
ring.parent = body

eyes, cheeks, wings = [], [], []
for side in (-1, 1):
    root = empty("Eye", (0.31 * side, -0.58, 2.2), parent=body)
    sphere("Eye White", 0.27, (0, 0, 0), M["white"], scale=(1, 0.6, 1.1), parent=root)
    sphere("Iris", 0.2, (0, -0.1, -0.02), M["iris"], scale=(1, 0.55, 1.1), parent=root)
    sphere("Pupil", 0.12, (0, -0.17, -0.02), M["pupil"], scale=(1, 0.5, 1.1), parent=root)
    sphere("Shine", 0.055, (0.07, -0.25, 0.1), M["shine"], parent=root, subd=0)
    sphere("Shine2", 0.03, (-0.06, -0.24, -0.1), M["shine"], parent=root, subd=0)
    eyes.append(root)
    cheeks.append(sphere("Cheek", 0.15, (0.52 * side, -0.6, 1.88), M["cheek"], scale=(1, 0.4, 0.7), parent=body))
    w = empty("Wing", (0.9 * side, 0, 1.25), parent=body)
    sphere("Wing", 0.36, (0.1 * side, 0, -0.1), M["yellow"], scale=(0.4, 0.75, 1), parent=w)
    wings.append((w, side))

# ---------------------------------------------------------------- Pip animation
kf(pip, 1, location=(0, 0, -3.2))
kf(pip, 6, location=(0, 0, -3.2))
kf(pip, 13, "BACK", location=(0, 0, 0.5))
kf(body, 1, scale=(0.8, 0.8, 1.35))
kf(body, 11, scale=(0.8, 0.8, 1.35))
kf(body, 24, "ELASTIC", scale=S(1))

# Idle hops on the beat (frames 24-110), each with a squash on landing.
f = 24
while f < 110:
    kf(pip, f, location=(0, 0, 0.5))
    kf(pip, f + 7, location=(0, 0, 0.85))
    kf(body, f, scale=(1.12, 1.12, 0.86))
    kf(body, f + 4, scale=(0.95, 0.95, 1.08))
    kf(body, f + 9, scale=S(1))
    kf(pip, f, rotation_euler=(0, 0.12 if (f // BEAT) % 2 else -0.12, 0))
    f += BEAT
kf(pip, 110, location=(0, 0, 0.5), rotation_euler=(0, 0, 0))

# Blinks.
for e in eyes:
    for b in (55, 160):
        kf(e, b - 2, scale=S(1))
        kf(e, b, scale=(1, 1, 0.08))
        kf(e, b + 3, scale=S(1))

# Wing flaps: on the burst, while hopping and before the dive.
for w, side in wings:
    for fr, ang in ((6, 0), (10, -1.1), (14, 0.3), (18, -0.9), (24, 0)):
        kf(w, fr, rotation_euler=(0, ang * side, 0))
    for fr in range(24, 110, BEAT):
        kf(w, fr, rotation_euler=(0, 0, 0))
        kf(w, fr + 7, rotation_euler=(0, -0.6 * side, 0))
    kf(w, 110, rotation_euler=(0, 0, 0))

# Blow the big bubble: puff the cheeks, and the body breathes in.
for c in cheeks:
    kf(c, 112, scale=(1, 0.4, 0.7))
    kf(c, 122, "ELASTIC", scale=(1.9, 1.0, 1.5))
    kf(c, 196, scale=(2.0, 1.0, 1.55))
    kf(c, 204, "BACK", scale=(1, 0.4, 0.7))
kf(body, 112, scale=S(1))
kf(body, 122, scale=(1.08, 1.08, 1.05))
kf(body, 198, scale=(1.08, 1.08, 1.05))
kf(body, 206, "ELASTIC", scale=S(1))

big = sphere("Big Bubble", 1.0, (0, -1.15, 2.0), M["bubble"], subd=1)
kf(big, 1, scale=S(0.001), location=(0, -1.15, 2.0))
kf(big, 118, scale=S(0.001), location=(0, -1.15, 2.0))
pos, f = Vector((0, -1.15, 2.0)), 118
while f < 198:
    f += 8
    t = (f - 118) / 80
    r = 0.08 + 1.55 * t
    wob = 0.09 if (f // 8) % 2 else -0.09
    pos = Vector((0, -1.15 - 0.5 * t, 2.0 + 2.9 * t))
    kf(big, f, location=pos, scale=(r * (1 + wob), r * (1 - wob), r))
kf(big, 200, location=pos, scale=S(1.75))
kf(big, 202, "LINEAR", location=pos, scale=S(0.001))
POP_AT = pos.copy()

# Mini bubbles pop out, land on the foam and bounce on the beat.
minis = []
for i in range(12):
    mat = M["red"] if i % 2 == 0 else M["blue"]
    o = sphere(f"Mini {i}", 0.28, POP_AT, mat, subd=1)
    sphere("Shine", 0.06, (0.1, -0.2, 0.12), M["shine"], parent=o, subd=0)
    ang = i / 12 * math.tau
    land = Vector((2.6 * math.cos(ang), -1.4 + 1.6 * math.sin(ang) * 0.6, 0.75))
    if abs(land.x) < 0.7:  # keep the middle clear for Pip
        land.x = 0.9 if land.x >= 0 else -0.9
    kf(o, 1, location=POP_AT, scale=S(0.001))
    kf(o, 200, location=POP_AT, scale=S(0.001))
    kf(o, 203, location=POP_AT + Vector((0, 0, 0.3)), scale=S(1.2))
    kf(o, 212, "BOUNCE", location=land, scale=S(1))
    off = (i % 3) * 3
    for b in (215, 230):
        kf(o, b + off, location=land, scale=(1.25, 1.25, 0.75))
        kf(o, b + off + 4, location=land + Vector((0, 0, 0.7)), scale=(0.9, 0.9, 1.15))
        kf(o, b + off + 10, location=land, scale=S(1))
    kf(o, 250 + i, location=land, scale=S(1.1))
    kf(o, 253 + i, "LINEAR", location=land, scale=S(0.001))
    minis.append(o)

# Pip hops left and right between the bubbles.
for fr, x in ((206, 0), (214, -1.0), (221, -1.0), (229, 1.0), (236, 1.0), (244, 0)):
    kf(pip, fr, location=(x, 0, 0.5))
for fr in (210, 225, 240):
    kf(pip, fr, location=(pip.location.x, 0, 0.5))
for a, b, x0, x1 in ((206, 214, 0, -1.0), (221, 229, -1.0, 1.0), (236, 244, 1.0, 0)):
    kf(pip, (a + b) // 2, location=((x0 + x1) / 2, 0, 1.25))

# Wink, crouch, then the dive into the foam.
kf(eyes[1], 246, scale=S(1))
kf(eyes[1], 249, scale=(1, 1, 0.08))
kf(eyes[1], 256, scale=(1, 1, 0.08))
kf(eyes[1], 259, scale=S(1))
kf(body, 250, scale=S(1))
kf(body, 256, scale=(1.18, 1.18, 0.78))
kf(body, 260, "BACK", scale=(0.85, 0.85, 1.25))
kf(pip, 256, location=(0, 0, 0.5), rotation_euler=(0, 0, 0))
kf(pip, 263, location=(0, -0.4, 2.1), rotation_euler=(0.5, 0, 0))
kf(pip, 274, "LINEAR", location=(0, -0.9, -3.2), rotation_euler=(1.9, 0, 0))
for w, side in wings:
    kf(w, 256, rotation_euler=(0, 0, 0))
    kf(w, 262, rotation_euler=(0, -1.4 * side, 0))

# Floating background bubbles drifting up, for constant gentle movement.
for i in range(10):
    x = random.uniform(-3, 3)
    y = random.uniform(0.5, 4)
    r = random.uniform(0.12, 0.3)
    o = sphere(f"Float {i}", r, (x, y, 0.4), M["bubble"], subd=0)
    start = random.randint(1, 120)
    kf(o, start, "LINEAR", location=(x, y, 0.2), scale=S(0.001))
    kf(o, start + 10, "LINEAR", location=(x + 0.1, y, 0.8), scale=S(1))
    kf(o, start + 170, "LINEAR", location=(x + random.uniform(-0.8, 0.8), y, 7.5), scale=S(1))

# ---------------------------------------------------------------- camera
target = empty("Cam Target")
bpy.ops.object.camera_add()
cam = bpy.context.active_object
scene.camera = cam
cam.data.lens = 35
cam.data.sensor_fit = "VERTICAL"
con = cam.constraints.new("TRACK_TO")
con.target = target
con.track_axis, con.up_axis = "TRACK_NEGATIVE_Z", "UP_Y"

CLOSE, CLOSE_T = (0, -4.6, 1.0), (0, 0, 0.5)
WIDE, WIDE_T = (0, -11.5, 2.4), (0, 0, 1.75)
kf(cam, 1, location=CLOSE)
kf(target, 1, location=CLOSE_T)
kf(cam, 8, location=CLOSE)
kf(target, 8, location=CLOSE_T)
kf(cam, 22, location=WIDE)
kf(target, 22, location=WIDE_T)
# Low angle, then a tilt up with the growing bubble.
kf(cam, 112, location=WIDE)
kf(target, 112, location=WIDE_T)
kf(cam, 150, location=(0, -10.5, 1.2))
kf(target, 150, location=(0, -0.6, 2.4))
kf(cam, 198, location=(0, -11.5, 1.4))
kf(target, 198, location=(0, -1.2, 3.0))
# A punch-in on the pop, then a high wide angle for the bouncing bubbles.
kf(cam, 201, location=(0, -9.0, 2.2))
kf(target, 201, location=(0, -1.2, 3.0))
kf(cam, 214, location=(0, -11.0, 5.2))
kf(target, 214, location=(0, -0.5, 0.8))
kf(cam, 250, location=(0, -11.0, 4.4))
kf(target, 250, location=(0, -0.3, 1.4))
# Follow the dive, then push into the foam: the last frame equals the first.
kf(cam, 264, location=(0, -9.5, 3.0))
kf(target, 264, location=(0, -0.4, 1.6))
kf(cam, 288, location=CLOSE)
kf(target, 288, location=CLOSE_T)
kf(cam, FRAMES, location=CLOSE)
kf(target, FRAMES, location=CLOSE_T)

# ---------------------------------------------------------------- captions (pinned to the camera)
def caption(text, start, end, size, mat, y=1.15):
    curve = bpy.data.curves.new(text, "FONT")
    curve.body = text
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.size = size
    curve.extrude = 0.03
    curve.bevel_depth = 0.012
    o = bpy.data.objects.new(text, curve)
    scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = cam
    o.location = (0, y, -4.0)
    kf(o, 1, scale=S(0.001))
    kf(o, start, scale=S(0.001))
    kf(o, start + 3, scale=S(1.3))
    kf(o, start + 12, "ELASTIC", scale=S(1))
    kf(o, end, scale=S(1))
    kf(o, end + 4, "BACK", scale=S(0.001))
    for b in range(start + BEAT, end - 4, BEAT):  # pulse on every beat
        kf(o, b, scale=S(1.12))
        kf(o, b + 5, scale=S(1))
    return o


caption("POP!", 6, 45, 0.75, caption_mats[0])
caption("Pop pop pop!", 112, 170, 0.26, caption_mats[1])
caption("Little bubbles\npop!", 172, 200, 0.22, caption_mats[3])
caption("Red! Blue!\nHop hop hop!", 206, 248, 0.22, caption_mats[2])
caption("Ready?\nDIVE!", 250, 280, 0.42, caption_mats[0])

# ---------------------------------------------------------------- lights
def light(kind, name, loc, energy, color=(1, 1, 1), size=None, rot=None):
    data = bpy.data.lights.new(name, kind)
    data.energy = energy
    data.color = color
    if size and hasattr(data, "size"):
        data.size = size
    o = bpy.data.objects.new(name, data)
    scene.collection.objects.link(o)
    o.location = loc
    if rot:
        o.rotation_euler = rot
    else:
        o.rotation_euler = (Vector((0, 0, 1.5)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


light("SUN", "Sun", (4, -6, 10), 1.6, (1.0, 0.96, 0.88), rot=(0.75, 0.25, 0.4))
light("AREA", "Key", (-5, -7, 6), 220, (1.0, 0.95, 0.9), size=5)
light("AREA", "Rim", (4, 4, 5), 180, (0.75, 0.85, 1.0), size=4)

# ---------------------------------------------------------------- sound (synthesized, no downloads)
def synth_audio(path, sr=44100):
    n = FRAMES * sr // FPS
    buf = [0.0] * n

    def add(t0, dur, fn, vol):
        s0 = int(t0 * sr)
        for k in range(int(dur * sr)):
            if 0 <= s0 + k < n:
                buf[s0 + k] += vol * fn(k / sr)

    def pluck(freq, dur=0.35):
        return lambda t: math.sin(math.tau * freq * t) * math.exp(-t * 9) + \
            0.3 * math.sin(math.tau * freq * 2 * t) * math.exp(-t * 14)

    def pop(t):
        f = 900 * math.exp(-t * 30) + 180
        return math.sin(math.tau * f * t) * math.exp(-t * 28)

    def sweep(f0, f1, dur):
        return lambda t: math.sin(math.tau * (f0 * t + (f1 - f0) * t * t / (2 * dur))) * \
            (0.6 + 0.4 * math.sin(math.tau * 7 * t))

    sec = lambda frame: (frame - 1) / FPS
    note = {"C": 523.25, "D": 587.33, "E": 659.25, "G": 783.99, "A": 880.0, "c": 1046.5}
    # A simple bouncy melody, one note per half beat.
    melody = "G G G E G A G - E E G G C - - - G G G E G A G - A G E D C - - -"
    beat_s = BEAT / FPS
    step = beat_s / 2
    for rep in range(3):
        for j, nm in enumerate(melody.split()):
            if nm != "-":
                add(rep * 32 * step + j * step, 0.4, pluck(note[nm]), 0.16)
    for b in range(int(SECONDS / beat_s)):  # soft clap on beats 2 and 4
        if b % 2:
            add(b * beat_s, 0.08, lambda t: random.uniform(-1, 1) * math.exp(-t * 45), 0.07)
        add(b * beat_s, 0.15, lambda t: math.sin(math.tau * 60 * t) * math.exp(-t * 25), 0.25)

    add(sec(6), 0.3, pop, 0.8)                               # hook POP
    add(sec(120), sec(198) - sec(120), sweep(300, 900, 2.6), 0.07)  # bubble grows
    add(sec(201), 0.3, pop, 0.9)                             # big pop
    for i, b in enumerate((212, 215, 218, 221, 230, 233, 236)):
        add(sec(b), 0.4, pluck([note["c"], note["G"], note["E"], note["A"]][i % 4] * 2), 0.18)
    add(sec(258), 0.6, sweep(500, 1400, 0.6), 0.15)          # slide-whistle jump
    add(sec(272), 0.4, sweep(600, 120, 0.4), 0.2)            # dive bloop

    peak = max(1e-6, max(abs(v) for v in buf))
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(b"".join(int(max(-1, min(1, v / peak * 0.85)) * 32767).to_bytes(2, "little", signed=True)
                               for v in buf))


# ---------------------------------------------------------------- render settings
r = scene.render
r.resolution_x, r.resolution_y = (540, 960) if args.preview else (1080, 1920)
r.resolution_percentage = 100
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"

if args.engine == "eevee":
    for eng in ("BLENDER_EEVEE_NEXT", "BLENDER_EEVEE"):
        try:
            r.engine = eng
            break
        except TypeError:
            continue
    scene.eevee.taa_render_samples = args.samples or (16 if args.preview else 64)
    for attr in ("use_raytracing", "use_gtao", "use_soft_shadows"):
        if hasattr(scene.eevee, attr):
            setattr(scene.eevee, attr, True)
else:
    r.engine = "CYCLES"
    cp = bpy.context.preferences.addons["cycles"].preferences
    scene.cycles.device = "CPU"
    for backend in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
        try:
            cp.compute_device_type = backend
            cp.get_devices()
            gpus = [d for d in cp.devices if d.type != "CPU"]
            if gpus:
                for d in cp.devices:
                    d.use = True
                scene.cycles.device = "GPU"
                print(f"[pip] Cycles using {backend}: {', '.join(d.name for d in gpus)}")
                break
        except TypeError:
            continue
    scene.cycles.samples = args.samples or (24 if args.preview else 96)
    scene.cycles.use_denoising = True

print(f"[pip] engine={r.engine} size={r.resolution_x}x{r.resolution_y} out={OUT}")

if args.still is not None:
    scene.frame_set(args.still)
    r.image_settings.file_format = "PNG"
    r.filepath = os.path.join(OUT, f"pip_frame_{args.still:03d}.png")
    bpy.ops.render.render(write_still=True)
    print(f"[pip] wrote {r.filepath}")
    sys.exit(0)

if args.frames:
    a, b = (int(v) for v in args.frames.split("-"))
    scene.frame_start, scene.frame_end = a, b

wav = os.path.join(OUT, "pip_sample_audio.wav")
synth_audio(wav)
se = scene.sequence_editor_create()
strips = se.strips if hasattr(se, "strips") else se.sequences
strips.new_sound("song", wav, 1, 1)

if hasattr(r.image_settings, "media_type"):
    r.image_settings.media_type = "VIDEO"
r.image_settings.file_format = "FFMPEG"
r.ffmpeg.format = "MPEG4"
r.ffmpeg.codec = "H264"
r.ffmpeg.constant_rate_factor = "HIGH"
r.ffmpeg.audio_codec = "AAC"
r.ffmpeg.audio_bitrate = 192
r.filepath = os.path.join(OUT, "pip_sample_" + ("preview" if args.preview else "1080x1920") + "_")
bpy.ops.render.render(animation=True)
print(f"[pip] done -> {OUT}")

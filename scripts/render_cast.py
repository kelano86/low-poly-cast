"""Renders a low-poly cast: a character sheet (front, side and back of every figure, labelled) and one transparent
PNG per figure and view, ready to drop into a video, a page or a prompt as a style reference.

    blender -b --factory-startup -P render_cast.py -- [cast.json] [out_folder] [--res 2400]

cast.json is a list of {"preset": "suit", "label": "The suit", ...any figure() override} entries; without it, every
preset in lowpoly_cast.PRESETS is drawn. Out folder defaults to ./cast_out.
"""
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lowpoly_cast as lc  # noqa: E402

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
res = 2400
if "--res" in argv:
    i = argv.index("--res")
    res = int(argv[i + 1])
    del argv[i:i + 2]
cast_path = next((a for a in argv if a.lower().endswith(".json")), None)
out = next((a for a in argv if not a.lower().endswith(".json")), os.path.join(os.getcwd(), "cast_out"))
os.makedirs(out, exist_ok=True)
cast = json.load(open(cast_path, encoding="utf8")) if cast_path else [
    {"preset": k, "label": k.capitalize()} for k in lc.PRESETS]

# ------------------------------------------------------------------ a clean scene
for ob in list(bpy.data.objects):
    bpy.data.objects.remove(ob, do_unlink=True)
sc = bpy.context.scene
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"):
    try:
        sc.render.engine = eng
        break
    except TypeError:
        continue
ee = sc.eevee
for k, v in (("taa_render_samples", 64), ("use_raytracing", True), ("use_shadows", True), ("shadow_ray_count", 3),
             ("use_gtao", True), ("gtao_distance", 0.05)):
    if hasattr(ee, k):
        try:
            setattr(ee, k, v)
        except Exception:
            pass
sc.view_settings.view_transform = "AgX"
try:
    sc.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
bg = next(n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs[0].default_value = (0.035, 0.03, 0.027, 1)
bg.inputs[1].default_value = 1.0


def light(name, kind, energy, color, rot=None, loc=None, size=None, angle=None):
    ld = bpy.data.lights.new(name, kind)
    ld.energy = energy
    ld.color = color
    if size is not None:
        ld.size = size
    if angle is not None:
        ld.angle = math.radians(angle)
    lo = bpy.data.objects.new(name, ld)
    sc.collection.objects.link(lo)
    if rot:
        lo.rotation_euler = [math.radians(a) for a in rot]
    if loc:
        lo.location = loc
    return lo


# the film's light: a low warm key from the front left, a cool fill, a rim from behind (fixed to the camera's view,
# so every turnaround view is lit the same way)
light("key", "SUN", 4.2, (1.0, 0.74, 0.50), rot=(60, 0, -32), angle=3)
light("fill", "SUN", 0.9, (0.62, 0.72, 1.0), rot=(70, 0, 48), angle=10)
light("rim", "SUN", 2.6, (1.0, 0.86, 0.70), rot=(-62, 0, 160), angle=4)

VIEWS = (("front", 0.0), ("side", -math.pi / 2), ("back", math.pi))
COL_W, ROW_H = 0.78, 1.30
n = len(cast)
cells = []      # (figure root, its objects, char index, view)


def tree(ob):
    out_, todo = [], [ob]
    while todo:
        o = todo.pop()
        out_.append(o)
        todo += list(o.children)
    return out_


for ci, c in enumerate(cast):
    args = {k: v for k, v in c.items() if k not in ("preset", "label", "about")}
    for ri, (view, face) in enumerate(VIEWS):
        nm = f"{c['preset']}_{ci}_{view}"
        ob, _ = lc.make(c["preset"], name=nm, x=ci * COL_W, y=0.0, face=face, **args)
        ob.location.z -= ri * ROW_H         # each view on its own row (moves the stool and glasses with it)
        cells.append((ob, tree(ob), ci, view))
    # the hero: three-quarter, kept far off to the side
    ob, _ = lc.make(c["preset"], name=f"{c['preset']}_{ci}_hero", x=100 + ci * 10, y=0.0, face=-0.62, **args)
    cells.append((ob, tree(ob), ci, "hero"))

# labels: the name under each column, the view at the left of each row
txt_mat = lc.mat_basic("label", (0.0, 0.0, 0.0), rough=1.0, emit=(0.93, 0.89, 0.81), emit_strength=1.0)


def label(text, x, z, size, align="CENTER"):
    cu = bpy.data.curves.new("t_" + text, "FONT")
    cu.body = text
    cu.size = size
    cu.align_x = align
    cu.align_y = "TOP"
    to = bpy.data.objects.new("t_" + text, cu)
    sc.collection.objects.link(to)
    to.location = (x, -0.6, z)
    to.rotation_euler = (math.pi / 2, 0, 0)
    to.data.materials.append(txt_mat)
    return to


labels = []
for ci, c in enumerate(cast):
    labels.append(label(c.get("label", c["preset"]).upper(), ci * COL_W, -(len(VIEWS) - 1) * ROW_H - 0.10, 0.075))
for ri, (view, _) in enumerate(VIEWS):
    labels.append(label(view.upper(), -0.52, -ri * ROW_H + 0.55, 0.06, align="RIGHT"))

# ------------------------------------------------------------------ the sheet
cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
sc.collection.objects.link(cam)
sc.camera = cam
cam.data.type = "ORTHO"
cam.rotation_euler = (math.pi / 2, 0, 0)          # looking along +y, at the figures' faces
x0, x1 = -0.75, (n - 1) * COL_W + 0.45
z0, z1 = -(len(VIEWS) - 1) * ROW_H - 0.32, 1.12
w, h = x1 - x0, z1 - z0
cam.data.ortho_scale = max(w, h)
cam.location = ((x0 + x1) / 2, -20, (z0 + z1) / 2)
r = sc.render
if w >= h:
    r.resolution_x, r.resolution_y = res, int(res * h / w)
else:
    r.resolution_x, r.resolution_y = int(res * w / h), res
r.resolution_percentage = 100
r.film_transparent = False
r.image_settings.file_format = "PNG"
for ob, obs, ci, view in cells:
    for o in obs:
        o.hide_render = view == "hero"
r.filepath = os.path.join(out, "sheet.png")
bpy.ops.render.render(write_still=True)
print("wrote", r.filepath)

# ------------------------------------------------------------------ one transparent PNG per figure and view
for t in labels:
    t.hide_render = True
r.film_transparent = True
for ob, obs, ci, view in cells:
    for o2, obs2, *_ in cells:
        for o in obs2:
            o.hide_render = o2 is not ob
    c = cast[ci]
    base = ob.location
    if view == "hero":
        cam.data.type = "PERSP"
        cam.data.lens = 70
        tgt = Vector((base.x, base.y, 0.52))
        cam.location = tgt + Vector((0.0, -3.4, 0.55))
        cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()
        r.resolution_x, r.resolution_y = 1400, 2100
    else:
        cam.data.type = "ORTHO"
        cam.rotation_euler = (math.pi / 2, 0, 0)
        cam.data.ortho_scale = 1.14
        cam.location = (base.x, -20, base.z - 0.015 + 0.53)
        r.resolution_x, r.resolution_y = 840, 1200
    slug = re.sub(r"[^a-z0-9]+", "-", c.get("label", c["preset"]).lower()).strip("-")
    r.filepath = os.path.join(out, f"{slug}_{view}.png")
    bpy.ops.render.render(write_still=True)
    print("wrote", r.filepath)

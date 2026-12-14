"""Optional art bake: blender -b -P tools/render_pedal.py -- lost|twisted [--draft] (Blender 5.x), after python tools/face_paint.py.

The normal MPC build uses this script's checked-in results in tools/chassis/: pedal_<side>.png (the colour plate, 1280 x 628),
anchors.json (where every live control sits on the screen) and toggle_0/1/2.png (the wave toggle's three positions).
All geometry, materials and lighting are original. Positions are in inches (face_geom.py).
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

TOOLS = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS))
import face_geom as G  # noqa: E402

DRAFT = "--draft" in sys.argv
SIDE = "twisted" if "twisted" in sys.argv else "lost"
TW = SIDE == "twisted"
OUT = TOOLS / "chassis"
OUT.mkdir(exist_ok=True)
SW, SH = 1280, 628
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.samples = 24 if DRAFT else 220
scene.cycles.use_denoising = True
prefs = bpy.context.preferences.addons["cycles"].preferences
for backend in ("OPTIX", "CUDA", "HIP", "METAL"):
    try:
        prefs.compute_device_type = backend
        prefs.refresh_devices()
        if any(dev.type == backend for dev in prefs.devices):
            for dev in prefs.devices:
                dev.use = dev.type == backend
            scene.cycles.device = "GPU"
            break
    except (TypeError, RuntimeError):
        continue
scene.render.resolution_x, scene.render.resolution_y = SW, SH
scene.render.resolution_percentage = 100
scene.render.image_settings.color_mode = "RGB"
scene.world = bpy.data.worlds.new("Dim studio")
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs[0].default_value = (0.20, 0.18, 0.17, 1)
scene.world.node_tree.nodes["Background"].inputs[1].default_value = 0.30
scene.view_settings.view_transform = "Standard"
scene.view_settings.look = "None"


def material(name, color, metal=0.0, rough=0.4, coat=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Metallic"].default_value = metal
    p.inputs["Roughness"].default_value = rough
    if coat:
        p.inputs["Coat Weight"].default_value = coat
        p.inputs["Coat Roughness"].default_value = 0.06
    return m


def srgb(c):
    return tuple(((v / 255.0) / 12.92) if v / 255.0 <= 0.04045 else (((v / 255.0) + 0.055) / 1.055) ** 2.4 for v in c)



BASE = srgb((196, 78, 112)) if False else srgb((240, 160, 188))
if TW:
    BASE = srgb((40, 40, 44))
chrome = material("Chrome", (0.86, 0.85, 0.82), 1.0, 0.09)
nickel = material("Satin nickel", (0.62, 0.61, 0.58), 1.0, 0.30)
if TW:
    nickel = material("Dull nickel", (0.34, 0.31, 0.28), 1.0, 0.55)
    chrome = material("Worn chrome", (0.55, 0.53, 0.50), 1.0, 0.30)
rubber = material("Black plastic", (0.012, 0.012, 0.012), 0.0, 0.5)
floor = material("Studio floor", (0.020, 0.012, 0.013) if TW else (0.30, 0.20, 0.23), 0.0, 0.55)
if TW:
    knob_mat = material("Gunmetal knob", srgb((52, 54, 58)), 0.85, 0.42)
else:
    knob_mat = material("Pearl knob", srgb((240, 232, 222)), 0.0, 0.28, 0.9)

enamel = material("Enamel", BASE, 0.0, 0.55 if TW else 0.30, 0.25 if TW else 0.9)
nt = enamel.node_tree
bsdf = nt.nodes["Principled BSDF"]
tc = nt.nodes.new("ShaderNodeTexCoord")
mp = nt.nodes.new("ShaderNodeMapping")
mp.inputs["Location"].default_value = (0.5, 0.5, 0)
mp.inputs["Scale"].default_value = (1.0 / G.PED_W, 1.0 / G.PED_L, 1)
tex = nt.nodes.new("ShaderNodeTexImage")
tex.image = bpy.data.images.load(str(OUT / ("face_%s.png" % SIDE)))
tex.extension = "EXTEND"
tex.interpolation = "Cubic"
geo = nt.nodes.new("ShaderNodeNewGeometry")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
rng_ = nt.nodes.new("ShaderNodeMapRange")
rng_.inputs["From Min"].default_value = 0.55
rng_.inputs["From Max"].default_value = 0.90
mixn = nt.nodes.new("ShaderNodeMix")
mixn.data_type = "RGBA"
mixn.inputs["A"].default_value = (*BASE, 1)
nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
nt.links.new(geo.outputs["Normal"], sep.inputs["Vector"])
nt.links.new(sep.outputs["Z"], rng_.inputs["Value"])
nt.links.new(rng_.outputs["Result"], mixn.inputs["Factor"])
nt.links.new(tex.outputs["Color"], mixn.inputs["B"])
nt.links.new(mixn.outputs["Result"], bsdf.inputs["Base Color"])


def finish(obj, name, mat, bevel=0.0, segments=4):
    obj.name = name
    obj.data.materials.append(mat)
    if bevel:
        mod = obj.modifiers.new("Rolled edge", "BEVEL")
        mod.width = bevel
        mod.segments = segments
        normal = obj.modifiers.new("Machined normals", "WEIGHTED_NORMAL")
        normal.keep_sharp = True
    return obj


def box(name, loc, dims, mat, bevel=0.035, segments=4):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return finish(o, name, mat, bevel, segments)


def cyl(name, loc, r, h, mat, rot=(0, 0, 0), bevel=0.012, n=96):
    bpy.ops.mesh.primitive_cylinder_add(vertices=n, radius=r, depth=h, location=loc, rotation=rot)
    o = bpy.context.object
    for f in o.data.polygons:
        f.use_smooth = len(f.vertices) == 4
    return finish(o, name, mat, bevel)


def knob(name, x, y, z0, R, h, lobes=10, seg=200):
    """The tall scalloped knob: a smooth skirt, fluted sides, a softly domed top."""
    rings = [(0.00, 0.900, 0.0), (0.03, 0.935, 0.0), (0.20, 0.935, 0.0), (0.25, 0.900, 0.0), (0.29, 0.975, 0.6), (0.36, 1.000, 1.0),
             (0.80, 0.985, 1.0), (0.92, 0.960, 1.0), (0.97, 0.915, 0.9), (0.995, 0.840, 0.6), (1.012, 0.700, 0.25), (1.024, 0.450, 0.0),
             (1.030, 0.200, 0.0)]
    bm = bmesh.new()
    loops = []
    for zf, rf, fl in rings:
        loop = []
        for i in range(seg):
            a = i * math.tau / seg
            flute = 1.0 - 0.105 * fl * (0.5 - 0.5 * math.cos(lobes * a)) ** 0.8
            r = R * rf * flute
            loop.append(bm.verts.new((r * math.cos(a), r * math.sin(a), zf * h)))
        loops.append(loop)
    for la, lb in zip(loops, loops[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((la[i], la[j], lb[j], lb[i]))
    top = bm.verts.new((0, 0, 1.032 * h))
    for i in range(seg):
        bm.faces.new((loops[-1][i], loops[-1][(i + 1) % seg], top))
    bm.faces.new(list(reversed(loops[0])))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for f in me.polygons:
        f.use_smooth = True
    o = bpy.data.objects.new(name, me)
    o.location = (x, y, z0)
    scene.collection.objects.link(o)
    me.materials.append(knob_mat)
    return o



H = G.PED_H
box("Studio floor", (0, 0, -0.05), (300, 300, 0.1), floor, 0)
box("Die-cast box", (0, 0, H / 2), (G.PED_W, G.PED_L, H), enamel, 0.115, 12)
box("Base plate", (0, 0, 0.012), (G.PED_W - 0.03, G.PED_L - 0.03, 0.05), rubber, 0.01)

anchors = {}
KR = G.KNOB_R * G.UNIT
KH = 0.34
for slot in G.SLOT_ORDER:
    u_, v_ = G.SLOTS[slot]
    x, y = G.model_xy(u_, v_)
    cyl("Pot nut", (x, y, H + 0.012), KR * 0.80, 0.024, nickel, bevel=0.004, n=6)
    knob("Knob " + slot, x, y, H + 0.03, KR, KH)
    top = H + 0.03 + 1.032 * KH
    anchors[slot] = dict(c=(x, y, top), ex=(x + KR, y, top), ey=(x, y + KR, top), ez=(x, y, top - KR))

feet = []
for fu, fv in G.FOOT:
    fx, fy = G.model_xy(fu, fv)
    feet.append((fx, fy))
    cyl("Switch washer", (fx, fy, H + 0.010), 0.36, 0.020, nickel, bevel=0.004)
    o = cyl("Switch nut", (fx, fy, H + 0.060), 0.335, 0.080, chrome, bevel=0.014, n=6)
    o.rotation_euler = (0, 0, math.radians(21))
    cyl("Switch bushing", (fx, fy, H + 0.15), 0.245, 0.12, chrome, bevel=0.012)
    cyl("Switch plunger", (fx, fy, H + 0.31), 0.200, 0.24, chrome, bevel=0.042)

tx, ty = G.model_xy(*G.TOGGLE)
if not TW:
    cyl("Toggle nut", (tx, ty, H + 0.024), 0.125, 0.048, chrome, bevel=0.008, n=6)
    cyl("Toggle bushing", (tx, ty, H + 0.075), 0.078, 0.060, chrome, bevel=0.010)
    cyl("Toggle well", (tx, ty, H + 0.107), 0.048, 0.006, rubber, bevel=0)

jx, jy = G.model_xy(0, G.JACK_V)
for side in (-1, 1):
    px = side * G.PED_W / 2
    rot = (0, math.pi / 2, 0)
    zc = 0.60
    cyl("Jack washer", (px + side * 0.008, jy, zc), 0.255, 0.016, rubber, rot, bevel=0.004)
    cyl("Jack nut", (px + side * 0.045, jy, zc), 0.225, 0.055, nickel, rot, bevel=0.012, n=6)
    cyl("Jack sleeve", (px + side * 0.105, jy, zc), 0.160, 0.075, nickel, rot, bevel=0.012)
    cyl("Jack bore", (px + side * 0.144, jy, zc), 0.105, 0.004, rubber, rot, bevel=0)

def area(name, loc, power, color, size, height, aim=(0, 0, 1.0)):
    bpy.ops.object.light_add(type="AREA", location=loc)
    ob = bpy.context.object
    ob.name = name
    ob.rotation_euler = (Vector(aim) - ob.location).to_track_quat("-Z", "Y").to_euler()
    ob.data.energy = power
    ob.data.color = color
    ob.data.shape = "RECTANGLE"
    ob.data.size = size
    ob.data.size_y = height


area("Key softbox", (-6.5, 2.5, 10), 900, (1.0, 0.95, 0.88), 7, 5)
area("Front fill", (1.5, -9, 6), 420, (1.0, 0.96, 0.92), 8, 3)
area("Right edge", (8, 1, 5), 520, (0.80, 0.88, 1.0), 4, 6)
area("Back strip", (0, 9, 6), 500, (1.0, 0.86, 0.70), 9, 1.2)

# camera: in front of and above the pedal, a normal lens, the pedal framed on the left of the screen
TILT = math.radians(21)
DIST = 20.6
target = Vector((0, -0.02, H * 0.60))
bpy.ops.object.camera_add(location=target + Vector((0, -math.sin(TILT) * DIST, math.cos(TILT) * DIST)))
cam = bpy.context.object
cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
cam.data.type = "PERSP"
cam.data.lens = 70
cam.data.shift_x = 0.355
cam.data.shift_y = 0.0
scene.camera = cam
bpy.context.view_layer.update()


def pixel(pos):
    v = world_to_camera_view(scene, cam, Vector(pos))
    return [round(SW * v.x, 2), round(SH * (1 - v.y), 2)]


layout = {"knobs": {k: {n: pixel(p) for n, p in d.items()} for k, d in anchors.items()}}
layout["leds"] = []
for lu, lv in G.LEDS:
    lx, ly = G.model_xy(lu, lv)
    layout["leds"].append(dict(c=pixel((lx, ly, H)), ex=pixel((lx + 0.1, ly, H)), ey=pixel((lx, ly + 0.1, H))))
layout["feet"] = []
for fx, fy in feet:
    layout["feet"].append(dict(c=pixel((fx, fy, H + 0.25)), top=pixel((fx, fy + 0.34, H + 0.43)), bottom=pixel((fx, fy - 0.37, H)),
                               left=pixel((fx - 0.40, fy, H + 0.1)), right=pixel((fx + 0.40, fy, H + 0.1))))
layout["toggle"] = pixel((tx, ty, H + 0.20))
corners = [pixel((sx * G.PED_W / 2, sy * G.PED_L / 2, z)) for sx in (-1, 1) for sy in (-1, 1) for z in (0, H)]
layout["box"] = [min(c[0] for c in corners), min(c[1] for c in corners), max(c[0] for c in corners), max(c[1] for c in corners)]
PATCH = (76, 88)
gx, gy = round(layout["toggle"][0]), round(layout["toggle"][1]) - 4
layout["toggle_patch"] = [gx - PATCH[0] // 2, gy - PATCH[1] // 2, PATCH[0], PATCH[1]]
(OUT / ("anchors_%s.json" % SIDE)).write_text(json.dumps(layout, indent=1) + "\n")
scene.render.filepath = str(OUT / ("pedal_draft_%s.png" % SIDE if DRAFT else "pedal_%s.png" % SIDE))
bpy.ops.render.render(write_still=True)

if not DRAFT and not TW:
    x0, y0, pw, ph = layout["toggle_patch"]
    scene.render.use_border = True
    scene.render.use_crop_to_border = True
    scene.render.border_min_x = (x0 + 0.01) / SW
    scene.render.border_max_x = (x0 + pw + 0.01) / SW
    scene.render.border_min_y = (SH - y0 - ph + 0.01) / SH
    scene.render.border_max_y = (SH - y0 + 0.01) / SH
    pivot = Vector((tx, ty, H + 0.085))
    for pos, ang in enumerate((-0.40, 0.0, 0.40)):
        d = Vector((math.sin(ang), 0, math.cos(ang)))
        bat = cyl("Toggle bat", pivot + 0.17 * d, 0.040, 0.34, chrome, (0, ang, 0), 0.036, 48)
        ball = cyl("Toggle bat root", pivot + 0.01 * d, 0.052, 0.05, chrome, (0, ang, 0), 0.02, 48)
        scene.render.filepath = str(OUT / ("toggle_%d.png" % pos))
        bpy.ops.render.render(write_still=True)
        bpy.data.objects.remove(bat, do_unlink=True)
        bpy.data.objects.remove(ball, do_unlink=True)

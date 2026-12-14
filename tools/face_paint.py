"""Paints the flat print of the Lost Habits pedal's top, for both sides: tools/chassis/face_lost.png and face_twisted.png
(4 px per face unit). render_pedal.py lays them on the 3D box. Original art; Pillow and numpy only.

LOST: pearl-pink enamel under a tone-on-tone cherry blossom, vines with real blossoms down the middle and the edges,
plum lettering. TWISTED: the same pedal years later: the pink flaked off to rusting steel in patches (the blossom
still shows in what is left), the vines have grown thick and dark, neon lettering and a glitched name.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import face_geom as G  # noqa: E402
import garden  # noqa: E402
import hardware as hw  # noqa: E402
from skin_kit import mont, FONT_SEMI, font, rgba, mix  # noqa: E402

PX = 4                                   # pixels per face unit
SZ = (G.FW * PX, G.FH * PX)
GS = (G.FW * 2, G.FH * 2)                # garden units are half face units, so its 2x layer is exactly PX per unit
OUT = os.path.join(HERE, "chassis")

PINK_TOP, PINK_LOW = (246, 178, 202), (236, 152, 186)
PLUM = (84, 20, 56)
PLUM_SOFT = (134, 60, 98)
WHITE = (255, 250, 248)
STEEL_TOP, STEEL_LOW = (58, 60, 66), (34, 36, 42)
CYAN, MAGENTA = (96, 246, 228), (255, 96, 196)
BONE = (214, 206, 190)


def u(v):
    return v * PX


def ground(top, low, seed, amount=4.0):
    w, h = SZ
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    a = np.asarray(top, np.float32) * (1 - t) + np.asarray(low, np.float32) * t
    a = np.broadcast_to(a, (h, w, 3)).copy()
    a += ((hw.fbm(w, h, seed, scale=300, octaves=3) - 0.5) * amount)[..., None]
    return Image.fromarray(np.uint8(np.clip(a + 0.5, 0, 255)), "RGB").convert("RGBA")


def text_c(im, xy, s, size, fill, track=0.0, weight="Bold", path=None, anchor="mm"):
    """Letters centred on face-unit xy; size in face units; track in face units."""
    fnt = mont(int(round(size * PX)), weight) if path is None else font(path, int(round(size * PX)))
    d = ImageDraw.Draw(im, "RGBA")
    widths = [d.textlength(ch, font=fnt) for ch in s]
    total = sum(widths) + track * PX * (len(s) - 1)
    x = u(xy[0]) - (total / 2 if anchor[0] == "m" else (total if anchor[0] == "r" else 0))
    for ch, w_ in zip(s, widths):
        d.text((x, u(xy[1])), ch, font=fnt, fill=fill, anchor="lm")
        x += w_ + track * PX
    return total / PX


def ticks(im, cx, cy, col, r0=G.KNOB_R + 5, r1=G.KNOB_R + 9):
    d = ImageDraw.Draw(im, "RGBA")
    for i in range(11):
        a = math.radians(-150 + 30 * i - 90)
        ln = 1.5 if i in (0, 5, 10) else 0.0
        p0 = (u(cx + math.cos(a) * r0), u(cy + math.sin(a) * r0))
        p1 = (u(cx + math.cos(a) * (r1 + ln)), u(cy + math.sin(a) * (r1 + ln)))
        d.line([p0, p1], fill=col, width=int(1.7 * PX if ln else 1.2 * PX))


def knob_boxes(pad=47):
    """avoid boxes for the vines, in garden units (twice the face units)."""
    out = []
    for (x, v) in G.SLOTS.values():
        out.append((2 * (x - pad), 2 * (v - pad + 4), 2 * (x + pad), 2 * (v + pad + 2)))
    return out


def lay(im, lyr, alpha=1.0, clip=None):
    if lyr.size != im.size:
        lyr = lyr.resize(im.size, Image.LANCZOS)
    a = lyr.getchannel("A")
    if clip is not None:
        a = ImageChops.multiply(a, clip)
    if alpha != 1.0:
        a = a.point(lambda v: int(v * alpha))
    lyr = lyr.copy()
    lyr.putalpha(a)
    im.alpha_composite(lyr)


def avoid_all():
    av = knob_boxes()
    av.append((2 * 60, 2 * 372, 2 * 280, 2 * 440))                # the toggle and its legends
    av.append((2 * 40, 2 * 446, 2 * 300, 2 * 490))                # LEDs and their names
    av.append((2 * 30, 2 * 486, 2 * 310, 2 * 588))                # footswitches
    av.append((2 * 40, 2 * 584, 2 * 300, 2 * 614))                # the name
    return av


def paint_lost():
    im = ground(PINK_TOP, PINK_LOW, 2)
    lay(im, garden.tone_print(GS, (0, 0, GS[0], GS[1]), garden.TONE, seed=7, count=34, r=(44, 84), alpha=84))
    return im


def pink_vines(im):
    av = avoid_all()
    L = garden.LOST
    for pts, o in (
        ([(340, -8), (350, 80), (332, 190), (348, 300), (334, 410), (346, 520), (338, 640), (342, 700)],
         dict(width=3.6, seed=23, leaf_gap=28, blooms=(0.06, 0.2, 0.34, 0.5, 0.62, 0.76), bloom_r=(13, 17))),
        ([(22, 1240), (30, 1100), (18, 940), (30, 780), (20, 620), (30, 460), (19, 300), (28, 160), (22, 20)],
         dict(width=3.2, seed=11, leaf_gap=30, blooms=(0.2, 0.42, 0.62, 0.84), bloom_r=(10, 13))),
        ([(660, 1240), (652, 1100), (664, 940), (652, 780), (662, 620), (652, 460), (664, 300), (654, 160), (660, 20)],
         dict(width=3.2, seed=37, leaf_gap=30, blooms=(0.14, 0.36, 0.58, 0.8), bloom_r=(10, 13))),
    ):
        lyr, _c = garden.vine(GS, pts, L, avoid=av, shadow=0, lush=True, **o)
        lay(im, lyr)
    sp = [(120, 836, 15), (214, 868, 11), (460, 836, 15), (566, 868, 11), (342, 1180, 12)]
    lay(im, garden.spray(GS, sp, L, seed=5, buds=0.0))


def lettering_lost(im):
    for (u_, v_), name in zip(G.SLOTS.values(), G.NAMES["lost"]):
        pass
    names = dict(zip(G.SLOT_ORDER, G.NAMES["lost"]))
    for slot, (x, v) in G.SLOTS.items():
        ticks(im, x, v, rgba(PLUM, 200))
        text_c(im, (x, v + 36), names[slot].upper(), 9.6, rgba(PLUM), track=0.7)
    tx, ty = G.TOGGLE
    text_c(im, (tx - 60, ty + 32), "ECHO", 9.5, rgba(PLUM), track=0.6)
    text_c(im, (tx, ty + 32), "WANDER", 9.5, rgba(PLUM), track=0.6)
    text_c(im, (tx + 62, ty + 32), "SCATTER", 9.5, rgba(PLUM), track=0.6)
    d = ImageDraw.Draw(im, "RGBA")
    for sx in (-1, 0, 1):                                      # dots over the three toggle positions
        e = 2.2
        d.ellipse([u(tx + sx * 58 - e), u(ty + 12 - e), u(tx + sx * 58 + e), u(ty + 12 + e)], fill=rgba(PLUM, 210))
    for (x, v), t in zip(G.LEDS, ("HOLD", "ENGAGE")):
        text_c(im, (x, v + 20), t, 9.4, rgba(PLUM), track=1.6)
    text_c(im, (G.FW / 2, 12), "LH-1  ECHO WITH A MEMORY", 8.6, rgba(PLUM_SOFT), track=1.4, weight="SemiBold")


def name_lost(im):
    for dx, dy, col, a in ((0.8, 2.6, (110, 30, 70), 120), (0, 0, WHITE, 255)):
        text_c(im, (G.FW / 2 + dx, 598 + dy), "lost habits", 29, rgba(col, a), track=0.3, weight="ExtraBold")


def badge_lost(im):
    b = hw.yinyang(int(46 * PX), pink=PINK_LOW, ring=WHITE)
    im.alpha_composite(b, (int(u(G.BADGE[0]) - b.width / 2), int(u(G.BADGE[1]) - b.height / 2)))


def lost_print():
    im = paint_lost()
    pink_vines(im)
    lettering_lost(im)
    name_lost(im)
    badge_lost(im)
    return im


def twisted_print(lost):
    w, h = SZ
    steel = ground(STEEL_TOP, STEEL_LOW, 5, amount=7.0)
    arr = np.asarray(steel, np.float32)[..., :3].copy()
    rust = hw.fbm(w, h, 12, scale=260, octaves=3)
    r_mask = np.clip((rust - 0.52) * 3.0, 0, 1)[..., None]
    arr = arr * (1 - r_mask * 0.80) + np.array((142, 66, 28), np.float32) * (r_mask * 0.80)
    pit = np.clip((hw.fbm(w, h, 31, scale=60, octaves=2) - 0.68) * 5.0, 0, 1)[..., None]
    arr = arr * (1 - pit * 0.35) + np.array((176, 84, 34), np.float32) * (pit * 0.35)
    base = Image.fromarray(np.uint8(np.clip(arr + 0.5, 0, 255)), "RGB").convert("RGBA")
    # what is left of the pink: flakes with ragged edges, strongest at the edges and in the corners
    m = hw.fbm(w, h, 77, scale=210, octaves=4)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy)) / (60.0 * PX)
    m = m * 0.75 + hw.fbm(w, h, 78, scale=40, octaves=3) * 0.25
    keep = np.clip((m - 0.60) * 16.0 + np.clip(1.0 - edge, 0, 1) * 0.30, 0, 1)
    hole = Image.new("L", (w, h), 255)
    hd = ImageDraw.Draw(hole)
    for (kx, kv) in list(G.SLOTS.values()) + [(92, 404), (248, 404), (170, 440), (92, 484), (248, 484), (170, 12)]:
        hd.rounded_rectangle([u(kx - 44), u(kv - 12), u(kx + 44), u(kv + 54)], radius=u(14), fill=0)
    keep = keep * (np.asarray(hole.filter(ImageFilter.GaussianBlur(u(7))), np.float32) / 255.0)
    keep = np.asarray(Image.fromarray(np.uint8(keep * 255)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255.0
    flake = lost.copy()
    flake.putalpha(Image.fromarray(np.uint8(keep * 235), "L"))
    shadow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shadow.putalpha(Image.fromarray(np.uint8(np.asarray(flake.getchannel("A"), np.float32) * 0.5), "L").filter(ImageFilter.GaussianBlur(5)))
    base.alpha_composite(shadow, (3, 5))
    base.alpha_composite(flake)
    return base


def twisted_overlay(im):
    av = avoid_all()
    T = garden.TWISTED
    for pts, o in (
        ([(340, -8), (326, 90), (352, 200), (330, 310), (352, 420), (330, 530), (350, 640), (336, 700)],
         dict(width=5.4, seed=23, leaf_gap=24, blooms=(0.2, 0.5, 0.78), bloom_r=(12, 15), withered=True)),
        ([(22, 1240), (36, 1090), (14, 930), (36, 770), (16, 600), (36, 440), (14, 290), (34, 150), (20, 20)],
         dict(width=4.8, seed=11, leaf_gap=22, blooms=(0.5,), bloom_r=(10, 12), withered=True)),
        ([(660, 1240), (648, 1090), (668, 930), (646, 770), (666, 600), (646, 440), (668, 290), (648, 150), (662, 20)],
         dict(width=4.8, seed=37, leaf_gap=22, blooms=(0.35,), bloom_r=(10, 12), withered=True)),
    ):
        lyr, _c = garden.vine(GS, pts, T, avoid=av, shadow=140, lush=False, **o)
        lay(im, lyr)
    # hazard tape under the footswitches
    tape = Image.new("RGBA", SZ, (0, 0, 0, 0))
    td = ImageDraw.Draw(tape)
    y0, y1 = u(584), u(592)
    x0, x1 = u(30), u(G.FW - 30)
    for k in range(-20, 60):
        xs = x0 + k * u(14)
        td.polygon([(xs, y1), (xs + u(7), y1), (xs + u(7) + u(12), y0), (xs + u(12), y0)], fill=(230, 190, 30, 235))
    mask = Image.new("L", SZ, 0)
    ImageDraw.Draw(mask).rectangle([x0, y0, x1, y1], fill=255)
    mask = ImageChops.multiply(mask, Image.fromarray(np.uint8(np.clip(hw.fbm(*SZ, 91, scale=60, octaves=3) * 2.2, 0, 1) * 255), "L"))
    tape.putalpha(ImageChops.multiply(tape.getchannel("A"), mask))
    im.alpha_composite(tape)
    # rivets
    d = ImageDraw.Draw(im, "RGBA")
    for rx, ry in ((14, 14), (G.FW - 14, 14), (14, G.FH - 14), (G.FW - 14, G.FH - 14)):
        d.ellipse([u(rx - 4), u(ry - 4), u(rx + 4), u(ry + 4)], fill=(52, 50, 54, 255), outline=(150, 140, 130, 255), width=PX)


def lettering_twisted(im):
    names = dict(zip(G.SLOT_ORDER, G.NAMES["twisted"]))
    for slot, (x, v) in G.SLOTS.items():
        col = CYAN if slot[0] == "A" else MAGENTA
        ticks(im, x, v, rgba(col, 190))
        text_c(im, (x, v + 36), names[slot].upper(), 9.6, rgba(mix(col, (255, 255, 255), 0.25)), track=0.7)
    text_c(im, (92, 404), "THE RETURN", 9.5, rgba(CYAN, 235), track=1.6, weight="SemiBold")
    text_c(im, (248, 404), "THE GROWTH", 9.5, rgba(MAGENTA, 235), track=1.6, weight="SemiBold")
    d = ImageDraw.Draw(im, "RGBA")
    d.line([(u(52), u(416)), (u(132), u(416))], fill=rgba(CYAN, 150), width=PX)
    d.line([(u(208), u(416)), (u(288), u(416))], fill=rgba(MAGENTA, 150), width=PX)
    for (x, v), t in zip(G.LEDS, ("TWISTED", "ENGAGE")):
        text_c(im, (x, v + 20), t, 9.4, rgba(BONE), track=1.6)
    text_c(im, (G.FW / 2, 12), "LH-2  THE OVERGROWN SIDE", 8.6, rgba(BONE, 200), track=1.4, weight="SemiBold")
    text_c(im, (G.FW / 2, 440), "WET ONLY", 9.0, rgba(BONE, 190), track=2.4, weight="SemiBold")


def name_twisted(im):
    glow = Image.new("RGBA", SZ, (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for dx, col in ((-1.8, CYAN), (1.8, MAGENTA)):
        text_c(glow, (G.FW / 2 + dx, 598), "twisted habits", 26, rgba(col, 255), track=0.2, weight="ExtraBold")
    im.alpha_composite(glow.filter(ImageFilter.GaussianBlur(7)))
    text_c(im, (G.FW / 2 - 1.6, 598), "twisted habits", 26, rgba(CYAN, 255), track=0.2, weight="ExtraBold")
    text_c(im, (G.FW / 2 + 1.6, 598), "twisted habits", 26, rgba(MAGENTA, 210), track=0.2, weight="ExtraBold")
    text_c(im, (G.FW / 2, 598), "twisted habits", 26, rgba((250, 246, 250)), track=0.2, weight="ExtraBold")


def badge_twisted(im):
    b = hw.yinyang(int(46 * PX), pink=(150, 80, 110), ring=BONE, rot=180)
    im.alpha_composite(b, (int(u(G.BADGE[0]) - b.width / 2), int(u(G.BADGE[1]) - b.height / 2)))


def main():
    os.makedirs(OUT, exist_ok=True)
    lost = lost_print()
    lost.convert("RGB").save(os.path.join(OUT, "face_lost.png"))
    base = twisted_print(paint_lost())
    twisted_overlay(base)
    lettering_twisted(base)
    name_twisted(base)
    badge_twisted(base)
    base.convert("RGB").save(os.path.join(OUT, "face_twisted.png"))
    for n in ("face_lost.png", "face_twisted.png"):
        Image.open(os.path.join(OUT, n)).resize((340, 614), Image.LANCZOS).save(os.path.join(OUT, "_look_" + n[5:]))
    print("face_paint: done")


if __name__ == "__main__":
    main()

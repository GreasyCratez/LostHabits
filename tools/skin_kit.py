"""skin_kit.py - Lost Habits' drawing helpers (text, gradients, toggles, LEDs, legends, the memory map, TUI cells),
shared by every page of tools/make_skin.py. Since the 0.2.1 reskin the knobs, footswitches and enclosures are the lit
ones in tools/hardware.py; knob_strip(), stomp(), puck() and enclosure() here are the 0.1.0 flat ones, kept unused.
"""
import math
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import Obj, obj, entry, component_definition, action, knob_filmstrip_data  # noqa: E402

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
FONT_MARKER = os.path.join(HERE, "fonts", "SedgwickAve-Regular.ttf")
FONT_BOLD = os.path.join(HERE, "fonts", "Montserrat-VF.ttf")   # variable: see mont()
FONT_NAME = "Titillium Web"   # what the MPC draws live values in

# Palette (0.2.1): the pink side is a rose enamel pedal with plum print on a pale table, beside an ivory panel
BODY_HI = (244, 168, 194)
BODY_LO = (230, 140, 172)
BODY = (237, 154, 183)
PRINT = (80, 20, 54)             # plum print, also the one accent (lit legends)
PRINT_SOFT = (132, 62, 96)
ART = (226, 176, 194)
CAP_HI = (255, 254, 250)
CAP = (242, 238, 232)
CAP_LO = (188, 180, 182)
HID_TOP, HID_BOT = (251, 245, 240), (240, 229, 225)   # the ivory panel
HID_LINE = (204, 92, 138)        # deep rose on ivory
HID_TEXT = (80, 20, 54)
HID_PILL = (204, 92, 138)
BACK_TOP, BACK_BOT = (240, 231, 231), (212, 198, 204)  # the table
RED_LED = (255, 64, 52)
ICE_LED = (150, 210, 255)        # HOLD
W, HT = 1280, 628
SS = 4

def font(path, size):
    return ImageFont.truetype(path, size)


def mont(size, weight="Bold"):
    f = ImageFont.truetype(FONT_BOLD, size)
    f.set_variation_by_name(weight)
    return f


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' / 'rm' = left / right."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def crate_mark(im, x, y, s, col, a=255):
    """Our mark's record crate, filled: two sleeves standing in a slatted crate with a hand hole. Top left at x, y; it
    is 32 x 30 units of s pixels. Drawn at 4 x into a mask and laid on im (RGB or RGBA) in col."""
    k = 4
    u = s * k
    w, h = int(32 * u) + k, int(30 * u) + k
    m = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(m)
    md.rectangle([6 * u, 0, 26 * u, 6 * u], fill=255)                                     # the sleeves
    md.rectangle([2 * u, 4 * u, 30 * u, 10 * u], fill=255)
    md.rectangle([0, 9 * u, 32 * u, 30 * u], fill=255)                                     # the crate
    for j in range(3):
        md.rectangle([3 * u, (13 + j * 6) * u, 29 * u, (14.5 + j * 6) * u], fill=0)         # slats
    md.rounded_rectangle([11 * u, 11 * u, 21 * u, 14 * u], radius=u, fill=0)              # hand hole
    m = m.resize((max(1, w // k), max(1, h // k)), Image.LANCZOS)
    m = m.point(lambda v: v * a // 255)
    pos = (int(round(x)), int(round(y)))
    if im.mode == "RGBA":
        lay = Image.new("RGBA", m.size, tuple(col[:3]) + (0,))
        lay.putalpha(m)
        im.alpha_composite(lay, pos)
    else:
        im.paste(tuple(col[:3]), pos + (pos[0] + m.width, pos[1] + m.height), m)


def gc_mark(im, xy, size, col, anchor="mm", a=255):
    """Our mark: the record crate and GREASYCRATEZ in capitals, `size` px type, placed by anchor ('mm', 'lm', 'rm')."""
    d = ImageDraw.Draw(im, "RGBA")
    f = font(FONT_SEMI, size)
    word, tr = "GREASYCRATEZ", size * 0.09
    tw = sum(d.textlength(ch, font=f) for ch in word) + tr * (len(word) - 1)
    cs = size * 0.034                                                   # the crate: about a cap height and a half
    gap = size * 0.38
    total = 32 * cs + gap + tw
    x0 = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    crate_mark(im, x0, xy[1] - 15 * cs - size * 0.04, cs, col, a)
    tracked(d, (x0 + 32 * cs + gap, xy[1]), word, f, rgba(col, a), track=tr, anchor="lm")

def rotated_text(text, fnt, fill, track=1.5, pad=4):
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    tracked(ImageDraw.Draw(im), (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def gradient(w, h, c1, c2, angle_deg=90):
    a = math.radians(angle_deg)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    proj = xx * math.cos(a) + yy * math.sin(a)
    t = (proj - proj.min()) / max(1e-6, float(proj.max() - proj.min()))
    out = np.zeros((h, w, 3), np.float32)
    for c in range(3):
        out[..., c] = c1[c] + (c2[c] - c1[c]) * t
    return Image.fromarray(np.uint8(np.clip(out + 0.5, 0, 255)))


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32)
    t = np.clip(np.hypot(xx - centre[0] * size, yy - centre[1] * size) / (size / 2), 0, 1) ** power
    out = np.zeros((size, size, 3), np.float32)
    for c in range(3):
        out[..., c] = inner[c] + (outer[c] - inner[c]) * t
    return Image.fromarray(np.uint8(np.clip(out + 0.5, 0, 255)))


def with_layer(base, draw_fn):
    """Semi-transparent detail on its own layer, composited (ImageDraw on RGBA replaces pixels)."""
    lyr = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw_fn(ImageDraw.Draw(lyr))
    return Image.alpha_composite(base, lyr)


def comp(dst, src, xy=(0, 0)):
    dst.paste(src, (int(xy[0]), int(xy[1])), src)


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


def knob_strip(size, frames=127, sweep=300.0, pointer=PRINT, shadow=(60, 20, 40), cap=None):
    """The pedal knob: a cap on a knurled skirt, a pointer line, fixed top-left light. cap = (highlight, face,
    shade), cream by default."""
    CAP_HI, CAP, CAP_LO = cap or (globals()["CAP_HI"], globals()["CAP"], globals()["CAP_LO"])
    big = size * SS
    c, cy = big / 2, big * 0.465
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).ellipse([big * 0.09, big * 0.10, big * 0.93, big * 0.935], fill=rgba(shadow, 130))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.018)))
    rim_r = big * 0.44
    rim = gradient(big, big, mix(CAP_HI, CAP, 0.3), CAP_LO, 55)
    base.paste(rim, (0, 0), circle_mask(big, rim_r, c, cy))

    def skirt(d):
        d.ellipse([c - rim_r, cy - rim_r, c + rim_r, cy + rim_r], outline=rgba(mix(CAP_LO, PRINT, 0.45), 230), width=int(SS * 1.2))
        for k in range(60):
            a = 2 * math.pi * k / 60
            r0, r1 = rim_r * 0.84, rim_r * 0.985
            lit = math.cos(a + 0.8)
            col = (255, 255, 255, int(80 * lit)) if lit > 0 else (70, 64, 80, int(80 * -lit))
            d.line([(c + math.cos(a) * r0, cy + math.sin(a) * r0), (c + math.cos(a) * r1, cy + math.sin(a) * r1)], fill=col, width=SS)
    base = with_layer(base, skirt)
    top_r = big * 0.36
    sh2 = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh2).ellipse([c - top_r, cy - top_r + SS * 3, c + top_r, cy + top_r + SS * 3], fill=(40, 30, 50, 90))
    base = Image.alpha_composite(base, sh2.filter(ImageFilter.GaussianBlur(SS * 2)))
    top = radial(big, CAP_HI, CAP, centre=(0.40, 0.34), power=1.1)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))

    def cap(d):
        d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=rgba(CAP_LO, 170), width=int(SS * 1.0))
        d.arc([c - top_r + SS * 2, cy - top_r + SS * 2, c + top_r - SS * 2, cy + top_r - SS * 2], 195, 300,
              fill=(255, 255, 255, 200), width=SS * 2)
    base = with_layer(base, cap)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        p0 = (c + math.cos(ang) * top_r * 0.10, cy + math.sin(ang) * top_r * 0.10)
        p1 = (c + math.cos(ang) * top_r * 0.90, cy + math.sin(ang) * top_r * 0.90)
        w_ = int(big * 0.055)   # 4.4 px on the 80 px knob: thinner pointers vanish on the MPC's screen
        dd.line([p0, p1], fill=rgba(pointer), width=w_)
        for p in (p0, p1):
            dd.ellipse([p[0] - w_ / 2, p[1] - w_ / 2, p[0] + w_ / 2, p[1] + w_ / 2], fill=rgba(pointer))
        q0 = (c + math.cos(ang) * rim_r * 0.80, cy + math.sin(ang) * rim_r * 0.80)
        q1 = (c + math.cos(ang) * rim_r * 0.99, cy + math.sin(ang) * rim_r * 0.99)
        dd.line([q0, q1], fill=rgba(mix(pointer, CAP_LO, 0.25)), width=int(w_ * 0.7))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def chrome(big, r, cx, cy, light=(245, 245, 248), dark=(120, 118, 124)):
    layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    layer.paste(gradient(big, big, light, dark, 60), (0, 0), circle_mask(big, r, cx, cy))
    return layer


def hex_points(cx, cy, r, rot=0.0):
    return [(cx + r * math.cos(math.radians(60 * k + rot)), cy + r * math.sin(math.radians(60 * k + rot))) for k in range(6)]


def toggle_strip(size, positions, shadow=(60, 20, 40)):
    """Mini bat toggle seen from above (hex nut, collar, lever). positions per frame: -1 left, 0 centre, 1 right."""
    big = size * SS
    c = big / 2
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 4, big * 0.34, 30), fill=rgba(shadow, 120))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(SS * 3)))
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(hex_points(c, c, big * 0.34, 30), fill=255)
    base.paste(gradient(big, big, (236, 236, 238), (122, 124, 126), 50), (0, 0), m)
    d = ImageDraw.Draw(base)
    d.polygon(hex_points(c, c, big * 0.34, 30), outline=(88, 92, 90, 255), width=SS)
    base = Image.alpha_composite(base, chrome(big, big * 0.21, c, c, (214, 214, 218), (90, 92, 94)))
    d = ImageDraw.Draw(base)
    d.ellipse([c - big * 0.13, c - big * 0.13, c + big * 0.13, c + big * 0.13], fill=(36, 40, 38, 255))
    strip = Image.new("RGBA", (size, size * len(positions)), (0, 0, 0, 0))
    for fi, pos in enumerate(positions):
        im = base.copy()
        dd = ImageDraw.Draw(im)
        if pos:
            tip = (c + pos * big * 0.31, c)
            sh3 = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(sh3).line([(c, c + SS * 3), (tip[0], tip[1] + SS * 5)], fill=(0, 0, 0, 110), width=int(big * 0.16))
            im = Image.alpha_composite(im, sh3.filter(ImageFilter.GaussianBlur(SS * 2)))
            dd = ImageDraw.Draw(im)
            for k in range(16, 0, -1):
                t = k / 16
                w_ = big * (0.072 + 0.04 * (1 - t))
                px_ = c + (tip[0] - c) * t
                col = mix((250, 250, 252), (128, 130, 134), 0.25 + 0.5 * (1 - t))
                dd.ellipse([px_ - w_, c - w_, px_ + w_, c + w_], fill=rgba(col))
            dd.ellipse([tip[0] - big * 0.10, tip[1] - big * 0.10, tip[0] + big * 0.10, tip[1] + big * 0.10], fill=(238, 238, 242, 255),
                       outline=(108, 110, 114, 255), width=SS)
            im = with_layer(im, lambda q: q.ellipse([tip[0] - big * 0.05, tip[1] - big * 0.07, tip[0] + big * 0.02, tip[1] - big * 0.01],
                                                    fill=(255, 255, 255, 210)))
        else:
            im = Image.alpha_composite(im, chrome(big, big * 0.12, c, c, (255, 255, 255), (128, 130, 134)))
            dd = ImageDraw.Draw(im)
            dd.ellipse([c - big * 0.12, c - big * 0.12, c + big * 0.12, c + big * 0.12], outline=(100, 102, 106, 255), width=SS)
            im = with_layer(im, lambda q: q.ellipse([c - big * 0.06, c - big * 0.08, c + big * 0.01, c - big * 0.02], fill=(255, 255, 255, 220)))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def stomp(size, pressed=False):
    """3PDT footswitch from above: dark hex nut, chrome ring, domed chrome cap."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(sh).polygon(hex_points(c + SS * 2, c + SS * 5, big * 0.44, 0), fill=(40, 10, 26, 150))
    im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.018)))
    d = ImageDraw.Draw(im)
    d.polygon(hex_points(c, c, big * 0.44, 0), fill=(34, 34, 40, 255))
    d.polygon(hex_points(c, c, big * 0.44, 0), outline=(74, 72, 82, 255), width=SS)
    im = Image.alpha_composite(im, chrome(big, big * 0.36, c, c, (238, 238, 242), (96, 98, 100)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.36, c - big * 0.36, c + big * 0.36, c + big * 0.36], outline=(70, 72, 74, 255), width=SS)
    capr = big * (0.26 if not pressed else 0.245)
    im = Image.alpha_composite(im, chrome(big, capr, c, c + (SS * 2 if pressed else 0), (252, 252, 254), (140, 142, 146)))

    def rings(d):
        for k, a in enumerate((0.21, 0.15)):
            d.ellipse([c - big * a, c - big * a, c + big * a, c + big * a], outline=(150, 152, 156, 160 - 40 * k), width=SS)
        d.ellipse([c - big * 0.15, c - big * 0.20, c - big * 0.02, c - big * 0.10], fill=(255, 255, 255, 170))
    im = with_layer(im, rings)
    return downsample(im, size, size)


def led_strip(size, colours):
    """LED: a 5 mm lens in a chrome bezel; the lit frame glows (kept inside the sprite)."""
    big = size * SS
    c = big / 2
    strip = Image.new("RGBA", (size, size * len(colours)), (0, 0, 0, 0))
    for fi, col in enumerate(colours):
        im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        sh = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(sh).ellipse([c - big * 0.22, c - big * 0.19, c + big * 0.24, c + big * 0.27], fill=(40, 10, 26, 120))
        im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(big * 0.025)))
        if col:
            glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(glow).ellipse([c - big * 0.34, c - big * 0.34, c + big * 0.34, c + big * 0.34], fill=rgba(col, 120))
            im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
        d = ImageDraw.Draw(im)
        d.ellipse([c - big * 0.22, c - big * 0.22, c + big * 0.22, c + big * 0.22], fill=(44, 40, 50, 255))
        im = Image.alpha_composite(im, chrome(big, big * 0.185, c, c, (244, 244, 246), (104, 106, 108)))
        d = ImageDraw.Draw(im)
        lens = col if col else (90, 40, 50)
        d.ellipse([c - big * 0.125, c - big * 0.125, c + big * 0.125, c + big * 0.125], fill=rgba(mix(lens, (0, 0, 0), 0.35)))
        d.ellipse([c - big * 0.11, c - big * 0.11, c + big * 0.11, c + big * 0.11], fill=rgba(lens))
        if col:
            d.ellipse([c - big * 0.06, c - big * 0.06, c + big * 0.06, c + big * 0.06], fill=rgba(mix(col, (255, 255, 255), 0.55)))
        im = with_layer(im, lambda q: q.ellipse([c - big * 0.075, c - big * 0.095, c - big * 0.01, c - big * 0.045], fill=(255, 255, 255, 170)))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def legend_button(text, on, w, h, fg, pill, on_text=(255, 255, 255), size=17):
    """A printed legend that lights up when its position is selected (touch to select)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    if on:
        d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS, fill=rgba(pill, 245))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, size * SS), rgba(on_text if on else fg), track=1.4 * SS)
    return downsample(big, w, h)


def puck(size):
    """The XY puck: a rose glow, a cream ring, a navy centre with a tiny reel (it is a tape head)."""
    big = size * SS
    c = big / 2
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    glow = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(glow).ellipse([c - big * 0.46, c - big * 0.46, c + big * 0.46, c + big * 0.46], fill=rgba(HID_LINE, 150))
    im = Image.alpha_composite(im, glow.filter(ImageFilter.GaussianBlur(big * 0.06)))
    d = ImageDraw.Draw(im)
    d.ellipse([c - big * 0.32, c - big * 0.32, c + big * 0.32, c + big * 0.32], fill=rgba(CAP_HI), outline=rgba(CAP_LO), width=SS)
    d.ellipse([c - big * 0.22, c - big * 0.22, c + big * 0.22, c + big * 0.22], fill=rgba(PRINT))
    for k in range(3):
        a = math.radians(-90 + 120 * k)
        d.ellipse([c + math.cos(a) * big * 0.11 - big * 0.045, c + math.sin(a) * big * 0.11 - big * 0.045,
                   c + math.cos(a) * big * 0.11 + big * 0.045, c + math.sin(a) * big * 0.11 + big * 0.045], fill=rgba(HID_LINE))
    d.ellipse([c - big * 0.035, c - big * 0.035, c + big * 0.035, c + big * 0.035], fill=rgba(CAP_HI))
    return downsample(im, size, size)


def enclosure(im, x0, y0, w, h, top, bot, outline, radius=30):
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 140))
    comp(im, sh.filter(ImageFilter.GaussianBlur(7)))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(gradient(w, h, top, bot, 90), (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 200), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 50), width=1)
    return m


def knob_ticks(d, cx, cy, size, col, n=11, sweep=300.0, r_in=6, r_out=11, width=2):
    for k in range(n):
        a = math.radians(-90 - sweep / 2 + sweep * k / (n - 1))
        r0, r1 = size / 2 + r_in, size / 2 + r_out + (2 if k in (0, n // 2, n - 1) else 0)
        d.line([(cx + math.cos(a) * r0, cy + math.sin(a) * r0), (cx + math.cos(a) * r1, cy + math.sin(a) * r1)],
               fill=col, width=width)


def memory_map(d, x0, y0, w, col_line, col_text, col_dim, now_left=True):
    """The memory as a printed strip: NOW at the left, three minutes ago at the right, three heads with what they
    do (forward, backwards, stuck)."""
    y = y0
    d.rounded_rectangle([x0, y - 16, x0 + w, y + 16], radius=16, outline=rgba(col_line, 150), width=2)
    for k in range(0, 61):
        xx = x0 + 16 + (w - 32) * k / 60
        hh = 7 if k % 10 == 0 else 3
        d.line([(xx, y - hh), (xx, y + hh)], fill=rgba(col_dim, 150 if k % 10 == 0 else 80), width=1)
    tiny = font(FONT_SEMI, 14)
    tracked(d, (x0 + 16, y + 30), "NOW", tiny, rgba(col_text), track=2, anchor="lm")
    tracked(d, (x0 + w - 16, y + 30), "3:00 AGO", tiny, rgba(col_text), track=2, anchor="rm")
    tracked(d, (x0 + w / 2, y + 30), "<  REACH  >", tiny, rgba(col_dim), track=2)
    heads = ((0.18, "1", 1), (0.47, "2", -1), (0.76, "3", 0))
    for u, name, dirn in heads:
        hx = x0 + 16 + (w - 32) * u
        d.polygon([(hx - 8, y - 30), (hx + 8, y - 30), (hx, y - 18)], fill=rgba(col_line))
        tracked(d, (hx, y - 41), "H" + name, font(FONT_SEMI, 15), rgba(col_text), track=1)
        if dirn:
            ax = hx + 30 * dirn
            d.line([(hx + 10 * dirn, y), (ax, y)], fill=rgba(col_line), width=3)
            d.polygon([(ax, y - 6), (ax, y + 6), (ax + 9 * dirn, y)], fill=rgba(col_line))
        else:
            for r in (8, 14):
                d.arc([hx - r, y - r, hx + r, y + r], 200, 520, fill=rgba(col_line), width=2)


def label(kind, colour, height, just="horizontallyCentred verticallyCentred", style="SemiBold", handle="Data"):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", FONT_NAME), ("style", style), ("height", float(height)))),
                                  ("colour", colour), ("justification", just), ("case", "Original"))),
                ("type", kind), ("handleName", handle)])


def focus_child(w, h, accent=(255, 255, 255)):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", argb(accent)),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def lever_cell(wd):
    s = wd["size"]
    name = "lever_%s" % wd["strip"].split(".")[0]
    children = [focus_child(s, s, wd.get("accent", PRINT)),
                entry("lever", "Knob", knob_filmstrip_data(wd["strip"], wd["frames"], drag="Horizontal"), "0 0 %d %d" % (s, s),
                      "No", "Show", "Always")]
    return name, component_definition([action("Mouse Down", "Q-Link", "Data", "")], children, "00000000")


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))

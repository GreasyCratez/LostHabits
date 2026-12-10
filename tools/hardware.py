"""hardware.py - Lost Habits' pedal hardware as lit hardware (0.2.1 reskin).

Every solid thing is a height map shaded by one top-left light, drawn at 4x and downsampled, so it reads as a part on
a product photo and not as a flat icon: the black knurled knob with an inlaid pointer line, the round chrome
footswitch on its hex nut, the die-cast enclosure with a rolled edge, side jacks, the DIP block that peeks over the
top edge, the engraved value slot, and the yin-yang badge that ties the pink side to the Twisted side.

The relief shading (bump / lit) is the family's usual method (see Skullcrushz's tools/fs_art.py); it is written out
again here because plugins do not import from each other. Original drawing code, nothing traced. Pillow, numpy, scipy.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from scipy import ndimage

SS = 4

_L = np.array([-0.46, -0.62, 0.64])
_L /= np.linalg.norm(_L)
_HV = _L + np.array([0.0, 0.0, 1.0])
_HV /= np.linalg.norm(_HV)


# ----------------------------------------------------------------------------------------------------------------
# Relief shading
# ----------------------------------------------------------------------------------------------------------------
def bump(mask, height, bevel, rounded=True):
    """Height of a raised shape: 0 at the edge of the mask, `height` once `bevel` pixels inside."""
    d = ndimage.distance_transform_edt(np.pad(mask, 1))[1:-1, 1:-1]     # the picture's border counts as an edge
    t = np.clip(d / max(bevel, 1e-6), 0.0, 1.0)
    return (height * (np.sqrt(1.0 - (1.0 - t) ** 2) if rounded else t)).astype(np.float32)


def normals(H):
    gy, gx = np.gradient(H.astype(np.float32))
    inv = 1.0 / np.sqrt(gx * gx + gy * gy + 1.0)
    return -gx * inv, -gy * inv, inv


def lit(A, H, amb=0.55, gloss=0.12, shin=16):
    """Shade albedo A (h, w, 3) by height map H under the top-left light; a flat surface keeps its colour."""
    nx, ny, nz = normals(H)
    diff = np.clip(nx * _L[0] + ny * _L[1] + nz * _L[2], 0.0, None)
    sh = (amb + (1.0 - amb) * diff) / (amb + (1.0 - amb) * _L[2])
    sp = np.clip(nx * _HV[0] + ny * _HV[1] + nz * _HV[2], 0.0, 1.0) ** shin - _HV[2] ** shin
    return np.clip(A * sh[..., None] + (255.0 * gloss * np.clip(sp, 0.0, None))[..., None], 0, 255)


def chrome(H, tint=(1.0, 1.0, 1.03), dim=1.0):
    """Polished metal: the surface mirrors a studio (bright above and to the left, a dark band, a floor bounce)."""
    nx, ny, _nz = normals(H)
    v = 0.5 + 0.5 * np.clip(-0.55 * nx - 0.85 * ny, -1.0, 1.0)
    env = np.interp(v, [0.0, 0.2, 0.36, 0.5, 0.66, 0.85, 1.0], [0.46, 0.36, 0.20, 0.72, 0.97, 1.0, 0.92])
    out = np.empty(H.shape + (3,), np.float32)
    for k in range(3):
        out[..., k] = np.clip(env * 255.0 * tint[k] * dim, 0, 255)
    return out


def fbm(w, h, seed, scale=64, octaves=4, fall=0.5):
    """Smooth value noise, 0..1 (a few octaves of a random grid, enlarged)."""
    rng = np.random.default_rng(seed)
    out = np.zeros((h, w), np.float32)
    amp, tot = 1.0, 0.0
    for o in range(octaves):
        s = max(2, int(scale / (2 ** o)))
        g = np.uint8(rng.random((h // s + 3, w // s + 3)) * 255)
        big = Image.fromarray(g).resize((w + 2 * s, h + 2 * s), Image.BICUBIC)
        out += amp * np.asarray(big, np.float32)[s:s + h, s:s + w] / 255.0
        tot += amp
        amp *= fall
    return out / tot


def to_img(rgb, alpha=None):
    im = Image.fromarray(np.uint8(np.clip(rgb + 0.5, 0, 255)), "RGB")
    if alpha is not None:
        im = im.convert("RGBA")
        im.putalpha(Image.fromarray(np.uint8(np.clip(alpha, 0, 1) * 255), "L"))
    return im


def _disc(big, cx, cy, r):
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    return np.hypot(xx - cx, yy - cy) <= r


def _poly_mask(big, pts):
    m = Image.new("L", (big, big), 0)
    ImageDraw.Draw(m).polygon(pts, fill=255)
    return np.asarray(m) > 127


def _shadow(big, shape, blur, alpha, colour=(0, 0, 0)):
    """shape(draw) paints the caster in white on an L image; returns the blurred RGBA shadow."""
    m = Image.new("L", (big, big), 0)
    shape(ImageDraw.Draw(m))
    m = m.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * alpha / 255))
    sh = Image.new("RGBA", (big, big), tuple(colour) + (0,))
    sh.putalpha(m)
    return sh


# ----------------------------------------------------------------------------------------------------------------
# The knob: black, straight-knurled grip, flat top with an inlaid pointer line that runs over the edge
# ----------------------------------------------------------------------------------------------------------------
def knob_strip(size, pointer, frames=127, sweep=300.0, body=(44, 44, 48), grip=(30, 30, 34), rust=0.0, glow=False,
               seed=1, shadow=150, shadow_col=(0, 0, 0)):
    """rust 0..1: the Twisted side's knob, pitted and browned. glow: the pointer is a lit strip (neon)."""
    big = size * SS
    c, cy = big / 2, big * 0.475
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    dx, dy = xx - c, yy - cy
    r = np.hypot(dx, dy)
    th = np.arctan2(dy, dx)
    R1, Rg, Rt = big * 0.435, big * 0.352, big * 0.325
    N = 36
    rout = R1 * (1.0 + 0.014 * np.cos(N * th))
    h_top = big * 0.10
    wall = np.clip((rout - r) / (rout - Rg), 0.0, 1.0)
    H = h_top * np.sqrt(wall)
    band = np.clip(np.minimum((r - Rg) / (big * 0.018), (rout - r) / (big * 0.03)), 0.0, 1.0)
    H = H + np.cos(N * th) * big * 0.013 * band
    H = np.where(r < Rg, h_top + big * 0.014 * np.clip((Rg - r) / (Rg - Rt), 0, 1), H)
    H = np.where(r < Rt, h_top + big * 0.014 + big * 0.006 * (1.0 - (r / Rt) ** 2), H)
    mask = r <= rout
    A = np.empty((big, big, 3), np.float32)
    A[:] = grip
    A[r < Rg] = body
    sheen = np.clip(1.0 - np.hypot(dx + Rt * 0.45, dy + Rt * 0.5) / (Rt * 1.7), 0.0, 1.0) ** 1.5
    A += (sheen * 30.0 * (r < Rt))[..., None]
    if rust > 0:
        n = fbm(big, big, seed, scale=big // 5, octaves=4)
        fine = fbm(big, big, seed + 7, scale=big // 24, octaves=2)
        m = np.clip((n * 0.7 + fine * 0.3 - (0.66 - 0.2 * rust)) * 7.0, 0.0, 1.0) * 0.85
        ramp = np.stack([92 + 50 * fine, 50 + 26 * fine, 30 + 10 * fine], -1)
        A = A * (1 - m[..., None]) + ramp * m[..., None]
        H = H - m * big * 0.006 * fine
    rgb = lit(A, H, amb=0.48, gloss=0.55 if rust == 0 else 0.3, shin=26)
    body_im = to_img(rgb, mask.astype(np.float32))
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    base.alpha_composite(_shadow(big, lambda d: d.ellipse([c - R1 + big * 0.035, cy - R1 + big * 0.06,
                                                           c + R1 + big * 0.035, cy + R1 + big * 0.06], fill=255),
                                 big * 0.03, shadow, shadow_col))
    base.alpha_composite(body_im)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    w_ = int(big * 0.052)
    for fi in range(frames):
        ang = math.radians(-90 - sweep / 2 + sweep * fi / (frames - 1))
        ca, sa = math.cos(ang), math.sin(ang)
        p0 = (c + ca * Rt * 0.20, cy + sa * Rt * 0.20)
        p1 = (c + ca * Rg * 0.985, cy + sa * Rg * 0.985)
        im = base.copy()
        if glow:
            gl = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(gl).line([p0, p1], fill=tuple(pointer) + (255,), width=int(w_ * 2.2))
            im.alpha_composite(gl.filter(ImageFilter.GaussianBlur(big * 0.035)))
        d = ImageDraw.Draw(im)
        d.line([p0, p1], fill=tuple(pointer) + (255,), width=w_)
        for p in (p0, p1):
            d.ellipse([p[0] - w_ / 2, p[1] - w_ / 2, p[0] + w_ / 2, p[1] + w_ / 2], fill=tuple(pointer) + (255,))
        # the line carries on down the grip, darker (it is in shade there)
        q0 = (c + ca * Rg * 1.03, cy + sa * Rg * 1.03)
        q1 = (c + ca * R1 * 0.985, cy + sa * R1 * 0.985)
        dim = tuple(int(v * 0.72) for v in pointer)
        d.line([q0, q1], fill=dim + (255,), width=int(w_ * 0.8))
        if glow:
            core = tuple(int(v + (255 - v) * 0.7) for v in pointer)
            d.line([p0, p1], fill=core + (255,), width=max(2, int(w_ * 0.36)))
        strip.paste(im.resize((size, size), Image.LANCZOS), (0, fi * size))
    return strip


# ----------------------------------------------------------------------------------------------------------------
# The footswitch: a round chrome plunger in a collar on a hex nut (what the photos of this kind of pedal show)
# ----------------------------------------------------------------------------------------------------------------
def stomp(size, pressed=False, grime=0.0, seed=3, shadow=170, shadow_col=(0, 0, 0)):
    big = size * SS
    c = big / 2
    hexpts = [(c + big * 0.44 * math.cos(math.radians(60 * k)), c + big * 0.44 * math.sin(math.radians(60 * k)))
              for k in range(6)]
    hexm = _poly_mask(big, hexpts)
    H = bump(hexm, big * 0.03, big * 0.016, rounded=False)
    collar = _disc(big, c, c, big * 0.345)
    H = H + bump(collar, big * 0.05, big * 0.03)
    capc = c + (big * 0.006 if pressed else 0.0)
    cap = _disc(big, c, capc, big * 0.262)
    H = H + bump(cap, big * (0.03 if pressed else 0.055), big * 0.05)
    rgb = chrome(H, dim=0.96 if pressed else 1.0)
    yy, xx = np.mgrid[0:big, 0:big].astype(np.float32)
    rr = np.hypot(xx - c, yy - capc)
    # the nut is duller steel; the cap's flat top is finely turned
    rgb = np.where((hexm & ~collar)[..., None], rgb * 0.80, rgb)
    turned = 1.0 + 0.035 * np.sin(rr * (2 * math.pi / (big * 0.022)))
    rgb = np.where((rr < big * 0.21)[..., None], rgb * turned[..., None], rgb)
    # a seam of shadow where the plunger enters the collar
    seam = np.clip(1.0 - np.abs(rr - big * 0.266) / (big * 0.012), 0.0, 1.0)
    rgb = rgb * (1.0 - 0.55 * seam[..., None])
    if grime > 0:
        n = fbm(big, big, seed, scale=big // 4, octaves=4)
        fine = fbm(big, big, seed + 3, scale=big // 20, octaves=2)
        m = (np.clip((n * 0.7 + fine * 0.3 - (0.64 - 0.2 * grime)) * 7.0, 0.0, 1.0) * 0.85)[..., None]
        rust = np.stack([98 + 46 * fine, 54 + 24 * fine, 32 + 10 * fine], -1)
        rgb = rgb * (0.62 + 0.1 * (1 - grime)) * (1 - m) + rust * m
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    im.alpha_composite(_shadow(big, lambda d: d.polygon([(x + big * 0.02, y + big * 0.045) for x, y in hexpts], fill=255),
                               big * 0.025, shadow, shadow_col))
    im.alpha_composite(to_img(rgb, hexm.astype(np.float32)))
    hi = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    ImageDraw.Draw(hi).ellipse([c - big * 0.15, capc - big * 0.19, c - big * 0.02, capc - big * 0.10],
                               fill=(255, 255, 255, int(150 * (1 - grime))))
    im.alpha_composite(hi.filter(ImageFilter.GaussianBlur(big * 0.012)))
    return im.resize((size, size), Image.LANCZOS)


# ----------------------------------------------------------------------------------------------------------------
# The enclosure: a die-cast box seen from above, its edge rolled over, painted
# ----------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, albedo, radius=30, bevel=11, height=9, gloss=0.2, shin=18, shadow=120,
              shadow_col=(0, 0, 0), sh_off=(5, 10), sh_blur=12, relief=None, sheen=0.0):
    """Paints the box onto page `im` (RGB). albedo: an (h, w, 3) float array or a (top, bottom) colour pair.
    relief: an optional (h, w) height map added to the box (chipped paint, pits). Returns the box's mask (L)."""
    k = 2
    mk = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=radius * k, fill=255)
    m = np.asarray(mk) > 127
    H = bump(m, height * k, bevel * k)
    if isinstance(albedo, tuple):
        top, bot = albedo
        t = np.linspace(0.0, 1.0, h * k, dtype=np.float32)[:, None, None]
        A = np.asarray(top, np.float32) * (1 - t) + np.asarray(bot, np.float32) * t
        A = np.broadcast_to(A, (h * k, w * k, 3)).copy()
    else:
        A = np.asarray(Image.fromarray(np.uint8(np.clip(albedo, 0, 255))).resize((w * k, h * k), Image.BICUBIC), np.float32)
    if relief is not None:
        H = H + np.asarray(Image.fromarray(relief.astype(np.float32), "F").resize((w * k, h * k), Image.BICUBIC)) * k
    rgb = lit(A, H, amb=0.6, gloss=gloss, shin=shin)
    if sheen:
        yy, xx = np.mgrid[0:h * k, 0:w * k].astype(np.float32)
        band = np.exp(-(((xx * 0.55 + yy) - 0.42 * (w * 0.55 + h) * k) / (0.16 * h * k)) ** 2)
        rgb = np.clip(rgb + band[..., None] * 255.0 * sheen, 0, 255)
    box = to_img(rgb).resize((w, h), Image.LANCZOS)
    mask = mk.resize((w, h), Image.LANCZOS)
    sh = Image.new("L", im.size, 0)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + sh_off[0], y0 + sh_off[1], x0 + w + sh_off[0], y0 + h + sh_off[1]],
                                         radius=radius, fill=shadow)
    shadow_im = Image.new("RGBA", im.size, tuple(shadow_col) + (0,))
    shadow_im.putalpha(sh.filter(ImageFilter.GaussianBlur(sh_blur)))
    im.paste(shadow_im, (0, 0), shadow_im)
    im.paste(box, (x0, y0), mask)
    return mask


def jack(im, x, y, side, length=11, width=46, tone=1.0):
    """A side jack's black barrel standing out of the enclosure's flank. side: -1 left, +1 right; (x, y) = where
    it leaves the box, y its centre."""
    k = 4
    w, h = length + 6, width
    A = np.empty((h * k, w * k, 3), np.float32)
    A[:] = (34 * tone, 34 * tone, 38 * tone)
    mk = Image.new("L", (w * k, h * k), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * k - 1, h * k - 1], radius=5 * k, fill=255)
    H = bump(np.asarray(mk) > 127, 7 * k, 7 * k)
    part = to_img(lit(A, H, amb=0.5, gloss=0.5, shin=20)).resize((w, h), Image.LANCZOS)
    mask = mk.resize((w, h), Image.LANCZOS)
    px = x - length if side < 0 else x - 6
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([px + 3, y - h // 2 + 6, px + w + 3, y + h // 2 + 6], radius=5, fill=(0, 0, 0, 90))
    sh = sh.filter(ImageFilter.GaussianBlur(5))
    im.paste(sh, (0, 0), sh)
    im.paste(part, (int(px), int(y - h // 2)), mask)


def dip_block(im, x, y, w, h=9, colour=(214, 62, 66)):
    """The DIP switches' red block, seen edge-on over the top of the box (the row of switches is its teeth)."""
    k = 4
    mk = Image.new("L", (w * k, (h + 6) * k), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, w * k - 1, (h + 6) * k - 1], radius=3 * k, fill=255)
    A = np.empty(((h + 6) * k, w * k, 3), np.float32)
    A[:] = colour
    for i in range(8):                      # the eight switch slots
        sx = int((w * k) * (i + 0.5) / 8)
        A[int(1.5 * k):int(5 * k), sx - int(2.2 * k):sx + int(2.2 * k)] = (244, 240, 232)
    H = bump(np.asarray(mk) > 127, 4 * k, 4 * k)
    part = to_img(lit(A, H, amb=0.6, gloss=0.3)).resize((w, h + 6), Image.LANCZOS)
    im.paste(part, (int(x), int(y)), mk.resize((w, h + 6), Image.LANCZOS))


def slot(d, box, fill, dark=(0, 0, 0, 70), light=(255, 255, 255, 110), radius=None):
    """An engraved value slot: sunk into the face (a shadow under its top lip, a catch-light on the bottom lip)."""
    x0, y0, x1, y1 = box
    rad = (y1 - y0) // 2 if radius is None else radius
    d.rounded_rectangle([x0, y0 + 1, x1, y1 + 1], radius=rad, fill=light)
    d.rounded_rectangle([x0, y0 - 1, x1, y1 - 1], radius=rad, fill=dark)
    d.rounded_rectangle([x0, y0, x1, y1], radius=rad, fill=fill)


# ----------------------------------------------------------------------------------------------------------------
# Yin and yang: the badge of the two sides. The pink half carries a dot of the dark, the dark half a blossom.
# ----------------------------------------------------------------------------------------------------------------
def yinyang(size, pink=(244, 170, 196), dark=(26, 30, 34), ring=(70, 20, 50), neon=(90, 240, 220), bloom=(255, 214, 230),
            rot=0.0, glow=None):
    """RGBA, size x size. rot in degrees. glow: a colour for a halo round the badge (the Twisted side, the XY puck)."""
    k = 6
    big = size * k
    c = big / 2
    R = big * (0.36 if glow else 0.46)
    im = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    disc = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    d = ImageDraw.Draw(disc)
    d.ellipse([c - R, c - R, c + R, c + R], fill=tuple(pink) + (255,))
    d.pieslice([c - R, c - R, c + R, c + R], -90, 90, fill=tuple(dark) + (255,))
    d.ellipse([c - R / 2, c - R, c + R / 2, c], fill=tuple(pink) + (255,))
    d.ellipse([c - R / 2, c, c + R / 2, c + R], fill=tuple(dark) + (255,))
    # the seed of the other side in each half
    e = R * 0.15
    d.ellipse([c - e, c - R / 2 - e, c + e, c - R / 2 + e], fill=tuple(dark) + (255,))
    d.ellipse([c - e * 0.45, c - R / 2 - e * 0.45, c + e * 0.45, c - R / 2 + e * 0.45], fill=tuple(neon) + (255,))
    for i in range(5):                      # a five-petal blossom in the dark half
        a = math.radians(-90 + 72 * i)
        px, py = c + math.cos(a) * e * 0.95, c + R / 2 + math.sin(a) * e * 0.95
        d.ellipse([px - e * 0.72, py - e * 0.72, px + e * 0.72, py + e * 0.72], fill=tuple(bloom) + (255,))
    d.ellipse([c - e * 0.42, c + R / 2 - e * 0.42, c + e * 0.42, c + R / 2 + e * 0.42], fill=(236, 120, 160, 255))
    d.ellipse([c - R, c - R, c + R, c + R], outline=tuple(ring) + (255,), width=max(2, int(R * 0.075)))
    if rot:
        disc = disc.rotate(rot, resample=Image.BICUBIC, center=(c, c))
    if glow:
        g = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([c - R * 1.2, c - R * 1.2, c + R * 1.2, c + R * 1.2], fill=tuple(glow) + (190,))
        im.alpha_composite(g.filter(ImageFilter.GaussianBlur(big * 0.05)))
    im.alpha_composite(disc)
    return im.resize((size, size), Image.LANCZOS)

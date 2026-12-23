"""sakura.py - painted growth for the 3D faces: shaded cherry blossoms, buds, leaves, bark and vines, and the hand-drawn
Lost Habits lettering. Everything is computed from code with fixed seeds (numpy + Pillow): no photo, no font, nothing traced.
Light comes from the upper left everywhere. MIT, (c) 2026 GreasyCratez.
"""
import math
import random

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 300                      # a flower sprite is drawn on S x S and scaled down when it is placed


def lerp(a, b, t):
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    return a + (b - a) * (t[..., None] if isinstance(t, np.ndarray) else t)


def smooth(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def blur(a, r):
    return np.asarray(Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255)).filter(ImageFilter.GaussianBlur(r)), np.float32) / 255


def noise(w, h, cell, seed, octaves=4, fall=.55, sx=1.0):
    """Cloud noise 0..1 (bicubic value noise); sx > 1 stretches it sideways."""
    rng = np.random.default_rng(seed)
    out, amp, tot = np.zeros((h, w), np.float32), 1.0, 0.0
    for _ in range(octaves):
        cw, ch = max(2, int(w / (cell * sx)) + 2), max(2, int(h / cell) + 2)
        g = Image.fromarray(np.uint8(rng.random((ch, cw)) * 255)).resize((w, h), Image.BICUBIC)
        out += np.asarray(g, np.float32) / 255 * amp
        tot += amp
        amp *= fall
        cell = max(1.5, cell / 2)
    out /= tot
    lo, hi = np.percentile(out, 1), np.percentile(out, 99)
    return np.clip((out - lo) / (hi - lo), 0, 1)


LIGHT = dict(tip=(255, 247, 246), mid=(250, 206, 219), base=(214, 92, 138), rim=(255, 255, 255), shade=(172, 78, 122), eye=(150, 34, 82),
             fil=(255, 232, 234), anther=(244, 190, 88), calyx=(134, 44, 66), calyx_hi=(196, 92, 104))
DEEP = dict(LIGHT, tip=(252, 214, 226), mid=(240, 158, 186), base=(190, 58, 110), shade=(140, 42, 92))
GHOST = dict(LIGHT, tip=(222, 196, 206), mid=(196, 132, 156), base=(132, 40, 82), shade=(66, 22, 48), rim=(255, 226, 238), eye=(70, 12, 38), fil=(230, 170, 190), anther=(255, 120, 190))


def _outline(size, length, wide, notch, bend, n=40):
    """A petal along +x from the origin: slim claw, broad shoulders, a soft cleft in the tip. Points in units of the sprite's radius."""
    up, dn = [], []
    for i in range(n + 1):
        t = i / n
        w = wide * .5 * (math.sin(math.pi * min(1, t * .965 + .010) ** 1.16) ** .66)
        x = length * t
        up.append((x, -w + bend * t * t))
        dn.append((x, w + bend * t * t))
    cut = (length * (1 - notch), bend)
    return up + [cut] + dn[::-1]


def flower(seed, pal=LIGHT, squash=1.0, tilt=0.0, petals=5):
    """One open blossom as an S x S RGBA sprite. squash < 1 + tilt: seen from the side."""
    rng = random.Random(seed)
    c, R = S / 2, S * .46
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    rgb, alpha = np.zeros((S, S, 3), np.float32), np.zeros((S, S), np.float32)
    a0 = rng.uniform(0, math.tau)
    order = list(range(petals))
    rng.shuffle(order)
    lx, ly = -.62, -.78
    for i in order:
        a = a0 + math.tau * i / petals + rng.uniform(-.07, .07)
        ln, wd, notch, bend = rng.uniform(.92, 1.0), rng.uniform(.80, .92), rng.uniform(.07, .13), rng.uniform(-.05, .05)
        cs, sn = math.cos(a), math.sin(a)
        pts = [(c + R * (u * cs - v * sn), c + R * (u * sn + v * cs)) for u, v in _outline(S, ln, wd, notch, bend)]
        big = Image.new("L", (S * 3, S * 3), 0)
        ImageDraw.Draw(big).polygon([(x * 3, y * 3) for x, y in pts], fill=255)
        m = np.asarray(big.resize((S, S), Image.LANCZOS).filter(ImageFilter.GaussianBlur(.8)), np.float32) / 255
        u = ((xx - c) * cs + (yy - c) * sn) / R / ln
        v = (-(xx - c) * sn + (yy - c) * cs) / R / (wd * .5)
        depth = blur(m, 9)                                              # 1 inside, falling at the edge: the cup of the petal
        side = v * (-sn * lx + cs * ly)                                 # which half faces the light
        fold = np.exp(-(v / .16) ** 2) * smooth(.1, .5, u)
        th = np.arctan2(v * .5, np.maximum(u, .02))
        vein = (np.sin(th * 46 + 2 * np.sin(u * 5)) * .5 + .5) ** 3 * smooth(.12, .45, u) * (1 - smooth(.72, .98, u))
        col = lerp(pal["base"], pal["mid"], smooth(.10, .46, u))
        col = col + (np.asarray(pal["tip"], np.float32) - col) * smooth(.34, .86, u)[..., None]
        k = 1 + .085 * side - .055 * fold - .035 * vein + .05 * (cs * lx + sn * ly)
        col = col * k[..., None]
        col = lerp(col, pal["shade"], .34 * smooth(.35, 0, u))
        edge = np.clip(1 - np.abs(depth - .56) / .10, 0, 1) * m
        lit = np.clip(.45 + .55 * side, 0, 1)
        col = lerp(col, pal["rim"], edge * lit * .75)
        col = lerp(col, pal["shade"], edge * (1 - lit) * .30)
        # the shadow this petal throws on what is already there
        sh = np.roll(np.roll(blur(m, 6), 5, 0), 4, 1) * (1 - m) * .46
        rgb = lerp(rgb, pal["shade"], sh)
        rgb = rgb * (1 - m[..., None]) + col * m[..., None]
        alpha = np.maximum(alpha, m)
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8), "RGBA").resize((S * 2, S * 2), Image.BICUBIC)
    # the eye and the stamens, twice the size and scaled back
    d, q = ImageDraw.Draw(im), S * 2
    cc, RR = q / 2, R * 2
    g = Image.new("RGBA", (q, q), tuple(pal["eye"]) + (0,))
    ImageDraw.Draw(g).ellipse([cc - RR * .17, cc - RR * .17, cc + RR * .17, cc + RR * .17], fill=tuple(pal["eye"]) + (235,))
    im.alpha_composite(g.filter(ImageFilter.GaussianBlur(RR * .045)))
    n = 17
    tips = []
    for i in range(n):
        a, r = math.tau * i / n + rng.uniform(-.15, .15), RR * rng.uniform(.24, .47)
        x, y = cc + math.cos(a) * r, cc + math.sin(a) * r
        mx, my = cc + math.cos(a + .16) * r * .55, cc + math.sin(a + .16) * r * .55
        d.line([(cc + 2, cc + 3), (mx + 2, my + 3), (x + 2, y + 3)], fill=tuple(pal["shade"]) + (120,), width=4)
        d.line([(cc, cc), (mx, my), (x, y)], fill=tuple(pal["fil"]) + (255,), width=4, joint="curve")
        tips.append((x, y))
    for x, y in tips:
        r = RR * .034
        d.ellipse([x - r + 2, y - r + 3, x + r + 2, y + r + 3], fill=(120, 50, 40, 150))
        d.ellipse([x - r, y - r, x + r, y + r], fill=tuple(pal["anther"]) + (255,))
        d.ellipse([x - r * .6, y - r * .7, x + r * .1, y], fill=(255, 238, 190, 255))
    r = RR * .05
    d.ellipse([cc - r, cc - r, cc + r, cc + r], fill=(214, 220, 150, 255))
    im = im.resize((S, S), Image.LANCZOS)
    if squash < 1:
        im = im.resize((S, max(8, int(S * squash))), Image.LANCZOS)
        out = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        out.alpha_composite(im, (0, (S - im.height) // 2))
        im = out.rotate(tilt, resample=Image.BICUBIC)
    return im


def bud(seed, pal=LIGHT):
    """A closed bud pointing up, on its calyx; the stalk starts at the sprite's centre bottom."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    cx, cy = S / 2, S * .40
    rgb, alpha = np.zeros((S, S, 3), np.float32), np.zeros((S, S), np.float32)
    for dx, w, k in ((-.10, .23, .82), (.10, .23, .72), (0, .21, 1.0)):
        x, y = (xx - cx - dx * S * .8) / (w * S), (yy - cy) / (.30 * S)
        r = np.hypot(x, y * (1 - .16 * y))
        m = smooth(1.02, .96, r)
        t = smooth(1.0, -.9, y)
        col = lerp(pal["base"], pal["mid"], t) * (k + .22 * np.clip(-.6 * x - .5 * y, -1, 1))[..., None]
        col = lerp(col, pal["tip"], np.exp(-((x + .34) ** 2 / .07 + (y + .30) ** 2 / .16)) * .8)
        rgb = lerp(rgb, col, m)
        alpha = np.maximum(alpha, m)
    im = Image.fromarray(np.dstack([np.clip(rgb, 0, 255), alpha * 255]).astype(np.uint8), "RGBA")
    d = ImageDraw.Draw(im)
    for a in (-1, 0, 1):                                                    # sepals
        x = cx + a * S * .115
        d.polygon([(cx + a * S * .03 - S * .07, S * .72), (x - S * .02, S * (.50 + .02 * abs(a))), (cx + a * S * .05 + S * .08, S * .72)], fill=tuple(pal["calyx_hi"] if a < 0 else pal["calyx"]) + (255,))
    d.ellipse([cx - S * .115, S * .62, cx + S * .115, S * .84], fill=tuple(pal["calyx"]) + (255,))
    d.ellipse([cx - S * .085, S * .64, cx - S * .005, S * .78], fill=tuple(pal["calyx_hi"]) + (255,))
    return im.filter(ImageFilter.GaussianBlur(.8))


YOUNG = dict(a=(146, 92, 84), b=(104, 128, 92), hi=(206, 196, 150), lo=(70, 58, 58), vein=(214, 190, 160))
ROT = dict(a=(30, 74, 50), b=(20, 50, 38), hi=(94, 158, 104), lo=(6, 18, 14), vein=(80, 140, 96))


def leaf(seed, pal=YOUNG, wide=.40):
    """A leaf from the sprite's left middle to its right middle."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    bend = rng.uniform(-.10, .10)
    u = xx / S
    v = (yy - S / 2) / S - bend * np.sin(math.pi * u)
    w = wide * .5 * np.sin(math.pi * np.clip(u, 0, 1) ** .80) ** .95 * (1 - .22 * u)
    ser = .006 * (np.abs(((u * 30) % 1) - .5) * 2)
    m = smooth(.006, -.006, np.abs(v) - np.maximum(w - ser * (w > .03), 0)) * (u > .015) * (u < .985)
    t = v / np.maximum(w, .01)
    col = lerp(pal["a"], pal["b"], smooth(.0, .75, u))
    half = np.where(v < 0, 1.14, .80)
    vein = np.exp(-(np.abs(((u - np.abs(v) * 1.1) * 9) % 1 - .5) / .09) ** 2)
    col = col * (half + .16 * np.cos(np.clip(t, -1, 1) * math.pi) * (v < 0))[..., None]
    col = lerp(col, pal["lo"], .38 * np.clip(np.abs(t), 0, 1) ** 5)
    col = lerp(col, pal["vein"], .30 * vein * smooth(.0, .25, np.abs(t)))
    col = lerp(col, pal["hi"], np.exp(-((t + .5) / .22) ** 2) * .34 * smooth(.1, .4, u) * smooth(1, .6, u))
    col = lerp(col, pal["vein"], np.exp(-(v / .0075) ** 2) * .85)
    return Image.fromarray(np.dstack([np.clip(col, 0, 255), np.clip(m, 0, 1) * 255]).astype(np.uint8), "RGBA").filter(ImageFilter.GaussianBlur(.5))


def petal(seed, pal=LIGHT):
    """One loose petal, a little curled."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)
    big = Image.new("L", (S * 2, S * 2), 0)
    ImageDraw.Draw(big).polygon([(S * .12 + x * S * 1.7, S + y * S * 1.7) for x, y in _outline(S, 1.0, rng.uniform(.62, .84), .10, rng.uniform(-.1, .1))], fill=255)
    m = np.asarray(big.resize((S, S), Image.LANCZOS), np.float32) / 255
    u, v = (xx - S * .06) / (S * .85), (yy - S / 2) / (S * .36)
    col = lerp(pal["base"], pal["mid"], smooth(.0, .3, u))
    col = col + (np.asarray(pal["tip"], np.float32) - col) * smooth(.2, .7, u)[..., None]
    col = col * (1 - .10 * np.clip(v, -1, 1) - .12 * np.exp(-((v - .12) / .16) ** 2))[..., None]
    e = np.clip(1 - np.abs(blur(m, 9) - .56) / .11, 0, 1) * m
    col = lerp(col, pal["rim"], e * np.clip(.5 - v, 0, 1) * .8)
    col = lerp(col, pal["shade"], e * np.clip(.4 + v, 0, 1) * .35)
    return Image.fromarray(np.dstack([np.clip(col, 0, 255), m * 255]).astype(np.uint8), "RGBA")


_cache = {}


def sprite(kind, seed, pal, **kw):
    key = (kind, seed, id(pal), tuple(sorted(kw.items())))
    if key not in _cache:
        _cache[key] = dict(flower=flower, bud=bud, leaf=leaf, petal=petal)[kind](seed, pal, **kw)
    return _cache[key]


def catmull(pts, steps=26):
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        for s in range(steps):
            t = s / steps
            out.append(tuple(.5 * (2 * b[k] + (c[k] - a[k]) * t + (2 * a[k] - 5 * b[k] + 4 * c[k] - d[k]) * t * t + (3 * b[k] - a[k] - 3 * c[k] + d[k]) * t ** 3) for k in (0, 1)))
    return out + [tuple(pts[-1])]


BARK = dict(hi=(196, 146, 140), mid=(116, 66, 72), lo=(52, 22, 36), band=(214, 172, 160), rough=1.0)
VINE = dict(hi=(108, 164, 104), mid=(38, 78, 52), lo=(6, 20, 16), band=(18, 48, 34), rough=.4)


class Canvas:
    """A transparent page (k px per flat px) to paint growth on, with real shadows under every part."""

    def __init__(self, size, k, shadow=(70, 16, 46), strength=.42):
        self.k, self.im, self.shadow, self.strength = k, Image.new("RGBA", size, (0, 0, 0, 0)), shadow, strength

    def _drop(self, art, x, y, lift, amount=1.0):
        """art's own shadow, lift px (flat) below and right of it."""
        r = max(1.0, lift * .62 * self.k)
        pad = int(r * 3)
        a = Image.new("L", (art.width + 2 * pad, art.height + 2 * pad), 0)
        a.paste(art.getchannel("A"), (pad, pad))
        a = a.filter(ImageFilter.GaussianBlur(r)).point(lambda v: int(v * self.strength * amount))
        s = Image.new("RGBA", a.size, tuple(self.shadow) + (0,))
        s.putalpha(a)
        self._over(s, x - pad + lift * .7 * self.k, y - pad + lift * self.k)

    def _over(self, art, x, y):
        x, y = int(round(x)), int(round(y))
        sx, sy = max(0, -x), max(0, -y)
        if sx < art.width and sy < art.height and x < self.im.width and y < self.im.height:
            self.im.alpha_composite(art, (max(0, x), max(0, y)), (sx, sy))

    def put(self, sp, x, y, size, ang=0.0, lift=1.6, soft=0.0, fade=1.0, tint=None, anchor=(.5, .5)):
        """A sprite `size` flat px across at flat (x, y). ang in degrees, clockwise. tint = (colour, amount): distance."""
        w = max(4, int(size * self.k))
        art = sp.resize((w, w), Image.LANCZOS)
        ax, ay = (anchor[0] - .5) * w, (anchor[1] - .5) * w
        if ang:
            art = art.rotate(-ang, expand=True, resample=Image.BICUBIC)
            c, s = math.cos(math.radians(ang)), math.sin(math.radians(ang))
            ax, ay = ax * c - ay * s, ax * s + ay * c
        if tint:
            a = art.getchannel("A")
            art = Image.blend(art.convert("RGB"), Image.new("RGB", art.size, tint[0]), tint[1]).convert("RGBA")
            art.putalpha(a)
        if soft:
            art = art.filter(ImageFilter.GaussianBlur(soft * self.k))
        if fade < 1:
            art.putalpha(art.getchannel("A").point(lambda v: int(v * fade)))
        px, py = x * self.k - art.width / 2 - ax, y * self.k - art.height / 2 - ay
        if lift:
            self._drop(art, px, py, lift, fade)
        self._over(art, px, py)

    def stem(self, pts, w0, w1, pal=BARK, seed=1, lift=1.6, knots=True):
        """A branch from pts[0] (w0 flat px wide) to its tip (w1), lit across its roundness, with lenticels or ribs."""
        rng = random.Random(seed)
        path = catmull(pts) if len(pts) > 2 else list(pts)
        n, k = len(path), self.k
        x0, y0 = min(p[0] for p in path) - w0 - 4, min(p[1] for p in path) - w0 - 4
        x1, y1 = max(p[0] for p in path) + w0 + 4, max(p[1] for p in path) + w0 + 4
        W, H = int((x1 - x0) * k), int((y1 - y0) * k)
        im = Image.new("RGBA", (W, H), tuple(pal["mid"]) + (0,))
        d = ImageDraw.Draw(im)
        wob = [rng.uniform(-.10, .10) * pal["rough"] for _ in range(n + 3)]
        nx, wd = [], []
        for i in range(n):
            a, b = path[max(0, i - 1)], path[min(n - 1, i + 1)]
            q = math.hypot(b[0] - a[0], b[1] - a[1]) or 1
            nx.append((-(b[1] - a[1]) / q, (b[0] - a[0]) / q))
            t = i / (n - 1)
            wd.append((w0 + (w1 - w0) * t ** .8) * (1 + (wob[i] + wob[i + 1] + wob[i + 2]) / 2))
        P = lambda i, s: ((path[i][0] - x0 + nx[i][0] * wd[i] / 2 * s) * k, (path[i][1] - y0 + nx[i][1] * wd[i] / 2 * s) * k)  # noqa: E731
        N = 13
        for i in range(n - 1):                                          # quads across the roundness
            g = rng.uniform(-.05, .05) * pal["rough"]
            for j in range(N):
                s0, s1 = -1 + 2 * j / N, -1 + 2 * (j + 1) / N
                s = (s0 + s1) / 2
                z = math.sqrt(max(0, 1 - s * s))
                L = max(0, (nx[i][0] * s) * -.55 + (nx[i][1] * s) * -.62 + z * .56) + g + rng.uniform(-.03, .03) * pal["rough"]
                c = lerp(pal["lo"], pal["mid"], min(1, L / .5)) if L < .5 else lerp(pal["mid"], pal["hi"], min(1, (L - .5) / .5))
                d.polygon([P(i, s0), P(i, s1 + .06), P(i + 1, s1 + .06), P(i + 1, s0)], fill=tuple(int(v) for v in np.clip(c, 0, 255)) + (255,))
        for i in range(2, n - 2):
            if wd[i] > 3.2 and rng.random() < .30 * pal["rough"] + .06:             # lenticels: short bars round the bark
                a = rng.uniform(-.8, .5)
                b = a + rng.uniform(.25, .7)
                d.line([P(i, a), P(i, min(.9, b))], fill=tuple(pal["band"] if rng.random() < .55 else pal["lo"]) + (150,), width=max(1, int(.45 * k)))
        if knots:
            for t in (.33, .71):
                i = int(t * n)
                r = wd[i] * .62 * k
                x, y = P(i, rng.choice((-.4, .4)))
                d.ellipse([x - r, y - r * .9, x + r, y + r * .9], fill=tuple(pal["mid"]) + (255,))
                d.ellipse([x - r * .8, y - r * .85, x + r * .3, y + r * .1], fill=tuple(int(v) for v in lerp(pal["mid"], pal["hi"], .55)) + (255,))
        im = im.filter(ImageFilter.GaussianBlur(.28 * k))
        a = im.getchannel("A")
        self._drop(im, x0 * k, y0 * k, lift)
        self._over(im, x0 * k, y0 * k)
        del a
        return path

    def twig(self, x0, y0, x1, y1, w, pal, bow=.18):
        mx, my = (x0 + x1) / 2 - (y1 - y0) * bow, (y0 + y1) / 2 + (x1 - x0) * bow
        self.stem([(x0, y0), (mx, my), (x1, y1)], w, w * .7, pal, 3, lift=.8, knots=False)
        return math.degrees(math.atan2(y1 - my, x1 - mx))


# --- lettering ------------------------------------------------------------------------------------------------------
def _arc(cx, cy, rx, ry, a0, a1, n=40):
    return [(cx + rx * math.cos(math.radians(a0 + (a1 - a0) * i / n)), cy + ry * math.sin(math.radians(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]


# letters in units of the x-height, baseline y = 0, up is negative: (advance, strokes)
GLYPHS = {
    "l": (.56, [[(.20, -1.72), (.20, -.34)] + _arc(.44, -.30, .24, .27, 180, 62)]),
    "o": (1.10, [_arc(.54, -.50, .42, .48, -120, 240, 60)]),
    "s": (.86, [_arc(.44, -.74, .30, .235, -28, -255, 34)[:-1] + _arc(.42, -.26, .33, .245, -75, 150, 34)]),
    "t": (.74, [[(.30, -1.44), (.30, -.34)] + _arc(.54, -.30, .24, .27, 180, 62), [(.02, -.98), (.66, -1.02)]]),
    "h": (1.06, [[(.18, -1.72), (.18, 0)], [(.18, -.52)] + _arc(.52, -.60, .34, .385, 190, 360, 26) + [(.86, -.20), (.92, 0)]]),
    "a": (1.08, [_arc(.50, -.49, .38, .47, -50, -400, 54), [(.88, -.98), (.88, -.26), (.98, -.02)]]),
    "b": (1.08, [[(.18, -1.72), (.18, -.10)], _arc(.56, -.49, .38, .47, -150, 150, 50)]),
    "d": (1.10, [_arc(.50, -.49, .38, .47, -40, -330, 50), [(.88, -1.72), (.88, -.26), (.98, -.02)]]),
    "i": (.44, [[(.20, -.98), (.20, -.26), (.28, -.02)]]),
    "w": (1.36, [[(.10, -.98), (.10, -.38)] + _arc(.38, -.36, .28, .35, 180, 0, 26) + [(.66, -.84)], [(.66, -.40)] + _arc(.94, -.36, .28, .35, 180, 0, 26) + [(1.22, -.98)]]),
    "e": (1.00, [[(.13, -.46), (.80, -.56)] + _arc(.47, -.50, .36, .47, -8, -318, 50)]),
    " ": (.50, []),
}


def lettering(word, xh, k, weight=.27, nib=34, flat=.62, track=.05, bounce=0.0):
    """A word as an "L" mask at k px per flat px, xh = x-height in flat px: strokes laid with a slanted broad nib. Returns
    (mask, baseline y in mask px, dot centres [(x, y)] in mask px). The dots of the i are left to the caller."""
    q = 2
    u = xh * k * q
    pad = u * .5
    w = sum(GLYPHS[c][0] + track for c in word) * u
    im = Image.new("L", (int(w + 2 * pad), int(u * 2.0 + 2 * pad + u * .2)), 0)
    d = ImageDraw.Draw(im)
    base = pad + u * 1.9
    a, b = weight * u / 2, weight * u / 2 * flat
    c, s = math.cos(math.radians(-nib)), math.sin(math.radians(-nib))
    tip = [(a * math.cos(t) * c - b * math.sin(t) * s, a * math.cos(t) * s + b * math.sin(t) * c) for t in (math.tau * i / 28 for i in range(28))]
    x, dots = pad, []
    for i, ch in enumerate(word):
        adv, strokes = GLYPHS[ch]
        dy = bounce * u * math.sin(i * 2.1 + .6)
        for st in strokes:
            pts = [(x + px * u, base + py * u + dy) for px, py in st]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                n = max(1, int(math.hypot(bx - ax, by - ay) / 2))
                for j in range(n + 1):
                    px, py = ax + (bx - ax) * j / n, ay + (by - ay) * j / n
                    d.polygon([(px + tx, py + ty) for tx, ty in tip], fill=255)
        if ch == "i":
            dots.append(((x + .20 * u) / q, (base - 1.42 * u + dy) / q))
        x += (adv + track) * u
    im = im.filter(ImageFilter.GaussianBlur(u * .018)).point(lambda v: max(0, min(255, int((v - 128) * 3.2 + 128))))
    return im.resize((im.width // q, im.height // q), Image.LANCZOS), base / q, dots

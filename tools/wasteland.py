"""wasteland.py - the Twisted side of Lost Habits (0.2.1 reskin): the same pedal, long after.

Everything here is original art drawn from code (no photos, nothing traced): a smog sky over a dead city, its towers
half fallen and grown over, a few signs still lit; the pedal's own enclosure with the pink enamel flaked down to
rusting steel; a terminal that still runs; neon that reads as light. Fixed seeds, so every build draws the same page.
"""
import math
import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import hardware as hw

CYAN = (70, 236, 220)
MAGENTA = (255, 72, 176)
ACID = (170, 255, 90)
AMBER = (255, 176, 84)
PINK = (255, 150, 190)
PHOSPHOR = (120, 255, 170)
BONE = (226, 228, 214)


def _rgba(c, a=255):
    return (c[0], c[1], c[2], a)


def _mix(a, b, t):
    return tuple(int(round(a[i] + (b[i] - a[i]) * t)) for i in range(3))


def glow(layer, blur, gain=1.0):
    """A layer of lit things plus its own halo."""
    halo = layer.filter(ImageFilter.GaussianBlur(blur))
    if gain != 1.0:
        halo.putalpha(halo.getchannel("A").point(lambda v: min(255, int(v * gain))))
    return Image.alpha_composite(halo, layer)


# ----------------------------------------------------------------------------------------------------------------
# Sky and city
# ----------------------------------------------------------------------------------------------------------------
def sky(w, h, horizon, sun=(0.62, 0.0), sun_r=96, seed=4):
    """Night teal above, a band of sick pink-orange smog on the horizon, the low sun a pale disc cut by smog bars.
    Returns RGB. sun = (x as a fraction of w, y offset from the horizon in px)."""
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip(yy / max(1.0, horizon), 0.0, 1.0)
    stops = [(0.0, (4, 9, 12)), (0.40, (9, 28, 32)), (0.70, (30, 50, 48)), (0.88, (122, 90, 54)), (1.0, (232, 150, 70))]
    out = np.zeros((h, w, 3), np.float32)
    for k in range(3):
        out[..., k] = np.interp(t, [s[0] for s in stops], [s[1][k] for s in stops])
    smog = hw.fbm(w, h, seed, scale=150, octaves=4)
    streak = np.asarray(Image.fromarray(np.uint8(hw.fbm(w // 6 + 2, h, seed + 1, scale=40, octaves=3) * 255)).resize((w, h), Image.BICUBIC),
                        np.float32) / 255.0
    out *= (0.72 + 0.5 * smog * streak)[..., None]
    sx, sy = w * sun[0], horizon + sun[1]
    r = np.hypot(xx - sx, yy - sy)
    halo = np.exp(-(r / (sun_r * 2.6)) ** 2)
    out += halo[..., None] * np.array((120, 84, 40), np.float32)
    disc = np.clip((sun_r - r) / 1.5, 0.0, 1.0)
    bars = (np.sin((yy - sy) * 0.19 + 1.0) > (0.2 - 0.9 * np.clip((yy - sy + sun_r) / (2 * sun_r), 0, 1))).astype(np.float32)
    disc *= 0.25 + 0.75 * bars
    sunc = np.stack([np.full_like(r, 255.0), 232 - 70 * np.clip((yy - sy + sun_r) / (2 * sun_r), 0, 1),
                     170 - 96 * np.clip((yy - sy + sun_r) / (2 * sun_r), 0, 1)], -1)
    out = out * (1 - disc[..., None] * 0.92) + sunc * disc[..., None] * 0.92
    out[yy > horizon] = (7, 9, 10)
    return Image.fromarray(np.uint8(np.clip(out, 0, 255)))


def skyline(size, base_y, seed, hmin, hmax, wmin, wmax, colour, x0=0, x1=None, lights=0.0, ruin=0.5, growth=None, k=2):
    """One row of dead towers as a silhouette. lights: share of windows still lit. growth: a colour for what hangs
    off the roofs. Returns (RGBA page-size layer, list of (x, top y, width) for signs and cables)."""
    rng = random.Random(seed)
    w, h = size
    x1 = w if x1 is None else x1
    lyr = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    lit_px = []
    tops = []
    x = x0 - rng.randint(0, wmax)
    while x < x1:
        bw = rng.randint(wmin, wmax)
        bh = rng.randint(hmin, hmax) * (1.0 if rng.random() > 0.18 else 1.45)
        top = base_y - bh
        kind = rng.random()
        pts = [(x, base_y), (x, top)]
        if kind < ruin * 0.55:                               # broken off: a jagged top
            n = rng.randint(3, 6)
            for i in range(1, n):
                pts.append((x + bw * i / n, top + rng.uniform(-0.02, 0.22) * bh))
            pts += [(x + bw, top + rng.uniform(0.05, 0.3) * bh), (x + bw, base_y)]
        elif kind < ruin * 0.55 + 0.25:                      # a setback tower
            sw = bw * rng.uniform(0.4, 0.7)
            so = rng.uniform(0, bw - sw)
            sh = bh * rng.uniform(0.18, 0.4)
            pts = [(x, base_y), (x, top + sh), (x + so, top + sh), (x + so, top), (x + so + sw, top),
                   (x + so + sw, top + sh), (x + bw, top + sh), (x + bw, base_y)]
        elif kind < ruin * 0.55 + 0.36:                      # leaning
            lean = rng.uniform(-0.16, 0.16) * bh
            pts = [(x, base_y), (x + lean, top), (x + lean + bw, top + rng.uniform(0, 0.08) * bh), (x + bw, base_y)]
        else:
            pts += [(x + bw, top), (x + bw, base_y)]
        d.polygon([(px * k, py * k) for px, py in pts], fill=_rgba(colour))
        tops.append((x, top, bw))
        if rng.random() < 0.4:                               # a mast, sometimes with a crossbar
            mx = x + bw * rng.uniform(0.2, 0.8)
            mh = rng.uniform(0.12, 0.4) * bh
            d.line([(mx * k, top * k), (mx * k, (top - mh) * k)], fill=_rgba(colour), width=max(1, k))
            if rng.random() < 0.5:
                cy = top - mh * rng.uniform(0.5, 0.85)
                d.line([((mx - 5) * k, cy * k), ((mx + 5) * k, cy * k)], fill=_rgba(colour), width=max(1, k))
        if rng.random() < ruin * 0.5:                        # bare girders above the last floor
            gh = rng.uniform(0.08, 0.2) * bh
            for i in range(rng.randint(2, 4)):
                gx = x + bw * (i + 0.5) / 4
                d.line([(gx * k, top * k), (gx * k, (top - gh) * k)], fill=_rgba(colour), width=max(1, k))
            d.line([(x * k, (top - gh * 0.6) * k), ((x + bw * 0.8) * k, (top - gh * 0.6) * k)], fill=_rgba(colour), width=max(1, k))
        if growth and rng.random() < 0.7:                    # the roof garden nobody planted
            for _ in range(rng.randint(2, 6)):
                gx = x + rng.uniform(0, bw)
                gr = rng.uniform(3, 8)
                d.ellipse([(gx - gr) * k, (top - gr * 0.6) * k, (gx + gr) * k, (top + gr * 0.7) * k], fill=_rgba(growth))
                if rng.random() < 0.6:
                    d.line([(gx * k, top * k), ((gx + rng.uniform(-3, 3)) * k, (top + rng.uniform(10, 0.4 * bh)) * k)],
                           fill=_rgba(growth), width=max(1, k))
        if lights > 0:
            for wy in range(int(top + 8), int(base_y - 4), 7):
                for wx in range(int(x + 4), int(x + bw - 4), 6):
                    if rng.random() < lights:
                        lit_px.append((wx, wy, rng.choice((AMBER, AMBER, CYAN, PINK))))
        x += bw + rng.randint(-6, 14)
    for wx, wy, c in lit_px:
        d.rectangle([wx * k, wy * k, (wx + 2) * k, (wy + 3) * k], fill=_rgba(c, 230))
    return lyr.resize(size, Image.LANCZOS), tops


def haze(size, y0, y1, colour, alpha):
    """Smog lying between two rows of towers: strongest at y1, gone by y0."""
    w, h = size
    a = np.zeros((h, w), np.float32)
    yy = np.arange(h, dtype=np.float32)[:, None]
    a[:] = np.clip((yy - y0) / max(1.0, y1 - y0), 0.0, 1.0) ** 1.6 * alpha
    a[int(y1):] = 0
    im = Image.new("RGBA", size, _rgba(colour, 0))
    im.putalpha(Image.fromarray(np.uint8(a)))
    return im


def sign(size, x, y, w, h, colour, seed, text=None, fnt=None, vertical=True):
    """A sign that still has power. With no text: a column of made-up glyph blocks (it is not a language)."""
    rng = random.Random(seed)
    lyr = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    d.rectangle([x, y, x + w, y + h], outline=_rgba(colour, 210), width=1)
    if text and fnt:
        if vertical:
            step = (h - 6) / len(text)
            for i, ch in enumerate(text):
                d.text((x + w / 2, y + 3 + step * (i + 0.5)), ch, font=fnt, fill=_rgba(colour), anchor="mm")
        else:
            d.text((x + w / 2, y + h / 2), text, font=fnt, fill=_rgba(colour), anchor="mm")
    else:
        n = max(2, int(h / (w * 0.95)))
        for i in range(n):
            gy = y + 3 + (h - 6) * i / n
            gs = (h - 6) / n - 3
            for _ in range(rng.randint(2, 4)):
                if rng.random() < 0.5:
                    yy = gy + rng.uniform(0, gs)
                    d.line([(x + 3, yy), (x + w - 3, yy)], fill=_rgba(colour), width=1)
                else:
                    xx = x + 3 + rng.uniform(0, w - 6)
                    d.line([(xx, gy), (xx, gy + gs)], fill=_rgba(colour), width=1)
    return glow(lyr, 5.0, 1.6)


def overpass(size, x0, x1, y, colour, pillars=(), ground=420, growth=None, seed=3, k=2):
    """A length of elevated road that ends in mid-air: deck, parapet, hammerhead pillars, the snapped end with its
    reinforcing bars bent down, a lamp post that still stands, and what has grown over the edge. RGBA page layer."""
    rng = random.Random(seed)
    lyr = Image.new("RGBA", (size[0] * k, size[1] * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    c = _rgba(colour)
    drop = 10.0                                              # the free end sags
    def top(x):
        t = (x - x0) / max(1.0, x1 - x0)
        return y + drop * t * t
    deck = [(x0, top(x0))] + [(x0 + (x1 - x0) * i / 12, top(x0 + (x1 - x0) * i / 12)) for i in range(1, 13)]
    end = [(x1 + 7, top(x1) + 5), (x1 - 4, top(x1) + 9), (x1 + 3, top(x1) + 14), (x1 - 9, top(x1) + 17)]
    under = [(x0 + (x1 - x0) * i / 12, top(x0 + (x1 - x0) * i / 12) + 17) for i in range(11, -1, -1)]
    d.polygon([(px * k, py * k) for px, py in deck + end + under], fill=c)
    d.line([(px * k, (py - 6) * k) for px, py in deck[:-2]], fill=c, width=2 * k)            # the parapet rail
    for i in range(0, 11):
        px = x0 + (x1 - x0) * i / 12
        d.line([(px * k, (top(px) - 6) * k), (px * k, top(px) * k)], fill=c, width=k)
    for px in pillars:
        ty = top(px) + 16
        d.polygon([((px - 20) * k, ty * k), ((px + 20) * k, ty * k), ((px + 8) * k, (ty + 18) * k), ((px + 8) * k, ground * k),
                   ((px - 8) * k, ground * k), ((px - 8) * k, (ty + 18) * k)], fill=c)
    for i in range(4):                                       # bars out of the broken end
        bx, by = x1 - 2 + i * 2, top(x1) + 4 + i * 4
        pts = [(bx, by)]
        a = rng.uniform(-0.2, 0.5)
        for _ in range(5):
            a += rng.uniform(0.15, 0.5)
            bx += math.cos(a) * 7
            by += math.sin(a) * 7
            pts.append((bx, by))
        d.line([(qx * k, qy * k) for qx, qy in pts], fill=c, width=k, joint="curve")
    lx = x0 + (x1 - x0) * 0.56                               # the lamp post, leaning
    ly = top(lx)
    d.line([(lx * k, ly * k), ((lx + 7) * k, (ly - 54) * k), ((lx + 24) * k, (ly - 58) * k)], fill=c, width=2 * k, joint="curve")
    d.ellipse([(lx + 21) * k, (ly - 60) * k, (lx + 30) * k, (ly - 55) * k], fill=c)
    if growth:
        g = _rgba(growth)
        for _ in range(22):
            gx = rng.uniform(x0, x1 - 6)
            gy = top(gx) + rng.choice((-2.0, 16.0))
            gr = rng.uniform(3, 8)
            d.ellipse([(gx - gr) * k, (gy - gr * 0.6) * k, (gx + gr) * k, (gy + gr * 0.7) * k], fill=g)
            if gy > top(gx):
                d.line([(gx * k, gy * k), ((gx + rng.uniform(-3, 3)) * k, (gy + rng.uniform(12, 64)) * k)], fill=g, width=k)
    return lyr.resize(size, Image.LANCZOS)


def pylon(size, base, height, lean_deg, colour, bw=50, tw=9, arms=((0.66, 56, 0), (0.82, 44, 0), (0.95, 26, 1)), k=2):
    """A power pylon gone over at an angle: a lattice of legs and braces, cross arms (one snapped). Returns
    (RGBA page layer, the arms' ends, to hang cables from)."""
    lyr = Image.new("RGBA", (size[0] * k, size[1] * k), (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    c = _rgba(colour)
    th = math.radians(lean_deg)
    up, side = (math.sin(th), -math.cos(th)), (math.cos(th), math.sin(th))

    def P(u, x):
        return ((base[0] + side[0] * x + up[0] * u * height) * k, (base[1] + side[1] * x + up[1] * u * height) * k)

    def half(u):
        return (bw + (tw - bw) * u ** 0.8) / 2
    n = 8
    for i in range(n):
        u0, u1 = i / n, (i + 1) / n
        h0, h1 = half(u0), half(u1)
        for sgn in (-1, 1):
            d.line([P(u0, sgn * h0), P(u1, sgn * h1)], fill=c, width=2 * k)
        d.line([P(u1, -h1), P(u1, h1)], fill=c, width=k)
        d.line([P(u0, -h0), P(u1, h1)], fill=c, width=k)
        d.line([P(u0, h0), P(u1, -h1)], fill=c, width=k)
    ends = []
    for (u, length, broken) in arms:
        for sgn in (-1, 1):
            ln = length * (0.45 if broken and sgn > 0 else 1.0)
            d.line([P(u, 0), P(u, sgn * ln)], fill=c, width=2 * k)
            d.line([P(u - 0.05, sgn * half(u - 0.05)), P(u, sgn * ln)], fill=c, width=k)
            e = P(u, sgn * ln)
            if not (broken and sgn > 0):
                d.line([e, (e[0], e[1] + 9 * k)], fill=c, width=2 * k)
                ends.append((e[0] / k, e[1] / k + 9))
    return lyr.resize(size, Image.LANCZOS), ends


def smoke(size, x, y, height, seed, colour=(16, 18, 18), drift=0.4, width=(8, 64), alpha=215):
    """A column of smoke from something still burning: thin at the foot, torn and leaning down-wind higher up."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    t = np.clip((y - yy) / height, 0.0, 1.0)
    cx = x + drift * height * t ** 1.3 + 12.0 * np.sin(t * 7.0 + seed)
    half = width[0] + (width[1] - width[0]) * t
    prof = np.exp(-((xx - cx) / half) ** 2)
    n = hw.fbm(w, h, seed, scale=44, octaves=4)
    a = prof * np.clip((n - 0.10) * 2.4, 0.0, 1.0) * (1.0 - t) ** 0.45 * (yy <= y) * (t > 0)
    im = Image.new("RGBA", size, _rgba(colour, 0))
    im.putalpha(Image.fromarray(np.uint8(np.clip(a * alpha, 0, 255))))
    return im


def lamps(size, dots, blur=7.0):
    """Small lights with a halo: dots = (x, y, r, colour)."""
    lyr = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    for x, y, r, col in dots:
        d.ellipse([x - r, y - r, x + r, y + r], fill=_rgba(col))
    return glow(lyr, blur, 2.2)


def cable(d, p0, p1, sag, colour, width=1, k=1, n=26):
    pts = []
    for i in range(n + 1):
        t = i / n
        pts.append(((p0[0] + (p1[0] - p0[0]) * t) * k, (p0[1] + (p1[1] - p0[1]) * t + sag * 4 * t * (1 - t)) * k))
    d.line(pts, fill=colour, width=width, joint="curve")
    return [(x / k, y / k) for x, y in pts]


# ----------------------------------------------------------------------------------------------------------------
# The ruined enclosure
# ----------------------------------------------------------------------------------------------------------------
def ruin(w, h, paint, seed=8, keep_clear=(), rivets=(), seams=(), hazard=()):
    """Albedo and relief of the pedal's face after the years: steel showing, rust spreading in from the edges and
    from every rivet, the old enamel (`paint`) hanging on in flakes. keep_clear: boxes (in face pixels) where print
    will sit, so no enamel is left there and the rust stays dark. hazard: (x0, y0, x1, y1) bands of worn
    yellow-and-black tape. Returns (albedo (h, w, 3), relief (h, w))."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    grain = np.asarray(Image.fromarray(np.uint8(hw.fbm(w // 8 + 2, h, seed, scale=6, octaves=2) * 255)).resize((w, h), Image.BICUBIC),
                       np.float32) / 255.0                                # brushed side to side
    cloud = hw.fbm(w, h, seed + 1, scale=120, octaves=4)
    steel = 40.0 + 20.0 * cloud + 12.0 * (grain - 0.5)
    A = np.stack([steel * 0.98, steel * 1.03, steel * 1.09], -1)
    relief = np.zeros((h, w), np.float32)

    clear = np.zeros((h, w), np.float32)
    for b in keep_clear:
        clear[max(0, int(b[1])):int(b[3]), max(0, int(b[0])):int(b[2])] = 1.0
    clear = np.asarray(Image.fromarray(np.uint8(clear * 255)).filter(ImageFilter.GaussianBlur(10)), np.float32) / 255.0

    edge = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy))
    edge_w = np.clip(1.0 - edge / 70.0, 0.0, 1.0)

    # hazard tape first: rust and dirt go over it
    for (hx0, hy0, hx1, hy1) in hazard:
        band = ((xx >= hx0) & (xx <= hx1) & (yy >= hy0) & (yy <= hy1))
        stripe = (((xx + yy) // 13) % 2 == 0)
        worn = hw.fbm(w, h, seed + 30, scale=26, octaves=3) > 0.40
        tape = band & worn
        col = np.where(stripe[..., None], np.array((214, 168, 36), np.float32), np.array((18, 18, 18), np.float32))
        A = np.where(tape[..., None], col * (0.72 + 0.4 * cloud[..., None]), A)
        relief += tape * 0.6

    # what is left of the enamel
    flakes = hw.fbm(w, h, seed + 2, scale=84, octaves=5, fall=0.62)
    left = np.clip((flakes + 0.16 * edge_w - 0.60) * 40.0, 0.0, 1.0) * (1.0 - np.clip(clear * 1.6, 0, 1))
    left = (left > 0.5).astype(np.float32)
    pcol = np.asarray(paint, np.float32) * (0.56 + 0.26 * cloud[..., None]) + np.array((-8, -4, -4), np.float32)
    A = A * (1 - left[..., None]) + pcol * left[..., None]
    relief += left * 1.6

    # rust: in from the edges, round the flakes, in blooms of its own
    r1 = hw.fbm(w, h, seed + 3, scale=70, octaves=5, fall=0.6)
    r2 = hw.fbm(w, h, seed + 4, scale=9, octaves=2)
    near_flake = np.asarray(Image.fromarray(np.uint8(left * 255)).filter(ImageFilter.GaussianBlur(7)), np.float32) / 255.0
    rust = np.clip((r1 * 0.8 + r2 * 0.2 + 0.30 * edge_w + 0.22 * near_flake * (1 - left) - 0.60) * 6.0, 0.0, 1.0)
    rust *= 1.0 - 0.55 * np.clip(clear, 0, 1)
    rcol = np.stack([70 + 86 * r2 * r1, 36 + 44 * r2 * r1, 22 + 16 * r2], -1)
    A = A * (1 - rust[..., None] * (1 - 0.75 * left[..., None])) + rcol * rust[..., None] * (1 - 0.75 * left[..., None])
    relief -= rust * (0.4 + 1.2 * r2) * (1 - left)

    # rivets, each with its streak
    streaks = np.zeros((h, w), np.float32)
    for (rx, ry) in rivets:
        rr = np.hypot(xx - rx, yy - ry)
        relief += np.clip(1.0 - (rr / 5.2) ** 2, 0.0, 1.0) * 3.4
        relief -= np.clip(1.0 - np.abs(rr - 6.4) / 1.4, 0.0, 1.0) * 0.8
        length = rng.uniform(34, 96)
        s = np.clip(1.0 - np.abs(xx - rx - 0.04 * (yy - ry)) / rng.uniform(2.5, 5.0), 0.0, 1.0) * np.clip((yy - ry) / 4.0, 0.0, 1.0) \
            * np.clip(1.0 - (yy - ry) / length, 0.0, 1.0)
        streaks = np.maximum(streaks, s * rng.uniform(0.5, 0.9))
        dome = rr < 5.2
        A[dome] = A[dome] * 0.4 + np.array((96, 100, 104), np.float32) * 0.6
    streaks *= 1.0 - 0.5 * np.clip(clear, 0, 1)
    A = A * (1 - streaks[..., None] * 0.7) + np.array((104, 52, 26), np.float32) * streaks[..., None] * 0.7

    # plate seams
    for (sx0, sy0, sx1, sy1) in seams:
        if sy0 == sy1:
            g = np.clip(1.0 - np.abs(yy - sy0) / 1.6, 0.0, 1.0) * ((xx >= sx0) & (xx <= sx1))
        else:
            g = np.clip(1.0 - np.abs(xx - sx0) / 1.6, 0.0, 1.0) * ((yy >= sy0) & (yy <= sy1))
        relief -= g * 2.2
        A *= (1.0 - 0.45 * g)[..., None]

    # scratches: bright hairlines through everything
    sc = Image.new("L", (w, h), 0)
    ds = ImageDraw.Draw(sc)
    for _ in range(70):
        x, y = rng.uniform(0, w), rng.uniform(0, h)
        a = rng.uniform(-0.5, 0.5) + (0 if rng.random() < 0.7 else 1.57)
        ln = rng.uniform(12, 90)
        ds.line([(x, y), (x + math.cos(a) * ln, y + math.sin(a) * ln)], fill=rng.randint(30, 110), width=1)
    scr = np.asarray(sc, np.float32) / 255.0 * (1 - 0.6 * np.clip(clear, 0, 1))
    A = A + scr[..., None] * 110.0
    # dirt gathers low
    A *= (1.0 - 0.22 * np.clip((yy - h * 0.55) / (h * 0.45), 0, 1) * cloud)[..., None]
    return np.clip(A, 0, 255), relief


# ----------------------------------------------------------------------------------------------------------------
# Things in the foreground
# ----------------------------------------------------------------------------------------------------------------
def concrete(w, h, seed=5, rebar=True, cracks_from=0.05):
    """A length of broken wall: poured concrete with form lines, stains and a snapped end. RGBA."""
    rng = random.Random(seed)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    n = hw.fbm(w, h, seed, scale=60, octaves=5)
    f = hw.fbm(w, h, seed + 1, scale=5, octaves=2)
    g = 78.0 + 30.0 * n + 12.0 * (f - 0.5)
    A = np.stack([g * 0.98, g * 1.0, g * 0.99], -1)
    stain = np.clip((hw.fbm(w, h, seed + 2, scale=40, octaves=3) - 0.5) * 4.0, 0, 1) * np.clip(yy / h, 0, 1)
    A = A * (1 - 0.5 * stain[..., None]) + np.array((30, 44, 34), np.float32) * 0.5 * stain[..., None]     # damp, mossy low
    top = 10 + 9 * np.sin(xx * 0.021 + 1.0) + 12 * (hw.fbm(w, 1, seed + 3, scale=30, octaves=3)[0][None, :] - 0.5) \
        + np.clip((xx - (w - 90)) / 90.0, 0, 1) ** 2 * 46          # the far end has broken away
    mask = (yy >= top)
    H = hw.bump(mask, 5.0, 5.0)
    H = H - 1.4 * (np.abs((yy % 44) - 2) < 1.2)                     # the lines the form boards left
    H = H + (f - 0.5) * 1.4
    rgb = hw.lit(A, H, amb=0.5, gloss=0.03)
    im = hw.to_img(rgb, mask.astype(np.float32))
    d = ImageDraw.Draw(im)
    for _ in range(5):                                              # cracks
        x, y = rng.uniform(cracks_from, 0.95) * w, rng.uniform(20, 40)
        pts = [(x, y)]
        for _k in range(rng.randint(4, 8)):
            x += rng.uniform(-12, 12)
            y += rng.uniform(8, 20)
            pts.append((x, y))
        d.line(pts, fill=(10, 12, 12, 200), width=1)
    if rebar:
        for i in range(4):
            x = w - 70 + i * 17
            y = float(top[0, min(w - 1, int(x))])
            d.line([(x, y + 6), (x + rng.uniform(-8, 8), y - rng.uniform(16, 40))], fill=(96, 50, 30, 255), width=3)
    return im


def pipe(length, radius, colour=(70, 76, 78), seed=1, flanges=(), vertical=False, rust=0.5):
    """A run of pipe: a lit cylinder with flange collars and rust. RGBA, length x 2*radius+8 (or turned)."""
    w, h = length, radius * 2 + 8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cy = h / 2
    rad = np.full((h, w), float(radius), np.float32)
    for fx in flanges:
        rad = np.where(np.abs(xx - fx) < 5, radius + 3.5, rad)
    dy = (yy - cy) / rad
    mask = np.abs(dy) <= 1.0
    H = np.sqrt(np.clip(1.0 - dy * dy, 0.0, 1.0)) * rad
    n = hw.fbm(w, h, seed, scale=40, octaves=4)
    f = hw.fbm(w, h, seed + 1, scale=6, octaves=2)
    A = np.empty((h, w, 3), np.float32)
    A[:] = colour
    A *= (0.8 + 0.4 * n)[..., None]
    m = np.clip((n * 0.75 + f * 0.25 - (0.62 - 0.2 * rust)) * 7.0, 0, 1)[..., None]
    A = A * (1 - m) + np.stack([96 + 50 * f, 50 + 26 * f, 28 + 10 * f], -1) * m
    rgb = hw.lit(A, H, amb=0.42, gloss=0.3, shin=14)
    im = hw.to_img(rgb, mask.astype(np.float32))
    return im.rotate(90, expand=True) if vertical else im


def terminal(w, h, lines, fnt, fnt_head, seed=2, casing=(74, 72, 64)):
    """A tube monitor that still runs: a moulded casing gone yellow-grey, a bulging screen, phosphor text with its
    bloom, scan lines, a reflection, one corner of the glass cracked. lines: (text, kind), kind 'h' heading, 't'
    text, 'd' dim, '' blank. RGBA w x h."""
    k = 2
    W2, H2 = w * k, h * k
    mk = Image.new("L", (W2, H2), 0)
    ImageDraw.Draw(mk).rounded_rectangle([0, 0, W2 - 1, H2 - 1], radius=16 * k, fill=255)
    m = np.asarray(mk) > 127
    bez = 20 * k
    sm = Image.new("L", (W2, H2), 0)
    ImageDraw.Draw(sm).rounded_rectangle([bez, bez - 4 * k, W2 - bez, H2 - bez - 12 * k], radius=22 * k, fill=255)
    s = np.asarray(sm) > 127
    Hm = hw.bump(m, 10 * k, 12 * k) - hw.bump(s, 7 * k, 9 * k)
    n = hw.fbm(W2, H2, seed, scale=80, octaves=4)
    A = np.empty((H2, W2, 3), np.float32)
    A[:] = casing
    A *= (0.82 + 0.3 * n)[..., None]
    grime = np.clip((hw.fbm(W2, H2, seed + 1, scale=30, octaves=3) - 0.55) * 6, 0, 1)[..., None]
    A = A * (1 - 0.6 * grime) + np.array((40, 30, 22), np.float32) * 0.6 * grime
    rgb = hw.lit(A, Hm, amb=0.5, gloss=0.18, shin=12)
    body = hw.to_img(rgb, m.astype(np.float32))
    # the screen
    yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32)
    sx0, sy0, sx1, sy1 = bez, bez - 4 * k, W2 - bez, H2 - bez - 12 * k
    u = (xx - (sx0 + sx1) / 2) / ((sx1 - sx0) / 2)
    v = (yy - (sy0 + sy1) / 2) / ((sy1 - sy0) / 2)
    vig = np.clip(1.0 - 0.55 * (u * u + v * v), 0.0, 1.0)
    scr = np.stack([4 + 8 * vig, 16 + 26 * vig, 12 + 16 * vig], -1)
    body.paste(hw.to_img(scr), (0, 0), sm)
    txt = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    d = ImageDraw.Draw(txt)
    y = sy0 + 13 * k
    for text, kind in lines:
        f = fnt_head if kind == "h" else fnt
        col = PHOSPHOR if kind in ("h", "t") else _mix(PHOSPHOR, (10, 40, 26), 0.42)
        if kind == "p":
            col = PINK
        if isinstance(text, tuple):                      # a name and what it does, in two columns
            d.text((sx0 + 14 * k, y), text[0], font=f, fill=_rgba(col))
            d.text((sx0 + 84 * k, y), text[1], font=f, fill=_rgba(_mix(col, (10, 40, 26), 0.25)))
        else:
            d.text((sx0 + 14 * k, y), text, font=f, fill=_rgba(col))
        y += (22 if kind == "h" else 19) * k if text else 9 * k
    d.rectangle([sx0 + 14 * k, y + 2 * k, sx0 + 23 * k, y + 15 * k], fill=_rgba(PHOSPHOR))        # the cursor
    txt = glow(txt, 3.0 * k, 1.5)
    txt.putalpha(Image.composite(txt.getchannel("A"), Image.new("L", (W2, H2), 0), sm))
    body.alpha_composite(txt)
    over = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    do = ImageDraw.Draw(over)
    for ly in range(int(sy0), int(sy1), 3 * k):
        do.line([(sx0, ly), (sx1, ly)], fill=(0, 0, 0, 46), width=k)
    do.polygon([(sx0 + 30 * k, sy0), (sx0 + 92 * k, sy0), (sx0 + 38 * k, sy1), (sx0 - 24 * k, sy1)], fill=(255, 255, 255, 12))
    rng = random.Random(seed)
    cx, cy = sx1 - 24 * k, sy0 + 20 * k                                                             # the crack
    for _ in range(6):
        a = rng.uniform(1.4, 3.6)
        pts = [(cx, cy)]
        rr = 0.0
        while rr < 52 * k:
            rr += rng.uniform(7, 15) * k
            a += rng.uniform(-0.35, 0.35)
            pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        do.line(pts, fill=(210, 240, 226, 120), width=1)
    over.putalpha(Image.composite(over.getchannel("A"), Image.new("L", (W2, H2), 0), sm))
    body.alpha_composite(over)
    d = ImageDraw.Draw(body)
    d.rounded_rectangle([sx0, sy0, sx1, sy1], radius=22 * k, outline=(6, 8, 8, 255), width=2 * k)
    # under the screen: a power lamp and two worn knobs
    ly = H2 - 14 * k
    lamp = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
    ImageDraw.Draw(lamp).ellipse([bez + 4 * k, ly - 4 * k, bez + 12 * k, ly + 4 * k], fill=_rgba(ACID))
    body.alpha_composite(glow(lamp, 4.0 * k, 1.4))
    d = ImageDraw.Draw(body)
    for i in range(2):
        kx = W2 - bez - 14 * k - i * 26 * k
        d.ellipse([kx - 8 * k, ly - 8 * k, kx + 8 * k, ly + 8 * k], fill=(26, 26, 26, 255), outline=(8, 8, 8, 255), width=k)
        d.line([(kx, ly), (kx + 5 * k * math.cos(1 + i * 2.2), ly - 5 * k * math.sin(1 + i * 2.2))], fill=(190, 190, 180, 255), width=k)
    return body.resize((w, h), Image.LANCZOS)


def neon_text(size, xy, text, fnt, colour, anchor="mm", tube=None, blur=7.0, gain=1.7, flicker=()):
    """Lettering as a lit tube: a halo, the colour, a pale core. flicker: indices of letters that have gone dim."""
    lyr = Image.new("RGBA", size, (0, 0, 0, 0))
    core = Image.new("RGBA", size, (0, 0, 0, 0))
    d, dc = ImageDraw.Draw(lyr), ImageDraw.Draw(core)
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    for i, (ch, cw) in enumerate(zip(text, widths)):
        dead = i in flicker
        d.text((x, xy[1]), ch, font=fnt, fill=_rgba(colour, 70 if dead else 255), anchor="l" + anchor[1])
        if not dead:
            dc.text((x, xy[1]), ch, font=fnt, fill=_rgba(_mix(colour, (255, 255, 255), 0.62), 200), anchor="l" + anchor[1])
        x += cw
    out = glow(lyr, blur, gain)
    return Image.alpha_composite(out, core.filter(ImageFilter.GaussianBlur(0.6)))

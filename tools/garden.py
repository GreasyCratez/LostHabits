"""garden.py - Lost Habits' growth, drawn from code: vines, leaves, blossoms, petals on the wind, and the old wall
that the Twisted side is growing over. Original art (no photos, nothing traced); Pillow only.

Everything is drawn on a K x supersampled RGBA layer and laid over the page with alpha, so thin stems stay smooth.
Two moods use the same shapes:
  LOST     pale sage stems, small leaves, five-petal blossoms, loose petals carried to the right by the wind
  TWISTED  thick dark stems, bigger leaves, a few withered blossoms, still air
"""
import math
import random

from PIL import Image, ImageDraw, ImageFilter

K = 2   # supersampling

LOST = dict(dark=(58, 104, 84), stem=(96, 146, 112), hi=(170, 204, 160), leaf=(118, 166, 122), leaf2=(84, 136, 102),
            vein=(58, 104, 84), petal=(255, 251, 250), petal2=(252, 218, 230), edge=(206, 104, 146), core=(222, 88, 136),
            stamen=(244, 200, 100), shadow=(120, 50, 80))
# the same blossoms as one pale ink, for the tone-on-tone print that covers the whole face
TONE = dict(dark=(255, 232, 240), stem=(255, 232, 240), hi=(255, 232, 240), leaf=(255, 232, 240), leaf2=(255, 232, 240),
            vein=(255, 232, 240), petal=(255, 232, 240), petal2=(255, 232, 240), edge=(255, 232, 240),
            core=(255, 232, 240), stamen=(255, 232, 240), shadow=(0, 0, 0))
TWISTED = dict(dark=(4, 12, 8), stem=(26, 58, 40), hi=(70, 128, 84), leaf=(34, 82, 52), leaf2=(20, 56, 38),
               vein=(10, 34, 24), petal=(206, 160, 176), petal2=(176, 128, 148), edge=(110, 70, 90), core=(150, 84, 108),
               stamen=(84, 40, 60), shadow=(0, 0, 0))


def layer(size):
    return Image.new("RGBA", (size[0] * K, size[1] * K), (0, 0, 0, 0))


def lay(base, lyr):
    """Composite a K x layer onto an RGB(A) page."""
    small = lyr.resize((lyr.width // K, lyr.height // K), Image.LANCZOS)
    out = Image.alpha_composite(base.convert("RGBA"), small)
    return out if base.mode == "RGBA" else out.convert(base.mode)


def _rgba(c, a=255):
    return (c[0], c[1], c[2], a)


def catmull(pts, steps=18):
    """A smooth path through the points (centripetal enough for hand-placed points)."""
    if len(pts) < 3:
        return list(pts)
    p = [pts[0]] + list(pts) + [pts[-1]]
    out = []
    for i in range(1, len(p) - 2):
        p0, p1, p2, p3 = p[i - 1], p[i], p[i + 1], p[i + 2]
        for s in range(steps):
            t = s / steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(0.5 * (2 * p1[k] + (-p0[k] + p2[k]) * t + (2 * p0[k] - 5 * p1[k] + 4 * p2[k] - p3[k]) * t2
                                    + (-p0[k] + 3 * p1[k] - 3 * p2[k] + p3[k]) * t3) for k in (0, 1)))
    out.append(tuple(pts[-1]))
    return out


def _stroke(d, path, width, fill):
    q = [(x * K, y * K) for x, y in path]
    w = max(1, int(round(width * K)))
    d.line(q, fill=fill, width=w, joint="curve")
    r = w / 2
    for x, y in (q[0], q[-1]):
        d.ellipse([x - r, y - r, x + r, y + r], fill=fill)


def _oval(cx, cy, a, b, rot, n=20):
    c, s = math.cos(rot), math.sin(rot)
    return [((cx + a * math.cos(t) * c - b * math.sin(t) * s) * K, (cy + a * math.cos(t) * s + b * math.sin(t) * c) * K)
            for t in (2 * math.pi * i / n for i in range(n))]


def leaf(d, x, y, length, ang, pal, alpha=255, wide=0.42):
    """A pointed leaf growing from (x, y) in direction ang, with a midrib."""
    c, s = math.cos(ang), math.sin(ang)
    left, right = [], []
    for i in range(11):
        t = i / 10
        hw = length * wide * 0.5 * (math.sin(math.pi * t) ** 0.75) * (1.0 - 0.35 * t)
        px, py = x + c * length * t, y + s * length * t
        left.append(((px - s * hw) * K, (py + c * hw) * K))
        right.append(((px + s * hw) * K, (py - c * hw) * K))
    d.polygon(left + right[::-1], fill=_rgba(pal["leaf"], alpha))
    d.polygon(left + [((x + c * length) * K, (y + s * length) * K), (x * K, y * K)], fill=_rgba(pal["leaf2"], alpha))
    d.line([(x * K, y * K), ((x + c * length * 0.92) * K, (y + s * length * 0.92) * K)], fill=_rgba(pal["vein"], alpha),
           width=max(1, K))


def blossom(d, x, y, r, rot, pal, alpha=255, withered=False):
    """A five-petal blossom seen from the front. withered: petals droop and one is missing."""
    for i in range(5):
        if withered and i == 3:
            continue
        a = rot + 2 * math.pi * i / 5
        rr = r * (0.86 if withered and i % 2 else 1.0)
        cx, cy = x + math.cos(a) * rr * 0.56, y + math.sin(a) * rr * 0.56
        d.polygon(_oval(cx, cy, rr * 0.50, rr * 0.36, a), fill=_rgba(pal["edge"], alpha))
        d.polygon(_oval(cx, cy, rr * 0.50 - 1.1, rr * 0.36 - 1.1, a), fill=_rgba(pal["petal"], alpha))
        ix, iy = x + math.cos(a) * rr * 0.34, y + math.sin(a) * rr * 0.34
        d.polygon(_oval(ix, iy, rr * 0.22, rr * 0.15, a), fill=_rgba(pal["petal2"], alpha))
    d.polygon(_oval(x, y, r * 0.2, r * 0.2, 0, 12), fill=_rgba(pal["core"], alpha))
    for i in range(5):
        a = rot + 0.6 + 2 * math.pi * i / 5
        sx, sy = x + math.cos(a) * r * 0.36, y + math.sin(a) * r * 0.36
        d.polygon(_oval(sx, sy, max(0.9, r * 0.055), max(0.9, r * 0.055), 0, 8), fill=_rgba(pal["stamen"], alpha))


def petal(d, x, y, r, rot, pal, alpha=220):
    """One loose petal."""
    d.polygon(_oval(x, y, r, r * 0.58, rot), fill=_rgba(pal["edge"], alpha))
    d.polygon(_oval(x + math.cos(rot) * 0.4, y + math.sin(rot) * 0.4, r - 1.0, r * 0.58 - 1.0, rot), fill=_rgba(pal["petal"], alpha))


def _notched(x, y, length, ang, wide=0.74, notch=0.15, n=9):
    """Outline of a cherry-blossom petal growing from (x, y): narrow at the base, broad, a small V cut in its tip."""
    c, s_ = math.cos(ang), math.sin(ang)
    left, right = [], []
    for i in range(n + 1):
        t = 0.97 * i / n
        hw = length * wide * 0.5 * math.sin(math.pi * t ** 0.9) ** 0.62
        px, py = x + c * length * t, y + s_ * length * t
        left.append(((px - s_ * hw) * K, (py + c * hw) * K))
        right.append(((px + s_ * hw) * K, (py - c * hw) * K))
    tip = ((x + c * length * (1 - notch)) * K, (y + s_ * length * (1 - notch)) * K)
    return left + [tip] + right[::-1]


def sakura(d, x, y, r, rot, pal, alpha=255, flat=False):
    """A cherry blossom seen from the front, as a three-ink print: five notched petals, a blush at each base, a
    ring of stamens. flat: one ink only (the tone-on-tone print)."""
    for i in range(5):
        a = rot + 2 * math.pi * i / 5
        pts = _notched(x, y, r, a)
        d.polygon(pts, fill=_rgba(pal["petal"], alpha))
        if not flat:
            d.polygon(_notched(x, y, r * 0.56, a, wide=0.5, notch=0.0), fill=_rgba(pal["petal2"], alpha))
            d.line(pts + [pts[0]], fill=_rgba(pal["edge"], int(alpha * 0.75)), width=max(1, int(K * 0.8)))
    if flat:
        return
    for i in range(10):
        a = rot + 0.31 + 2 * math.pi * i / 10
        rr = r * (0.36 if i % 2 else 0.27)
        sx, sy = x + math.cos(a) * rr, y + math.sin(a) * rr
        d.line([(x * K, y * K), (sx * K, sy * K)], fill=_rgba(pal["core"], alpha), width=max(1, int(K * 0.7)))
        e = max(0.9, r * 0.05)
        d.ellipse([(sx - e) * K, (sy - e) * K, (sx + e) * K, (sy + e) * K], fill=_rgba(pal["stamen"], alpha))
    e = r * 0.13
    d.ellipse([(x - e) * K, (y - e) * K, (x + e) * K, (y + e) * K], fill=_rgba(pal["core"], alpha))


def bud(d, x, y, r, ang, pal, alpha=255):
    """A closed bud on its stalk."""
    c, s_ = math.cos(ang), math.sin(ang)
    d.polygon(_oval(x + c * r * 0.5, y + s_ * r * 0.5, r * 0.7, r * 0.46, ang), fill=_rgba(pal["core"], alpha))
    d.polygon(_oval(x + c * r * 0.75, y + s_ * r * 0.75, r * 0.42, r * 0.3, ang), fill=_rgba(pal["petal2"], alpha))
    d.polygon(_oval(x + c * r * 0.05, y + s_ * r * 0.05, r * 0.34, r * 0.36, ang), fill=_rgba(pal["leaf2"], alpha))


def tone_print(size, box, pal, seed=1, count=40, r=(26, 52), alpha=46, avoid=()):
    """The all-over print: big blossoms and a few leaves in one pale ink, spaced so they never crowd."""
    rng = random.Random(seed)
    lyr = layer(size)
    d = ImageDraw.Draw(lyr)
    placed = []
    tries = 0
    while len(placed) < count and tries < count * 60:
        tries += 1
        rr = rng.uniform(*r)
        x, y = rng.uniform(box[0], box[2]), rng.uniform(box[1], box[3])
        if any(math.hypot(x - px, y - py) < (rr + pr) * 1.02 for px, py, pr in placed):
            continue
        placed.append((x, y, rr))
        if rng.random() < 0.22:
            a = rng.uniform(0, 6.28)
            for da in (-0.5, 0.5):
                leaf(d, x - math.cos(a + da) * rr * 0.1, y - math.sin(a + da) * rr * 0.1, rr * 1.1, a + da, pal, alpha, wide=0.5)
        else:
            sakura(d, x, y, rr, rng.uniform(0, 6.28), pal, alpha, flat=True)
            e = rr * 0.12
            d.ellipse([(x - e) * K, (y - e) * K, (x + e) * K, (y + e) * K], fill=(0, 0, 0, 0))
    return lyr


def spray(size, pts, pal, seed=1, r=(12, 22), leaves=2, avoid=(), buds=0.25):
    """Blossoms set down by hand at pts (x, y[, r]), each with a leaf or two tucked behind it; some are buds."""
    rng = random.Random(seed)
    lyr = layer(size)
    d = ImageDraw.Draw(lyr)
    for p in pts:
        x, y = p[0], p[1]
        rr = p[2] if len(p) > 2 else rng.uniform(*r)
        a0 = rng.uniform(0, 6.28)
        for k in range(leaves):
            la = a0 + k * rng.uniform(1.6, 2.6)
            leaf(d, x + math.cos(la) * rr * 0.3, y + math.sin(la) * rr * 0.3, rr * rng.uniform(1.05, 1.4), la, pal, wide=0.46)
    for p in pts:
        x, y = p[0], p[1]
        rr = p[2] if len(p) > 2 else rng.uniform(*r)
        if len(p) <= 2 and rng.random() < buds:
            bud(d, x, y, rr * 0.7, rng.uniform(0, 6.28), pal)
        else:
            sakura(d, x, y, rr, rng.uniform(0, 6.28), pal)
    return lyr


def fallen(size, pts, pal, seed=1, r=(5.5, 9.0), shadow=(90, 40, 60), sh_alpha=110):
    """Real petals lying on the table round the pedal (a styled product photo): each with a soft shadow."""
    rng = random.Random(seed)
    sh = layer(size)
    lyr = layer(size)
    ds, d = ImageDraw.Draw(sh), ImageDraw.Draw(lyr)
    for x, y in pts:
        rr, rot = rng.uniform(*r), rng.uniform(0, 3.14)
        ds.polygon(_oval(x + 2.0, y + 3.0, rr, rr * 0.6, rot), fill=_rgba(shadow, sh_alpha))
        d.polygon(_notched(x - math.cos(rot) * rr, y - math.sin(rot) * rr, rr * 2.0, rot, wide=0.8), fill=_rgba(pal["edge"]))
        d.polygon(_notched(x - math.cos(rot) * rr * 0.94, y - math.sin(rot) * rr * 0.94, rr * 1.86, rot, wide=0.74),
                  fill=_rgba(pal["petal2"]))
        d.polygon(_notched(x - math.cos(rot) * rr * 0.9, y - math.sin(rot) * rr * 0.9, rr * 1.5, rot, wide=0.6, notch=0.0),
                  fill=_rgba(pal["petal"]))
    sh = sh.filter(ImageFilter.GaussianBlur(2.4 * K))
    return Image.alpha_composite(sh, lyr)


def glow_dots(size, dots, blur=7.0, core=0.45):
    """Lit buds for the Twisted side: dots = (x, y, r, colour). A soft halo, the bud, a white-hot core. Page size."""
    halo = Image.new("RGBA", size, (0, 0, 0, 0))
    dh = ImageDraw.Draw(halo)
    for x, y, r, col in dots:
        dh.ellipse([x - r * 2.6, y - r * 2.6, x + r * 2.6, y + r * 2.6], fill=_rgba(col, 150))
    halo = halo.filter(ImageFilter.GaussianBlur(blur))
    lyr = layer(size)
    d = ImageDraw.Draw(lyr)
    for x, y, r, col in dots:
        d.ellipse([(x - r) * K, (y - r) * K, (x + r) * K, (y + r) * K], fill=_rgba(col))
        hot = tuple(int(v + (255 - v) * 0.75) for v in col)
        d.ellipse([(x - r * core) * K, (y - r * core) * K, (x + r * core) * K, (y + r * core) * K], fill=_rgba(hot))
    return Image.alpha_composite(halo, lyr.resize(size, Image.LANCZOS))


def _inside(boxes, x, y, pad):
    for b in boxes:
        if b[0] - pad <= x <= b[2] + pad and b[1] - pad <= y <= b[3] + pad:
            return True
    return False


def vine(size, pts, pal, width=5.0, seed=1, leaf_gap=34, leaf_len=(15, 22), blooms=(), bloom_r=(11, 15), avoid=(),
         tendrils=2, withered=False, shadow=110, draw_blooms=True, lush=False):
    """One vine through the points. Returns (layer, blossom centres). Leaves alternate sides; nothing but the stem
    is drawn inside the `avoid` boxes (the controls and their print), so labels stay clean. blooms: positions along
    the path, 0..1, where a blossom sits on a short stalk."""
    rng = random.Random(seed)
    path = catmull(pts)
    # arc length
    acc, total = [0.0], 0.0
    for a, b in zip(path, path[1:]):
        total += math.hypot(b[0] - a[0], b[1] - a[1])
        acc.append(total)

    def at(u):
        target = u * total
        for i in range(1, len(acc)):
            if acc[i] >= target:
                a, b = path[i - 1], path[i]
                seg = max(1e-6, acc[i] - acc[i - 1])
                t = (target - acc[i - 1]) / seg
                return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, math.atan2(b[1] - a[1], b[0] - a[0]))
        return path[-1][0], path[-1][1], 0.0

    lyr = layer(size)
    if shadow:
        sh = layer(size)
        _stroke(ImageDraw.Draw(sh), [(x + 2, y + 3) for x, y in path], width + 1, _rgba(pal["shadow"], shadow))
        lyr = Image.alpha_composite(lyr, sh.filter(ImageFilter.GaussianBlur(2.2 * K)))
    d = ImageDraw.Draw(lyr)
    # leaves first, the stem over their stalks
    n = int(total / leaf_gap)
    side = 1
    for i in range(1, n):
        u = (i + rng.uniform(-0.25, 0.25)) / n
        x, y, ang = at(u)
        side = -side
        la = ang + side * rng.uniform(0.75, 1.15)
        ll = rng.uniform(*leaf_len) * (0.75 + 0.5 * math.sin(math.pi * u))
        tip = (x + math.cos(la) * ll, y + math.sin(la) * ll)
        if _inside(avoid, tip[0], tip[1], 3) or _inside(avoid, x, y, 0):
            continue
        leaf(d, x, y, ll, la, pal)
    # tendrils: thin curls leaving the stem
    for _ in range(tendrils):
        x, y, ang = at(rng.uniform(0.15, 0.9))
        if _inside(avoid, x, y, 16):
            continue
        sgn = rng.choice((-1, 1))
        curl = []
        for k in range(22):
            t = k / 21
            rr = 12 * (1 - 0.82 * t)
            th = ang + sgn * (1.2 + 5.2 * t)
            curl.append((x + math.cos(ang + sgn * 1.2) * 12 * min(1, t * 3) + math.cos(th) * rr * t,
                         y + math.sin(ang + sgn * 1.2) * 12 * min(1, t * 3) + math.sin(th) * rr * t))
        _stroke(d, curl, max(1.2, width * 0.24), _rgba(pal["stem"], 235))
    _stroke(d, path, width + 1.6, _rgba(pal["dark"]))
    _stroke(d, path, width, _rgba(pal["stem"]))
    _stroke(d, [(x - 0.9, y - 1.1) for x, y in path], max(1.0, width * 0.3), _rgba(pal["hi"], 190))
    centres = []
    for j, u in enumerate(blooms):
        x, y, ang = at(u)
        sgn = 1 if j % 2 else -1
        sa = ang + sgn * rng.uniform(1.0, 1.5)
        sl = rng.uniform(10, 18)
        bx, by = x + math.cos(sa) * sl, y + math.sin(sa) * sl
        if _inside(avoid, bx, by, 12):
            continue
        _stroke(d, [(x, y), (bx, by)], max(1.4, width * 0.34), _rgba(pal["stem"]))
        br, brot = rng.uniform(*bloom_r), rng.uniform(0, 6.28)
        if draw_blooms and lush:
            sakura(d, bx, by, br, brot, pal)
        elif draw_blooms:
            blossom(d, bx, by, br, brot, pal, withered=withered and j % 2 == 0)
        centres.append((bx, by))
    return lyr, centres


def wind(size, sources, pal, seed=7, per=4, reach=(40, 300), drift=0.2, avoid=(), clip=None):
    """Loose petals blown to the right from the blossoms: smaller and fainter the further they have gone."""
    rng = random.Random(seed)
    lyr = layer(size)
    d = ImageDraw.Draw(lyr)
    for sx, sy in sources:
        for _ in range(per):
            dist = rng.uniform(*reach)
            t = (dist - reach[0]) / max(1.0, reach[1] - reach[0])
            x = sx + dist
            y = sy + dist * drift * rng.uniform(0.2, 1.6) + 16 * math.sin(dist * 0.03 + rng.uniform(0, 6.28))
            if clip and not (clip[0] <= x <= clip[2] and clip[1] <= y <= clip[3]):
                continue
            if _inside(avoid, x, y, 8):
                continue
            petal(d, x, y, rng.uniform(4.2, 6.6) * (1.0 - 0.35 * t), rng.uniform(0, 3.14), pal, alpha=int(235 - 120 * t))
    return lyr


# ----------------------------------------------------------------------------------------------------------------
# The old wall (Twisted)
# ----------------------------------------------------------------------------------------------------------------
def wall(w, h, top, bot, seed=3, course=76, block=176, joint=(0, 0, 0), light=(255, 255, 255)):
    """Courses of big cut blocks, quietly: thin dark joints with a pale lower edge, each block a shade apart, a few
    hairline cracks. RGB."""
    rng = random.Random(seed)
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        t = y / max(1, h - 1)
        row = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        for x in range(w):
            px[x, y] = row
    tone = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tone)
    lines = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lines)
    y, r = -rng.randint(0, course // 2), 0
    while y < h:
        ch = course + rng.randint(-8, 8)
        x = -rng.randint(0, block) if r % 2 else -block // 2 - rng.randint(0, 30)
        while x < w:
            bw = block + rng.randint(-40, 46)
            v = rng.randint(-9, 9)
            td.rectangle([x, y, x + bw, y + ch], fill=(255, 255, 255, v) if v > 0 else (0, 0, 0, -v * 2))
            ld.line([(x, y), (x, y + ch)], fill=_rgba(joint, 150), width=2)
            ld.line([(x + 2, y + 2), (x + 2, y + ch)], fill=_rgba(light, 16), width=1)
            x += bw
        ld.line([(0, y), (w, y)], fill=_rgba(joint, 170), width=2)
        ld.line([(0, y + 2), (w, y + 2)], fill=_rgba(light, 22), width=1)
        y += ch
        r += 1
    for _ in range(4):   # hairline cracks
        x, y = rng.uniform(0.1, 0.9) * w, rng.uniform(0.05, 0.8) * h
        pts = [(x, y)]
        for _k in range(rng.randint(5, 9)):
            x += rng.uniform(-16, 16)
            y += rng.uniform(10, 26)
            pts.append((x, y))
        ld.line(pts, fill=_rgba(joint, 120), width=1)
    out = Image.alpha_composite(im.convert("RGBA"), tone)
    return Image.alpha_composite(out, lines).convert("RGB")


def moss(size, spots, colour=(52, 88, 52), alpha=70, blur=26):
    """Soft green growth in the damp places: (x, y, radius) spots, blurred."""
    lyr = Image.new("RGBA", size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lyr)
    for x, y, r in spots:
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=_rgba(colour, alpha))
    return lyr.filter(ImageFilter.GaussianBlur(blur))


def window(w, h, glow=(236, 120, 160), frame=(78, 84, 80), bar=(46, 52, 50), cols=2, rows=3, seed=5):
    """A window in the old wall: a stone surround with a sill, iron glazing bars, dark glass, and the pink of the
    Lost side still glowing somewhere inside. One pane is cracked. RGBA, w x h."""
    rng = random.Random(seed)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, w - 1, h - 15], fill=_rgba(frame))
    d.rectangle([-0, h - 16, w - 1, h - 1], fill=_rgba(tuple(min(255, c + 14) for c in frame)))      # the sill
    d.line([(0, h - 16), (w, h - 16)], fill=(0, 0, 0, 120), width=2)
    m = 14
    gx0, gy0, gx1, gy1 = m, m, w - m, h - 16 - m + 4
    glass = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glass)
    gd.rectangle([gx0, gy0, gx1, gy1], fill=(9, 11, 13, 255))
    im = Image.alpha_composite(im, glass)
    gl = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gld = ImageDraw.Draw(gl)
    cx, cy = (gx0 + gx1) / 2, gy1 - (gy1 - gy0) * 0.22
    for k, (rad, a) in enumerate(((0.62, 34), (0.44, 50), (0.27, 70), (0.13, 90))):
        rx, ry = (gx1 - gx0) * rad, (gy1 - gy0) * rad * 0.8
        gld.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=_rgba(glow, a))
    gl = gl.filter(ImageFilter.GaussianBlur(22))
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rectangle([gx0, gy0, gx1, gy1], fill=255)
    gl.putalpha(Image.composite(gl.getchannel("A"), Image.new("L", (w, h), 0), mask))
    im = Image.alpha_composite(im, gl)
    d = ImageDraw.Draw(im)
    pw, ph = (gx1 - gx0) / cols, (gy1 - gy0) / rows
    # the cracked pane
    cxp, cyp = gx0 + pw * 0.5, gy0 + ph * 1.5
    for _ in range(5):
        a = rng.uniform(0, 6.28)
        pts = [(cxp, cyp)]
        rr = 0
        while rr < min(pw, ph) * 0.48:
            rr += rng.uniform(8, 16)
            a += rng.uniform(-0.3, 0.3)
            pts.append((cxp + math.cos(a) * rr, cyp + math.sin(a) * rr))
        d.line(pts, fill=(200, 210, 206, 70), width=1)
    for c in range(1, cols):
        x = gx0 + pw * c
        d.rectangle([x - 3, gy0, x + 3, gy1], fill=_rgba(bar))
    for r in range(1, rows):
        y = gy0 + ph * r
        d.rectangle([gx0, y - 3, gx1, y + 3], fill=_rgba(bar))
    d.rectangle([gx0, gy0, gx1, gy1], outline=(0, 0, 0, 200), width=2)
    d.rectangle([0, 0, w - 1, h - 1], outline=(0, 0, 0, 160), width=2)
    d.line([(2, 2), (w - 3, 2)], fill=(255, 255, 255, 30), width=1)
    return im

"""Lost Habits' LOST and TWISTED pages as two stomp3d scenes (0.3.0): the same box, before and after the rot.

LOST     pearl-pink enamel under a flowering cherry branch that winds through a yin-yang; ivory panel with a small screen.
TWISTED  the enamel has flaked off the steel, rust runs, vines hold the emblem, the pointers glow; the panel's terminal still runs.
make_skin.py --scene DIR --page lost|twisted exports a page, tools/stomp3d/bake.py --page=... bakes it into tools/chassis_lost/ and
tools/chassis_twisted/. Positions are flat 1280 x 628 page pixels. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import random
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import sakura as sk  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")
K = stomp3d.K

FACE = (10, 6, 612, 616)
HID = (658, 6, 612, 616)
CA, CB, CX = 88, 544, 316                 # the two knob columns of the pedal and its middle
ROWS = [50, 171, 292, 413]
KNOB, NAME_DY, WIN_DY = 66, 43, 67
WIN_W, WIN_H = 108, 26
FS_Y, FS, LED_Y, LED_DX, FNAME_Y = 562, 72, 528, 78, 562
TOG_Y, LEG_Y, LEG_H = 428, 472, 27
YY = (316, 138, 100)                      # the yin-yang: centre, radius
# the panel
PC, PD = 744, 896
PROWS = [72, 217, 362, 507]
PKNOB, PNAME_DY, PWIN_DY = 78, 50, 77
SCR = (988, 34, 1252, 332)                # the LOST panel's screen
MAP_Y, MODE_Y0, MODE_DY = 148, 232, 35
TERM = (690, 32, 1238, 326)               # the TWISTED panel's terminal

PINK, PINK_LO = (235, 180, 195), (221, 153, 174)
IVORY, IVORY_LO = (250, 238, 230), (238, 220, 214)
PLUM, PLUM_MID, ROSE = (84, 20, 56), (132, 52, 92), (196, 84, 130)
WIN_C, WIN_RIM = (58, 18, 42), (206, 132, 158)
TEXT = (255, 240, 244)
BONE, CYAN, MAGENTA, ACID, PHOS = (228, 230, 218), (70, 236, 220), (255, 84, 180), (178, 255, 104), (128, 255, 176)
STEEL = (46, 44, 46)


def pagemask(fn):
    m = Image.new("L", (stomp3d.W * K, stomp3d.HT * K), 0)
    fn(stomp3d.ScaledDraw(m))
    return m


def slabmask(rect, inset=5, radius=22):
    x, y, w, h = rect
    return pagemask(lambda d: d.rounded_rectangle([x + inset, y + inset, x + w - inset, y + h - inset], radius=radius, fill=255))


def clip_to(im, mask):
    im.putalpha(ImageChops.multiply(im.getchannel("A"), mask))
    return im


# --- the yin-yang -------------------------------------------------------------------------------------------------------
def yy_half(cx, cy, r, ang):
    """The half that is dark (page mask), its S curve turned by ang degrees."""
    k, n = K * 2, int(r * K * 2 * 2)
    m = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(m)
    d.pieslice([0, 0, n, n], 90, 270, fill=255)
    d.ellipse([n / 4, 0, n * 3 / 4, n / 2], fill=0)
    d.ellipse([n / 4, n / 2, n * 3 / 4, n], fill=255)
    m = m.rotate(-ang, resample=Image.BICUBIC).resize((n // 2, n // 2), Image.LANCZOS)
    out = Image.new("L", (stomp3d.W * K, stomp3d.HT * K), 0)
    out.paste(m, (int(cx * K - n / 4), int(cy * K - n / 4)))
    del k
    a = math.radians(ang)
    eye = lambda s: (cx + s * math.sin(a) * r / 2, cy - s * math.cos(a) * r / 2)  # noqa: E731
    return out, eye(1), eye(-1)                                          # mask, the light half's eye, the dark half's eye


def radial(mask_im, cx, cy, r, c0, c1):
    """A colour ramp from c0 at (cx, cy) to c1 at r, through a page mask."""
    x0, y0, x1, y1 = [int(v) for v in mask_im.getbbox()]
    yy, xx = np.mgrid[y0:y1, x0:x1].astype(np.float32)
    t = np.clip(np.hypot(xx / K - cx, yy / K - cy) / r, 0, 1)
    art = Image.fromarray(np.uint8(np.clip(sk.lerp(c0, c1, t), 0, 255)), "RGB").convert("RGBA")
    art.putalpha(mask_im.crop((x0, y0, x1, y1)))
    out = Image.new("RGBA", mask_im.size, (0, 0, 0, 0))
    out.paste(art, (x0, y0))
    return out


def word_art(pr, lines, xh, cx, base_y, dy, fill, edge, shade, out=2.1, drop=(1.6, 2.8), dot=None, name="", offs=(0, 0), wide=False):
    """The hand-drawn wordmark: fill inside a dark keyline with a solid shade under it. Returns the fill's page mask and the i dots."""
    page = Image.new("L", pr.im.size, 0)
    dots = []
    for i, w in enumerate(lines):
        m, base, dd = sk.lettering(w, xh, K)
        x, y = cx * K - m.width / 2 + offs[i] * K, (base_y + i * dy) * K - base
        page.paste(255, (int(x), int(y)), m)
        dots += [((x + a) / K, (y + b) / K) for a, b in dd]
        bb = m.getbbox()
        pr.note(name + w, ((x + bb[0]) / K, (y + bb[1]) / K, (x + bb[2]) / K, (y + bb[3]) / K), None, fill, wide=wide)
    r = int(out * K) | 1
    b = page.getbbox()
    b = (b[0] - 60, b[1] - 60, b[2] + 60, b[3] + 60)
    small = page.crop(b)
    fat = small.filter(ImageFilter.GaussianBlur(out * K * .62)).point(lambda v: max(0, min(255, int((v - 22) * 9))))
    del r
    for ox, oy, col, mm in [(drop[0] * t / 6, drop[1] * t / 6, shade, fat) for t in range(6, 0, -1)] + [(0, 0, edge, fat)]:
        pr.im.paste(col + (255,), (int(b[0] + ox * K), int(b[1] + oy * K)), mm)
    return page, small, b, dots


# --- LOST --------------------------------------------------------------------------------------------------------------
def tone_blossoms(pr, rect, col, seed, count, sizes, opacity, keep=()):
    """Big out-of-focus blossoms in one tint, far behind everything."""
    rng = random.Random(seed)
    lay = Image.new("RGBA", pr.im.size, (0, 0, 0, 0))
    x, y, w, h = rect
    done = []
    for _ in range(count * 40):
        if len(done) >= count:
            break
        s = rng.uniform(*sizes)
        a, b = rng.uniform(x, x + w), rng.uniform(y, y + h)
        if any(math.hypot(a - p, b - q) < (s + z) * .52 for p, q, z in done) or any(k[0] - s * .3 < a < k[2] + s * .3 and k[1] - s * .3 < b < k[3] + s * .3 for k in keep):
            continue
        done.append((a, b, s))
        sp = sk.sprite("flower", 40 + len(done) % 5, sk.LIGHT).resize((int(s * K),) * 2, Image.LANCZOS)
        g = np.asarray(sp.convert("L"), np.float32) / 255                      # the flower's own drawing as one ink
        al = np.asarray(sp.getchannel("A"), np.float32) / 255 * np.clip((g - .42) / .50, 0, 1)
        t = Image.new("RGBA", sp.size, tuple(col) + (0,))
        t.putalpha(Image.fromarray(np.uint8(al * 255)))
        t = t.filter(ImageFilter.GaussianBlur(.45 * K))
        px, py = int(a * K - t.width / 2), int(b * K - t.height / 2)
        lay.alpha_composite(t, (max(0, px), max(0, py)), (max(0, -px), max(0, -py)))
    clip_to(lay, slabmask(rect))
    lay.putalpha(lay.getchannel("A").point(lambda v: int(v * opacity)))
    pr.im.alpha_composite(lay)


def cluster(cv, x, y, r, seed, n=7, size=(26, 44), pal=None, leaves=3, buds=2, stalk=sk.BARK, far=0.0):
    """A bunch of blossoms round (x, y): leaves behind, a back row in the shade, big ones in front."""
    rng = random.Random(seed)
    for i in range(leaves):
        a = rng.uniform(0, 360)
        cv.put(sk.sprite("leaf", rng.randint(0, 4), sk.YOUNG), x + math.cos(math.radians(a)) * r * .35, y + math.sin(math.radians(a)) * r * .35, rng.uniform(.8, 1.1) * size[1], a,
               anchor=(.04, .5), lift=1.2)
    for i in range(buds):
        a = rng.uniform(-150, -30) if i % 2 else rng.uniform(10, 170)
        d = r * rng.uniform(.95, 1.2)
        bx, by = x + math.cos(math.radians(a)) * d, y + math.sin(math.radians(a)) * d
        cv.twig(x, y, bx, by, 1.5, stalk)
        cv.put(sk.sprite("bud", rng.randint(0, 3), sk.LIGHT), bx, by, size[0] * .72, a + 90, anchor=(.5, .72), lift=1.0)
    pts = []
    for i in range(n * 30):
        if len(pts) >= n:
            break
        a, d = rng.uniform(0, math.tau), r * math.sqrt(rng.random()) * .92
        s = rng.uniform(*size)
        p = (x + math.cos(a) * d, y + math.sin(a) * d * .85, s)
        if all(math.hypot(p[0] - q[0], p[1] - q[1]) > (s + q[2]) * .30 for q in pts):
            pts.append(p)
    pts.sort(key=lambda p: p[2])
    for i, (a, b, s) in enumerate(pts):
        back = i < len(pts) * .35
        q = 1 if rng.random() < .55 else rng.choice((.62, .74, .84))
        cv.put(sk.sprite("flower", rng.randint(0, 8), sk.DEEP if back or rng.random() < .22 else sk.LIGHT, squash=q, tilt=rng.choice((-40, 0, 35, 80))), a, b, s, rng.uniform(0, 360),
               lift=1.2 if back else 1.9)


def loose(cv, pts, seed, size=(11, 17), pal=None, fade=1.0):
    rng = random.Random(seed)
    for x, y in pts:
        cv.put(sk.sprite("petal", rng.randint(0, 4), pal or rng.choice((sk.LIGHT, sk.DEEP, sk.DEEP))), x, y, rng.uniform(*size), rng.uniform(0, 360), lift=1.5, fade=fade)


def lost_emblem(pr):
    cx, cy, r = YY
    disc = pagemask(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255))
    dark, eye_l, eye_d = yy_half(cx, cy, r, 28)
    dark = ImageChops.multiply(dark, disc)
    with pr.layer(opacity=.40, blur=5) as d:
        d.ellipse([cx - r - 2, cy - r + 3, cx + r + 4, cy + r + 9], fill=(120, 34, 76, 255))
    pr.im.alpha_composite(radial(disc, cx - r * .4, cy - r * .5, r * 1.8, (252, 232, 230), (238, 186, 202)))
    pr.im.alpha_composite(radial(dark, cx - r * .3, cy + r * .1, r * 1.3, (112, 34, 78), (58, 12, 44)))
    # soft stars of light in the night half
    rng = random.Random(4)
    with pr.layer(opacity=.85, mask=dark) as d:
        for _ in range(46):
            a, q = rng.uniform(0, math.tau), r * math.sqrt(rng.random())
            s = rng.choice((.5, .7, .7, 1.1))
            d.ellipse([cx + math.cos(a) * q - s, cy + math.sin(a) * q - s, cx + math.cos(a) * q + s, cy + math.sin(a) * q + s], fill=(255, 214, 226, 220))
    with pr.layer(foil=True) as d:
        d.ellipse([cx - r - 2.4, cy - r - 2.4, cx + r + 2.4, cy + r + 2.4], outline=(236, 178, 160, 255), width=2.6)
    return eye_l, eye_d


def lost_pedal(pr):
    tone_blossoms(pr, FACE, (255, 232, 236), 11, 15, (90, 175), .26)
    eye_l, eye_d = lost_emblem(pr)
    e = 11
    pr.d.ellipse([eye_l[0] - e, eye_l[1] - e, eye_l[0] + e, eye_l[1] + e], fill=(88, 22, 60))
    cv = sk.Canvas(pr.im.size, K)
    cx, cy, r = YY
    cv.put(sk.sprite("flower", 3, sk.LIGHT), eye_d[0], eye_d[1], 31, 12, lift=1.4)
    # the branch: up from the lower left, behind the emblem's edge, over the top and out to the right
    main = [(180, 392), (188, 340), (202, 286), (208, 232), (222, 190), (262, 172), (312, 178), (362, 158), (398, 116), (420, 72), (452, 40)]
    side = [(204, 236), (186, 190), (190, 140), (206, 98), (238, 58), (262, 30)]
    low = [(362, 158), (400, 172), (432, 206), (446, 246)]
    cv.stem(side, 5.6, 1.8, seed=5)
    cv.stem(low, 5.0, 1.8, seed=8)
    cv.stem(main, 11.5, 2.4, seed=2)
    for a, b, c, d in ((300, 178, 296, 148), (222, 190, 246, 214), (398, 116, 374, 92)):
        cv.twig(a, b, c, d, 2.2, sk.BARK)
        cv.put(sk.sprite("bud", int(a) % 3, sk.LIGHT), c, d, 18, math.degrees(math.atan2(d - b, c - a)) + 90, anchor=(.5, .72), lift=1.0)
    cluster(cv, 404, 100, 37, 3, 8, (28, 52), leaves=5)
    cluster(cv, 214, 226, 31, 9, 7, (26, 50), leaves=5)
    cluster(cv, 250, 50, 21, 21, 5, (21, 36), leaves=3, buds=1)
    cluster(cv, 440, 240, 20, 17, 4, (22, 40), leaves=3, buds=1)
    cluster(cv, 186, 386, 11, 27, 4, (18, 30), leaves=2, buds=0)
    cluster(cv, 446, 44, 10, 23, 2, (16, 24), leaves=2, buds=0)
    cv.put(sk.sprite("flower", 6, sk.LIGHT, squash=.74, tilt=35), 330, 172, 28, 30)
    cv.put(sk.sprite("flower", 2, sk.DEEP), 190, 334, 23, 80)
    loose(cv, [(300, 236), (352, 246), (404, 268), (236, 300), (456, 300), (190, 300), (420, 322), (214, 398), (440, 386), (232, 508), (392, 512), (290, 40), (356, 68)], 5)
    pr.im.alpha_composite(clip_to(cv.im, slabmask(FACE)))
    # the name
    page, small, b, dots = word_art(pr, ("lost", "habits"), 31, CX, 318, 62, (255, 247, 244), PLUM, (120, 34, 82), offs=(-24, 16))
    pr.im.paste((255, 247, 244, 255), (b[0], b[1]), small)
    h = small.height
    tint = Image.new("RGBA", small.size, (0, 0, 0, 0))                     # a blush at the foot of the letters
    ramp = Image.fromarray(np.uint8(np.clip((np.linspace(0, 2, h * 1)[:, None] % 1 - .45) * 1.5, 0, 1) * 120).repeat(small.width, 1))
    tint.paste((244, 166, 190, 255), (0, 0), ImageChops.multiply(small, ramp))
    pr.im.alpha_composite(tint, (b[0], b[1]))
    pr.raise_mask(page, 70)
    cv = sk.Canvas(pr.im.size, K)
    for x, y in dots:
        cv.put(sk.sprite("flower", 4, sk.LIGHT), x, y - 1, 19, 20, lift=1.2)
    pr.im.alpha_composite(cv.im)
    for x, names in ((CA, ("TIME", "REPEATS", "REACH", "MIX")), (CB, ("SKIP", "REVERSE", "STICK", "LOSS"))):
        for y, n in zip(ROWS, names):
            pr.text((x, y + NAME_DY), n, SEMI, 19.5, PLUM, track=1.6)
    for s, n in ((CA + LED_DX, "HOLD"), (CB - LED_DX, "ENGAGE")):
        pr.text((s, FNAME_Y), n, SEMI, 18, PLUM, track=1.4)
    pr.mark(gc_mark, CX, 536, 104, PLUM)
    pr.text((CX, 578), "LH-1", SEMI, 18, PLUM, track=3)
    pr.text((CX, 599), "ECHO WITH A MEMORY", SEMI, 17.5, PLUM, track=1.6)


def heads_art(d, lit, box=SCR):
    """The memory as a strip: NOW at the left, three minutes ago at the right, three heads and what they do. lit: how many heads
    run (0 = the dim picture under the live one). d draws in flat coordinates."""
    x0, x1 = box[0] + 14, box[2] - 14
    y = MAP_Y
    for i, (u, name, dirn) in enumerate(((.17, "H1", 1), (.47, "H2", -1), (.77, "H3", 0))):
        hx = x0 + (x1 - x0) * u
        on = i < lit
        if lit and not on:
            continue
        c = (255, 176, 206, 255) if on else (146, 74, 108, 255)
        d.polygon([(hx - 8, y - 29), (hx + 8, y - 29), (hx, y - 17)], fill=c)
        if dirn:
            a = hx + 19 * dirn
            d.line([(hx + 4 * dirn, y), (a, y)], fill=c, width=3)
            d.polygon([(a, y - 6), (a, y + 6), (a + 8 * dirn, y)], fill=c)
        else:
            for r in (5, 10):
                d.arc([hx - r, y - r, hx + r, y + r], 200, 520, fill=c, width=2)


def glass(pr, box, tone, hot, radius=9):
    x0, y0, x1, y1 = box
    m = pagemask(lambda d: d.rounded_rectangle([x0 - 3, y0 - 3, x1 + 3, y1 + 3], radius=radius + 1, fill=255))
    pr.im.alpha_composite(radial(m, (x0 + x1) / 2, (y0 + y1) / 2 - 20, (x1 - x0) * .75, hot, tone))
    return m


def shine(pr, m, box, op=.055):
    x0, y0, x1, y1 = box
    w = (x1 - x0) * .36
    with pr.layer(opacity=op, mask=m) as d:
        d.polygon([(x0 - 4, y0 - 4), (x0 + w, y0 - 4), (x0 + w - 90, y1 + 4), (x0 - 4, y1 + 4)], fill=(255, 255, 255, 255))
        d.polygon([(x0 + w + 18, y0 - 4), (x0 + w + 40, y0 - 4), (x0 + w - 50, y1 + 4), (x0 + w - 72, y1 + 4)], fill=(255, 255, 255, 255))


def lost_panel(pr, sc):
    tone_blossoms(pr, HID, (255, 250, 246), 5, 12, (100, 190), .55)
    x, y, w, h = HID
    with pr.layer(foil=True) as d:
        d.rounded_rectangle([x + 9, y + 9, x + w - 9, y + h - 9], radius=15, outline=(214, 148, 140, 255), width=1.8)
    with pr.layer(opacity=.55) as d:
        for gx in ((PC + PD) / 2, 972):
            for yy in range(30, 604, 9):
                d.ellipse([gx - 1, yy - 1, gx + 1, yy + 1], fill=ROSE + (255,))
    # growth in the lower right corner
    cv = sk.Canvas(pr.im.size, K, strength=.34)
    cv.stem([(1268, 470), (1246, 500), (1234, 536), (1208, 562), (1168, 574), (1122, 574)], 8, 2.0, seed=12)
    cv.stem([(1240, 528), (1216, 508), (1196, 482), (1190, 452)], 4.4, 1.6, seed=13)
    cluster(cv, 1214, 552, 38, 31, 9, (30, 60), leaves=6, buds=2)
    cluster(cv, 1194, 474, 19, 35, 4, (22, 42), leaves=4, buds=1)
    cluster(cv, 1124, 570, 14, 33, 3, (20, 34), leaves=3, buds=1)
    loose(cv, [(1040, 560), (1072, 596), (1020, 500), (1090, 470), (1004, 590)], 8, (11, 16))
    pr.im.alpha_composite(clip_to(cv.im, slabmask(HID, 5, 20)))
    for yy, n in zip(PROWS, ("SLICE", "WARP", "SPACE", "TONE")):
        pr.text((PC, yy + PNAME_DY), n, SEMI, 20, PLUM, track=1.6)
    for yy, n in zip(PROWS, ("LEVEL", "HEADS", "SPREAD", "SYNC")):
        pr.text((PD, yy + PNAME_DY), n, SEMI, 20, PLUM, track=1.6)
    # the screen
    m = glass(pr, SCR, (34, 8, 26), (74, 24, 56))
    x0, y0, x1, y1 = SCR
    c = (x0 + x1) / 2
    pr.text((c, y0 + 20), "MODE: HOW THE", SEMI, 17.5, (255, 206, 222), track=2.2)
    pr.text((c, y0 + 42), "THREE HEADS BEHAVE", SEMI, 17.5, (255, 206, 222), track=2.2)
    a, b = x0 + 14, x1 - 14
    pr.d.rounded_rectangle([a, MAP_Y - 14, b, MAP_Y + 14], radius=14, fill=(20, 4, 16), outline=(170, 92, 128), width=1.5)
    for i in range(41):
        xx = a + 12 + (b - a - 24) * i / 40
        q = 8 if i % 10 == 0 else 3.4
        pr.d.line([(xx, MAP_Y - q), (xx, MAP_Y + q)], fill=(132, 66, 98) if i % 10 else (190, 110, 146), width=.9, caps=False)
    for u, n in ((.17, "H1"), (.47, "H2"), (.77, "H3")):
        pr.text((a + (b - a) * u, MAP_Y - 41), n, SEMI, 17.5, TEXT, track=1)
    heads_art(pr.d, 0)
    pr.text((a, MAP_Y + 31), "NOW", SEMI, 17.5, TEXT, track=1, anchor="lm")
    pr.text((b, MAP_Y + 31), "3:00 AGO", SEMI, 17.5, TEXT, track=.8, anchor="rm")
    pr.text((c - 13, MAP_Y + 31), "< REACH >", SEMI, 17.5, (242, 160, 190), track=.8)
    pr.d.line([(a, MODE_Y0 - 24), (b, MODE_Y0 - 24)], fill=(120, 58, 90), width=1)
    shine(pr, m, SCR)
    sc.screen(c, (y0 + y1) / 2, x1 - x0, y1 - y0, (204, 140, 136), metal=.9, bezel=6, height=.075, rough=.3)
    pr.text((c, 374), "LH-1", SEMI, 24, PLUM, track=5)
    pr.text((c, 400), "IT FORGETS A LITTLE", SEMI, 18, PLUM_MID, track=1.6)
    pr.text((c, 422), "EVERY TIME", SEMI, 18, PLUM_MID, track=1.6)


# --- TWISTED -----------------------------------------------------------------------------------------------------------
def ruin(rect, seed, pink=.52, calm=()):
    """What the years left: enamel in flakes over primer over rusting steel. Returns (RGBA art, relief L) at K px, slab-sized.
    calm: flat page boxes that stay plain dark steel (print goes there)."""
    X, Y, w, h = rect
    W, H = w * K, h * K
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    cl = np.zeros((H, W), np.float32)
    for a, b, c, d in calm:
        cl[max(0, int((b - Y) * K)):int((d - Y) * K), max(0, int((a - X) * K)):int((c - X) * K)] = 1
    cl = blur_big(cl, 9 * K)
    edge = np.clip(1 - np.minimum(np.minimum(xx, W - xx), np.minimum(yy, H - yy)) / (70 * K), 0, 1)
    cloud, fine = sk.noise(W, H, 130 * K, seed, 5), sk.noise(W, H, 2.2 * K, seed + 1, 2)
    hair = sk.noise(W, H, .7 * K, seed + 2, 2, sx=60)
    base = 38 + 20 * cloud + 12 * (hair - .5) + 5 * (fine - .5)
    A = np.stack([base * 1.02, base * 1.0, base * 1.02], -1)
    r1, r2 = sk.noise(W, H, 60 * K, seed + 3, 6, .62), sk.noise(W, H, 5 * K, seed + 4, 4, .7)
    f = sk.noise(W, H, 92 * K, seed + 5, 7, .60) + .15 * edge - .55 * cl
    lim = 1 - pink * .58
    left = np.clip((f - lim) * 90, 0, 1)
    prim = np.clip((f - lim + .014) * 90, 0, 1)
    halo = blur_big(left, 6 * K)
    rust = np.clip((r1 * .74 + r2 * .22 + .22 * edge + .42 * halo * (1 - left) - .56 - .30 * cl) * 5, 0, 1)
    run = np.zeros_like(rust)                                              # rust carried down by the rain
    cur = np.zeros(W, np.float32)
    seedline = (np.clip(rust - .55, 0, 1) * (sk.noise(W, H, 1.6 * K, seed + 7, 1) > .80)).astype(np.float32) * 2
    dec = .9965 + .0025 * np.random.default_rng(seed).random(W)
    for j in range(H):
        cur = np.maximum(cur * dec, seedline[j])
        run[j] = cur
    run = np.asarray(Image.fromarray(np.uint8(np.clip(run, 0, 1) * 255)).filter(ImageFilter.GaussianBlur(1.1 * K)), np.float32) / 255 * (1 - .8 * cl)
    rc = sk.lerp((44, 24, 20), (146, 70, 34), np.clip(r2 * 1.15, 0, 1))
    rc = rc + (np.array((204, 126, 66), np.float32) - rc) * (np.clip((r2 - .72) * 4, 0, 1) * .8)[..., None]
    A = sk.lerp(A, rc, rust * .92)
    A = sk.lerp(A, (108, 54, 30), run * .55)
    A = sk.lerp(A, (150, 140, 134), prim * .9)                              # primer shows as a pale rim
    pc = sk.lerp((176, 104, 128), (226, 158, 178), np.clip(cloud * .7 + fine * .3, 0, 1))
    pc = sk.lerp(pc, (120, 62, 52), np.clip((r2 - .55) * 2.0, 0, 1) * .55)
    A = sk.lerp(A, pc, left)
    A = sk.lerp(A, (96, 48, 34), run * left * .55)
    hgt = left * 1.0 + prim * .35 - rust * (1 - prim) * .30 * r2
    gx, gy = np.roll(hgt, 3, 1) - hgt, np.roll(hgt, 3, 0) - hgt
    A = A * (1 - np.clip((gx + gy) * .55, -.55, .55))[..., None]              # lit upper-left lips, dark lower-right ones
    sh = np.clip(np.roll(np.roll(blur_big(prim, 1.6 * K), 2 * K, 0), int(1.4 * K), 1) - prim, 0, 1)
    A = A * (1 - .62 * sh)[..., None]
    sc = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(sc)
    rng = random.Random(seed)
    for _ in range(60):
        x, y, a, n = rng.uniform(0, W), rng.uniform(0, H), rng.gauss(-.35, .35), rng.uniform(10, 90) * K
        d.line([(x, y), (x + math.cos(a) * n, y + math.sin(a) * n)], fill=rng.randint(24, 90), width=rng.choice((1, 1, 2)))
    A = A + (np.asarray(sc, np.float32) / 255 * (1 - .7 * cl))[..., None] * 90
    A = A * (1 - .20 * edge)[..., None]
    A = A * (1 - .30 * cl)[..., None]
    im = Image.fromarray(np.uint8(np.clip(A, 0, 255)), "RGB").convert("RGBA")
    rel = Image.fromarray(np.uint8(np.clip(108 + 46 * hgt + 14 * (r2 - .5) * rust, 0, 255)))
    return im, rel


def blur_big(a, r):
    """A wide blur, done small."""
    q = max(1, int(r / 6))
    im = Image.fromarray(np.uint8(np.clip(a, 0, 1) * 255))
    s = im.resize((max(1, im.width // q), max(1, im.height // q)), Image.BOX).filter(ImageFilter.GaussianBlur(r / q))
    return np.asarray(s.resize(im.size, Image.BICUBIC), np.float32) / 255


def lay_ruin(pr, rect, **kw):
    art, rel = ruin(rect, **kw)
    m = slabmask(rect, 0, 24).crop((rect[0] * K, rect[1] * K, (rect[0] + rect[2]) * K, (rect[1] + rect[3]) * K))
    art.putalpha(m)
    pr.paste(art, rect[0], rect[1])
    if pr.relief is None:
        pr.relief = Image.new("L", pr.im.size, 128)
    pr.relief.paste(rel, (rect[0] * K, rect[1] * K), m)


def neon(pr, fn, col, blur=3.4, op=.8):
    """fn(d, colour) drawn as a lit tube: halo, colour, pale core is up to fn's own ink."""
    with pr.layer(opacity=op, blur=blur) as d:
        fn(d, col + (255,))
    with pr.layer(opacity=op * .45, blur=blur * 3) as d:
        fn(d, col + (255,))


def neon_text(pr, xy, s, size, col, angle=0, track=2.4, font=SEMI):
    pr2 = Image.new("RGBA", pr.im.size, (0, 0, 0, 0))
    keep, texts = pr.im, len(pr.texts)
    pr.im = pr2
    pr.text(xy, s, font, size, col, track=track, angle=angle)
    pr.im = keep
    del pr.texts[texts:]
    for r, op in ((2.0, .75), (6.0, .55)):
        g = pr2.filter(ImageFilter.GaussianBlur(r * K))
        g.putalpha(g.getchannel("A").point(lambda v, op=op: min(255, int(v * 1.6 * op))))
        pr.im.alpha_composite(g)
    pr.text(xy, s, font, size, tuple(int(v + (255 - v) * .42) for v in col), track=track, angle=angle)


def lights(pr, dots):
    for x, y, r, col in dots:
        with pr.layer(opacity=.75, blur=r * 1.5) as d:
            d.ellipse([x - r * 2, y - r * 2, x + r * 2, y + r * 2], fill=col + (255,))
        pr.d.ellipse([x - r, y - r, x + r, y + r], fill=col)
        pr.d.ellipse([x - r * .6, y - r * .7, x + r * .3, y + r * .2], fill=tuple(int(v + (255 - v) * .75) for v in col))


def creeper(cv, pts, w0, w1, seed, gap=17, size=(17, 28), thorns=True, skip=()):
    """A vine with leaves on both sides and thorns."""
    rng = random.Random(seed)
    path = cv.stem(pts, w0, w1, sk.VINE, seed, lift=2.6, knots=False)
    acc, side = 0.0, 1
    leaves = []
    for a, b in zip(path, path[1:]):
        acc += math.hypot(b[0] - a[0], b[1] - a[1])
        if acc >= gap:
            acc = rng.uniform(-4, 3)
            side = -side
            if any(q[0] < b[0] < q[2] and q[1] < b[1] < q[3] for q in skip):
                continue
            leaves.append((b[0], b[1], math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) + side * rng.uniform(38, 78)))
            if thorns and rng.random() < .5:
                t = math.radians(leaves[-1][2] - side * 120)
                n = (math.cos(t), math.sin(t))
                d = ImageDraw.Draw(cv.im)
                d.polygon([((b[0] - n[1] * 1.6) * K, (b[1] + n[0] * 1.6) * K), ((b[0] + n[1] * 1.6) * K, (b[1] - n[0] * 1.6) * K), ((b[0] + n[0] * 7) * K, (b[1] + n[1] * 7) * K)], fill=(66, 104, 66, 255))
    for x, y, a in leaves:
        cv.put(sk.sprite("leaf", rng.randint(0, 4), sk.ROT), x, y, rng.uniform(*size), a, anchor=(.03, .5), lift=2.0)
    return path


def rivet(pr, x, y, r=5):
    with pr.layer(opacity=.6, blur=1.4) as d:
        d.ellipse([x - r, y - r + 1.6, x + r + 1.6, y + r + 2.6], fill=(0, 0, 0, 255))
    pr.d.ellipse([x - r, y - r, x + r, y + r], fill=(76, 66, 62))
    pr.d.ellipse([x - r * .78, y - r * .82, x + r * .42, y + r * .34], fill=(134, 122, 114))
    pr.raise_mask(pagemask(lambda d: d.ellipse([x - r, y - r, x + r, y + r], fill=255)), 90)


def plate(pr, x0, y0, x1, y1, op=.74, r=6):
    with pr.layer(opacity=op, blur=1.0) as d:
        d.rounded_rectangle([x0, y0, x1, y1], radius=r, fill=(12, 12, 15, 255))


def hazard(pr, x0, y0, x1, y1, seed):
    """Worn yellow-and-black tape."""
    m = pagemask(lambda d: d.rectangle([x0, y0, x1, y1], fill=255))
    b = m.getbbox()
    n = sk.noise(b[2] - b[0], b[3] - b[1], 16 * K, seed, 4)
    worn = Image.fromarray(np.uint8(np.clip((n - .34) * 14, 0, 1) * 235))
    m.paste(ImageChops.multiply(m.crop(b), worn), b[:2])
    with pr.layer(opacity=.88, mask=m) as d:
        d.rectangle([x0, y0, x1, y1], fill=(20, 19, 20, 255))
        s = y1 - y0
        x = x0 - s
        while x < x1 + s:
            d.polygon([(x, y1), (x + s, y0), (x + s * 2, y0), (x + s, y1)], fill=(204, 158, 48, 255))
            x += s * 2


def twisted_pedal(pr):
    calm = [(x - 60, y + NAME_DY - 12, x + 60, y + WIN_DY + 15) for x in (CA, CB) for y in ROWS] + [(180, 262, 452, 400), (CA + 32, 510, CA + 104, 580), (CB - 104, 510, CB - 32, 580), (212, 440, 420, 612)]
    lay_ruin(pr, FACE, seed=21, pink=.60, calm=calm)
    for x, y in ((28, 25), (604, 25), (28, 603), (604, 603)):
        rivet(pr, x, y)
    cx, cy, r = YY
    disc = pagemask(lambda d: d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=255))
    dark, eye_l, eye_d = yy_half(cx, cy, r, 28)
    dark = ImageChops.multiply(dark, disc)
    with pr.layer(opacity=.8, blur=7) as d:
        d.ellipse([cx - r - 5, cy - r - 1, cx + r + 7, cy + r + 13], fill=(0, 0, 0, 255))
    # the pale half: what enamel is left on it, stained; the dark half: a hole into the night with the current still in it
    n = int(2 * r) + 8
    art, _ = ruin((0, 0, n, n), seed=66, pink=1.25)
    page = Image.new("RGBA", pr.im.size, (0, 0, 0, 0))
    page.paste(art, (int((cx - n / 2) * K), int((cy - n / 2) * K)))
    page.putalpha(disc)
    pr.im.alpha_composite(page)
    pr.im.alpha_composite(radial(dark, cx - r * .3, cy + r * .2, r * 1.2, (26, 34, 40), (7, 8, 12)))
    inner = ImageChops.multiply(dark, ImageChops.invert(dark.filter(ImageFilter.GaussianBlur(3 * K))))
    g = Image.new("RGBA", pr.im.size, MAGENTA + (0,))
    g.putalpha(inner.filter(ImageFilter.GaussianBlur(1.2 * K)).point(lambda v: min(255, int(v * 1.5))))
    pr.im.alpha_composite(g)
    with pr.layer(foil=True) as d:
        d.ellipse([cx - r - 3, cy - r - 3, cx + r + 3, cy + r + 3], outline=(122, 92, 80, 255), width=4.6)
    pr.d.ellipse([eye_l[0] - 11, eye_l[1] - 11, eye_l[0] + 11, eye_l[1] + 11], fill=(10, 10, 14))
    lights(pr, [(eye_l[0], eye_l[1], 4.2, CYAN)])
    cv = sk.Canvas(pr.im.size, K, shadow=(0, 0, 0), strength=.72)
    cv.put(sk.sprite("flower", 3, sk.GHOST), eye_d[0], eye_d[1], 30, 12, lift=1.4)
    # the same branch line as on the pink side: now it is the vine
    main = [(184, 398), (188, 340), (202, 286), (208, 232), (222, 190), (262, 172), (312, 178), (362, 158), (398, 116), (420, 72), (452, 34)]
    side = [(204, 236), (186, 190), (190, 140), (206, 98), (238, 58), (262, 26)]
    low = [(362, 158), (400, 172), (432, 206), (446, 254), (438, 300), (452, 350), (444, 404)]
    creeper(cv, side, 5.0, 1.8, 5, 17)
    creeper(cv, low, 5.4, 1.8, 8, 18)
    creeper(cv, main, 9.5, 2.4, 2, 16, (19, 31))
    for a, z in ((20, 17), (-165, 24), (150, 19), (-120, 14)):             # leaves where it comes out of the steel
        cv.put(sk.sprite("leaf", z % 5, sk.ROT), 184, 394, z, a, anchor=(.03, .5), lift=2.0)
    creeper(cv, [(236, 214), (250, 236), (282, 240), (318, 232), (352, 238), (386, 226), (404, 200)], 3.6, 1.6, 14, 22, (13, 20))
    pr.im.alpha_composite(clip_to(cv.im, slabmask(FACE)))
    lights(pr, [(404, 104, 3.6, MAGENTA), (212, 222, 3.2, CYAN), (246, 52, 2.8, MAGENTA), (440, 232, 3.0, ACID), (330, 236, 2.4, CYAN), (186, 336, 2.4, ACID)])
    # the name, signal split
    lines, xh, y, dy, off = ("twisted", "habits"), 29, 314, 62, (0, 6)
    page, small, b, dots = word_art(pr, lines, xh, CX, y, dy, BONE, (12, 10, 14), (0, 0, 0), offs=off, drop=(1.0, 2.0))
    for ox, col in ((-2.0, CYAN), (2.0, MAGENTA)):
        g = Image.new("RGBA", small.size, col + (0,))
        g.putalpha(small.filter(ImageFilter.GaussianBlur(1.0 * K)).point(lambda v: int(v * .55)))
        pr.im.alpha_composite(g, (int(b[0] + ox * K), b[1]))
        pr.im.paste(col + (255,), (int(b[0] + ox * K), b[1]), small)
    bone = small.copy()
    worn = np.asarray(bone, np.float32) * np.clip((sk.noise(bone.width, bone.height, 10 * K, 5, 5, .65) - .10) * 9, .25, 1)
    pr.im.paste(BONE + (255,), (b[0], b[1]), Image.fromarray(np.uint8(worn)))
    for x, yq in dots:
        lights(pr, [(x, yq, 4.0, MAGENTA if yq < y else CYAN)])
    for x, names in ((CA, ("LO CUT", "HI CUT", "RESO", "SWAY")), (CB, ("CODEC", "CRUSH", "SHARP", "GLASS"))):
        for yq, nme in zip(ROWS, names):
            plate(pr, x - 45, yq + NAME_DY - 11, x + 45, yq + NAME_DY + 11, .80)
            pr.text((x, yq + NAME_DY), nme, SEMI, 19.5, BONE, track=1.8)
    for s, nme in ((CA + LED_DX, "TWISTED"), (CB - LED_DX, "ENGAGE")):
        w = stomp3d.text_width(SEMI, 18, nme, 1.0)
        plate(pr, s - w / 2 - 5, FNAME_Y - 11, s + w / 2 + 5, FNAME_Y + 11, .80)
        pr.text((s, FNAME_Y), nme, SEMI, 18, BONE, track=1.0)
    plate(pr, CX - 104, 428, CX + 104, 498, .66, 9)
    pr.text((CX, 443), "WET ONLY", SEMI, 19, ACID, track=3)
    pr.text((CX, 464), "LH-2", SEMI, 18, BONE, track=3)
    pr.text((CX, 485), "THE OVERGROWN SIDE", SEMI, 18, BONE, track=1.6)
    plate(pr, CX - 62, 517, CX + 62, 555, .60, 9)
    pr.mark(gc_mark, CX, 536, 104, (240, 160, 190))
    hazard(pr, CX - 108, 580, CX + 108, 594, 9)


def twisted_panel(pr, sc):
    calm = [(668, 344, 1262, 520), (668, 520, 1090, 612)]
    lay_ruin(pr, HID, seed=48, pink=.50, calm=calm)
    for x, y in ((676, 24), (1252, 24), (676, 604), (1252, 604)):
        rivet(pr, x, y)
    x0, y0, x1, y1 = TERM
    pr.relief.paste(128, tuple(v * K for v in (x0 - 4, y0 - 4, x1 + 4, y1 + 4)))      # smooth glass
    m = glass(pr, TERM, (4, 14, 10), (12, 44, 30), 14)
    lines = [("LH-2 // THE OVERGROWN SIDE", None), ("RETURN", "filters only the hall"), ("CODEC", "starved, stuck, dropped"), ("CRUSH", "rate and bits together"),
             ("SHARP", "lift, push, glass"), ("GLASS", "the note that rings"), ("WET > CRUSH > CODEC >", 0), ("HALL + RETURN > SHARP > OUT", 0)]
    keep = pr.im
    pr.im = Image.new("RGBA", keep.size, (0, 0, 0, 0))
    y = y0 + 28
    for a, b in lines:
        if b is None:
            pr.text((x0 + 26, y), a, SEMI, 22, (200, 255, 220), track=1.6, anchor="lm")
            y += 40
        elif b == 0:
            y += 10 if a.startswith("WET") else 0
            pr.text((x0 + 26, y), a, SEMI, 20, (104, 212, 146), track=1.0, anchor="lm")
            y += 28
        else:
            pr.text((x0 + 26, y), a, SEMI, 20.5, (190, 255, 214), track=1.2, anchor="lm")
            pr.text((x0 + 128, y), b, MED, 20.5, PHOS, track=.6, anchor="lm")
            y += 29
    ImageDraw.Draw(pr.im).rectangle([(x0 + 310) * K, (y - 37) * K, (x0 + 320) * K, (y - 19) * K], fill=PHOS + (255,))
    # a scope trace on the right: the hall ringing out
    d = stomp3d.ScaledDraw(pr.im)
    gx0, gx1, gy = x0 + 372, x1 - 24, (y0 + y1) / 2 + 12
    for i in range(7):
        gx = gx0 + (gx1 - gx0) * i / 6
        d.line([(gx, gy - 86), (gx, gy + 86)], fill=(40, 104, 70), width=.8, caps=False)
    for i in range(7):
        q = gy - 86 + 172 * i / 6
        d.line([(gx0, q), (gx1, q)], fill=(40, 104, 70), width=.8, caps=False)
    pts = [(gx0 + (gx1 - gx0) * t / 300, gy - 78 * math.exp(-t / 105) * math.sin(t * .30) * (1 + .25 * math.sin(t * 1.7) * (t > 90))) for t in range(301)]
    d.line(pts, fill=(196, 255, 216), width=2.0)
    ink = pr.im
    pr.im = keep
    for r, op in ((1.6, .8), (6, .55)):
        g = ink.filter(ImageFilter.GaussianBlur(r * K))
        g.putalpha(g.getchannel("A").point(lambda v, op=op: int(v * op)))
        pr.im.alpha_composite(g)
    pr.im.alpha_composite(ink)
    with pr.layer(opacity=.20, mask=m) as d:
        for i in range(int(y0), int(y1), 3):
            d.line([(x0, i), (x1, i)], fill=(0, 0, 0, 255), width=1, caps=False)
    shine(pr, m, TERM, .06)
    with pr.layer(opacity=.5) as d:                                       # the crack
        for q in (((1238, 246), (1204, 262), (1184, 292), (1150, 306), (1130, 328)), ((1204, 262), (1172, 258), (1150, 240)), ((1184, 292), (1206, 312), (1212, 328))):
            d.line(list(q), fill=(214, 255, 232, 255), width=.9)
    sc.screen((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0, y1 - y0, (92, 88, 78), metal=.15, bezel=9, height=.11, radius=15, rough=.55)
    # the two halves of the pedal, as signs
    hazard(pr, 690, 348, 1238, 361, 4)
    for cx, a, b, col in ((819, "THE RETURN", "THE REVERB'S WET FILTER", CYAN), (1101, "THE GROWTH", "ON THE WET, AFTER THE REPEATS", MAGENTA)):
        plate(pr, cx - 137 - (cx > 1000) * 2, 376, cx + 137 + (cx > 1000) * 2, 442, .80, 8)
        neon_text(pr, (cx, 396), a, 25, col, track=3.6)
        pr.text((cx, 424), b, SEMI, 17.5, BONE, track=.8)
    plate(pr, 682, 456, 1024, 538, .80, 8)
    pr.text((702, 475), "NEW SOUND COMES FROM", SEMI, 19, BONE, track=2.2, anchor="lm")
    pr.text((702, 498), "THE LOST OVERGROWN", SEMI, 19, ACID, track=2.2, anchor="lm")
    pr.text((702, 521), "WET ONLY: THE ECHOES ARE LEFT ALONE", SEMI, 17.5, BONE, track=.7, anchor="lm")
    slots = [(700 + i * 21, 558, 709 + i * 21, 598) for i in range(14)]     # a cooling grille
    for a, b, c, e in slots:
        pr.d.rounded_rectangle([a - .8, b - .2, c + 1.6, e + 1.6], radius=5, fill=(112, 98, 90))
        pr.d.rounded_rectangle([a, b, c, e], radius=4.5, fill=(7, 7, 9))
    pr.raise_mask(pagemask(lambda d: [d.rounded_rectangle(list(q), radius=4.5, fill=255) for q in slots]), -80)
    # out of the crack in the plate, one blossom that came through
    cv = sk.Canvas(pr.im.size, K, shadow=(0, 0, 0), strength=.72)
    creeper(cv, [(1266, 616), (1240, 590), (1200, 584), (1160, 566), (1130, 536), (1096, 524), (1060, 536), (1030, 566)], 9, 2.4, 41, 17, (20, 32))
    creeper(cv, [(1200, 584), (1210, 548), (1236, 520), (1244, 486), (1258, 452), (1254, 408), (1263, 366)], 5.4, 1.8, 44, 20, (12, 19))
    creeper(cv, [(1130, 536), (1138, 504), (1164, 482), (1168, 462)], 3.8, 1.8, 47, 18, (14, 22))
    cv.put(sk.sprite("flower", 6, sk.LIGHT), 1160, 512, 62, 20, lift=3.2)
    cv.put(sk.sprite("bud", 2, sk.LIGHT), 1216, 532, 26, 30, anchor=(.5, .72), lift=1.6)
    loose(cv, [(1072, 588), (1110, 602), (1036, 596)], 3, (11, 15))
    pr.im.alpha_composite(clip_to(cv.im, slabmask(HID)))
    lights(pr, [(1066, 540, 3.0, CYAN), (1240, 482, 3.2, MAGENTA), (1206, 586, 3.4, ACID), (1257, 398, 2.6, CYAN)])


# --- the scenes ---------------------------------------------------------------------------------------------------------
def build(widgets, page):
    lost = page == "lost"
    if lost:
        col = dict(color=PINK, color2=PINK_LO, finish="satin", finish_opts=dict(coat=.55, rough=.38))
        pan = dict(color=IVORY, color2=IVORY_LO, finish="satin")
        st = {"cap": dict(shape="dome", height=.29, skirt=(238, 224, 212), cap_color=(252, 244, 236), cap=.74, coat=.9, rough=.22, flutes=44, collar=True, collar_color=(206, 146, 136))}
    else:
        col = dict(color=(58, 46, 44), color2=(44, 36, 36), finish="satin", ink_glow=.10)
        pan = dict(color=(52, 44, 44), color2=(40, 36, 38), finish="satin", ink_glow=.10)
        st = {n: dict(shape="dome", height=.29, skirt=(58, 46, 42), cap_color=(24, 24, 27), cap=.74, coat=.35, rough=.42, flutes=44, collar=True, collar_color=(128, 84, 62)) for n in ("cy", "mg")}
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=26, jacks=[[-1, 330], [-1, 440], [1, 330], [1, 440]], dips=[[160, 300], [330, 470]], **col),
               dict(id="hid", rect=list(HID), height=.42, radius=22, **pan)],
        styles=st)
    pr = sc.print
    if lost:
        lost_pedal(pr)
        lost_panel(pr, sc)
        window, rim = WIN_C, lambda w: WIN_RIM
    else:
        twisted_pedal(pr)
        twisted_panel(pr, sc)
        window, rim = (6, 9, 12), lambda w: (40, 122, 118) if w.get("style") == "cy" else (134, 46, 98)
    skin.scene(sc, [w for w in widgets if w["kind"] != "film"], SEMI, window=window, rim=rim)
    return sc

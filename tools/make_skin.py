#!/usr/bin/env python3
"""Lost Habits skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Yin and yang: the pink side is a real pedal, the Twisted side is the same pedal long after. Four tabs (function keys). Every page
but BENT is laid out in vertical Q-Link columns of four, read top to bottom (the Key 61's four Q-Link knobs are a column):
  LOST     (3D, tools/face3d.py) pearl-pink pedal: TIME / REPEATS / REACH / MIX left, SKIP / REVERSE / STICK / LOSS right, the
           cherry branch, the name and the MODE toggle between them, HOLD and ENGAGE. Ivory panel: SLICE / WARP / SPACE / TONE,
           LEVEL / HEADS / SPREAD / SYNC, and a screen that shows the heads that run and what each MODE does.
  XY       (flat) the XY pad as the place where the two sides meet; right: X / Y / ORBIT / DEPTH, XY MODE, memory MODE, HOLD / ENGAGE.
  TWISTED  (3D) the same box rusted and overgrown: LO CUT / HI CUT / RESO / SWAY (THE RETURN) left, CODEC / CRUSH / SHARP / GLASS
           (THE GROWTH) right, TWISTED and ENGAGE; on the panel a terminal that still runs.
  BENT     the circuit-bent board (tools/bent_board.py + tools/bent_spec.py): two Q-Link rows, as before.

The 3D pages are baked by tools/stomp3d/bake.py --page=lost|twisted; everything else is drawn here (tools/hardware.py,
tools/garden.py). One layout table per tab drives both TUI.json and the previews (text is approximate: the MPC draws values in
Titillium Web). No MenuOverlay (it draws blank on the MPC): every choice is a toggle with touch legends; knobs open the KnobOverlay
on a double tap.

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import argparse
import json
import math
import os
import shutil
import sys

import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
from skin_kit import (FONT_SEMI, FONT_MED, BODY_HI, BODY_LO, BODY, PRINT, PRINT_SOFT,  # noqa: E402
                      HID_TOP, HID_BOT, HID_LINE, HID_TEXT, HID_PILL, BACK_TOP, BACK_BOT, RED_LED, ICE_LED, W, HT,
                      font, mont, rgba, argb, mix, tracked, gc_mark, rotated_text, downsample, gradient, comp,
                      toggle_strip, led_strip, legend_button, knob_ticks, memory_map, label,
                      focus_child, lever_cell, frame)
import hardware as hw   # noqa: E402  lit knobs, footswitches, enclosures, the yin-yang badge
import garden      # noqa: E402  blossoms, vines, petals
import wasteland as wl  # noqa: E402  the Twisted side
import face3d      # noqa: E402  the LOST and TWISTED pages as 3D scenes (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402  (also registers the rose mask and the goldfish with bent_board)

NAME = "Lost Habits"

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/LostHabits.cpp (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Time", "Repeats", "Reach", "Mix", "Skip", "Reverse", "Stick", "Loss",
          "Slice", "Warp", "Space", "Tone", "Mode", "Heads", "Spread", "Sync", "Hold", "Engage",
          "XY X", "XY Y", "Orbit", "XY Depth", "XY Mode",
          "Bit Rot", "Addr Jump", "Wow", "Ghost", "Starve", "Cross", "RAM", "Bend",
          "Lo Cut", "Hi Cut", "Reso", "Sway", "Codec", "Crush", "Sharp", "Glass", "Twisted"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Mode": ["Echo", "Wander", "Scatter"], "Heads": ["1", "2", "3"], "XY Mode": ["Drift", "Scrub", "Tangle"],
           "RAM": ["16", "12", "8"]}
BOOLS = ["Spread", "Sync", "Hold", "Engage", "Bend", "Twisted"]
RANGES = {"Level": (-12.0, 12.0, False), "Time": (0.03, 3.0, True), "Slice": (0.02, 1.5, True),
          "Tone": (-100.0, 100.0, False), "Lo Cut": (20.0, 2000.0, True), "Hi Cut": (400.0, 20000.0, True),
          "Glass": (0.0, 48.0, False)}   # else 0..100


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Geometry. Two panels side by side; each holds two Q-Link columns of four cells. A cell is a knob (or a lever) on
# the left with its printed name and its value to the right, so four fit under each other on the 628 px page.
# ------------------------------------------------------------------------------------------------------------------
FACE_X, HID_X, PANEL_W, PANEL_Y, PANEL_H = 10, 658, 612, 6, 616
ROWS_Y = [62, 162, 262, 362]     # cell centres, top to bottom
KNOB_S = 80
CELL_W, CELL_H = 226, 94
KX = 56                          # knob centre from the cell's left edge
NAME_X, PILL_X, PILL_W, VAL_H = 112, 110, 100, 24
QPAD = 8
LEG_Y, LEG_H = 498, 28
LED_Y, LED = 488, 56
FS_Y, FS = 554, 88
RULE_Y = 426

# XY tab
PAD_X, PAD_Y, PAD_W, PAD_H = 22, 18, 596, 592
PUCK = 64
XY_COL = HID_X + 22
XY_CX = HID_X + 430              # centre of the legends beside the column

# The pink side's inks
WHITE = (255, 251, 249)
ROSE = (244, 150, 184)
# XY pad: where the two sides meet
PAD_TOP, PAD_BOT = (46, 24, 44), (30, 12, 28)
PAD_TEXT = (255, 236, 244)
# Twisted: steel, rust, bone print; cyan for THE RETURN, magenta for THE GROWTH
BONE = wl.BONE
CYAN, MAGENTA = wl.CYAN, wl.MAGENTA
TW_VAL_A, TW_VAL_B = (170, 255, 244), (255, 184, 224)
ROSE_LED = (255, 112, 164)


# ------------------------------------------------------------------------------------------------------------------
# Layout tables
# ------------------------------------------------------------------------------------------------------------------
def kw(p, x0, row, strip, vcol, group, bipolar=False):
    """group: 'face' (the pink pedal), 'hid' (the ivory panel) or 'tw' (the Twisted side)."""
    return dict(kind="knob", param=p, x0=x0, cy=ROWS_Y[row], size=KNOB_S, strip=strip, vcol=vcol, group=group,
                accent=BONE if group == "tw" else PRINT, bipolar=bipolar)


def legends(param, texts, x, y, lw, h, fg, pill, on_text, size, prefix, vertical=False, gap=0):
    out = []
    n = len(texts)
    for k, t in enumerate(texts):
        out.append(dict(kind="legend", param=param, idx=k, n=n, x=int(x + (0 if vertical else k * lw)),
                        y=int(y + (k * (h + gap) if vertical else 0)), w=lw, h=h,
                        img="%s_%d" % (prefix, k), text=t, fg=fg, pill=pill, on_text=on_text, size=size))
    return out


def footswitches(xs, params, strips, led_y=LED_Y, fs_y=FS_Y, img="stomp"):
    wg = []
    for x, p, strip in zip(xs, params, strips):
        wg.append(dict(kind="led", param=p, cx=x, cy=led_y, size=LED, strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=fs_y, size=FS, img=img))
    return wg


def xy_widgets():
    wg = [dict(kind="caption", param="XY Mode", strip="xy_captions.png", frames=3),
          dict(kind="xypad", param="XY X", x=PAD_X, y=PAD_Y, w=PAD_W, h=PAD_H)]
    for row, p in enumerate(("XY X", "XY Y", "Orbit", "XY Depth")):
        wg.append(kw(p, XY_COL, row, "knob_hidden.png", HID_TEXT, "hid"))
    wg += legends("XY Mode", ("DRIFT", "SCRUB", "TANGLE"), XY_CX - 75, 52, 150, 36, PRINT, HID_PILL, WHITE, 19,
                  "lg_xymode", vertical=True, gap=4)
    wg += legends("Mode", ("ECHO", "WANDER", "SCATTER"), XY_CX - 75, 276, 150, 36, PRINT, HID_PILL, WHITE, 18,
                  "lg_mode_xy", vertical=True, gap=4)
    wg += footswitches((XY_CX - 84, XY_CX + 84), ("Hold", "Engage"), ("led_hold.png", "led_engage.png"))
    return wg


def col_rect(x0, rows=None, cw=None, ch=None):
    rows = rows or ROWS_Y
    cw, ch = cw or CELL_W, ch or CELL_H
    return "%d %d %d %d" % (x0 - QPAD, rows[0] - ch // 2 - QPAD, cw + 2 * QPAD, rows[3] - rows[0] + ch + 2 * QPAD)


LOST_COLS = [["Time", "Repeats", "Reach", "Mix"], ["Skip", "Reverse", "Stick", "Loss"],
             ["Slice", "Warp", "Space", "Tone"], ["Level", "Heads", "Spread", "Sync"]]
XY_COLS = [["XY X", "XY Y", "Orbit", "XY Depth"]]
XY_RECTS = [col_rect(XY_COL)]
TW_COLS = [["Lo Cut", "Hi Cut", "Reso", "Sway"], ["Codec", "Crush", "Sharp", "Glass"]]


def bbox(wd):
    k = wd["kind"]
    if k == "knob":
        cw_, ch_ = wd.get("cw", CELL_W), wd.get("ch", CELL_H)
        return (wd["x0"], wd["cy"] - ch_ // 2, wd["x0"] + cw_, wd["cy"] + ch_ // 2)
    if k in ("lever", "stomp", "led"):
        s = wd["size"]
        return (wd["cx"] - s // 2, wd["cy"] - s // 2, wd["cx"] + s // 2, wd["cy"] + s // 2)
    if k in ("legend", "xypad"):
        return (wd["x"], wd["y"], wd["x"] + wd["w"], wd["y"] + wd["h"])
    return None


def check_layout(widgets, rects, cols, tab):
    """Q-Link frames must enclose their column cleanly; nothing may overlap or leave the page."""
    errs = []
    boxes = [(wd, bbox(wd)) for wd in widgets if bbox(wd)]
    for wd, b in boxes:
        if b[0] < 0 or b[1] < 0 or b[2] > W or b[3] > HT:
            errs.append("%s: %s leaves the page %s" % (tab, wd["param"], b))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            (a, ba), (c, bc) = boxes[i], boxes[j]
            if {a["kind"], c["kind"]} == {"led", "stomp"}:
                continue
            if ba[0] < bc[2] and bc[0] < ba[2] and ba[1] < bc[3] and bc[1] < ba[3]:
                errs.append("%s: %s (%s) overlaps %s (%s)" % (tab, a["param"], a["kind"], c["param"], c["kind"]))
    for rect, col in zip(rects, cols):
        x, y, w, h = map(int, rect.split())
        if h <= w:
            errs.append("%s: the Q-Link frame %s is not a column" % (tab, rect))
        for wd, b in boxes:
            inside = b[0] >= x and b[1] >= y and b[2] <= x + w and b[3] <= y + h
            crosses = b[0] < x + w and x < b[2] and b[1] < y + h and y < b[3]
            if wd["param"] in col and wd["kind"] in ("knob", "lever", "legend") and not inside:
                errs.append("%s: %s is not inside its Q-Link frame" % (tab, wd["param"]))
            if crosses and not inside:
                errs.append("%s: the Q-Link frame %s cuts %s (%s)" % (tab, rect, wd["param"], wd["kind"]))
    if errs:
        sys.exit("make_skin: layout check failed:\n  " + "\n  ".join(errs))


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
SLOT_HID = dict(fill=(246, 230, 232), dark=(110, 40, 76, 90), light=(255, 255, 255, 200))
KNOB_DY = -2                      # the lit knob sits 2 px above its sprite's centre (room for its shadow)


def print_cells(im, widgets, names, fnt, name_col, tick_col, slot, track=0.8):
    """The printed part of every knob cell: the tick ring, the name, and the value's slot (an Image under a value
    label was not drawn on the MPC, so the slot is part of the background). slot: one style, or a function of the
    widget."""
    d = ImageDraw.Draw(im, "RGBA")
    for wd in widgets:
        if wd["kind"] != "knob":
            continue
        x0, cy = wd["x0"], wd["cy"]
        kx_, nx_, px_, pw_ = wd.get("kx", KX), wd.get("name_x", NAME_X), wd.get("pill_x", PILL_X), wd.get("pill_w", PILL_W)
        knob_ticks(d, x0 + kx_, cy + KNOB_DY, wd["size"], tick_col, r_in=1, r_out=6)
        tracked(d, (x0 + nx_, cy - 17), names.get(wd["param"], wd["param"].upper()), fnt, name_col, track=track, anchor="lm")
        st = slot(wd) if callable(slot) else slot
        hw.slot(d, [x0 + px_, cy + 3, x0 + px_ + pw_, cy + 3 + VAL_H], **st)


def avoid_boxes(widgets, extra=()):
    return [bbox(wd) for wd in widgets if bbox(wd)] + list(extra)


def table():
    """The pale table the pink side stands on: lit from the upper left, falling off to the lower right."""
    yy, xx = np.mgrid[0:HT, 0:W].astype(np.float32)
    t = np.clip((xx / W) * 0.35 + (yy / HT) * 0.65, 0, 1)[..., None]
    arr = np.asarray(BACK_TOP, np.float32) * (1 - t) + np.asarray(BACK_BOT, np.float32) * t
    return Image.fromarray(np.uint8(np.clip(arr + 0.5, 0, 255)))


def face_mask(x0, y0, w, h, inset=8, radius=30):
    m = Image.new("L", (W, HT), 0)
    ImageDraw.Draw(m).rounded_rectangle([x0 + inset, y0 + inset, x0 + w - 1 - inset, y0 + h - 1 - inset],
                                        radius=max(2, radius - inset), fill=255)
    return m


def lay_on(im, lyr, clip=None, alpha=1.0):
    """Lay a garden layer (2x) or a page-size RGBA on the RGB page, optionally only where `clip` (L) is set."""
    small = lyr if lyr.size == im.size else lyr.resize(im.size, Image.LANCZOS)
    if clip is not None or alpha != 1.0:
        a = small.getchannel("A")
        if clip is not None:
            a = ImageChops.multiply(a, clip)
        if alpha != 1.0:
            a = a.point(lambda v: int(v * alpha))
        small = small.copy()
        small.putalpha(a)
    im.paste(small, (0, 0), small)


def enamel(w, h, top, bot, seed, amount=3.0):
    """Painted metal: a top-to-bottom gradient with the faintest orange-peel in it."""
    t = np.linspace(0.0, 1.0, h, dtype=np.float32)[:, None, None]
    A = np.asarray(top, np.float32) * (1 - t) + np.asarray(bot, np.float32) * t
    A = np.broadcast_to(A, (h, w, 3)).copy()
    return A + ((hw.fbm(w, h, seed, scale=90, octaves=3) - 0.5) * amount)[..., None]


def ivory_panel(im, seed=4):
    """The outboard panel of the pink side: ivory enamel, the same blossoms as a whisper of rose."""
    hw.enclosure(im, HID_X, PANEL_Y, PANEL_W, PANEL_H, enamel(PANEL_W, PANEL_H, HID_TOP, HID_BOT, seed, 2.0),
                 gloss=0.16, shadow=120, shadow_col=(96, 60, 76), sheen=0.02)
    clip = face_mask(HID_X, PANEL_Y, PANEL_W, PANEL_H)
    ink = {k_: (240, 196, 212) for k_ in garden.TONE}
    lay_on(im, garden.tone_print((W, HT), (HID_X, PANEL_Y, HID_X + PANEL_W, PANEL_Y + PANEL_H), ink, seed=seed + 20,
                                 count=20, r=(34, 62), alpha=64), clip)
    return clip


def badge(im, cx, cy, size=40, **kw_):
    b = hw.yinyang(size, **kw_)
    im.paste(b, (int(cx - size // 2), int(cy - size // 2)), b)


XY_TEXT = {   # per XY MODE: (title, x caption, y caption, two lines of help)
    0: ("DRIFT", "NOW  >  FURTHER BACK", "CALM  >  CHAOS",
        "X: the heads reach further back", "Y: more skipping, reversing, loss"),
    1: ("SCRUB", "NOW  >  AS FAR BACK AS REACH", "2x BACK  <  STOP  >  2x FWD",
        "X: where head 1 reads", "Y: its speed (centre: a frozen loop)"),
    2: ("TANGLE", "LONG SLICES  >  TINY SLICES", "FORWARDS  <  KNOBS  >  BACKWARDS",
        "X: slice size (with STICK: ratchets)", "Y: direction of every slice"),
}
XY_HELP_Y = (190, 212)


def draw_xy_tab(widgets):
    im = table()
    # the pad: the memory as a dark field. The near, calm corner still has the pink in it; the far corner is cold.
    pw, ph = PAD_W + 12, PAD_H + 12
    yy, xx = np.mgrid[0:ph, 0:pw].astype(np.float32)
    t = (yy / ph)[..., None]
    A = np.asarray(PAD_TOP, np.float32) * (1 - t) + np.asarray(PAD_BOT, np.float32) * t
    warm = np.exp(-((xx / pw) ** 2 + ((ph - yy) / ph) ** 2) / 0.30)[..., None]
    cold = np.exp(-(((pw - xx) / pw) ** 2 + (yy / ph) ** 2) / 0.30)[..., None]
    A = A + warm * np.array((150, 46, 92), np.float32) + cold * np.array((-22, 46, 46), np.float32)
    hw.enclosure(im, PAD_X - 6, PAD_Y - 6, pw, ph, A, radius=22, bevel=7, height=-5, gloss=0.1, shadow=120,
                 shadow_col=(96, 60, 76))
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(1, 8):
        x = PAD_X + PAD_W * k / 8
        y = PAD_Y + PAD_H * k / 8
        a = 80 if k == 4 else 30
        d.line([(x, PAD_Y + 10), (x, PAD_Y + PAD_H - 10)], fill=rgba(ROSE, a), width=1)
        d.line([(PAD_X + 10, y), (PAD_X + PAD_W - 10, y)], fill=rgba(ROSE, a), width=1)
    rng = np.random.default_rng(3)
    env = np.convolve(rng.random(240), np.ones(9) / 9, mode="same")
    for i in range(240):
        x = PAD_X + 40 + (PAD_W - 56) * i / 239
        a = 10 + 70 * env[i] * (0.4 + 0.6 * abs(math.sin(i * 0.07)))
        col = mix(ROSE, CYAN, i / 239)
        d.line([(x, PAD_Y + PAD_H / 2 - a), (x, PAD_Y + PAD_H / 2 + a)], fill=rgba(col, 40), width=2)
    # a blossom in the calm corner, cold sparks in the far one
    pad_clip = face_mask(PAD_X - 6, PAD_Y - 6, pw, ph, inset=10, radius=22)
    lyr, c = garden.vine((W, HT), [(8, 640), (40, 596), (58, 566), (96, 560)], garden.LOST, width=3.2, seed=6, leaf_gap=22,
                         blooms=(0.5, 1.0), bloom_r=(11, 14), shadow=0, lush=True, tendrils=1)
    lay_on(im, lyr, pad_clip)
    lay_on(im, garden.glow_dots((W, HT), [(PAD_X + PAD_W - 34, PAD_Y + 62, 2.6, CYAN), (PAD_X + PAD_W - 70, PAD_Y + 86, 1.8, MAGENTA),
                                          (PAD_X + PAD_W - 26, PAD_Y + 112, 1.6, CYAN)], blur=5.0), pad_clip)
    ivory_panel(im, seed=9)
    clip = face_mask(HID_X, PANEL_Y, PANEL_W, PANEL_H)
    avoid = avoid_boxes([wd for wd in widgets if wd["kind"] != "xypad"],
                        ((XY_CX - 170, 170, XY_CX + 170, 236), (XY_CX - 120, 420, XY_CX + 120, 460)))
    lyr, c = garden.vine((W, HT), [(1262, 640), (1250, 590), (1258, 540), (1246, 500), (1250, 470)], garden.LOST, width=3.4, seed=3,
                         leaf_gap=22, blooms=(0.55, 1.0), avoid=avoid, tendrils=1, shadow=0, lush=True)
    lay_on(im, lyr, clip)
    print_cells(im, [wd for wd in widgets if wd["kind"] == "knob"], {"XY X": "X", "XY Y": "Y", "XY Depth": "DEPTH"},
                mont(19), rgba(HID_TEXT), rgba(HID_LINE, 170), SLOT_HID)
    d = ImageDraw.Draw(im, "RGBA")
    rule = rgba(HID_LINE, 110)
    small = mont(14)
    tracked(d, (XY_CX, 32), "XY MODE", small, rgba(HID_LINE), track=3.4)
    d.line([(XY_CX - 150, 244), (XY_CX + 150, 244)], fill=rule, width=1)
    tracked(d, (XY_CX, 260), "MEMORY MODE", small, rgba(HID_LINE), track=3.4)
    d.line([(HID_X + 30, RULE_Y), (HID_X + PANEL_W - 30, RULE_Y)], fill=rule, width=1)
    for x, t in zip((XY_CX - 84, XY_CX + 84), ("HOLD", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, mont(13), rgba(PRINT), track=2.4)
    badge(im, XY_COL + CELL_W / 2, 470, 44, pink=BODY, ring=PRINT)
    d = ImageDraw.Draw(im, "RGBA")
    gc_mark(im, (XY_COL + CELL_W / 2, 536), 17, HID_TEXT)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (XY_COL + CELL_W / 2, 568), "LH-1  ECHO WITH A MEMORY", font(FONT_MED, 14), rgba(PRINT_SOFT), track=1.6)
    return im


def xy_caption_strip():
    """Film strip, one frame per XY MODE: the pad's axis captions and the help under the mode legends.
    Frame size: the whole tab (transparent), so the strip is a single Image widget over everything."""
    frames = []
    for m in range(3):
        fr = Image.new("RGBA", (W, HT), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)
        title, xcap, ycap, h1, h2 = XY_TEXT[m]
        f = font(FONT_SEMI, 15)
        tracked(d, (PAD_X + PAD_W / 2 + 30, PAD_Y + PAD_H - 18), xcap, f, rgba(PAD_TEXT, 235), track=2.5)
        t = rotated_text(ycap, f, rgba(PAD_TEXT, 235), track=2.5)
        comp(fr, t, (PAD_X + 6, PAD_Y + PAD_H / 2 - t.height / 2 - 30))
        tracked(d, (PAD_X + 22, PAD_Y + 26), title, mont(20), rgba(ROSE), track=4, anchor="lm")
        fm = font(FONT_MED, 15)
        tracked(d, (XY_CX, XY_HELP_Y[0]), h1, fm, rgba(PRINT), track=0.6)
        tracked(d, (XY_CX, XY_HELP_Y[1]), h2, fm, rgba(PRINT), track=0.6)
        frames.append(fr)
    return frames


# ------------------------------------------------------------------------------------------------------------------
# LOST and TWISTED (0.3.0): two baked 3D pages. The tables hold FLAT positions; tools/face3d.py builds the scenes from them,
# tools/stomp3d/bake.py --page=lost|twisted bakes tools/chassis_lost/ and tools/chassis_twisted/ (checked in, so this script
# needs only Pillow and numpy) and skin.place() moves every control to where it landed.
# ------------------------------------------------------------------------------------------------------------------
F = face3d
PAGES = ("lost", "twisted")
CH, WG = {}, {}                           # page -> stomp3d.Chassis / its placed widgets, filled in main()
LEG_FG, LEG_ON = F.PLUM, (255, 244, 246)


def knob3(p, x, y, size, style, name_dy, win_dy, **kw_):
    return dict(kind="knob", param=p, cx=x, cy=y, size=size, style=style, wy=y + win_dy, ww=F.WIN_W, wh=F.WIN_H, **kw_)


def feet3(left, page):
    wg = []
    for p, x, s, col in ((left, F.CA, 1, ICE_LED if page == "lost" else ROSE_LED), ("Engage", F.CB, -1, (255, 70, 60))):
        wg.append(dict(kind="led", param=p, cx=x + s * F.LED_DX, cy=F.LED_Y, top=F.ROWS[3] + F.WIN_DY + F.WIN_H / 2 + 9, colors=[col], strip="glow_%s_%s.png" % (page, p.lower()), frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=F.FS_Y, size=F.FS))
    return wg


def legends3(p, texts, cx, cy, lw, size, img, fg=LEG_FG, hi=F.ROSE, h=None):
    n, h = len(texts), h or F.LEG_H
    return [dict(kind="legend", param=p, idx=k, n=n, x=cx - lw * n / 2 + k * lw, y=cy - h / 2, w=lw, h=h, img="%s_%d" % (img, k), text=t,
                 size=size, fg=fg, hi=hi, on_fg=LEG_ON, track=1.0) for k, t in enumerate(texts)]


def lost_widgets():
    wg = [dict(kind="lever", param="Mode", cx=F.CX, cy=F.TOG_Y, pos=(-1, 0, 1))]
    for x, names in ((F.CA, LOST_COLS[0]), (F.CB, LOST_COLS[1])):
        wg += [knob3(p, x, y, F.KNOB, "cap", F.NAME_DY, F.WIN_DY) for y, p in zip(F.ROWS, names)]
    wg += legends3("Mode", ("ECHO", "WANDER", "SCATTER"), F.CX, F.LEG_Y, 94, 18, "lg3_mode")
    for y, p in zip(F.PROWS, LOST_COLS[2]):
        wg.append(knob3(p, F.PC, y, F.PKNOB, "cap", F.PNAME_DY, F.PWIN_DY, **(dict(overlay="knob overlay bipolar") if p == "Tone" else {})))
    wg.append(knob3("Level", F.PD, F.PROWS[0], F.PKNOB, "cap", F.PNAME_DY, F.PWIN_DY, overlay="knob overlay bipolar"))
    for y, p, texts, lw, pos in ((F.PROWS[1], "Heads", ("1", "2", "3"), 36, (-1, 0, 1)), (F.PROWS[2], "Spread", ("OFF", "ON"), 54, (-1, 1)),
                                 (F.PROWS[3], "Sync", ("OFF", "ON"), 54, (-1, 1))):
        wg.append(dict(kind="lever", param=p, cx=F.PD, cy=y + 6, pos=pos))
        wg += legends3(p, texts, F.PD, y + F.PWIN_DY, lw, 18, "lg3_" + p.lower())
    # the screen: how many heads run, and what the MODE does (each line is also a touch button)
    x0, _, x1, _ = F.SCR
    wg.append(dict(kind="film", param="Heads", rect=(x0 + 4, F.MAP_Y - 31, x1 - x0 - 8, 48), strip="scr_heads.png", frames=3))
    for k, t in enumerate(("ECHO: TAPS AT TIME x1 x2 x3", "WANDER: HEADS DRIFT", "SCATTER: ANYWHERE")):
        wg.append(dict(kind="legend", param="Mode", idx=k, n=3, x=(x0 + x1) / 2 - 119, y=F.MODE_Y0 + k * F.MODE_DY - 14, w=238, h=29, img="scr_mode_%d" % k,
                       text=t, size=17.5, fg=(226, 160, 188), hi=(178, 66, 114), on_fg=(255, 246, 248), track=.4, tag="screen "))
    return wg + feet3("Hold", "lost")


def twisted_widgets():
    wg = []
    for x, names, st in ((F.CA, TW_COLS[0], "cy"), (F.CB, TW_COLS[1], "mg")):
        wg += [knob3(p, x, y, F.KNOB, st, F.NAME_DY, F.WIN_DY) for y, p in zip(F.ROWS, names)]
    return wg + feet3("Twisted", "twisted")


FLAT = {"lost": lost_widgets, "twisted": twisted_widgets}
POINTERS = {"lost": {"cap": dict(color=(104, 24, 68), width=4.4, edge=(255, 250, 246, 130), r0=.10, r1=.66)},
            "twisted": {"cy": dict(color=(150, 255, 244), width=4.0, edge=(10, 60, 60, 255), r0=.10, r1=.66, glow=(40, 230, 214)),
                        "mg": dict(color=(255, 170, 220), width=4.0, edge=(80, 10, 50, 255), r0=.10, r1=.66, glow=(255, 60, 170))}}


def val_col(wd):
    return {"cy": TW_VAL_A, "mg": TW_VAL_B}.get(wd.get("style"), F.TEXT)


def flat_film(ch, rect, frames, draw):
    """draw(d, frame) in flat coordinates -> a film strip of that part of the face, in the page's own perspective. Returns (strip, box)."""
    K_, S_ = stomp3d.K, 3
    x, y, w, h = ch.rect(*rect)
    inv = np.linalg.inv(ch.h[ch.slab_at(rect[0] + rect[2] / 2, rect[1] + rect[3] / 2)])
    m = np.diag([K_, K_, 1.0]) @ np.array([[1, 0, -rect[0]], [0, 1, -rect[1]], [0, 0, 1.0]]) @ inv @ np.array([[1 / S_, 0, x], [0, 1 / S_, y], [0, 0, 1.0]])
    m /= m[2, 2]
    strip = Image.new("RGBA", (w, h * frames), (0, 0, 0, 0))
    for k in range(frames):
        im = Image.new("RGBA", (int(rect[2] * K_), int(rect[3] * K_)), (255, 176, 206, 0))
        full = Image.new("RGBA", (stomp3d.W * K_, stomp3d.HT * K_), (255, 176, 206, 0))
        draw(stomp3d.ScaledDraw(full), k)
        im.paste(full.crop((int(rect[0] * K_), int(rect[1] * K_), int((rect[0] + rect[2]) * K_), int((rect[1] + rect[3]) * K_))))
        g = im.filter(ImageFilter.GaussianBlur(3 * K_))
        g.alpha_composite(im)
        strip.paste(g.transform((w * S_, h * S_), Image.PERSPECTIVE, m.ravel()[:8], Image.BICUBIC).resize((w, h), Image.LANCZOS), (0, k * h))
    return strip, [x, y, w, h]


def rects3(page, cols):
    return [skin.qrect([w for w in WG[page] if w["kind"] != "film" and not w.get("tag")], c, pad=5, ch=CH[page]) for c in cols]


def knob_cell(wd):
    s = wd["size"]
    cw_, ch_, kx_, px_, pw_ = wd.get("cw", CELL_W), wd.get("ch", CELL_H), wd.get("kx", KX), wd.get("pill_x", PILL_X), wd.get("pill_w", PILL_W)
    overlay = "knob overlay bipolar" if wd.get("bipolar") else "knob overlay"
    name = "knob_%s_%d%s_%d" % (wd["strip"].split(".")[0], s, "_bi" if wd.get("bipolar") else "", cw_)
    children = [focus_child(cw_, ch_, wd["accent"]),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127),
                      "%d %d %d %d" % (kx_ - s // 2, ch_ // 2 - s // 2, s, s), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 20.0),
                      "%d %d %d %d" % (px_, ch_ // 2 + 3, pw_, VAL_H), "No", "Show", "Always")]
    acts = [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", overlay),
            action("Enter Pressed", "Show Overlay", "Data", overlay)]
    return name, component_definition(acts, children, "00000000")


def film(wd):
    return obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
               ("numFrames", wd["frames"]), ("handleName", "Data"))


def children_for(widgets, defs):
    ch = []
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        remap = [("Data", H(p))]
        if k == "film":
            ch.append(entry(p + " screen", "Image", film(wd), "%d %d %d %d" % tuple(wd["box"]), "No", "Hide", "Always", remap=remap))
        elif skin.baked(wd):
            ch.append(skin.entry_for(wd, H, remap))
        elif k == "knob":
            name, cd = knob_cell(wd)
            defs[name] = cd
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x0"], wd["cy"] - wd.get("ch", CELL_H) // 2, wd.get("cw", CELL_W), wd.get("ch", CELL_H)), "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            name, cd = lever_cell(wd)
            defs[name] = cd
            s = wd["size"]
            ch.append(entry(p + " lever", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "Yes", "Hide", "Always", remap=remap))
        elif k == "legend":
            ch.append(entry("%s%s %d" % (wd.get("tag", ""), p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            ch.append(entry(p + " led", "Image", film(wd), "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s),
                            "No", "Hide", "Always", remap=remap))
        elif k == "caption":
            ch.append(entry("xy captions", "Image", film(wd), "0 0 %d %d" % (W, HT), "No", "Hide", "Always", remap=remap))
        elif k == "xypad":
            pad = obj(("version", 1), ("xPositionHandle", H("XY X")), ("yPositionHandle", H("XY Y")), ("image", "puck.png"))
            ch.append(entry("XY pad", "XYPad", pad, "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always"))
    return ch


def build_tui(lw, xw, tw):
    defs = {**skin.defs(lw, val_col, toggle_overlay=""), **skin.defs(tw, val_col, toggle_overlay="")}
    lost_ch = children_for(lw, defs)
    xy_ch = children_for(xw, defs)
    tw_ch = children_for(tw, defs)
    bgc = "ff120c12"
    defs_list = list(defs.items())
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs_list.extend(bdefs.items())
    defs_list.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs_list.append(("knob overlay bipolar", overlay_component("KnobOverlay", knob_overlay_data(True), bgc)))

    def tab(name, key, children, bg, rects):
        return obj(("version", 1), ("tabName", name), ("fnKeyIndex", key), ("fnKeySubIndex", 0),
                   ("componentDefinition", component_definition([], children, bgc, bg_image=bg)),
                   ("qlinkBoundsData", rects))
    tabs = [tab("LOST", 0, lost_ch, "bg_lost.png", rects3("lost", LOST_COLS)), tab("XY", 1, xy_ch, "bg_xy.png", XY_RECTS),
            tab("TWISTED", 2, tw_ch, "bg_twisted.png", rects3("twisted", TW_COLS)), tab("BENT", 3, bchildren, "bg_bent.png", brects)]
    replacements = [obj(("key", H(n)), ("value", list(c))) for n, c in CHOICES.items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in BOOLS]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs_list]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def qmap_cols(cols):
    """Column banks (Bank Direction "Column"): column c, read top to bottom, is Q-Links 13+c, 9+c, 5+c, 1+c."""
    m = {}
    for c, params in enumerate(cols):
        for r, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def qmap_rows(rows):
    m = {}
    for r, params in enumerate(rows):
        for c, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def build_qlinks():
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(LOST_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(XY_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(TW_COLS))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "RowTopDown"),
                   ("Q-Links", qmap_rows(bent_board.qlink_rows(bent_spec.SPEC))))]
    # Program mode (the plugin screen closed): the pedal's three knob columns and the XY column (all 16 keys are
    # written: the MPC ignores the whole file otherwise)
    prog = qmap_cols(LOST_COLS[:3] + XY_COLS)
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Previews (the plugin's defaults; the Twisted page with Twisted on)
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 0.0, "Time": 0.42, "Repeats": 40, "Reach": 35, "Mix": 45, "Skip": 25, "Reverse": 20, "Stick": 10,
        "Loss": 30, "Slice": 0.25, "Warp": 0, "Space": 25, "Tone": 0, "Mode": 0, "Heads": 2, "Spread": 1, "Sync": 0,
        "Hold": 0, "Engage": 1, "XY X": 62, "XY Y": 70, "Orbit": 0, "XY Depth": 100, "XY Mode": 0,
        "Lo Cut": 180, "Hi Cut": 7000, "Reso": 25, "Sway": 30, "Codec": 40, "Crush": 15, "Sharp": 45, "Glass": 24,
        "Twisted": 1}
DEMO_TEXT = {"Level": "0.0 dB", "Time": "420 ms", "Repeats": "40 %", "Reach": "4.9 s", "Mix": "45 %", "Skip": "25 %",
             "Reverse": "20 %", "Stick": "10 %", "Loss": "30 %", "Slice": "250 ms", "Warp": "0 %", "Space": "25 %",
             "Tone": "Flat", "XY X": "62", "XY Y": "70", "Orbit": "Off", "XY Depth": "100 %",
             "Lo Cut": "180 Hz", "Hi Cut": "7.0 kHz", "Reso": "25 %", "Sway": "30 %", "Codec": "40 %", "Crush": "15 %",
             "Sharp": "45 %", "Glass": "C6"}


def norm_of(p, demo=None):
    demo = demo or DEMO
    v = demo.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi, log = RANGES.get(p, (0.0, 100.0, False))
    return math.log(v / lo) / math.log(hi / lo) if log else (v - lo) / (hi - lo)


def render_preview(bg, widgets, assets, qrects=(), demo=None):
    demo = demo or DEMO
    im = bg.copy().convert("RGBA")
    d = ImageDraw.Draw(im, "RGBA")
    vf = font(FONT_SEMI, 18)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "film":
            comp(im, frame(assets[wd["strip"]], int(demo.get(p, 0)), wd["frames"]), tuple(wd["box"][:2]))
        elif skin.baked(wd):
            skin.preview(im, wd, assets, lambda q: norm_of(q, demo), DEMO_TEXT.get(p, ""), font(FONT_SEMI, 21), val_col)
        elif k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p, demo) * 126))
            comp(im, frame(assets[wd["strip"]], fi, 127), (wd["x0"] + wd.get("kx", KX) - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["x0"] + wd.get("pill_x", PILL_X) + wd.get("pill_w", PILL_W) / 2, wd["cy"] + 3 + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s, n = wd["size"], wd["frames"]
            fi = int(round(norm_of(p, demo) * (n - 1)))
            comp(im, frame(assets[wd["strip"]], fi, n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "legend":
            on = int(round(norm_of(p, demo) * (wd["n"] - 1))) == wd["idx"]
            comp(im, assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            comp(im, assets[wd["img"] + ("_on.png" if norm_of(p, demo) >= 0.5 else "_off.png")], (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "led":
            s = wd["size"]
            comp(im, frame(assets[wd["strip"]], int(demo.get(p, 0)), wd["frames"]), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "caption":
            comp(im, frame(assets[wd["strip"]], int(demo.get(p, 0)), wd["frames"]), (0, 0))
        elif k == "xypad":
            px = wd["x"] + wd["w"] * demo["XY X"] / 100.0
            py = wd["y"] + wd["h"] * (1.0 - demo["XY Y"] / 100.0)   # assumed: top = 100 (unverified on the MPC)
            comp(im, assets["puck.png"], (px - PUCK // 2, py - PUCK // 2))
    for q in qrects:
        x, y, w, h = map(int, q.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=12, outline=(255, 162, 26, 255), width=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
def check_params(params_json):
    with open(params_json, encoding="utf-8") as f:
        params = json.load(f)["params"]
    names = [p["name"] for p in params]
    if names != PARAMS:
        for i, (a, b) in enumerate(zip(names, PARAMS)):
            if a != b:
                sys.exit('make_skin: parameter %d is "%s", the skin expects "%s"' % (i, a, b))
        sys.exit("make_skin: the plugin has %d parameters, the skin expects %d" % (len(names), len(PARAMS)))
    for p in params:
        if p["name"] in CHOICES and p.get("choices") and p["choices"] != CHOICES[p["name"]]:
            sys.exit("make_skin: choices of %s differ: %s" % (p["name"], p["choices"]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("params")
    ap.add_argument("out")
    ap.add_argument("--preview")
    ap.add_argument("--scene", help="only write a 3D scene for tools/stomp3d/bake.py into this folder")
    ap.add_argument("--page", default="lost", help="with --scene: lost or twisted")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if a.scene:
        face3d.build(FLAT[a.page](), a.page).export(a.scene)
        return
    films = {}
    for page in PAGES:
        ch = CH[page] = stomp3d.Chassis(os.path.join(HERE, "chassis_" + page))
        WG[page] = skin.place(ch, FLAT[page]())
        for wd in WG[page]:
            if wd["kind"] == "film":
                films[wd["strip"]], wd["box"] = flat_film(ch, wd["rect"], wd["frames"], lambda d, k: face3d.heads_art(d, k + 1))
    lw, xw, tw = WG["lost"], xy_widgets(), WG["twisted"]
    check_layout([w for w in xw if w["kind"] != "xypad"], XY_RECTS, XY_COLS, "XY")
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    tsh = (70, 24, 46)
    save("knob_face.png", hw.knob_strip(KNOB_S, WHITE, shadow_col=tsh))                      # XY page
    save("knob_hidden.png", hw.knob_strip(KNOB_S, PRINT, body=(238, 230, 222), grip=(206, 188, 180), shadow=120,
                                           shadow_col=tsh))                              # XY page: LOST's ivory knobs
    for page in PAGES:
        skin.save_parts(CH[page], WG[page], save, POINTERS[page], FONT_SEMI)
    for n, im in films.items():
        save(n, im)
    save("stomp_off.png", hw.stomp(FS, shadow_col=tsh))
    save("stomp_on.png", hw.stomp(FS, pressed=True, shadow_col=tsh))
    save("led_engage.png", led_strip(LED, [None, RED_LED]))
    save("led_hold.png", led_strip(LED, [None, ICE_LED]))
    save("puck.png", hw.yinyang(PUCK, pink=BODY, ring=(255, 246, 250), glow=ROSE))
    caps = xy_caption_strip()
    strip = Image.new("RGBA", (W, HT * 3), (0, 0, 0, 0))
    for k, fr in enumerate(caps):
        strip.paste(fr, (0, k * HT))
    save("xy_captions.png", strip)
    for wd in xw:
        if wd["kind"] == "legend" and wd["img"] + "_on.png" not in assets:
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"),
                     legend_button(wd["text"], on, wd["w"], wd["h"], wd["fg"], wd["pill"], wd["on_text"], wd["size"]))

    bg = CH["lost"].background().convert("RGB")
    bg.save(os.path.join(a.out, "bg_lost.png"), optimize=True)
    bg_xy = draw_xy_tab(xw)
    bg_xy.save(os.path.join(a.out, "bg_xy.png"), optimize=True)
    bg_tw = CH["twisted"].background().convert("RGB")
    bg_tw.save(os.path.join(a.out, "bg_twisted.png"), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(lw, xw, tw)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for old in os.listdir(a.preview):
            if old.endswith(".png"):
                os.remove(os.path.join(a.preview, old))

        def out(name, im):
            im.convert("RGB").save(os.path.join(a.preview, NAME + " - " + name + ".png"))
        out("LOST", render_preview(bg, lw, assets, rects3("lost", LOST_COLS)))
        out("LOST (clean)", render_preview(bg, lw, assets))
        out("XY", render_preview(bg_xy, xw, assets, XY_RECTS))
        scrub = dict(DEMO, **{"XY Mode": 1, "XY X": 30, "XY Y": 50, "Hold": 1})
        out("XY (Scrub, Hold)", render_preview(bg_xy, xw, assets, (), scrub))
        out("TWISTED", render_preview(bg_tw, tw, assets, rects3("twisted", TW_COLS)))
        out("TWISTED (clean)", render_preview(bg_tw, tw, assets))
        out("BENT", bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Lost Habits skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Four tabs (function keys). Every page but BENT is laid out in vertical Q-Link columns of four, read top to bottom
(the Key 61's four Q-Link knobs are a column):
  LOST     the pink side. The rose pedal upright: column A TIME / REPEATS / REACH / MIX, column B the habits SKIP /
           REVERSE / STICK / LOSS, under them the MODE lever (ECHO / WANDER / SCATTER) and the HOLD and ENGAGE
           footswitches. To its right the navy HIDDEN OPTIONS panel: column C SLICE / WARP / SPACE / TONE, column D
           LEVEL / HEADS / SPREAD / SYNC, and the printed map of the memory. Vines climb round the pedal the way Old
           Habits' cables run round its face; their blossoms lose petals to a wind that blows to the right.
  XY       the XY pad on a navy "memory" field; right: the column X / Y / ORBIT / DEPTH, the XY MODE and memory MODE
           legends and the HOLD / ENGAGE footswitches.
  TWISTED  the other side of the pedal, grown over: an old wall of cut stone in the pedal's shape, column A THE
           RETURN (LO CUT / HI CUT / RESO / SWAY, the reverb's wet filter), column B THE GROWTH (CODEC / CRUSH /
           SHARP / GLASS), the TWISTED and ENGAGE footswitches where HOLD and ENGAGE are on the pink side; right: a
           window in the wall with the pink still glowing inside, and the vines that have taken it.
  BENT     the circuit-bent board (tools/bent_board.py + tools/bent_spec.py): two Q-Link rows, as before.

The art (tools/garden.py) is drawn from code. One layout table per tab drives both TUI.json and the previews, so the
previews show exactly the geometry the MPC gets (text is approximate: the MPC draws values in Titillium Web). No
MenuOverlay (it draws blank on the MPC): every choice is a toggle with touch legends; knobs open the KnobOverlay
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
from skin_kit import (FONT_SEMI, FONT_MED, FONT_MARKER, BODY_HI, BODY_LO, BODY, PRINT, PRINT_SOFT,  # noqa: E402
                      HID_TOP, HID_BOT, HID_LINE, HID_TEXT, HID_PILL, BACK_TOP, BACK_BOT, RED_LED, ICE_LED, W, HT,
                      font, rgba, argb, mix, tracked, rotated_text, downsample, gradient, comp, knob_strip,
                      toggle_strip, stomp, led_strip, legend_button, puck, enclosure, knob_ticks, memory_map, label,
                      focus_child, lever_cell, frame)
import garden      # noqa: E402  vines, blossoms, petals, the old wall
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
LEVER_Y = [62, 167, 271, 376]    # column D: the levers are shorter than a knob cell, so they are spread to end on
                                 # the same line (the Q-Link frame then has the same gap on every side)
KNOB_S = 80
CELL_W, CELL_H = 226, 94
KX = 56                          # knob centre from the cell's left edge
NAME_X, PILL_X, PILL_W, VAL_H = 112, 110, 100, 24
TICK_M = 11
QPAD = 8
COL_A, COL_B = FACE_X + 30, FACE_X + 326
COL_C, COL_D = HID_X + 30, HID_X + 326
FACE_CX = FACE_X + PANEL_W // 2
MODE_Y = 462                     # the MODE lever
LEG_Y, LEG_H = 498, 28
LED_Y, LED = 488, 56
FS_Y, FS = 554, 88
FS_X = [FACE_X + 96, FACE_X + PANEL_W - 96]   # the two footswitches of a pedal face
TOG = 66
WORD_Y = 568
RULE_Y = 426

# XY tab
PAD_X, PAD_Y, PAD_W, PAD_H = 22, 18, 596, 592
PUCK = 64
XY_COL = HID_X + 22
XY_CX = HID_X + 430              # centre of the legends beside the column

# Twisted: an old wall. Stone greys, bone print, moss for the one accent; rose only where the Lost side shows through
STONE_TOP, STONE_BOT = (64, 69, 66), (38, 42, 40)
STONE2_TOP, STONE2_BOT = (48, 53, 51), (27, 30, 29)
TW_BACK_TOP, TW_BACK_BOT = (15, 19, 17), (5, 7, 6)
BONE = (228, 230, 216)
MOSS = (166, 196, 142)
MOSS_DIM = (118, 142, 108)
TW_PILL_ON = (20, 26, 22)
IRON = ((126, 132, 126), (74, 80, 76), (30, 34, 32))    # the Twisted knob cap: highlight, face, shade
ROSE_LED = (255, 112, 164)
WIN_X, WIN_Y, WIN_W, WIN_H = HID_X + 40, 40, 304, 384


# ------------------------------------------------------------------------------------------------------------------
# Layout tables
# ------------------------------------------------------------------------------------------------------------------
def kw(p, x0, row, strip, vcol, dark, bipolar=False):
    return dict(kind="knob", param=p, x0=x0, cy=ROWS_Y[row], size=KNOB_S, strip=strip, vcol=vcol, dark=dark,
                bipolar=bipolar)


def legends(param, texts, x, y, lw, h, fg, pill, on_text, size, prefix, vertical=False, gap=0):
    out = []
    n = len(texts)
    for k, t in enumerate(texts):
        out.append(dict(kind="legend", param=param, idx=k, n=n, x=int(x + (0 if vertical else k * lw)),
                        y=int(y + (k * (h + gap) if vertical else 0)), w=lw, h=h,
                        img="%s_%d" % (prefix, k), text=t, fg=fg, pill=pill, on_text=on_text, size=size))
    return out


def footswitches(xs, params, strips, led_y=LED_Y, fs_y=FS_Y):
    wg = []
    for x, p, strip in zip(xs, params, strips):
        wg.append(dict(kind="led", param=p, cx=x, cy=led_y, size=LED, strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=fs_y, size=FS))
    return wg


def lost_widgets():
    wg = []
    for x0, names in ((COL_A, ("Time", "Repeats", "Reach", "Mix")), (COL_B, ("Skip", "Reverse", "Stick", "Loss"))):
        for row, p in enumerate(names):
            wg.append(kw(p, x0, row, "knob_face.png", PRINT, False))
    for row, p in enumerate(("Slice", "Warp", "Space", "Tone")):
        wg.append(kw(p, COL_C, row, "knob_hidden.png", HID_TEXT, True, bipolar=(p == "Tone")))
    wg.append(kw("Level", COL_D, 0, "knob_hidden.png", HID_TEXT, True, bipolar=True))
    # column D, under LEVEL: three toggles, their legends where a knob's value would be
    for row, p, texts, lw, strip, frames in ((1, "Heads", ("1", "2", "3"), 34, "tog3_dark.png", 3),
                                             (2, "Spread", ("OFF", "ON"), 50, "tog2_dark.png", 2),
                                             (3, "Sync", ("OFF", "ON"), 50, "tog2_dark.png", 2)):
        cy = LEVER_Y[row]
        wg.append(dict(kind="lever", param=p, cx=COL_D + KX, cy=cy, strip=strip, frames=frames, size=TOG,
                       accent=(255, 255, 255)))
        wg += legends(p, texts, COL_D + PILL_X - 2, cy + 3, lw, VAL_H, HID_LINE, HID_PILL, HID_BOT, 15, "lg_" + p.lower())
    # MODE: the three-way lever; its printed legends are touch buttons
    wg.append(dict(kind="lever", param="Mode", cx=FACE_CX, cy=MODE_Y, strip="tog3.png", frames=3, size=TOG, accent=PRINT))
    wg += legends("Mode", ("ECHO", "WANDER", "SCATTER"), FACE_CX - 150, LEG_Y, 100, LEG_H, PRINT, PRINT, BODY_HI, 16, "lg_mode")
    wg += footswitches(FS_X, ("Hold", "Engage"), ("led_hold.png", "led_engage.png"))
    return wg


def xy_widgets():
    wg = [dict(kind="caption", param="XY Mode", strip="xy_captions.png", frames=3),
          dict(kind="xypad", param="XY X", x=PAD_X, y=PAD_Y, w=PAD_W, h=PAD_H)]
    for row, p in enumerate(("XY X", "XY Y", "Orbit", "XY Depth")):
        wg.append(kw(p, XY_COL, row, "knob_hidden.png", HID_TEXT, True))
    wg += legends("XY Mode", ("DRIFT", "SCRUB", "TANGLE"), XY_CX - 75, 52, 150, 36, HID_LINE, HID_PILL, HID_BOT, 19,
                  "lg_xymode", vertical=True, gap=4)
    wg += legends("Mode", ("ECHO", "WANDER", "SCATTER"), XY_CX - 75, 276, 150, 36, HID_LINE, HID_PILL, HID_BOT, 18,
                  "lg_mode_xy", vertical=True, gap=4)
    wg += footswitches((XY_CX - 84, XY_CX + 84), ("Hold", "Engage"), ("led_hold.png", "led_engage.png"))
    return wg


def twisted_widgets():
    wg = []
    for x0, names in ((COL_A, ("Lo Cut", "Hi Cut", "Reso", "Sway")), (COL_B, ("Codec", "Crush", "Sharp", "Glass"))):
        for row, p in enumerate(names):
            wg.append(kw(p, x0, row, "knob_twisted.png", BONE, True))
    wg += footswitches(FS_X, ("Twisted", "Engage"), ("led_twisted.png", "led_engage.png"))
    return wg


def col_rect(x0):
    return "%d %d %d %d" % (x0 - QPAD, ROWS_Y[0] - CELL_H // 2 - QPAD, CELL_W + 2 * QPAD, ROWS_Y[3] - ROWS_Y[0] + CELL_H + 2 * QPAD)


LOST_COLS = [["Time", "Repeats", "Reach", "Mix"], ["Skip", "Reverse", "Stick", "Loss"],
             ["Slice", "Warp", "Space", "Tone"], ["Level", "Heads", "Spread", "Sync"]]
LOST_RECTS = [col_rect(COL_A), col_rect(COL_B), col_rect(COL_C), col_rect(COL_D)]
XY_COLS = [["XY X", "XY Y", "Orbit", "XY Depth"]]
XY_RECTS = [col_rect(XY_COL)]
TW_COLS = [["Lo Cut", "Hi Cut", "Reso", "Sway"], ["Codec", "Crush", "Sharp", "Glass"]]
TW_RECTS = [col_rect(COL_A), col_rect(COL_B)]


def bbox(wd):
    k = wd["kind"]
    if k == "knob":
        return (wd["x0"], wd["cy"] - CELL_H // 2, wd["x0"] + CELL_W, wd["cy"] + CELL_H // 2)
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
def print_cells(im, widgets, names, name_col, tick_col, size=22):
    """The printed part of every knob cell: the tick ring, the name, and the value's pill (an Image under a value
    label was not drawn on the MPC, so the pill is part of the background)."""
    d = ImageDraw.Draw(im, "RGBA")
    f = font(FONT_SEMI, size)
    for wd in widgets:
        if wd["kind"] != "knob":
            continue
        x0, cy = wd["x0"], wd["cy"]
        knob_ticks(d, x0 + KX, cy, KNOB_S, tick_col, r_in=4, r_out=8)
        tracked(d, (x0 + NAME_X, cy - 17), names.get(wd["param"], wd["param"].upper()), f, name_col, track=2.0, anchor="lm")
        fill = (255, 255, 255, 30) if wd["dark"] else (255, 255, 255, 120)
        d.rounded_rectangle([x0 + PILL_X, cy + 3, x0 + PILL_X + PILL_W, cy + 3 + VAL_H], radius=VAL_H // 2, fill=fill)


def wordmark(w, h, cy, word, col, echo_from, slip=-5, size=50):
    """The name with an echo of itself drifting off to the right and one slice of it slipped, as if a head stuck
    for a moment. RGBA, panel-local, drawn at 2x."""
    k = 2
    big = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    fnt = font(FONT_SEMI, size * k)
    track = 2 * k
    probe = ImageDraw.Draw(big)
    widths = [probe.textlength(ch, font=fnt) for ch in word]
    total = sum(widths) + track * (len(word) - 1)

    def text_layer(c, dx):
        lyr = Image.new("RGBA", big.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(lyr)
        x = w * k / 2 - total / 2 + dx
        for ch, cw in zip(word, widths):
            dl.text((x, cy * k), ch, font=fnt, fill=rgba(c), anchor="lm")
            x += cw + track
        return lyr
    for dx, a in ((22 * k, 0.12), (11 * k, 0.26)):
        big.alpha_composite(text_layer(mix(echo_from, col, a), dx))
    main = text_layer(col, 0)
    y0, y1 = int((cy + 1) * k), int((cy + 4) * k)
    band = main.crop((0, y0, w * k, y1))
    main_cut = main.copy()
    ImageDraw.Draw(main_cut).rectangle([0, y0, w * k, y1], fill=(0, 0, 0, 0))
    canvas = Image.new("RGBA", (w * k + 40 * k, h * k), (0, 0, 0, 0))   # room for the slipped slice (no negative paste)
    canvas.alpha_composite(main_cut, (20 * k, 0))
    canvas.alpha_composite(band, (20 * k + slip * k, y0))
    big.alpha_composite(canvas.crop((20 * k, 0, 20 * k + w * k, h * k)))
    return downsample(big, w, h)


def avoid_boxes(widgets, extra=()):
    return [bbox(wd) for wd in widgets if bbox(wd)] + list(extra)


def draw_lost_tab(widgets):
    im = gradient(W, HT, BACK_TOP, BACK_BOT, 90)
    # ---- the rose pedal ----
    x0, y0, w, h = FACE_X, PANEL_Y, PANEL_W, PANEL_H
    m = enclosure(im, x0, y0, w, h, BODY_HI, BODY_LO, PRINT_SOFT)
    wm = wordmark(w, h, WORD_Y - y0, "lost habits", PRINT, BODY)
    im.paste(wm, (x0, y0), ImageChops.multiply(wm.getchannel("A"), m))
    # ---- the navy hidden panel ----
    hx = HID_X
    enclosure(im, hx, PANEL_Y, PANEL_W, PANEL_H, HID_TOP, HID_BOT, HID_LINE)
    title = rotated_text("HIDDEN OPTIONS", font(FONT_SEMI, 18), rgba(HID_LINE), track=4)
    comp(im, title, ((FACE_X + PANEL_W + HID_X) // 2 - title.width // 2, HT // 2 - title.height // 2))

    # ---- the growth: vines round the pedal, blossoms, petals on the wind (under every label and control) ----
    wordbox = (FACE_CX - 150, WORD_Y - 30, FACE_CX + 170, WORD_Y + 30)
    mapbox = (hx + 20, RULE_Y, hx + PANEL_W - 20, PANEL_Y + PANEL_H)
    titlebox = (FACE_X + PANEL_W + 4, HT // 2 - 100, HID_X - 4, HT // 2 + 100)
    avoid = avoid_boxes(widgets, (wordbox, mapbox, titlebox, (FS_X[0] - 60, FS_Y + 40, FS_X[0] + 60, HT),
                                  (FS_X[1] - 60, FS_Y + 40, FS_X[1] + 60, HT)))
    size = (W, HT)
    sources = []
    # up the left edge, on and off the enclosure
    lyr, c = garden.vine(size, [(0, 634), (8, 590), (24, 520), (12, 446), (26, 368), (13, 290), (27, 212), (14, 134),
                                (26, 64), (20, 22), (34, 8)],
                         garden.LOST, width=4.6, seed=11, leaf_gap=30, blooms=(0.2, 0.42, 0.6, 0.8, 0.97), avoid=avoid, bloom_r=(12, 17))
    im = garden.lay(im, lyr)
    sources += c
    # hanging down between the two columns
    lyr, c = garden.vine(size, [(296, -8), (304, 34), (296, 92), (308, 150), (297, 212), (309, 270), (298, 330), (306, 384),
                                (300, 414)],
                         garden.LOST, width=4.0, seed=23, leaf_gap=32, blooms=(0.16, 0.38, 0.62, 0.84, 1.0), avoid=avoid, bloom_r=(12, 17))
    im = garden.lay(im, lyr)
    sources += c
    # up the right edge of the pedal and over its shoulder toward the hidden panel
    lyr, c = garden.vine(size, [(612, 634), (604, 596), (590, 520), (604, 446), (588, 368), (602, 290), (588, 212),
                                (602, 134), (592, 66), (606, 24), (634, 12), (662, 22)],
                         garden.LOST, width=4.6, seed=37, leaf_gap=30, blooms=(0.1, 0.3, 0.5, 0.7, 0.86, 1.0), avoid=avoid, bloom_r=(12, 17))
    im = garden.lay(im, lyr)
    sources += c
    # the wind: every blossom loses petals to the right, and a looser drift crosses the foot of the pedal
    im = garden.lay(im, garden.wind(size, sources, garden.LOST, seed=5, per=7, reach=(30, 380), drift=0.16, avoid=avoid,
                                    clip=(0, 0, W, HT)))
    gusts = [(30, 430), (60, 452), (150, 440), (210, 470), (330, 436), (380, 456), (640, 430), (700, 444)]
    im = garden.lay(im, garden.wind(size, gusts, garden.LOST, seed=17, per=4, reach=(10, 260), drift=0.2, avoid=avoid,
                                    clip=(14, 420, W - 14, HT - 8)))

    # ---- print ----
    names = {"XY X": "X", "XY Y": "Y", "XY Depth": "DEPTH"}
    face = [wd for wd in widgets if wd["kind"] == "knob" and not wd["dark"]]
    hid = [wd for wd in widgets if wd["kind"] == "knob" and wd["dark"]]
    print_cells(im, face, names, rgba(PRINT), rgba(PRINT, 130), 23)
    print_cells(im, hid, names, rgba(HID_TEXT), rgba(HID_LINE, 110), 21)
    d = ImageDraw.Draw(im, "RGBA")
    small = font(FONT_SEMI, 13)
    for x, t in zip(FS_X, ("HOLD", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, small, rgba(PRINT_SOFT), track=3)
    # hidden panel: toggle names, the scale ends, the memory map, the model plate
    lab = font(FONT_SEMI, 21)
    for row, name in ((1, "HEADS"), (2, "SPREAD"), (3, "SYNC")):
        tracked(d, (COL_D + NAME_X, LEVER_Y[row] - 17), name, lab, rgba(HID_TEXT), track=2, anchor="lm")
    rule = rgba(HID_LINE, 55)
    d.line([(hx + 30, RULE_Y), (hx + PANEL_W - 30, RULE_Y)], fill=rule, width=1)
    memory_map(d, hx + 44, 482, PANEL_W - 88, HID_LINE, HID_TEXT, HID_LINE)
    tracked(d, (hx + PANEL_W / 2, 534), "ECHO: TAPS AT TIME x1 x2 x3     WANDER: HEADS DRIFT     SCATTER: ANYWHERE",
            font(FONT_MED, 13), rgba(HID_LINE, 200), track=1.2)
    py = 586
    d.line([(hx + 30, py - 30), (hx + PANEL_W - 30, py - 30)], fill=rule, width=1)
    tracked(d, (hx + 40, py - 4), "LH-1  ECHO WITH A MEMORY", font(FONT_SEMI, 18), rgba(HID_TEXT), track=3, anchor="lm")
    tracked(d, (hx + 40, py + 18), "IT FORGETS A LITTLE EVERY TIME", font(FONT_MED, 13), rgba(HID_LINE, 190), track=2, anchor="lm")
    d.text((hx + PANEL_W - 40, py + 6), "GreasyCratez", font=font(FONT_MARKER, 30), fill=rgba(HID_TEXT), anchor="rm")
    return im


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
    im = gradient(W, HT, BACK_TOP, BACK_BOT, 90)
    enclosure(im, PAD_X - 6, PAD_Y - 6, PAD_W + 12, PAD_H + 12, (34, 46, 98), (14, 18, 46), HID_LINE, radius=22)
    d = ImageDraw.Draw(im, "RGBA")
    for k in range(1, 8):
        x = PAD_X + PAD_W * k / 8
        y = PAD_Y + PAD_H * k / 8
        a = 70 if k == 4 else 28
        d.line([(x, PAD_Y + 10), (x, PAD_Y + PAD_H - 10)], fill=rgba(HID_LINE, a), width=1)
        d.line([(PAD_X + 10, y), (PAD_X + PAD_W - 10, y)], fill=rgba(HID_LINE, a), width=1)
    rng = np.random.default_rng(3)
    env = np.convolve(rng.random(240), np.ones(9) / 9, mode="same")
    for i in range(240):
        x = PAD_X + 12 + (PAD_W - 24) * i / 239
        a = 10 + 70 * env[i] * (0.4 + 0.6 * abs(math.sin(i * 0.07)))
        d.line([(x, PAD_Y + PAD_H / 2 - a), (x, PAD_Y + PAD_H / 2 + a)], fill=rgba(HID_LINE, 34), width=2)
    enclosure(im, HID_X, PANEL_Y, PANEL_W, PANEL_H, HID_TOP, HID_BOT, HID_LINE)
    # one sprig over the panel's corner and a few petals that got this far
    avoid = avoid_boxes([wd for wd in widgets if wd["kind"] != "xypad"],
                        ((XY_CX - 170, 170, XY_CX + 170, 236), (XY_CX - 120, 420, XY_CX + 120, 460)))
    lyr, c = garden.vine((W, HT), [(1284, 330), (1262, 300), (1272, 250), (1254, 236)], garden.LOST, width=3.6, seed=3,
                         leaf_gap=22, blooms=(0.55, 1.0), avoid=avoid, tendrils=1)
    im = garden.lay(im, lyr)
    im = garden.lay(im, garden.wind((W, HT), [(HID_X + 6, 250), (HID_X - 4, 150), (HID_X + 10, 380)], garden.LOST, seed=9,
                                    per=3, reach=(20, 560), drift=0.12, avoid=avoid, clip=(HID_X + 8, 12, W - 12, HT - 12)))
    print_cells(im, [wd for wd in widgets if wd["kind"] == "knob"], {"XY X": "X", "XY Y": "Y", "XY Depth": "DEPTH"},
                rgba(HID_TEXT), rgba(HID_LINE, 110), 21)
    d = ImageDraw.Draw(im, "RGBA")
    rule = rgba(HID_LINE, 55)
    small = font(FONT_SEMI, 14)
    tracked(d, (XY_CX, 32), "XY MODE", small, rgba(HID_LINE), track=4)
    d.line([(XY_CX - 150, 244), (XY_CX + 150, 244)], fill=rule, width=1)
    tracked(d, (XY_CX, 260), "MEMORY MODE", small, rgba(HID_LINE), track=4)
    d.line([(HID_X + 30, RULE_Y), (HID_X + PANEL_W - 30, RULE_Y)], fill=rule, width=1)
    for x, t in zip((XY_CX - 84, XY_CX + 84), ("HOLD", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, font(FONT_SEMI, 13), rgba(HID_LINE), track=3)
    d.text((XY_COL + CELL_W / 2, 560), "GreasyCratez", font=font(FONT_MARKER, 28), fill=rgba(HID_TEXT, 210), anchor="mm")
    tracked(d, (XY_COL + CELL_W / 2, 590), "LH-1  ECHO WITH A MEMORY", font(FONT_MED, 12), rgba(HID_LINE, 190), track=2)
    return im


def xy_caption_strip():
    """Film strip, one frame per XY MODE: the pad's axis captions and the help under the mode legends.
    Frame size: the whole tab (transparent), so the strip is a single Image widget over everything."""
    frames = []
    for m in range(3):
        fr = Image.new("RGBA", (W, HT), (0, 0, 0, 0))
        d = ImageDraw.Draw(fr)
        title, xcap, ycap, h1, h2 = XY_TEXT[m]
        f = font(FONT_SEMI, 14)
        tracked(d, (PAD_X + PAD_W / 2, PAD_Y + PAD_H - 18), xcap, f, rgba(HID_TEXT, 220), track=2.5)
        t = rotated_text(ycap, f, rgba(HID_TEXT, 220), track=2.5)
        comp(fr, t, (PAD_X + 6, PAD_Y + PAD_H / 2 - t.height / 2))
        tracked(d, (PAD_X + PAD_W - 18, PAD_Y + 24), title, font(FONT_SEMI, 22), rgba(HID_LINE), track=5, anchor="rm")
        fm = font(FONT_MED, 15)
        tracked(d, (XY_CX, XY_HELP_Y[0]), h1, fm, rgba(HID_TEXT, 230), track=0.6)
        tracked(d, (XY_CX, XY_HELP_Y[1]), h2, fm, rgba(HID_TEXT, 230), track=0.6)
        frames.append(fr)
    return frames


def stone_panel(im, x0, y0, w, h, top, bot, seed, radius=30):
    """An enclosure-shaped slab of the old wall."""
    sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 170))
    comp(im, sh.filter(ImageFilter.GaussianBlur(7)))
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(garden.wall(w, h, top, bot, seed=seed), (x0, y0), m)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=(8, 10, 9, 230), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 22), width=1)
    return m


def draw_twisted_tab(widgets):
    im = gradient(W, HT, TW_BACK_TOP, TW_BACK_BOT, 90)
    x0, y0, w, h = FACE_X, PANEL_Y, PANEL_W, PANEL_H
    m = stone_panel(im, x0, y0, w, h, STONE_TOP, STONE_BOT, seed=8)
    stone_panel(im, HID_X, PANEL_Y, PANEL_W, PANEL_H, STONE2_TOP, STONE2_BOT, seed=21)
    # damp places
    comp(im, garden.moss((W, HT), [(40, 600, 120), (330, 630, 150), (610, 560, 90), (700, 440, 110),
                                   (1000, 610, 160), (1230, 80, 90)]))
    # the window, the pink still on inside
    win = garden.window(WIN_W, WIN_H)
    comp(im, win, (WIN_X, WIN_Y))
    wm = wordmark(w, h, WORD_Y - y0, "twisted habits", BONE, mix(STONE_BOT, (0, 0, 0), 0.2), slip=6, size=43)
    im.paste(wm, (x0, y0), ImageChops.multiply(wm.getchannel("A"), m))

    # ---- the growth that has taken it ----
    wordbox = (FACE_CX - 176, WORD_Y - 30, FACE_CX + 196, WORD_Y + 30)
    textbox = (WIN_X + WIN_W + 16, 40, HID_X + PANEL_W - 14, 250)
    platebox = (HID_X + 20, 500, HID_X + PANEL_W - 20, PANEL_Y + PANEL_H)
    pathbox = (FACE_X + 30, 430, FACE_X + PANEL_W - 30, 506)
    avoid = avoid_boxes(widgets, (wordbox, textbox, platebox, pathbox, (FS_X[0] - 60, FS_Y + 40, FS_X[0] + 60, HT),
                                  (FS_X[1] - 60, FS_Y + 40, FS_X[1] + 60, HT)))
    size = (W, HT)
    T = garden.TWISTED
    vines = [
        # up the left edge and over the slab's shoulder
        ([(-4, 640), (10, 590), (28, 516), (10, 440), (27, 362), (11, 284), (28, 206), (12, 128), (26, 60), (14, 18),
          (44, 4), (96, 10)], dict(width=8.0, seed=5, leaf_gap=27, leaf_len=(20, 30), blooms=(0.34, 0.72), tendrils=3)),
        # down between the columns, heavier than on the pink side
        ([(300, -10), (290, 40), (308, 100), (292, 164), (310, 226), (294, 290), (308, 350), (298, 412)],
         dict(width=6.6, seed=13, leaf_gap=26, leaf_len=(18, 28), blooms=(0.5, 0.98), tendrils=2)),
        # the gap between the slab and the wall: growing over both
        ([(642, 640), (632, 580), (648, 500), (630, 420), (648, 340), (632, 258), (647, 176), (633, 96), (644, 30),
          (636, -8)], dict(width=9.0, seed=29, leaf_gap=24, leaf_len=(22, 34), blooms=(0.22, 0.61, 0.9), tendrils=3)),
        # across the window, from the foot of the wall to its top corner
        ([(1012, 640), (1000, 566), (1018, 486), (996, 420), (1004, 350), (968, 286), (912, 236), (852, 196),
          (792, 140), (742, 96), (700, 52), (672, 16)],
         dict(width=8.4, seed=31, leaf_gap=24, leaf_len=(22, 34), blooms=(0.3, 0.5, 0.74), tendrils=3)),
        # a second runner up the window's other side and along its head
        ([(690, 640), (704, 560), (688, 476), (700, 404), (690, 300), (704, 200), (694, 110), (716, 44), (800, 30),
          (900, 40), (1000, 28), (1050, 44)],
         dict(width=6.0, seed=43, leaf_gap=25, leaf_len=(18, 28), blooms=(0.45, 0.8), tendrils=2)),
        # the far right edge
        ([(1284, 640), (1264, 560), (1276, 470), (1258, 380), (1272, 290), (1260, 250)],
         dict(width=6.4, seed=47, leaf_gap=26, leaf_len=(18, 28), blooms=(0.6,), tendrils=1)),
        # along the foot of the slab
        ([(30, 632), (70, 616), (120, 624), (168, 610), (210, 622)], dict(width=4.4, seed=53, leaf_gap=20,
                                                                         leaf_len=(14, 22), blooms=(), tendrils=1)),
        ([(600, 634), (566, 618), (520, 626), (470, 612), (430, 624)], dict(width=4.4, seed=59, leaf_gap=20,
                                                                           leaf_len=(14, 22), blooms=(0.5,), tendrils=1)),
    ]
    for pts, o in vines:
        lyr, _c = garden.vine(size, pts, T, avoid=avoid, withered=True, bloom_r=(8, 11), shadow=170, **o)
        im = garden.lay(im, lyr)

    # ---- print ----
    names = {"Lo Cut": "LO CUT", "Hi Cut": "HI CUT"}
    print_cells(im, [wd for wd in widgets if wd["kind"] == "knob"], names, rgba(BONE), rgba(MOSS, 120), 23)
    d = ImageDraw.Draw(im, "RGBA")
    small = font(FONT_SEMI, 13)
    cap = font(FONT_SEMI, 14)
    for x0c, t1, t2 in ((COL_A, "THE RETURN", "THE REVERB'S WET FILTER"), (COL_B, "THE GROWTH", "ON THE WET, AFTER THE REPEATS")):
        tracked(d, (x0c + CELL_W / 2, 440), t1, cap, rgba(MOSS), track=4)
        tracked(d, (x0c + CELL_W / 2, 458), t2, font(FONT_MED, 11), rgba(MOSS_DIM), track=1.6)
    tracked(d, (FACE_CX, 494), "WET > CRUSH > CODEC > HALL + RETURN > SHARP > OUT", font(FONT_MED, 12),
            rgba(BONE, 170), track=1.4)
    for x, t in zip(FS_X, ("TWISTED", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, small, rgba(MOSS), track=3)
    # the wall's plate, beside the window
    tx = WIN_X + WIN_W + 30
    tracked(d, (tx, 62), "LH-2", font(FONT_SEMI, 18), rgba(BONE), track=3, anchor="lm")
    tracked(d, (tx, 86), "THE OVERGROWN SIDE", font(FONT_SEMI, 14), rgba(MOSS), track=2.4, anchor="lm")
    d.line([(tx, 104), (HID_X + PANEL_W - 34, 104)], fill=rgba(MOSS, 70), width=1)
    fm = font(FONT_MED, 13)
    for i, (a, b) in enumerate((("RETURN", "filters only the hall"), ("CODEC", "starved, stuck, dropped"),
                                ("CRUSH", "rate and bits together"), ("SHARP", "lift, push, glass"),
                                ("GLASS", "the note that rings"))):
        yy = 124 + i * 25
        tracked(d, (tx, yy), a, font(FONT_SEMI, 13), rgba(BONE, 230), track=2, anchor="lm")
        tracked(d, (tx + 70, yy), b, fm, rgba(MOSS_DIM), track=0.6, anchor="lm")
    py = 566
    d.line([(HID_X + 34, py - 34), (HID_X + PANEL_W - 34, py - 34)], fill=rgba(MOSS, 60), width=1)
    tracked(d, (HID_X + 44, py - 6), "NEW SOUND COMES FROM", font(FONT_SEMI, 17), rgba(BONE), track=3, anchor="lm")
    tracked(d, (HID_X + 44, py + 18), "THE LOST OVERGROWN", font(FONT_SEMI, 17), rgba(MOSS), track=3, anchor="lm")
    d.text((HID_X + PANEL_W - 44, py + 8), "GreasyCratez", font=font(FONT_MARKER, 30), fill=rgba(BONE, 235), anchor="rm")
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
def knob_cell(wd):
    s = wd["size"]
    overlay = "knob overlay bipolar" if wd.get("bipolar") else "knob overlay"
    name = "knob_%s_%d%s" % (wd["strip"].split(".")[0], s, "_bi" if wd.get("bipolar") else "")
    accent = (255, 255, 255) if wd["dark"] else PRINT
    children = [focus_child(CELL_W, CELL_H, accent),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127),
                      "%d %d %d %d" % (KX - s // 2, CELL_H // 2 - s // 2, s, s), "No", "Show", "Always"),
                entry("value", "Label", label("Value", argb(wd["vcol"]), 20.0),
                      "%d %d %d %d" % (PILL_X, CELL_H // 2 + 3, PILL_W, VAL_H), "No", "Show", "Always")]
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
        if k == "knob":
            name, cd = knob_cell(wd)
            defs[name] = cd
            ch.append(entry(p, name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x0"], wd["cy"] - CELL_H // 2, CELL_W, CELL_H), "Yes", "Hide", "Always", remap=remap))
        elif k == "lever":
            name, cd = lever_cell(wd)
            defs[name] = cd
            s = wd["size"]
            ch.append(entry(p + " lever", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "Yes", "Hide", "Always", remap=remap))
        elif k == "legend":
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data("stomp_on.png", "stomp_off.png", 1, 1),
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
    defs = {}
    lost_ch = children_for(lw, defs)
    xy_ch = children_for(xw, defs)
    tw_ch = children_for(tw, defs)
    bgc = "ff0c0a14"
    defs_list = list(defs.items())
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs_list.extend(bdefs.items())
    defs_list.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    defs_list.append(("knob overlay bipolar", overlay_component("KnobOverlay", knob_overlay_data(True), bgc)))

    def tab(name, key, children, bg, rects):
        return obj(("version", 1), ("tabName", name), ("fnKeyIndex", key), ("fnKeySubIndex", 0),
                   ("componentDefinition", component_definition([], children, bgc, bg_image=bg)),
                   ("qlinkBoundsData", rects))
    tabs = [tab("LOST", 0, lost_ch, "bg_lost.png", LOST_RECTS), tab("XY", 1, xy_ch, "bg_xy.png", XY_RECTS),
            tab("TWISTED", 2, tw_ch, "bg_twisted.png", TW_RECTS), tab("BENT", 3, bchildren, "bg_bent.png", brects)]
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
        if k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p, demo) * 126))
            comp(im, frame(assets[wd["strip"]], fi, 127), (wd["x0"] + KX - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["x0"] + PILL_X + PILL_W / 2, wd["cy"] + 3 + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "lever":
            s, n = wd["size"], wd["frames"]
            fi = int(round(norm_of(p, demo) * (n - 1)))
            comp(im, frame(assets[wd["strip"]], fi, n), (wd["cx"] - s // 2, wd["cy"] - s // 2))
        elif k == "legend":
            on = int(round(norm_of(p, demo) * (wd["n"] - 1))) == wd["idx"]
            comp(im, assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "stomp":
            s = wd["size"]
            comp(im, assets["stomp_on.png" if norm_of(p, demo) >= 0.5 else "stomp_off.png"], (wd["cx"] - s // 2, wd["cy"] - s // 2))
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
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    lw, xw, tw = lost_widgets(), xy_widgets(), twisted_widgets()
    check_layout(lw, LOST_RECTS, LOST_COLS, "LOST")
    check_layout([w for w in xw if w["kind"] != "xypad"], XY_RECTS, XY_COLS, "XY")
    check_layout(tw, TW_RECTS, TW_COLS, "TWISTED")
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_face.png", knob_strip(KNOB_S))
    save("knob_hidden.png", knob_strip(KNOB_S, shadow=(0, 0, 0)))
    save("knob_twisted.png", knob_strip(KNOB_S, pointer=(246, 206, 220), shadow=(0, 0, 0), cap=IRON))
    save("tog3.png", toggle_strip(TOG, [-1, 0, 1]))
    save("tog3_dark.png", toggle_strip(TOG, [-1, 0, 1], shadow=(0, 0, 0)))
    save("tog2_dark.png", toggle_strip(TOG, [-1, 1], shadow=(0, 0, 0)))
    save("stomp_off.png", stomp(FS))
    save("stomp_on.png", stomp(FS, pressed=True))
    save("led_engage.png", led_strip(LED, [None, RED_LED]))
    save("led_hold.png", led_strip(LED, [None, ICE_LED]))
    save("led_twisted.png", led_strip(LED, [None, ROSE_LED]))
    save("puck.png", puck(PUCK))
    caps = xy_caption_strip()
    strip = Image.new("RGBA", (W, HT * 3), (0, 0, 0, 0))
    for k, fr in enumerate(caps):
        strip.paste(fr, (0, k * HT))
    save("xy_captions.png", strip)
    for wd in lw + xw + tw:
        if wd["kind"] == "legend" and wd["img"] + "_on.png" not in assets:
            for on in (0, 1):
                save(wd["img"] + ("_on.png" if on else "_off.png"),
                     legend_button(wd["text"], on, wd["w"], wd["h"], wd["fg"], wd["pill"], wd["on_text"], wd["size"]))

    bg = draw_lost_tab(lw)
    bg.save(os.path.join(a.out, "bg_lost.png"), optimize=True)
    bg_xy = draw_xy_tab(xw)
    bg_xy.save(os.path.join(a.out, "bg_xy.png"), optimize=True)
    bg_tw = draw_twisted_tab(tw)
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
        out("LOST", render_preview(bg, lw, assets, LOST_RECTS))
        out("LOST (clean)", render_preview(bg, lw, assets))
        out("XY", render_preview(bg_xy, xw, assets, XY_RECTS))
        scrub = dict(DEMO, **{"XY Mode": 1, "XY X": 30, "XY Y": 50, "Hold": 1})
        out("XY (Scrub, Hold)", render_preview(bg_xy, xw, assets, (), scrub))
        out("TWISTED", render_preview(bg_tw, tw, assets, TW_RECTS))
        out("TWISTED (clean)", render_preview(bg_tw, tw, assets))
        out("BENT", bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()

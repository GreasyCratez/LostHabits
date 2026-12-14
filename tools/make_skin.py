#!/usr/bin/env python3
"""Lost Habits skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Yin and yang (the 0.2.1 reskin): the pink side is a real pedal on a pale table, the Twisted side is the same pedal
long after, in the dark. Four tabs (function keys). Every page but BENT is laid out in vertical Q-Link columns of
four, read top to bottom (the Key 61's four Q-Link knobs are a column):
  LOST     the pink side, lit like a product photo. A rose enamel box with black knurled knobs, chrome toggles and
           footswitches, jacks and the DIP block: column A TIME / REPEATS / REACH / MIX, column B the habits SKIP /
           REVERSE / STICK / LOSS, under them the MODE lever (ECHO / WANDER / SCATTER) and the HOLD and ENGAGE
           footswitches. Its print is cherry blossom: a pale tone-on-tone all over, branches in full colour between
           the columns and round the lever. To its right the ivory HIDDEN OPTIONS panel: column C SLICE / WARP /
           SPACE / TONE, column D LEVEL / HEADS / SPREAD / SYNC, and the printed map of the memory.
  XY       the XY pad as the place where the two sides meet (rose in the calm corner, cold light in the far one);
           right: the column X / Y / ORBIT / DEPTH, the XY MODE and memory MODE legends, HOLD / ENGAGE.
  TWISTED  the other side: the same enclosure with the enamel flaked down to rusting steel, hazard tape, rivets,
           neon pointers and lit value windows. Column A THE RETURN (LO CUT / HI CUT / RESO / SWAY, the reverb's wet
           filter), column B THE GROWTH (CODEC / CRUSH / SHARP / GLASS), the TWISTED and ENGAGE footswitches where
           HOLD and ENGAGE are on the pink side; right: a dead city under smog, grown over, a terminal that still
           runs, and one cherry blossom that came through.
  BENT     the circuit-bent board (tools/bent_board.py + tools/bent_spec.py): two Q-Link rows, as before.

The art is drawn from code: tools/hardware.py (lit knobs, footswitches, enclosures, the yin-yang badge),
tools/garden.py (blossoms, vines, petals) and tools/wasteland.py (the Twisted side). One layout table per tab drives
both TUI.json and the previews, so the previews show exactly the geometry the MPC gets (text is approximate: the MPC
draws values in Titillium Web). No MenuOverlay (it draws blank on the MPC): every choice is a toggle with touch
legends; knobs open the KnobOverlay on a double tap. The 0.2.0 skin code is kept in tools/legacy/skin-0.2.0/.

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

# The pink side's inks
WHITE = (255, 251, 249)
GOLD = (255, 214, 120)
ROSE = (244, 150, 184)
# XY pad: where the two sides meet
PAD_TOP, PAD_BOT = (46, 24, 44), (30, 12, 28)
PAD_TEXT = (255, 236, 244)
# Twisted: steel, rust, bone print; cyan for THE RETURN, magenta for THE GROWTH
BONE = wl.BONE
CYAN, MAGENTA = wl.CYAN, wl.MAGENTA
TW_VAL_A, TW_VAL_B = (170, 255, 244), (255, 184, 224)
ROSE_LED = (255, 112, 164)
HORIZON = 372
TERM_X, TERM_Y, TERM_W, TERM_H = HID_X + 262, 322, 340, 264
WALL_Y = 506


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


def lost_widgets():
    wg = []
    for x0, names, strip in ((COL_A, ("Time", "Repeats", "Reach", "Mix"), "knob_face.png"),
                             (COL_B, ("Skip", "Reverse", "Stick", "Loss"), "knob_habit.png")):
        for row, p in enumerate(names):
            wg.append(kw(p, x0, row, strip, PRINT, "face"))
    for row, p in enumerate(("Slice", "Warp", "Space", "Tone")):
        wg.append(kw(p, COL_C, row, "knob_hidden.png", HID_TEXT, "hid", bipolar=(p == "Tone")))
    wg.append(kw("Level", COL_D, 0, "knob_hidden.png", HID_TEXT, "hid", bipolar=True))
    # column D, under LEVEL: three toggles, their legends where a knob's value would be
    for row, p, texts, lw, strip, frames in ((1, "Heads", ("1", "2", "3"), 34, "tog3_dark.png", 3),
                                             (2, "Spread", ("OFF", "ON"), 50, "tog2_dark.png", 2),
                                             (3, "Sync", ("OFF", "ON"), 50, "tog2_dark.png", 2)):
        cy = LEVER_Y[row]
        wg.append(dict(kind="lever", param=p, cx=COL_D + KX, cy=cy, strip=strip, frames=frames, size=TOG, accent=PRINT))
        wg += legends(p, texts, COL_D + PILL_X - 2, cy + 3, lw, VAL_H, PRINT, HID_PILL, WHITE, 17, "lg_" + p.lower())
    # MODE: the three-way lever; its printed legends are touch buttons
    wg.append(dict(kind="lever", param="Mode", cx=FACE_CX, cy=MODE_Y, strip="tog3.png", frames=3, size=TOG, accent=PRINT))
    wg += legends("Mode", ("ECHO", "WANDER", "SCATTER"), FACE_CX - 150, LEG_Y, 100, LEG_H, PRINT, PRINT, WHITE, 16, "lg_mode")
    wg += footswitches(FS_X, ("Hold", "Engage"), ("led_hold.png", "led_engage.png"))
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


def twisted_widgets():
    wg = []
    for x0, names, strip, vcol in ((COL_A, ("Lo Cut", "Hi Cut", "Reso", "Sway"), "knob_tw_a.png", TW_VAL_A),
                                   (COL_B, ("Codec", "Crush", "Sharp", "Glass"), "knob_tw_b.png", TW_VAL_B)):
        for row, p in enumerate(names):
            wg.append(kw(p, x0, row, strip, vcol, "tw"))
    wg += footswitches(FS_X, ("Twisted", "Engage"), ("led_twisted.png", "led_engage.png"), img="stomp_tw")
    return wg


def col_rect(x0, rows=None, cw=None, ch=None):
    rows = rows or ROWS_Y
    cw, ch = cw or CELL_W, ch or CELL_H
    return "%d %d %d %d" % (x0 - QPAD, rows[0] - ch // 2 - QPAD, cw + 2 * QPAD, rows[3] - rows[0] + ch + 2 * QPAD)


LOST_COLS = [["Time", "Repeats", "Reach", "Mix"], ["Skip", "Reverse", "Stick", "Loss"],
             ["Slice", "Warp", "Space", "Tone"], ["Level", "Heads", "Spread", "Sync"]]
LOST_RECTS = None   # set once the deck geometry is defined (see deck_rect)
XY_COLS = [["XY X", "XY Y", "Orbit", "XY Depth"]]
XY_RECTS = [col_rect(XY_COL)]
TW_COLS = [["Lo Cut", "Hi Cut", "Reso", "Sway"], ["Codec", "Crush", "Sharp", "Glass"]]
TW_RECTS = None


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
SLOT_FACE = dict(fill=(255, 244, 240), dark=(110, 30, 70, 110), light=(255, 255, 255, 110))
SLOT_HID = dict(fill=(246, 230, 232), dark=(110, 40, 76, 90), light=(255, 255, 255, 200))
SLOT_VFD_A = dict(fill=(4, 14, 16), dark=(0, 0, 0, 220), light=(70, 236, 220, 70))
SLOT_VFD_B = dict(fill=(16, 6, 14), dark=(0, 0, 0, 220), light=(255, 72, 176, 70))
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


def wordmark(w, h, cy, word, col, echo_from, fontf, slip=-5, size=50, echoes=((22, 0.12), (11, 0.26)), slips=None,
             track=2):
    """The name with an echo of itself drifting off to the right and one slice of it slipped, as if a head stuck
    for a moment. echoes: (dx, share of col[, colour]); slips: (y0, y1, dx) bands relative to cy. RGBA, panel-local,
    drawn at 2x."""
    k = 2
    big = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    fnt = fontf(size * k)
    track = track * k
    probe = ImageDraw.Draw(big)
    widths = [probe.textlength(ch, font=fnt) for ch in word]
    total = sum(widths) + track * (len(word) - 1)

    def text_layer(c, dx, alpha=255):
        lyr = Image.new("RGBA", big.size, (0, 0, 0, 0))
        dl = ImageDraw.Draw(lyr)
        x = w * k / 2 - total / 2 + dx
        for ch, cw in zip(word, widths):
            dl.text((x, cy * k), ch, font=fnt, fill=rgba(c, alpha), anchor="lm")
            x += cw + track
        return lyr
    for e in echoes:
        c = e[2] if len(e) > 2 else mix(echo_from, col, e[1])
        big.alpha_composite(text_layer(c, e[0] * k, 255 if len(e) < 3 else int(255 * e[1])))
    main = text_layer(col, 0)
    pad = 40
    canvas = Image.new("RGBA", (w * k + 2 * pad * k, h * k), (0, 0, 0, 0))   # room for the slipped slices
    cut_main = main.copy()
    bands = []
    for (b0, b1, dx) in (((1, 4, slip),) if slips is None else slips):
        y0, y1 = int((cy + b0) * k), int((cy + b1) * k)
        bands.append((main.crop((0, y0, w * k, y1)), y0, dx))
        ImageDraw.Draw(cut_main).rectangle([0, y0, w * k, y1 - 1], fill=(0, 0, 0, 0))
    canvas.alpha_composite(cut_main, (pad * k, 0))
    for band, y0, dx in bands:
        canvas.alpha_composite(band, (pad * k + dx * k, y0))
    big.alpha_composite(canvas.crop((pad * k, 0, pad * k + w * k, h * k)))
    return downsample(big, w, h)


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


def draw_lost_tab(widgets):
    im = table()
    x0, y0, w, h = FACE_X, PANEL_Y, PANEL_W, PANEL_H
    hx = HID_X
    # ---- the rose pedal: jacks and the DIP block first (the box hides their inner ends) ----
    for jy in (150, 470):
        hw.jack(im, x0, jy, -1)
        hw.jack(im, x0 + w, jy, 1)
    for dxp in (150, 352):
        hw.dip_block(im, x0 + dxp, 0, 110)
    hw.enclosure(im, x0, y0, w, h, enamel(w, h, BODY_HI, BODY_LO, 2), bevel=16, height=22, gloss=0.34, shadow=170,
                 shadow_col=(96, 50, 70), sheen=0.085)
    clip = face_mask(x0, y0, w, h)
    ivory_panel(im)
    title = rotated_text("HIDDEN OPTIONS", mont(15), rgba(PRINT_SOFT), track=4)
    comp(im, title, ((FACE_X + PANEL_W + HID_X) // 2 - title.width // 2, HT // 2 - title.height // 2))

    # ---- the print: cherry blossom. First one pale ink over the whole face, then the branches in full colour ----
    lay_on(im, garden.tone_print((W, HT), (x0, y0, x0 + w, y0 + h), garden.TONE, seed=7, count=30, r=(30, 60), alpha=86), clip)
    wordbox = (FACE_CX - 152, WORD_Y - 30, FACE_CX + 172, WORD_Y + 30)
    mapbox = (hx + 20, RULE_Y, hx + PANEL_W - 20, PANEL_Y + PANEL_H)
    avoid = avoid_boxes(widgets, (wordbox, mapbox, (FS_X[0] - 60, FS_Y + 40, FS_X[0] + 60, HT),
                                  (FS_X[1] - 60, FS_Y + 40, FS_X[1] + 60, HT)))
    size = (W, HT)
    L = garden.LOST
    sources = []
    branches = [
        # down between the two columns
        ([(304, -8), (311, 40), (298, 96), (312, 150), (299, 212), (311, 270), (300, 330), (309, 384), (302, 420)],
         dict(width=3.6, seed=23, leaf_gap=30, blooms=(0.1, 0.3, 0.5, 0.7, 0.9), bloom_r=(12, 15))),
        # up the left edge
        ([(18, 640), (25, 590), (17, 520), (28, 446), (18, 368), (28, 290), (17, 212), (27, 134), (19, 64), (27, 16)],
         dict(width=3.4, seed=11, leaf_gap=30, blooms=(0.22, 0.4, 0.58, 0.76, 0.93), bloom_r=(10, 13))),
        # up the right edge
        ([(604, 640), (597, 590), (607, 520), (595, 446), (606, 368), (595, 290), (607, 212), (597, 134), (605, 64),
          (597, 16)], dict(width=3.4, seed=37, leaf_gap=30, blooms=(0.14, 0.32, 0.5, 0.68, 0.86), bloom_r=(10, 13))),
        # a sprig each side of the lever
        ([(142, 492), (168, 463), (206, 445), (250, 441), (274, 430)],
         dict(width=3.0, seed=41, leaf_gap=24, blooms=(), tendrils=1)),
        ([(492, 492), (466, 463), (428, 445), (384, 441), (358, 430)],
         dict(width=3.0, seed=43, leaf_gap=24, blooms=(), tendrils=1)),
    ]
    for pts, o in branches:
        lyr, c = garden.vine(size, pts, L, avoid=avoid, shadow=0, lush=True, **o)
        lay_on(im, lyr, clip)
        sources += c
    clusters = [(174, 446, 18), (214, 467, 13), (248, 438, 15), (152, 471, 10), (270, 467, 9),
                (458, 446, 18), (418, 467, 13), (384, 438, 15), (480, 471, 10), (362, 467, 9),
                (44, 606, 11), (588, 606, 11)]
    lay_on(im, garden.spray(size, clusters, L, seed=5, buds=0.0), clip)
    sources += [(c_[0], c_[1]) for c_ in clusters[:10]]
    # loose petals, printed: every blossom sheds a few to the right
    lay_on(im, garden.wind(size, sources, L, seed=5, per=3, reach=(24, 250), drift=0.14, avoid=avoid, clip=(0, 0, W, HT)), clip)

    fontf = lambda sz: mont(sz, "ExtraBold")   # noqa: E731
    # (no echo and no slipped slice on this side: the pink side is the clean one. The Twisted side has the glitch.)
    wm_shadow = wordmark(w, h, WORD_Y - y0, "lost habits", PRINT, BODY, fontf, size=46, echoes=(), track=0.5, slips=())
    wm = wordmark(w, h, WORD_Y - y0, "lost habits", WHITE, BODY, fontf, size=46, echoes=(), track=0.5, slips=())
    local = clip.crop((x0, y0, x0 + w, y0 + h))
    soft = wm_shadow.getchannel("A").filter(ImageFilter.GaussianBlur(1.6)).point(lambda v: int(v * 0.62))
    im.paste(wm_shadow, (x0 + 1, y0 + 3), ImageChops.multiply(soft, local))
    im.paste(wm, (x0, y0), ImageChops.multiply(wm.getchannel("A"), local))

    # ---- print ----
    names = {"XY X": "X", "XY Y": "Y", "XY Depth": "DEPTH"}
    face = [wd for wd in widgets if wd["kind"] == "knob" and wd["group"] == "face"]
    hid = [wd for wd in widgets if wd["kind"] == "knob" and wd["group"] == "hid"]
    print_cells(im, face, names, mont(19), rgba(PRINT), rgba(PRINT, 150), SLOT_FACE)
    print_cells(im, hid, names, mont(19), rgba(HID_TEXT), rgba(HID_LINE, 170), SLOT_HID)
    d = ImageDraw.Draw(im, "RGBA")
    small = mont(13)
    for x, t in zip(FS_X, ("HOLD", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, small, rgba(PRINT), track=2.4)
    # hidden panel: toggle names, the memory map, the model plate
    lab = mont(19)
    for row, name in ((1, "HEADS"), (2, "SPREAD"), (3, "SYNC")):
        tracked(d, (COL_D + NAME_X, LEVER_Y[row] - 17), name, lab, rgba(HID_TEXT), track=0.8, anchor="lm")
    rule = rgba(HID_LINE, 110)
    d.line([(hx + 30, RULE_Y), (hx + PANEL_W - 30, RULE_Y)], fill=rule, width=1)
    memory_map(d, hx + 44, 482, PANEL_W - 88, HID_LINE, HID_TEXT, PRINT_SOFT)
    tw_ = tracked(d, (hx + PANEL_W / 2, 536), "ECHO: TAPS AT TIME x1 x2 x3    WANDER: HEADS DRIFT    SCATTER: ANYWHERE",
                  font(FONT_SEMI, 14), rgba(PRINT), track=0.8)
    assert tw_ < PANEL_W - 60, tw_
    py = 586
    d.line([(hx + 30, py - 30), (hx + PANEL_W - 30, py - 30)], fill=rule, width=1)
    badge(im, hx + 58, py + 6, 40, pink=BODY, ring=PRINT)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (hx + 90, py - 4), "LH-1  ECHO WITH A MEMORY", mont(15), rgba(HID_TEXT), track=2.2, anchor="lm")
    tracked(d, (hx + 90, py + 18), "IT FORGETS A LITTLE EVERY TIME", font(FONT_SEMI, 14), rgba(PRINT_SOFT), track=1.8, anchor="lm")
    gc_mark(im, (hx + PANEL_W - 40, py + 6), 17, HID_TEXT, anchor="rm")
    # a few real petals have come down on the table and the panel (it is a photo of a spring day)
    lay_on(im, garden.fallen(size, [(640, 96), (636, 456), (648, 566), (948, 244), (936, 400), (1240, 438)], L, seed=3))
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


TW_RIVETS = [(15, 15), (597, 15), (15, 601), (597, 601), (14, 112), (14, 212), (14, 312), (598, 112), (598, 212),
             (598, 312), (36, 430), (576, 430), (306, 16), (306, 600)]


def draw_twisted_tab(widgets):
    size = (W, HT)
    # ---- far to near: smog sky and the low sun, three rows of dead towers, a road that ends in the air ----
    im = wl.sky(W, HT, HORIZON, sun=(0.672, -30), sun_r=112).convert("RGB")
    far, _t = wl.skyline(size, HORIZON, 11, 30, 120, 12, 34, (118, 92, 62), x0=600, ruin=0.6)
    lay_on(im, far)
    lay_on(im, wl.haze(size, 190, HORIZON, (232, 150, 76), 110))
    mid, _mt = wl.skyline(size, HORIZON + 14, 12, 50, 176, 22, 52, (52, 50, 44), x0=600, lights=0.006, ruin=0.8,
                          growth=(34, 60, 50))
    lay_on(im, mid)
    lay_on(im, wl.haze(size, 230, HORIZON + 14, (170, 112, 62), 90))
    # something is still burning out there: smoke across the sun, the fires under it
    lay_on(im, wl.smoke(size, 786, HORIZON + 30, 300, 3, drift=0.5))
    lay_on(im, wl.smoke(size, 866, HORIZON + 36, 250, 9, drift=0.62, width=(6, 52), alpha=150))
    lay_on(im, wl.smoke(size, 1010, HORIZON - 40, 280, 14, drift=0.45, width=(8, 70), alpha=140))
    dark = (11, 15, 19)
    grown = (14, 44, 30)
    rubble, _r = wl.skyline(size, HORIZON + 44, 23, 14, 56, 14, 40, dark, x0=760, x1=950, ruin=1.6, growth=grown)
    lay_on(im, rubble)
    near, ntops = wl.skyline(size, HORIZON + 44, 21, 150, 330, 44, 96, dark, x0=958, lights=0.012, ruin=0.75, growth=grown)
    lay_on(im, near)
    py_layer, arm_ends = wl.pylon(size, (902, HORIZON + 50), 272, -9.0, dark)
    lay_on(im, py_layer)
    lay_on(im, wl.overpass(size, 606, 806, 262, dark, pillars=(664, 752), ground=HORIZON + 50, growth=grown))
    # signs still lit (made-up glyphs: it is no language), and one word in the old pink, on the road's pillar
    lay_on(im, wl.sign(size, 738, 298, 28, 118, wl.PINK, 5, text="LOST", fnt=mont(22, "ExtraBold")))
    lay_on(im, wl.sign(size, 656, 310, 16, 62, CYAN, 31))
    lay_on(im, wl.sign(size, 1136, 150, 18, 84, MAGENTA, 51))
    lay_on(im, wl.sign(size, 1204, 196, 16, 70, wl.ACID, 52))
    # fires in the rubble, a warning lamp that still blinks on the pylon, a strip light under the road
    lay_on(im, wl.lamps(size, [(790, HORIZON + 34, 3.2, wl.AMBER), (868, HORIZON + 40, 2.6, (255, 120, 50)),
                               (826, HORIZON + 44, 1.8, wl.AMBER), (arm_ends[-1][0] + 14, arm_ends[-1][1] - 26, 2.4, (255, 60, 50))],
                        blur=8.0))
    strip = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(strip).line([(676, 284), (738, 286)], fill=rgba(CYAN), width=2)
    lay_on(im, wl.glow(strip, 6.0, 1.8))
    cols = [MAGENTA, wl.ACID, CYAN, MAGENTA]
    k = 0
    for (tx, ty, tw_) in ntops:
        if tx < 960 or tx + tw_ > W - 6 or ty > 250:
            continue
        lay_on(im, wl.sign(size, int(tx + tw_ * 0.5 - 8), int(ty + 24 + 14 * (k % 2)), 16, 56 + 14 * (k % 3), cols[k % 4], 40 + k))
        k += 1
    # cables: from the pylon's arms off to both sides, and two heavy ones across the top of the picture
    cl = Image.new("RGBA", (W * 2, HT * 2), (0, 0, 0, 0))
    cd = ImageDraw.Draw(cl)
    hang = []
    for i, e in enumerate(arm_ends):
        target = (806 - 8 * i, 268 + 3 * i) if e[0] < 880 else (1290, 150 + 40 * i)
        hang += wl.cable(cd, e, target, 30 + 8 * i, (6, 9, 10, 255), width=2, k=2)[5:-3:5]
    hang += wl.cable(cd, (640, 70), (1284, 120), 60, (5, 7, 8, 255), width=3, k=2)[3:-2:3]
    hang += wl.cable(cd, (640, 26), (1284, 226), 96, (5, 7, 8, 255), width=4, k=2)[4:-2:4]
    rng = np.random.default_rng(8)
    for (hx_, hy_) in hang:                                # what grows on a cable hangs straight down
        ln = float(rng.uniform(6, 34))
        cd.line([(hx_ * 2, hy_ * 2), (hx_ * 2 + float(rng.uniform(-2, 2)), (hy_ + ln) * 2)], fill=(16, 44, 30, 255), width=2)
        if rng.random() < 0.5:
            cd.ellipse([(hx_ - 2.5) * 2, (hy_ + ln - 3) * 2, (hx_ + 2.5) * 2, (hy_ + ln + 3) * 2], fill=(26, 66, 42, 255))
    lay_on(im, cl)
    # ground fog with the city's light in it
    lay_on(im, wl.haze(size, HORIZON - 10, HORIZON + 130, (110, 84, 50), 120))

    # ---- near us: a broken wall, pipes, the terminal ----
    for py_, rad, seed_, fl in ((462, 9, 3, (30, 190, 250)), (486, 13, 6, (80, 236))):
        p_ = wl.pipe(TERM_X - 600, rad, seed=seed_, flanges=fl)
        im.paste(p_, (632, py_), p_)
    wall = wl.concrete(W - 632, HT - WALL_Y + 4, seed=5, cracks_from=0.47)
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rectangle([632, WALL_Y + 14, W, HT], fill=(0, 0, 0, 150))
    lay_on(im, sh.filter(ImageFilter.GaussianBlur(10)))
    im.paste(wall, (632, WALL_Y), wall)
    lines = [("LH-2 // THE OVERGROWN SIDE", "h"), ("", ""),
             (("RETURN", "filters only the hall"), "t"), (("CODEC", "starved, stuck, dropped"), "t"),
             (("CRUSH", "rate and bits together"), "t"), (("SHARP", "lift, push, glass"), "t"),
             (("GLASS", "the note that rings"), "t"), ("", ""),
             ("WET > CRUSH > CODEC >", "d"), ("HALL + RETURN > SHARP > OUT", "d")]
    term = wl.terminal(TERM_W, TERM_H, lines, font(FONT_MED, 30), font(FONT_SEMI, 32))
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([TERM_X + 6, TERM_Y + 12, TERM_X + TERM_W + 8, TERM_Y + TERM_H + 12], radius=16, fill=(0, 0, 0, 190))
    lay_on(im, sh.filter(ImageFilter.GaussianBlur(9)))
    im.paste(term, (TERM_X, TERM_Y), term)
    # its light on the wall under it
    spill = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(spill).ellipse([TERM_X + 30, TERM_Y + TERM_H - 30, TERM_X + TERM_W - 30, TERM_Y + TERM_H + 40], fill=rgba(wl.PHOSPHOR, 46))
    lay_on(im, spill.filter(ImageFilter.GaussianBlur(22)))
    # stencil and spray on the wall, on a patch someone rollered dark first
    patch = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(patch).rounded_rectangle([650, WALL_Y + 30, 916, WALL_Y + 118], radius=8, fill=(8, 10, 10, 150))
    lay_on(im, patch.filter(ImageFilter.GaussianBlur(6)))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (664, WALL_Y + 46), "NEW SOUND COMES FROM", font(FONT_SEMI, 17), rgba(BONE, 235), track=3, anchor="lm")
    tracked(d, (664, WALL_Y + 68), "THE LOST OVERGROWN", font(FONT_SEMI, 17), rgba(wl.ACID, 235), track=3, anchor="lm")
    tag = Image.new("RGBA", size, (0, 0, 0, 0))
    gc_mark(tag, (666, WALL_Y + 101), 18, wl.PINK, anchor="lm", a=250)
    lay_on(im, tag.filter(ImageFilter.GaussianBlur(0.5)))
    badge(im, 888, WALL_Y + 92, 46, pink=(214, 132, 160), dark=(14, 18, 20), ring=(10, 12, 12), glow=MAGENTA)

    # ---- the pedal, long after ----
    x0, y0, w, h = FACE_X, PANEL_Y, PANEL_W, PANEL_H
    keep = [(wd["x0"] - x0 - 6, wd["cy"] - y0 - CELL_H // 2 - 2, wd["x0"] - x0 + CELL_W + 6, wd["cy"] - y0 + CELL_H // 2 + 2)
            for wd in widgets if wd["kind"] == "knob"]
    keep += [(40, 422, w - 40, 470), (150, 530, w - 132, 600), (40, 594, w - 40, 614)]
    A, relief = wl.ruin(w, h, BODY, seed=8, keep_clear=keep, rivets=TW_RIVETS, seams=[(10, 418, w - 10, 418)],
                        hazard=[(154, 474, 458, 496)])
    ImageDraw.Draw(im).rectangle([0, 0, x0 + 20, HT], fill=(6, 8, 9))
    for jy in (150, 470):
        hw.jack(im, x0, jy, -1, tone=0.8)
        hw.jack(im, x0 + w, jy, 1, tone=0.8)
    hw.enclosure(im, x0, y0, w, h, A, bevel=16, height=22, gloss=0.12, shadow=230, sh_off=(8, 12), sh_blur=14, relief=relief)
    slab_clip = face_mask(x0, y0, w, h, inset=2)
    wm = wordmark(w, h, WORD_Y - y0, "twisted habits", (255, 236, 248), (0, 0, 0), lambda sz: mont(sz, "ExtraBold"),
                  size=38, echoes=((-3, 0.9, CYAN), (3, 0.9, MAGENTA)), slips=((-12, -10, 6), (9, 11, -5)),
                  track=0.8)
    wml = Image.new("RGBA", size, (0, 0, 0, 0))
    wml.alpha_composite(wm, (x0, y0))
    halo = wml.filter(ImageFilter.GaussianBlur(10))
    halo_c = Image.new("RGBA", size, rgba(MAGENTA, 0))
    halo_c.putalpha(halo.getchannel("A").point(lambda v: min(255, int(v * 0.75))))
    lay_on(im, halo_c, slab_clip)
    lay_on(im, wml, slab_clip)

    # ---- the growth that has taken it: dark vines, their buds lit ----
    wordbox = (FACE_CX - 176, WORD_Y - 30, FACE_CX + 196, WORD_Y + 30)
    capbox = (FACE_X + 30, 428, FACE_X + PANEL_W - 30, 474)
    termbox = (TERM_X + 16, TERM_Y + 10, TERM_X + TERM_W - 16, TERM_Y + TERM_H - 26)
    wallbox = (644, WALL_Y + 18, 924, WALL_Y + 122)
    avoid = avoid_boxes(widgets, (wordbox, capbox, termbox, wallbox, (FS_X[0] - 60, FS_Y + 40, FS_X[0] + 60, HT),
                                  (FS_X[1] - 60, FS_Y + 40, FS_X[1] + 60, HT)))
    T = garden.TWISTED
    vines = [
        # up the left edge and over the box's shoulder
        ([(-4, 640), (10, 590), (28, 516), (10, 440), (27, 362), (11, 284), (28, 206), (12, 128), (26, 60), (14, 18),
          (44, 4), (96, 10)], dict(width=7.4, seed=5, leaf_gap=27, leaf_len=(20, 30), blooms=(0.34, 0.72), tendrils=3)),
        # down between the columns
        ([(300, -10), (290, 40), (308, 100), (292, 164), (310, 226), (294, 290), (308, 350), (298, 412)],
         dict(width=6.0, seed=13, leaf_gap=26, leaf_len=(18, 28), blooms=(0.24, 0.98), tendrils=2)),
        # the gap between the box and the city: growing over both
        ([(642, 640), (632, 580), (648, 500), (630, 420), (648, 340), (632, 258), (647, 176), (633, 96), (644, 30),
          (636, -8)], dict(width=9.0, seed=29, leaf_gap=24, leaf_len=(22, 34), blooms=(0.22, 0.44, 0.61, 0.9), tendrils=3)),
        # up over the terminal's corner
        ([(1290, 620), (1262, 560), (1272, 470), (1250, 380), (1262, 318), (1222, 300), (1180, 312)],
         dict(width=7.0, seed=47, leaf_gap=24, leaf_len=(18, 30), blooms=(0.3, 0.62, 0.95), tendrils=2)),
        # hanging in from the top of the picture
        ([(760, -10), (772, 40), (756, 92), (770, 150), (760, 196)],
         dict(width=5.0, seed=61, leaf_gap=24, leaf_len=(16, 26), blooms=(0.55, 1.0), tendrils=1)),
        ([(1110, -10), (1098, 36), (1114, 84), (1102, 120)],
         dict(width=4.4, seed=67, leaf_gap=22, leaf_len=(14, 24), blooms=(1.0,), tendrils=1)),
        # along the wall's top and the foot of the box
        ([(650, 524), (700, 506), (760, 516), (820, 502), (880, 514), (928, 500)],
         dict(width=5.0, seed=71, leaf_gap=22, leaf_len=(16, 24), blooms=(0.2, 0.7), tendrils=2)),
        ([(30, 632), (70, 616), (120, 624), (168, 610), (210, 622)], dict(width=4.4, seed=53, leaf_gap=20,
                                                                         leaf_len=(14, 22), blooms=(0.6,), tendrils=1)),
        ([(600, 634), (566, 618), (520, 626), (470, 612), (430, 624)], dict(width=4.4, seed=59, leaf_gap=20,
                                                                           leaf_len=(14, 22), blooms=(0.5,), tendrils=1)),
    ]
    buds = []
    palette = (CYAN, MAGENTA, wl.ACID, MAGENTA, CYAN)
    for vi, (pts, o) in enumerate(vines):
        lyr, cs = garden.vine(size, pts, T, avoid=avoid, bloom_r=(8, 11), shadow=190, draw_blooms=False, **o)
        lay_on(im, lyr)
        for ci, (bx, by) in enumerate(cs):
            buds.append((bx, by, 3.4 if (vi + ci) % 3 else 4.4, palette[(vi * 2 + ci) % 5]))
    lay_on(im, garden.glow_dots(size, buds, blur=8.0))
    # ...and one cherry blossom came through, the same as on the other side
    bx, by = 300, 196
    halo = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(halo).ellipse([bx - 30, by - 30, bx + 30, by + 30], fill=rgba(wl.PINK, 120))
    lay_on(im, halo.filter(ImageFilter.GaussianBlur(12)))
    lay_on(im, garden.spray(size, [(bx, by, 15)], garden.LOST, seed=2, leaves=0))

    # ---- print: bone stencil, lit windows for the values, the two section names as signs ----
    names = {"Lo Cut": "LO CUT", "Hi Cut": "HI CUT"}
    print_cells(im, [wd for wd in widgets if wd["kind"] == "knob"], names, font(FONT_SEMI, 23), rgba(BONE), rgba(BONE, 120),
                lambda wd: SLOT_VFD_A if wd["x0"] == COL_A else SLOT_VFD_B, track=2.0)
    band = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle([FACE_X + 26, 430, FACE_X + PANEL_W - 26, 473], radius=10, fill=(4, 6, 7, 170))
    lay_on(im, band.filter(ImageFilter.GaussianBlur(5)))
    for x0c, t1, t2, col in ((COL_A, "THE RETURN", "THE REVERB'S WET FILTER", CYAN),
                             (COL_B, "THE GROWTH", "ON THE WET, AFTER THE REPEATS", MAGENTA)):
        lay_on(im, wl.neon_text(size, (x0c + CELL_W / 2, 441), "  ".join(t1.split()), font(FONT_SEMI, 21), col, blur=5.0, gain=1.5))
        d = ImageDraw.Draw(im, "RGBA")
        tracked(d, (x0c + CELL_W / 2, 463), t2, font(FONT_SEMI, 15), rgba(BONE, 245), track=0.9)
    d = ImageDraw.Draw(im, "RGBA")
    for x, t in zip(FS_X, ("TWISTED", "ENGAGE")):
        tracked(d, (x, FS_Y + FS // 2 + 9), t, font(FONT_SEMI, 15), rgba(BONE), track=3)
    return im


# ------------------------------------------------------------------------------------------------------------------
# 0.3.0: LOST and TWISTED as a 3D pedal (tools/render_pedal.py, Blender; the print is tools/face_paint.py) with a control
# deck beside it. The plate and its anchors are checked in under tools/chassis/, so this script needs only Pillow and numpy.
# ------------------------------------------------------------------------------------------------------------------
import face_geom as G  # noqa: E402

CHASSIS = os.path.join(HERE, "chassis")
ANCH = {}
for _side in ("lost", "twisted"):
    with open(os.path.join(CHASSIS, "anchors_%s.json" % _side), encoding="utf-8") as _f:
        ANCH[_side] = json.load(_f)
FACE_S, FACE_UP = 64, 26                  # a face knob's film strip cell (pointer only); the cap's centre sits FACE_UP from its top
PSS = 4
DPX, DPY, DPW, DPH = 398, 8, 874, 612     # the deck panel
DK_X = [416, 628, 840, 1052]              # four Q-Link columns, 212 apart
DK_ROWS = [76, 172, 268, 364]
DK = dict(cw=196, ch=94, kx=44, name_x=92, pill_x=88, pill_w=104, size=72)
LEDP = 30                                 # the lamps on the pedal itself
KEY_Y, KEY_LED_Y = 548, 486
SLOT_DECK = dict(fill=(246, 230, 232), dark=(110, 40, 76, 90), light=(255, 255, 255, 200))
DECK_TXT = (84, 20, 56)


def dkw(p, col, row, strip, vcol, group, bipolar=False, accent=None):
    return dict(kind="knob", param=p, x0=DK_X[col], cy=DK_ROWS[row], strip=strip, vcol=vcol, group=group,
                accent=accent or (BONE if group == "tw" else PRINT), bipolar=bipolar, **DK)


def face_origin(side, slot):
    c = ANCH[side]["knobs"][slot]["c"]
    return int(round(c[0] - FACE_S / 2.0)), int(round(c[1] - FACE_UP))


def pedal_widgets(side):
    """The live parts drawn on the 3D pedal."""
    a = ANCH[side]
    wg = []
    if side == "lost":
        x0, y0, w, h = a["toggle_patch"]
        wg.append(dict(kind="toggle3", param="Mode", x=x0, y=y0, cw=w, ch=h, strip="face_mode.png"))
    for slot, p in zip(G.SLOT_ORDER, G.NAMES[side]):
        x, y = face_origin(side, slot)
        wg.append(dict(kind="face", param=p, x=x, y=y, cw=FACE_S, ch=FACE_S, strip="face_%s_%s.png" % (side, slot)))
    params = ("Hold", "Engage") if side == "lost" else ("Twisted", "Engage")
    strips = ("led_p_hold.png", "led_p_engage.png") if side == "lost" else ("led_p_twisted.png", "led_p_engage.png")
    for i, (p, st) in enumerate(zip(params, strips)):
        c = a["leds"][i]["c"]
        wg.append(dict(kind="led", param=p, cx=int(round(c[0])), cy=int(round(c[1])), size=LEDP, strip=st, frames=2))
        f = a["feet"][i]
        fx0, fx1 = int(f["left"][0]) - 2, int(f["right"][0]) + 3
        fy0, fy1 = int(f["top"][1]) - 2, int(f["bottom"][1]) + 3
        wg.append(dict(kind="clearbtn", param=p, x=fx0, y=fy0, cw=fx1 - fx0, ch=fy1 - fy0))
    return wg


def lost_deck_widgets():
    wg = []
    for col, names, strip in ((0, ("Time", "Repeats", "Reach", "Mix"), "knob_dk_a.png"),
                              (1, ("Skip", "Reverse", "Stick", "Loss"), "knob_dk_a.png"),
                              (2, ("Slice", "Warp", "Space", "Tone"), "knob_dk_a.png")):
        for row, p in enumerate(names):
            wg.append(dkw(p, col, row, strip, HID_TEXT, "dk", bipolar=(p == "Tone"), accent=PRINT))
    wg.append(dkw("Level", 3, 0, "knob_dk_a.png", HID_TEXT, "dk", bipolar=True, accent=PRINT))
    for row, p, texts, lw, strip, frames in ((1, "Heads", ("1", "2", "3"), 34, "tog3_dark.png", 3),
                                             (2, "Spread", ("OFF", "ON"), 50, "tog2_dark.png", 2),
                                             (3, "Sync", ("OFF", "ON"), 50, "tog2_dark.png", 2)):
        cy = (175, 277, 378)[row - 1]      # the levers are shorter than a knob cell: spread so the last one ends on the frame's gap
        wg.append(dict(kind="lever", param=p, cx=DK_X[3] + DK["kx"], cy=cy, strip=strip, frames=frames, size=TOG, accent=PRINT))
        wg += legends(p, texts, DK_X[3] + DK["pill_x"] - 2, cy + 3, lw, VAL_H, PRINT, HID_PILL, WHITE, 17, "lg_" + p.lower())
    wg += legends("Mode", ("ECHO", "WANDER", "SCATTER"), DK_X[0], 434, 104, 30, PRINT, HID_PILL, WHITE, 16, "lg_mode")
    for x, p, strip in ((1076, "Hold", "led_hold.png"), (1196, "Engage", "led_engage.png")):
        wg.append(dict(kind="led", param=p, cx=x, cy=KEY_LED_Y, size=LED, strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=KEY_Y, size=FS, img="stomp"))
    return wg


def twisted_deck_widgets():
    wg = []
    for col, names, strip, vcol in ((0, ("Lo Cut", "Hi Cut", "Reso", "Sway"), "knob_dk_tw_a.png", TW_VAL_A),
                                    (1, ("Codec", "Crush", "Sharp", "Glass"), "knob_dk_tw_b.png", TW_VAL_B)):
        for row, p in enumerate(names):
            wg.append(dkw(p, col, row, strip, vcol, "tw"))
    for x, p, strip in ((DK_X[0] + 98, "Twisted", "led_twisted.png"), (DK_X[1] + 98, "Engage", "led_engage.png")):
        wg.append(dict(kind="led", param=p, cx=x, cy=KEY_LED_Y, size=LED, strip=strip, frames=2))
        wg.append(dict(kind="stomp", param=p, cx=x, cy=KEY_Y, size=FS, img="stomp_tw"))
    return wg


def deck_rect(c):
    return col_rect(DK_X[c], DK_ROWS, DK["cw"], DK["ch"])


def pedal_page_widgets(side):
    return pedal_widgets(side) + (lost_deck_widgets() if side == "lost" else twisted_deck_widgets())


def face_pointer_strip(side, slot, top, side_col, frames=127, sweep=300.0):
    """The line on a rendered knob: along the cap's top, then down its side when that side faces the camera. The cap's
    plane comes from three projected points, so the line turns in the plate's own perspective."""
    a_ = ANCH[side]["knobs"][slot]
    c = np.array(a_["c"])
    ex, ey, ez = np.array(a_["ex"]) - c, np.array(a_["ey"]) - c, np.array(a_["ez"]) - c
    ox, oy = face_origin(side, slot)
    strip = Image.new("RGBA", (FACE_S, FACE_S * frames), (0, 0, 0, 0))

    def px(rho, ang, drop=0.0):
        v = c + ex * (rho * math.sin(ang)) + ey * (rho * math.cos(ang)) + ez * drop
        return ((v[0] - ox) * PSS, (v[1] - oy) * PSS)

    wd = 3.1 * PSS
    for fi in range(frames):
        ang = math.radians(-sweep / 2 + sweep * fi / (frames - 1))
        im = Image.new("RGBA", (FACE_S * PSS, FACE_S * PSS), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        pts = [px(0.16, ang), px(0.76, ang)]
        d.line(pts, fill=rgba(top), width=int(wd))
        for q in pts:
            d.ellipse([q[0] - wd / 2, q[1] - wd / 2, q[0] + wd / 2, q[1] + wd / 2], fill=rgba(top))
        facing = -math.cos(ang)
        if facing > 0.02:
            al = int(255 * min(1.0, facing / 0.30))
            sd = [px(0.86, ang, 0.10), px(0.95, ang, 0.34), px(0.97, ang, 0.80)]
            lay = Image.new("RGBA", im.size, (0, 0, 0, 0))
            ImageDraw.Draw(lay).line(sd, fill=rgba(side_col, al), width=int(wd * 0.9), joint="curve")
            im.alpha_composite(lay)
        strip.paste(downsample(im, FACE_S, FACE_S), (0, fi * FACE_S))
    return strip


def face_toggle_strip(side):
    """The MODE toggle on the pedal: three rendered positions, each feathered into the plate at its edges."""
    x0, y0, w, h = ANCH[side]["toggle_patch"]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    edge = np.minimum(np.minimum(xx, w - xx), np.minimum(yy, h - yy))
    feather = np.clip((edge - 1.0) / 7.0, 0.0, 1.0)
    strip = Image.new("RGBA", (w, h * 3), (0, 0, 0, 0))
    for i in range(3):
        im = Image.open(os.path.join(CHASSIS, "toggle_%d.png" % i)).convert("RGB")
        if im.size != (w, h):
            raise ValueError("toggle_%d.png is %s, anchors say %s" % (i, im.size, (w, h)))
        t = im.convert("RGBA")
        t.putalpha(Image.fromarray((feather * 255).astype(np.uint8), "L"))
        strip.paste(t, (0, i * h))
    return strip


def clear_size(side):
    f = ANCH[side]["feet"][0]
    return int(f["right"][0]) + 3 - (int(f["left"][0]) - 2), int(f["bottom"][1]) + 3 - (int(f["top"][1]) - 2)


def plate_of(side):
    im = Image.open(os.path.join(CHASSIS, "pedal_%s.png" % side)).convert("RGB")
    if im.size != (W, HT):
        raise ValueError("pedal_%s.png must be %dx%d" % (side, W, HT))
    return im


def deck_cells(im, widgets, names, fnt, name_col, tick_col, slot, track=0.8):
    print_cells(im, [wd for wd in widgets if wd["kind"] == "knob"], names, fnt, name_col, tick_col, slot, track=track)


def draw_lost_page(widgets):
    im = plate_of("lost")
    hw.enclosure(im, DPX, DPY, DPW, DPH, enamel(DPW, DPH, HID_TOP, HID_BOT, 4, 2.0), radius=26, bevel=14, height=18, gloss=0.16,
                 shadow=150, shadow_col=(70, 30, 52), sheen=0.03)
    clip = face_mask(DPX, DPY, DPW, DPH, inset=8, radius=26)
    ink = {k_: (240, 196, 212) for k_ in garden.TONE}
    lay_on(im, garden.tone_print((W, HT), (DPX, DPY, DPX + DPW, DPY + DPH), ink, seed=24, count=22, r=(34, 62), alpha=60), clip)
    d = ImageDraw.Draw(im, "RGBA")
    names = {"XY X": "X", "XY Y": "Y", "XY Depth": "DEPTH"}
    deck_cells(im, widgets, names, mont(17), rgba(DECK_TXT), rgba(HID_LINE, 170), SLOT_DECK)
    lab = mont(17)
    for row, name in ((1, "HEADS"), (2, "SPREAD"), (3, "SYNC")):
        tracked(d, (DK_X[3] + DK["name_x"], (175, 277, 378)[row - 1] - 17), name, lab, rgba(DECK_TXT), track=0.8, anchor="lm")
    rule = rgba(HID_LINE, 110)
    d.line([(DK_X[0], 424), (DK_X[0] + 586, 424)], fill=rule, width=1)
    tracked(d, (DK_X[0] + 328, 449), "MODE: HOW THE THREE HEADS BEHAVE", font(FONT_SEMI, 14), rgba(PRINT_SOFT), track=1.6, anchor="lm")
    memory_map(d, DK_X[0] + 14, 520, 560, HID_LINE, HID_TEXT, PRINT_SOFT)
    tracked(d, (DK_X[0] + 294, 574), "ECHO: TAPS AT TIME x1 x2 x3    WANDER: HEADS DRIFT    SCATTER: ANYWHERE", font(FONT_SEMI, 13),
            rgba(PRINT), track=0.5)
    d.line([(DK_X[0], 590), (DK_X[0] + 586, 590)], fill=rule, width=1)
    badge(im, DK_X[0] + 18, 606, 26, pink=BODY, ring=PRINT)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (DK_X[0] + 40, 605), "LH-1  ECHO WITH A MEMORY.  IT FORGETS A LITTLE EVERY TIME.", font(FONT_SEMI, 13), rgba(HID_TEXT),
            track=1.4, anchor="lm")
    for x, t in ((1076, "HOLD"), (1196, "ENGAGE")):
        tracked(d, (x, KEY_Y + FS // 2 + 14), t, font(FONT_SEMI, 14), rgba(HID_TEXT), track=2.4)
    d.line([(1030, 424), (1256, 424)], fill=rule, width=1)
    tracked(d, (1143, 442), "FOOTSWITCHES", font(FONT_SEMI, 13), rgba(PRINT_SOFT), track=2.6)
    gc_mark(im, (1010, 606), 13, HID_TEXT, anchor="rm")
    return im


def draw_twisted_page(widgets):
    im = plate_of("twisted")
    size = (W, HT)
    keep = [(wd["x0"] - DPX - 6, wd["cy"] - DPY - DK["ch"] // 2 - 2, wd["x0"] - DPX + DK["cw"] + 6, wd["cy"] - DPY + DK["ch"] // 2 + 2)
            for wd in widgets if wd["kind"] == "knob"]
    keep += [(860 - DPX, 24 - DPY, 1262 - DPX, 330 - DPY), (DK_X[0] - DPX - 6, 426 - DPY, DK_X[1] - DPX + 210, 470 - DPY),
             (DK_X[0] - DPX, 480 - DPY, DK_X[1] - DPX + 200, 612 - DPY)]
    A, relief = wl.ruin(DPW, DPH, BODY, seed=19, keep_clear=keep, rivets=[(15, 15), (DPW - 15, 15), (15, DPH - 15), (DPW - 15, DPH - 15),
                                                                      (15, 300), (DPW - 15, 300)], seams=[(10, 418 - DPY, DPW - 10, 418 - DPY)],
                        hazard=[(DK_X[0] + 16 - DPX, 474 - DPY, DK_X[1] + 180 - DPX, 484 - DPY)])
    hw.enclosure(im, DPX, DPY, DPW, DPH, A, radius=26, bevel=14, height=22, gloss=0.12, shadow=230, sh_off=(8, 12), sh_blur=14, relief=relief)
    # the terminal that still runs, and what the dark side does
    lines = [("LH-2 // THE OVERGROWN SIDE", "h"), ("", ""),
             (("RETURN", "filters only the hall"), "t"), (("CODEC", "starved, stuck, dropped"), "t"),
             (("CRUSH", "rate and bits together"), "t"), (("SHARP", "lift, push, glass"), "t"),
             (("GLASS", "the note that rings"), "t"), ("", ""),
             ("WET > CRUSH > CODEC >", "d"), ("HALL + RETURN > SHARP > OUT", "d")]
    TX, TY, TWD, THT = 866, 30, 388, 300
    term = wl.terminal(TWD, THT, lines, font(FONT_MED, 30), font(FONT_SEMI, 32))
    sh = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([TX + 6, TY + 12, TX + TWD + 8, TY + THT + 12], radius=16, fill=(0, 0, 0, 190))
    lay_on(im, sh.filter(ImageFilter.GaussianBlur(9)))
    im.paste(term, (TX, TY), term)
    spill = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(spill).ellipse([TX + 30, TY + THT - 30, TX + TWD - 30, TY + THT + 40], fill=rgba(wl.PHOSPHOR, 46))
    lay_on(im, spill.filter(ImageFilter.GaussianBlur(22)))
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([866, 372, 1254, 450], radius=8, fill=(8, 10, 10, 150))
    tracked(d, (884, 394), "NEW SOUND COMES FROM", font(FONT_SEMI, 17), rgba(BONE, 235), track=3, anchor="lm")
    tracked(d, (884, 418), "THE LOST OVERGROWN", font(FONT_SEMI, 17), rgba(wl.ACID, 235), track=3, anchor="lm")
    badge(im, 1218, 410, 44, pink=(214, 132, 160), dark=(14, 18, 20), ring=(10, 12, 12), glow=MAGENTA)
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (884, 442), "WET ONLY: THE ECHOES ARE LEFT ALONE", font(FONT_SEMI, 13), rgba(BONE, 200), track=1.6, anchor="lm")
    # growth over the deck: vines, their buds lit
    T = garden.TWISTED
    avoid = avoid_boxes(widgets, ((866, 30, 1254, 330), (DK_X[0], 426, DK_X[1] + 196, 612), (866, 372, 1254, 450)))
    buds = []
    palette = (CYAN, MAGENTA, wl.ACID, MAGENTA, CYAN)
    vines = [
        ([(402, 640), (416, 560), (400, 470), (418, 380), (402, 290), (418, 190), (402, 90), (416, 10)],
         dict(width=6.6, seed=5, leaf_gap=26, leaf_len=(20, 30), blooms=(0.3, 0.7), tendrils=3)),
        ([(618, -10), (608, 60), (624, 150), (610, 240), (624, 330), (612, 410)],
         dict(width=5.4, seed=13, leaf_gap=24, leaf_len=(18, 26), blooms=(0.35, 0.95), tendrils=2)),
        ([(850, -10), (842, 70), (856, 160), (842, 250), (856, 340), (846, 420)],
         dict(width=5.4, seed=29, leaf_gap=24, leaf_len=(18, 28), blooms=(0.3, 0.9), tendrils=2)),
        ([(1274, 600), (1252, 520), (1268, 460), (1250, 392), (1268, 340), (1236, 322)],
         dict(width=6.0, seed=47, leaf_gap=24, leaf_len=(18, 28), blooms=(0.5, 0.95), tendrils=2)),
        ([(1000, 8), (1010, 20), (1004, 40)], dict(width=4.0, seed=61, leaf_gap=22, blooms=(1.0,), tendrils=1)),
        ([(900, 628), (960, 612), (1010, 622), (1070, 604), (1130, 620)],
         dict(width=4.6, seed=71, leaf_gap=22, leaf_len=(14, 22), blooms=(0.4, 0.9), tendrils=2)),
    ]
    for vi, (pts, o) in enumerate(vines):
        lyr, cs = garden.vine(size, pts, T, avoid=avoid, bloom_r=(8, 11), shadow=190, draw_blooms=False, **o)
        lay_on(im, lyr)
        for ci, (bx, by) in enumerate(cs):
            buds.append((bx, by, 3.4 if (vi + ci) % 3 else 4.4, palette[(vi * 2 + ci) % 5]))
    lay_on(im, garden.glow_dots(size, buds, blur=8.0))
    names = {"Lo Cut": "LO CUT", "Hi Cut": "HI CUT"}
    deck_cells(im, widgets, names, font(FONT_SEMI, 21), rgba(BONE), rgba(BONE, 120),
               lambda wd: SLOT_VFD_A if wd["x0"] == DK_X[0] else SLOT_VFD_B, track=1.6)
    band = Image.new("RGBA", size, (0, 0, 0, 0))
    ImageDraw.Draw(band).rounded_rectangle([DK_X[0] - 6, 428, DK_X[1] + 202, 466], radius=10, fill=(4, 6, 7, 170))
    lay_on(im, band.filter(ImageFilter.GaussianBlur(4)))
    for x0c, t1, col in ((DK_X[0], "THE RETURN", CYAN), (DK_X[1], "THE GROWTH", MAGENTA)):
        lay_on(im, wl.neon_text(size, (x0c + DK["cw"] / 2, 438), "  ".join(t1.split()), font(FONT_SEMI, 20), col, blur=5.0, gain=1.5))
    d = ImageDraw.Draw(im, "RGBA")
    tracked(d, (DK_X[0] + DK["cw"] / 2, 458), "THE REVERB'S WET FILTER", font(FONT_SEMI, 13), rgba(BONE, 245), track=0.9)
    tracked(d, (DK_X[1] + DK["cw"] / 2, 458), "ON THE WET, AFTER THE REPEATS", font(FONT_SEMI, 13), rgba(BONE, 245), track=0.9)
    for x, t in ((DK_X[0] + 98, "TWISTED"), (DK_X[1] + 98, "ENGAGE")):
        tracked(d, (x, KEY_Y + FS // 2 + 14), t, font(FONT_SEMI, 14), rgba(BONE), track=3)
    gc_mark(im, (1256, 604), 13, wl.PINK, anchor="rm")
    return im


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
LOST_RECTS = [deck_rect(c) for c in range(4)]
TW_RECTS = [deck_rect(c) for c in range(2)]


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
        if k == "knob":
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
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", wd["idx"], wd["n"]),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "stomp":
            s = wd["size"]
            ch.append(entry(p, "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", 1, 1),
                            "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s), "No", "Hide", "Always", remap=remap))
        elif k == "led":
            s = wd["size"]
            ch.append(entry(p + " led", "Image", film(wd), "%d %d %d %d" % (wd["cx"] - s // 2, wd["cy"] - s // 2, s, s),
                            "No", "Hide", "Always", remap=remap))
        elif k == "face":
            name = "face_" + wd["strip"].split(".")[0]
            children_ = [focus_child(wd["cw"], wd["ch"], (255, 255, 255)),
                         entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "0 0 %d %d" % (wd["cw"], wd["ch"]), "No", "Show", "Always")]
            defs[name] = component_definition([action("Mouse Down", "Q-Link", "Data", ""),
                                               action("Double Click", "Show Overlay", "Data", "knob overlay"),
                                               action("Enter Pressed", "Show Overlay", "Data", "knob overlay")], children_, "00000000")
            ch.append(entry(p + " pedal", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["cw"], wd["ch"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "toggle3":
            name = "toggle_" + wd["strip"].split(".")[0]
            children_ = [entry("lever", "Knob", knob_filmstrip_data(wd["strip"], 3, drag="Horizontal"), "0 0 %d %d" % (wd["cw"], wd["ch"]),
                               "No", "Show", "Always")]
            defs[name] = component_definition([action("Mouse Down", "Q-Link", "Data", "")], children_, "00000000")
            ch.append(entry(p + " toggle", name, obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["cw"], wd["ch"]), "Yes", "Hide", "Always", remap=remap))
        elif k == "clearbtn":
            ch.append(entry(p + " footswitch", "Button", button_data("clear.png", "clear.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["cw"], wd["ch"]), "No", "Hide", "Always", remap=remap))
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
            comp(im, frame(assets[wd["strip"]], fi, 127), (wd["x0"] + wd.get("kx", KX) - s // 2, wd["cy"] - s // 2))
            tracked(d, (wd["x0"] + wd.get("pill_x", PILL_X) + wd.get("pill_w", PILL_W) / 2, wd["cy"] + 3 + VAL_H / 2), DEMO_TEXT.get(p, ""), vf, rgba(wd["vcol"]), track=0.5)
        elif k == "face":
            comp(im, frame(assets[wd["strip"]], int(round(norm_of(p, demo) * 126)), 127), (wd["x"], wd["y"]))
        elif k == "toggle3":
            comp(im, frame(assets[wd["strip"]], int(round(norm_of(p, demo) * 2)), 3), (wd["x"], wd["y"]))
        elif k == "clearbtn":
            pass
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
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    lw, xw, tw = pedal_page_widgets("lost"), xy_widgets(), pedal_page_widgets("twisted")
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

    tsh = (70, 24, 46)
    DS = DK["size"]
    save("knob_face.png", hw.knob_strip(KNOB_S, WHITE, shadow_col=tsh))                      # XY page
    save("knob_hidden.png", hw.knob_strip(KNOB_S, ROSE, shadow=120, shadow_col=tsh))         # XY page
    save("knob_dk_a.png", hw.knob_strip(DS, (84, 20, 56), body=(240, 232, 222), grip=(206, 194, 184), shadow=120, shadow_col=tsh))   # the LOST deck: pearl, like the pedal
    tw_body = dict(body=(60, 62, 66), grip=(40, 42, 46), rust=0.5, glow=True, shadow=210)
    save("knob_dk_tw_a.png", hw.knob_strip(DS, CYAN, seed=5, **tw_body))
    save("knob_dk_tw_b.png", hw.knob_strip(DS, MAGENTA, seed=9, **tw_body))
    # the pedal itself: a pointer on every rendered cap, the toggle's three positions, lamps, an invisible footswitch
    PLUM_P, PLUM_SIDE = (84, 20, 56), (196, 120, 156)
    for slot in G.SLOT_ORDER:
        save("face_lost_%s.png" % slot, face_pointer_strip("lost", slot, PLUM_P, PLUM_SIDE))
        save("face_twisted_%s.png" % slot, face_pointer_strip("twisted", slot, CYAN if slot[0] == "A" else MAGENTA,
                                                              (240, 240, 236)))
    save("face_mode.png", face_toggle_strip("lost"))
    save("led_p_hold.png", led_strip(LEDP, [None, ICE_LED]))
    save("led_p_engage.png", led_strip(LEDP, [None, RED_LED]))
    save("led_p_twisted.png", led_strip(LEDP, [None, ROSE_LED]))
    cw_, ch_ = clear_size("lost")
    save("clear.png", Image.new("RGBA", (cw_, ch_), (0, 0, 0, 0)))
    save("tog3.png", toggle_strip(TOG, [-1, 0, 1], shadow=tsh))
    save("tog3_dark.png", toggle_strip(TOG, [-1, 0, 1], shadow=tsh))
    save("tog2_dark.png", toggle_strip(TOG, [-1, 1], shadow=tsh))
    save("stomp_off.png", hw.stomp(FS, shadow_col=tsh))
    save("stomp_on.png", hw.stomp(FS, pressed=True, shadow_col=tsh))
    save("stomp_tw_off.png", hw.stomp(FS, grime=0.5, shadow=220))
    save("stomp_tw_on.png", hw.stomp(FS, pressed=True, grime=0.5, shadow=220))
    save("led_engage.png", led_strip(LED, [None, RED_LED]))
    save("led_hold.png", led_strip(LED, [None, ICE_LED]))
    save("led_twisted.png", led_strip(LED, [None, ROSE_LED]))
    save("puck.png", hw.yinyang(PUCK, pink=BODY, ring=(255, 246, 250), glow=ROSE))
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

    bg = draw_lost_page(lw)
    bg.save(os.path.join(a.out, "bg_lost.png"), optimize=True)
    bg_xy = draw_xy_tab(xw)
    bg_xy.save(os.path.join(a.out, "bg_xy.png"), optimize=True)
    bg_tw = draw_twisted_page(tw)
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

"""bent_spec.py - Lost Habits' BENT page: what goes on the rose board (drawn by tools/bent_board.py).

The board is a memory echo's: U1 is the head controller (it decides where the three heads read), U2 / U3 are the
memory chips that hold the last three minutes, Y1 is the memory clock. The bends:
  BIT ROT    a scratched chip lid, a wire touching the data pins  -> random bits flip in the memory (crackle that stays)
  ADDR JUMP  address lines bridged with a croc lead                -> slices land a power-of-two block away; high: buzz
  WOW        a fingertip on the clock crystal (and a hair dryer)   -> every head's speed wanders
  GHOST      the write-enable pin lifted half way                  -> new memories do not fully erase the old ones
  STARVE     a pot in series with the 9 V supply                   -> the echoes sag with their own level, drop out
  CROSS      a bodge wire between two heads' address buses         -> heads land on each other (canons), L / R swap
  RAM        which data-line jumpers are cut on the tape: 16 / 12 / 8 bit memory
  BEND       the toggle that switches all of it in (down = the stock pedal)

Lost Habits' mask colour (rose: The Lost Hertz's pink face; maroon is The Lost Hertz's own board) and mascot (a
goldfish: a three-second memory). bent_board.py must stay a byte-identical copy of MoodRing's master, so both are
added here at import time, as Swayz does.
"""

import math

from PIL import Image, ImageDraw

import bent_board as bb

# ---- the rose solder mask (same keys as bent_board.MASKS; the white silkscreen stays readable) ------------------
bb.MASKS["rose"] = dict(sub=(54, 12, 32), pour=(150, 50, 92), hi=(170, 62, 106), hi2=(204, 92, 136),
                       hatch=(196, 84, 128), panel=(30, 8, 20), line=(246, 214, 228),
                       dim=(240, 200, 218), edge=(32, 6, 18), bevel=(176, 70, 114))

# ---- the goldfish mascot ---------------------------------------------------------------------------------------
_stock_mascot_mask = bb.mascot_mask


def _goldfish(x, y, s):
    """A goldfish swimming left in the copper pour: round body with a scale pattern cut into it, a big split veil
    tail, dorsal and belly fins, a hollow eye, and the bubbles (vias) it forgets about as soon as it blows them.
    Same conventions as bent_board.mascot_mask: page coordinates, 2x canvas."""
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        (ax, ay) = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    # body
    ell(92, 96, 66, 46)
    ell(52, 100, 34, 30)                      # the round head
    # veil tail: two flowing lobes from the tail root
    poly([(150, 88), (196, 36), (236, 40), (214, 78), (176, 98)])
    poly([(150, 104), (178, 100), (222, 122), (240, 166), (200, 158)])
    poly([(146, 92), (168, 96), (150, 112)])
    # dorsal fin and belly fins
    poly([(70, 56), (96, 22), (132, 30), (140, 60)])
    poly([(82, 134), (100, 168), (118, 136)])
    poly([(120, 132), (146, 160), (150, 128)])
    # scales: little arcs cut out of the body
    for row, (yy, xs) in enumerate(((80, (78, 100, 122)), (100, (68, 90, 112, 134)), (120, (82, 104, 126)))):
        for xx in xs:
            (ax, ay) = T(xx, yy)
            r = 9 * s
            d.arc([bb.P(ax - r), bb.P(ay - r), bb.P(ax + r), bb.P(ay + r)], 90, 270, fill=0, width=max(1, int(bb.PW(2.2 * s))))
    # gill line and eye
    (gx, gy) = T(66, 100)
    d.arc([bb.P(gx - 22 * s), bb.P(gy - 30 * s), bb.P(gx + 22 * s), bb.P(gy + 30 * s)], 300, 60, fill=0,
          width=max(1, int(bb.PW(2.6 * s))))
    ell(40, 90, 10, 10, 0)
    ell(40, 90, 4.5, 4.5)
    # tail rays (exposed gold)
    for a, b in (((156, 94), (214, 52)), ((158, 100), (226, 146)), ((156, 96), (230, 96))):
        extras.append(([T(*a), T(*b)], 1.6))
    # the bubbles it forgot about
    for bx_, by_, r in ((6, 70, 4.5), (-8, 44, 3.6), (4, 18, 3.0), (-6, -6, 2.4)):
        px_, py_ = T(bx_, by_)
        dots.append((px_, py_, r))
    return m, extras, dots


def mascot_mask(kind, x, y, s=1.0):
    if kind == "goldfish":
        return _goldfish(x, y, s)
    return _stock_mascot_mask(kind, x, y, s)


bb.mascot_mask = mascot_mask

# ---- the board ------------------------------------------------------------------------------------------------
U1 = (400, 262)          # head controller
U2 = (650, 392)          # memory, first half
U3 = (900, 392)          # memory, second half


def parts(d, lyr):
    _ = lyr
    bb.dip(d, U1[0], U1[1], 16, 176, 54, ["LH-HEADS", "3x READ CTRL"], print_size=14)
    bb.silk_text(d, (U1[0] - 108, U1[1] - 56), "U1", 14)
    bb.dip(d, U2[0], U2[1], 16, 168, 50, ["62256", "MEMORY A"], print_size=14)
    bb.silk_text(d, (U2[0] - 76, U2[1] + 46), "U2", 14)
    bb.dip(d, U3[0], U3[1], 16, 168, 50, ["62256", "MEMORY B"], print_size=14)
    bb.silk_text(d, (U3[0] + 70, U3[1] - 58), "U3", 14)
    # the memory clock: WOW warms it
    bb.crystal(d, 452, 190, "18.432")
    bb.silk_text(d, (426, 166), "Y1", 12)
    bb.ceramic(d, 410, 214, 9, "22p")
    bb.ceramic(d, 496, 214, 9, "22p")
    # supply: STARVE pot, reservoir cap, polarity diode
    bb.pot(d, 162, 218, 22, "")
    bb.electrolytic(d, 252, 262, 15, "C1 220u")
    bb.glass_diode(d, 140, 300, (200, 60, 40), (40, 30, 30))
    bb.silk_text(d, (112, 312), "D1", 12)
    # BIT ROT: a resistor ladder on the data pins
    bb.resistor(d, 720, 800, 228)
    bb.silk_text(d, (734, 202), "R7 D0-D7", 12)
    # ADDR JUMP: the address-line pull-ups the croc bites
    bb.resistor(d, 930, 1010, 238)
    bb.silk_text(d, (944, 212), "R12 A10", 12)
    bb.ceramic(d, 1000, 330, 10, "100n")
    # GHOST: the write-enable line
    bb.resistor(d, 120, 200, 404)
    bb.silk_text(d, (126, 378), "R9 /WE", 12)
    # CROSS: a trimmer on the head bus
    bb.trimpot(d, 482, 430, 26, 30)
    bb.silk_text(d, (500, 448), "VR2", 12)


def on_tape(d, lyr):
    _ = lyr
    # RAM: three cut jumpers on a strip of tape: 16 / 12 / 8 bit
    for x in (762, 822, 882):
        bb.leads(d, (x - 14, 460), (x + 14, 460), 2.4)
        bb.solder_joint(d, x - 14, 460, 4)
        bb.solder_joint(d, x + 14, 460, 4)
    for x, t in ((762, "16"), (822, "12"), (882, "8")):
        bb.marker_text(lyr, (x, 441), t, 14, bb.INK, angle=-1, anchor="mt")


PRODUCT = "Lost Habits"
TABS = ["PEDAL", "XY", "BENT"]
ACTIVE = 2
DEMO = {"Bit Rot": (0.35, "35 %"), "Addr Jump": (0.2, "20 %"), "Wow": (0.5, "50 %"), "Ghost": (0.0, "Off"),
        "Starve": (0.3, "30 %"), "Cross": (0.6, "60 %"), "RAM": (1, ""), "Bend": (1, "")}

SPEC = dict(
    mask="rose",
    title="LOST HABITS",
    rev="REV GC-40",
    mascot=("goldfish", 1010, 196, 0.82),
    seed=17,
    top=[
        dict(kind="knob", param="Starve", name="Starve", to=(162, 196)),
        dict(kind="knob", param="Wow", name="Wow", to=(452, 179), pad_dx=109),
        dict(kind="knob", param="Bit Rot", name="Bit Rot", to=(742, 215), pad_dx=79),
        dict(kind="knob", param="Addr Jump", name="Addr Jump", to=(1010, 226), pad_dx=27),
    ],
    bottom=[
        dict(kind="knob", param="Ghost", name="Ghost", to=(162, 436)),
        dict(kind="knob", param="Cross", name="Cross", to=(482, 443)),
        dict(kind="seg", param="RAM", name="RAM bits", options=["16", "12", "8"]),
        dict(kind="toggle", param="Bend", name="BEND", sub="down = stock", sub2="up = bent"),
    ],
    traces=[
        [(162, 252), (162, 284), (148, 298)],
        [(268, 262), (300, 262)],
        [(160, 300), (200, 300), (224, 276), (238, 262)],
        [(488, 262), (520, 262), (560, 302), (560, 392), (566, 392)],    # U1 -> U2
        [(734, 392), (816, 392)],                                        # U2 -> U3
        [(984, 392), (1010, 392), (1020, 382), (1020, 342)],             # U3 -> out
        [(200, 404), (260, 404), (280, 384), (440, 384), (460, 392), (566, 392)],   # /WE -> U2
        [(495, 430), (520, 430), (560, 400)],                            # VR2 -> head bus
        [(452, 202), (452, 234)],                                        # Y1 -> U1
    ],
    parts=parts,
    tape=[(822, 460, 214, 32, -0.8, 29)],
    on_tape=on_tape,
    wires=[
        ((482, 418), (560, 330), (760, 330), (900, 366), (60, 160, 236)),          # CROSS: head bus -> U3
        ((176, 218), (210, 190), (240, 220), (252, 244), (240, 200, 40)),          # STARVE pot in the supply
    ],
    leads=[((970, 250), (880, 368), 80, -40, (220, 40, 40), 50)],                   # ADDR JUMP croc on A10
    toggles=[(162, 436, True)],                                                      # GHOST: the lifted /WE leg
    glue=[(168, 438, 22, 14)],
    kapton=[(452, 190, 64, 18, -6, 41)],
    sticker=(1170, 384),
    notes=[
        (34, 150, "kill the juice", 19, 4),
        (780, 150, "rotten bits", 20, 3),
        (512, 150, "warm the clock", 19, -3),
        (846, 262, "jumpy", 20, -4),
        (196, 424, "it never forgets", 18, -3),
        (300, 452, "crossed wires", 18, 2),
        (1120, 452, "forget harder", 19, -4),
    ],
    arrows=[[(990, 280), (1010, 300), (1030, 318)]],
    stars=[(262, 168), (1244, 440)],
    tag=(1000, 430),
    legend=(72, 330),  mark_w=90,
)

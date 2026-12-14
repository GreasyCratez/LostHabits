"""Lost Habits face geometry, shared by the painter (face_paint.py) and the 3D bake (render_pedal.py). No dependencies.

Face units: 340 wide x 614 tall, origin top left. The pedal is our own design (a tall upright box in the proportions of
the boutique "memory" pedals, no copied layout): eight knobs in two columns, the MODE toggle, two footswitches.
Model space (Blender): inches, x to the right, y to the back (top of the pedal), z up, origin under the box's centre.
"""
FW, FH = 340, 614
PED_W = 2.60                         # inches across
PED_L = PED_W * FH / FW              # 4.70 long
PED_H = 1.30                         # box height
UNIT = PED_W / FW                    # inches per face unit

COL_X = (92, 248)                    # the two knob columns
ROW_V = (66, 152, 238, 324)          # four rows
SLOTS = {}                           # slot name -> (u, v);  A0..A3 left column, B0..B3 right column
for _c, _x in enumerate("AB"):
    for _r in range(4):
        SLOTS["%s%d" % (_x, _r)] = (COL_X[_c], ROW_V[_r])
KNOB_R = 25                          # face units (the cap's widest radius)
TOGGLE = (170, 390)
LEDS = ((92, 462), (248, 462))
FOOT = ((92, 534), (248, 534))       # the two footswitches
BADGE = (170, 534)
JACK_V = 330                         # the side jacks, face units from the top

# What each side calls the eight slots, in Q-Link order (column A top to bottom, then column B)
NAMES = {
    "lost": ["Time", "Repeats", "Reach", "Mix", "Skip", "Reverse", "Stick", "Loss"],
    "twisted": ["Lo Cut", "Hi Cut", "Reso", "Sway", "Codec", "Crush", "Sharp", "Glass"],
}
SLOT_ORDER = ["A0", "A1", "A2", "A3", "B0", "B1", "B2", "B3"]


def model_xy(u, v):
    """Face units -> model x, y."""
    return (u - FW / 2.0) * UNIT, (FH / 2.0 - v) * UNIT

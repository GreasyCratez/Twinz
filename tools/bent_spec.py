"""bent_spec.py - Twinz's BENT page: the twin-overdrive board after a circuit bender got to it (drawn by
tools/bent_board.py, the family's shared board; this file only says what is on Twinz's board).

The board: the treble booster's germanium transistor Q1 with its three trimmers, the two channels' dual op-amps (U1,
U2) with their socketed clipping diodes, the 9 V supply. The bends:
  STARVE      a pot in series with the 9 V supply        -> the rails sag with the playing, then it sputters and gates
  VELCRO      the bias resistor cut, a pot across it     -> crossover dead zone: splatty, gated, velcro fuzz
  OCTAVE      two diodes bodged in as a rectifier        -> octave-up fuzz between the channels
  SQUEAL      a bodge wire from the output to the input  -> it howls at a pitch TONE 2 tunes
  TOUCH       brass body contacts on U1's input          -> hum, hiss, and the gain wanders under your finger
  COLD JOINT  an alligator lead on a cracked joint       -> drop-outs and crackle
  DIODES      the socketed clipping diodes: Si (stock) / Ge (soft, early) / LED (loud, open)
  BEND        the toggle that switches all of it in (down = the stock pedal)
Teal solder mask, twin cherries in the copper (two on one stem), REV GC-9.

The teal mask and the cherries are registered here, not in bent_board.py, so that file stays identical in every
plugin (MoodRing's copy is the master).
"""

import bent_board as bb

# ---- Twinz's own mask and mascot (added to the shared board's tables at import)
bb.MASKS.setdefault("teal", dict(sub=(6, 36, 38), pour=(14, 88, 90), hi=(20, 106, 108), hi2=(40, 138, 138),
                                 hatch=(36, 130, 130), panel=(5, 22, 23), line=(204, 232, 228),
                                 dim=(178, 218, 214), edge=(4, 24, 26), bevel=(36, 118, 118)))

_mascot_mask = bb.mascot_mask


def _cherries_mask(kind, x, y, s=1.0):
    """Two cherries on one forked stem, with a leaf (Twinz's mascot: twins)."""
    if kind != "cherries":
        return _mascot_mask(kind, x, y, s)
    from PIL import Image, ImageDraw
    m = Image.new("L", (bb.W * bb.K, bb.H * bb.K), 0)
    d = ImageDraw.Draw(m)
    extras, dots = [], []

    def T(px, py):
        return (x + px * s, y + py * s)

    def ell(cx, cy, rx, ry, fill=255):
        ax, ay = T(cx, cy)
        bb._ell(d, ax, ay, rx * s, ry * s, fill)

    def poly(points, fill=255):
        d.polygon(bb.pts([T(*q) for q in points]), fill=fill)

    ell(56, 124, 42, 40)                                                   # left cherry
    ell(150, 132, 42, 40)                                                  # right cherry
    ell(42, 108, 9, 12, 0); ell(136, 116, 9, 12, 0)                        # highlights cut out
    for path in (bb.bezier(T(56, 86), T(62, 52), T(84, 24), T(110, 6), 30),
                 bb.bezier(T(150, 94), T(142, 56), T(126, 26), T(110, 6), 30)):
        for (px_, py_) in path:                                            # the forked stem
            bb._ell(d, px_, py_, 4.2 * s, 4.2 * s)
    poly([(110, 6), (150, -18), (196, -10), (176, 12), (132, 14)])         # leaf
    extras.append((bb.bezier(T(114, 6), T(140, -6), T(166, -8), T(190, -8), 16), 1.6))   # leaf vein
    extras.append((bb.bezier(T(20, 132), T(26, 158), T(60, 170), T(88, 150), 20), 1.8))  # gold rims
    extras.append((bb.bezier(T(114, 140), T(120, 166), T(154, 178), T(182, 158), 20), 1.8))
    return m, extras, dots


bb.mascot_mask = _cherries_mask

Q1 = (300, 316)     # treble booster transistor
U1 = (560, 300)     # channel 1 op-amp
U2 = (860, 300)     # channel 2 op-amp


def parts(d, lyr):
    _ = lyr
    # the treble booster: Q1 (a metal can) and its three trimmers
    bb.electrolytic(d, Q1[0], Q1[1], 20, "Q1 GE", col=(150, 152, 160))
    for k, x in enumerate((246, 300, 354)):
        bb.trimpot(d, x, 232, 24, 40 + 30 * k)
        bb.silk_text(d, (x - 4, 252), str(k + 1), 13)
    bb.silk_text(d, (220, 268), "IMP  OUT  BIAS", 12)
    bb.film_box(d, 394, 350, 34, 18, "4n7")
    # U1 / U2: the two channels, each with its socketed diode pair
    bb.dip(d, U1[0], U1[1], 8, 112, 58, ["4558", "CH 1"], print_size=14)
    bb.silk_text(d, (U1[0] - 90, U1[1] + 20), "U1", 14)
    bb.dip(d, U2[0], U2[1], 8, 112, 58, ["4558", "CH 2"], print_size=14)
    bb.silk_text(d, (U2[0] - 90, U2[1] + 20), "U2", 14)
    for cx in (U1[0], U2[0]):
        bb.glass_diode(d, cx - 22, 372, (200, 96, 70), (30, 30, 30))
        bb.glass_diode(d, cx + 22, 372, (200, 96, 70), (30, 30, 30))
        bb.silk_rect(d, (cx - 48, 360, cx + 48, 384), r=4)
    bb.silk_text(d, (U2[0] + 54, 366), "D3 D4", 12)
    bb.silk_text(d, (U1[0] + 54, 366), "D1 D2", 12)
    # the octave bodge: two diodes across between the channels
    bb.glass_diode(d, 712, 226, (226, 226, 220), (40, 40, 40))
    bb.glass_diode(d, 712, 250, (226, 226, 220), (40, 40, 40))
    # the starve pot and the supply
    bb.pot(d, 120, 236, 24, "STARVE")
    bb.electrolytic(d, 150, 352, 16, "C1 100u")
    bb.silk_text(d, (56, 296), "9V", 16, bold=True)
    bb.resistor(d, 430, 500, 230)
    bb.silk_text(d, (446, 206), "R12", 13)
    bb.pot(d, 466, 178, 18, "")
    # touch contacts on U1's input
    bb.body_contact(d, 470, 440)
    bb.body_contact(d, 518, 440)
    bb.ceramic(d, 1004, 300, 10, "100p")
    bb.resistor(d, 960, 1040, 362)


SPEC = dict(
    mask="teal",
    title="TWINZ",
    rev="REV GC-9",
    mascot=("cherries", 1080, 182, 0.6),
    seed=19,
    top=[
        dict(kind="knob", param="Starve", name="Starve", to=(120, 212), pad_dx=97),
        dict(kind="knob", param="Velcro", name="Velcro", to=(466, 196)),
        dict(kind="knob", param="Octave", name="Octave", to=(712, 214), pad_dx=49),
        dict(kind="knob", param="Squeal", name="Squeal", to=(1030, 300), pad_dx=47),
    ],
    bottom=[
        dict(kind="knob", param="Touch", name="Touch", to=(470, 452)),
        dict(kind="knob", param="Cold Joint", name="Cold Joint", to=(720, 444), pad_dx=250),
        dict(kind="seg", param="Diodes", name="Diodes", options=["Si", "Ge", "LED"]),
        dict(kind="toggle", param="Bend", name="BEND"),
    ],
    traces=[
        [(166, 352), (260, 352), (280, 332)],                              # supply
        [(320, 316), (420, 316), (440, 296), (500, 296)],                   # Q1 -> U1
        [(616, 300), (700, 300), (720, 280), (800, 280)],                   # U1 -> U2
        [(616, 316), (708, 316), (728, 296), (800, 296)],
        [(916, 300), (990, 300)],                                           # U2 -> out
    ],
    parts=parts,
    tape=[(200, 300, 84, 24, -6.0, 41)],
    wires=[
        ((1036, 306), (1010, 352), (380, 350), (318, 324), (60, 160, 236)),          # SQUEAL: output -> input
        ((712, 238), (700, 300), (640, 320), (616, 304), (240, 200, 40)),            # OCTAVE diodes into U1's out
        ((480, 180), (500, 230), (520, 250), (530, 272), (236, 236, 236)),           # VELCRO pot across R12
    ],
    leads=[((720, 432), (850, 384), -80, -110, (220, 40, 40), 50)],                  # COLD JOINT
    glue=[(712, 238, 20, 16)],
    kapton=[(300, 272, 40, 14, 6, 21)],
    sticker=(1190, 392),
    notes=[
        (60, 160, "kill the juice", 19, -4),
        (360, 160, "gate it", 19, 3),
        (742, 182, "octave up", 19, -2),
        (944, 190, "howl", 20, 4),
        (548, 404, "finger here", 19, -3),
        (742, 446, "wiggle it", 19, 3),
        (904, 396, "swap me", 18, -4),
        (1120, 448, "flip it", 20, -5),
    ],
    arrows=[[(900, 404), (880, 396), (870, 388)]],
    skulls=[(1238, 300, 10)],
    stars=[(40, 200), (1244, 446)],
    tag=(980, 430),
    legend=(72, 404),  mark_w=90,
)

PRODUCT = "Twinz"
TABS = ["PEDAL", "HIDDEN", "DIPS", "MIDI", "BENT"]
ACTIVE = 4
DEMO = {"Starve": (0.4, "40 %"), "Velcro": (0.25, "25 %"), "Octave": (0.0, "Off"), "Squeal": (0.3, "30 %"),
        "Touch": (0.5, "50 %"), "Cold Joint": (0.15, "15 %"), "Diodes": (1, ""), "Bend": (1, "")}

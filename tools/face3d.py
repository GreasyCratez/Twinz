"""Twinz's PEDAL / HIDDEN page as a stomp3d scene (0.2.0): the artwork and the hardware, in the flat page's own positions.
The plum pedal and its aubergine hidden panel, with a peek at the green circuit board and its trimmers, lie side by side on
the desk. make_skin.py --scene exports it, tools/stomp3d/bake.py bakes it into tools/chassis/. MIT, (c) 2026 GreasyCratez.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "stomp3d"))
import stomp3d  # noqa: E402
import gc_mark  # noqa: E402
import skin  # noqa: E402

SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
K = stomp3d.K

FACE = (10, 6, 612, 616)
HID = (658, 6, 612, 616)
STRIP = 204
HCX = [777, 968, 1163]                   # the hidden panel's columns
KNOB, TRIM = 82, 74
K1Y, K2Y = 64, 220
NAME_DY, WIN_DY = 51, 79                 # printed name / value window centres below a knob's centre
WIN_W, WIN_H = 108, 27
LEV_Y = 356                              # mode / treble levers
LEG_Y = 401                              # their legends
BADGE_Y = 447
LED_Y, FS_Y, FS = 499, 569, 72
CAP_Y, LOGO_Y = 432, 467                 # TREBLE BOOSTER, rings + name
PRE_Y = 553
BANK_X, BANK_Y, BANK_W = 325, 595, 100
HROW = [64, 212, 360, 513]               # hidden panel rows
CARD_W, CARD_H, CARD_Y = 170, 115, (242, 390, 538)
BOARD = (878, 17, 1058, 460)

PLUM, PLUM_LO = (122, 40, 100), (88, 24, 74)
AUB, AUB_LO = (62, 22, 55), (38, 12, 35)
PRINT = (255, 212, 198)                  # peach-pink print
GOLD, GOLD_LO = (255, 204, 78), (214, 142, 30)              # channel 1
PINK, PINK_LO = (255, 142, 170), (218, 84, 124)             # channel 2
BONE = (244, 236, 226)
HTEXT, HLINE = (252, 228, 242), (222, 160, 200)
GREEN, GREEN_HI = (12, 50, 44), (26, 86, 72)
PAD = (236, 190, 96)
CH = {"1": GOLD, "2": PINK}


def cx(col):
    return FACE[0] + STRIP // 2 + STRIP * col


def canvas_mask(fn):
    """An "L" canvas in print pixels; fn draws white on it in flat coordinates."""
    m = Image.new("L", (stomp3d.W * K, stomp3d.HT * K), 0)
    fn(stomp3d.ScaledDraw(m))
    return m


def ramp(y0, y1, c0, c1):
    """A vertical gradient canvas from flat y0 to y1."""
    full = Image.new("L", (8, stomp3d.HT * K), 0)
    full.paste(255, (0, int(y1 * K), 8, full.height))
    full.paste(Image.linear_gradient("L").resize((8, int((y1 - y0) * K))), (0, int(y0 * K)))
    full = full.resize((stomp3d.W * K, stomp3d.HT * K), Image.NEAREST)
    return Image.composite(Image.new("RGBA", full.size, c1 + (255,)), Image.new("RGBA", full.size, c0 + (255,)), full)


def stamp(pr, art, mask):
    art = art.copy()
    art.putalpha(mask)
    pr.im.alpha_composite(art)


def ring_mask(x, y, r, w):
    return canvas_mask(lambda d: d.ellipse([x - r, y - r, x + r, y + r], outline=255, width=w))


def two_rings(x, y, r, w):
    """Two linked rings (left, right), woven: the left one passes over at the top crossing and under at the bottom one."""
    a, b = ring_mask(x - r * .5, y, r, w), ring_mask(x + r * .5, y, r, w)
    yc = r * math.sqrt(3) / 2                                             # where they cross
    gap = w * .55

    def patch(yy):
        q = r * .34
        return canvas_mask(lambda d: d.ellipse([x - q, yy - q, x + q, yy + q], fill=255))
    wide = lambda sx: ring_mask(x + sx * r * .5, y, r + gap, w + 2 * gap)  # noqa: E731
    top, bot = patch(y - yc), patch(y + yc)
    b = ImageChops.subtract(b, ImageChops.multiply(wide(-1), top))
    a = ImageChops.subtract(a, ImageChops.multiply(wide(1), bot))
    return a, b


def name(pr, x, y, text, num, size, ink, track=1.7):
    """A printed name with its channel number in a ring after it: GAIN (2)."""
    if not num:
        pr.text((x, y), text, SEMI, size, ink, track=track)
        return
    f = ImageFont.truetype(SEMI, int(size * K))
    tw = sum(f.getlength(c) for c in text) / K + track * (len(text) - 1)
    r = 10.8
    x0 = x - (tw + 6 + 2 * r) / 2
    pr.text((x0 + tw / 2, y), text, SEMI, size, ink, track=track)
    bx = x0 + tw + 6 + r
    pr.d.ellipse([bx - r, y - r, bx + r, y + r], outline=CH[num], width=2)
    pr.text((bx, y), num, SEMI, 17.5, CH[num], track=0)


def sun(d, x, y, r, col, half=False, width=2.0):
    """Full sun (filled disc) or half sun (lower half filled), with rays."""
    for k in range(8):
        a = math.radians(k * 45)
        d.line([(x + math.cos(a) * r * 1.5, y + math.sin(a) * r * 1.5), (x + math.cos(a) * r * 2.05, y + math.sin(a) * r * 2.05)], fill=col, width=int(width))
    if half:
        d.ellipse([x - r, y - r, x + r, y + r], outline=col, width=int(width))
        d.pieslice([x - r, y - r, x + r, y + r], 0, 180, fill=col)
    else:
        d.ellipse([x - r, y - r, x + r, y + r], fill=col)


def build(widgets):
    """widgets = make_skin.pedal_widgets(): every live control in flat positions."""
    wine = dict(shape="dome", height=.30, skirt=(80, 10, 28), cap_color=(106, 18, 40), cap=.76)
    sc = stomp3d.Scene(
        slabs=[dict(id="face", rect=list(FACE), height=.95, radius=30, color=PLUM, color2=PLUM_LO, finish="flake",
                    flake_color=(255, 176, 226), finish_opts=dict(flake_amount=.10),
                    jacks=[[-1, 330], [-1, 440], [1, 330], [1, 440]], dips=[[150, 302], [330, 482]]),
               dict(id="hidden", rect=list(HID), height=.42, radius=24, color=AUB, color2=AUB_LO, finish="satin", bevel=.07,
                    screws=[[BOARD[0] + 13, BOARD[1] + 13], [BOARD[2] - 13, BOARD[1] + 13], [BOARD[0] + 13, BOARD[3] - 13], [BOARD[2] - 13, BOARD[3] - 13]])],
        styles={"wine2": wine, "wine1": wine, "wine0": wine,
                "trim": dict(shape="trimmer", height=.26, skirt=(38, 88, 190), cap_color=(246, 196, 104), cap_metal=.45, rough=.28, cap=.60)})
    pr = sc.print
    face(pr)
    hidden(pr)
    on_face = lambda w: w["cx"] < 640  # noqa: E731

    def window(w):
        return (44, 12, 38) if on_face(w) else (8, 22, 22) if w["style"] == "trim" else (20, 6, 19)

    def rim(w):
        return (150, 78, 132) if on_face(w) else (60, 122, 106) if w["style"] == "trim" else (112, 62, 100)
    skin.scene(sc, widgets, SEMI, window=window, rim=rim, key=(58, 24, 54))
    sc.window(BANK_X, BANK_Y, BANK_W, 24, (44, 12, 38), rim=(150, 78, 132))
    return sc


def face(pr):
    d = pr.d
    mid = cx(1)
    inside = canvas_mask(lambda q: q.rounded_rectangle([FACE[0] + 9, FACE[1] + 9, FACE[0] + FACE[2] - 9, FACE[1] + FACE[3] - 9], radius=24, fill=255))
    # the twins, large and quiet in the enamel: two linked rings behind the lower half
    fine = canvas_mask(lambda q: [q.ellipse([mid + s * 88 - r, 470 - r, mid + s * 88 + r, 470 + r], outline=255, width=1.5)
                                  for s in (-1, 1) for r in (176, 170, 164, 158)])
    a, b = two_rings(mid, 470, 176, 19.5)                                 # its weave decides which twin passes over
    fade = ramp(525, 582, (255, 255, 255), (0, 0, 0)).convert("L")         # gone before the slot window
    fine = ImageChops.multiply(fine, fade)
    for m, c in ((a, (176, 92, 112)), (b, (186, 78, 142))):
        stamp(pr, Image.new("RGBA", m.size, c + (255,)), ImageChops.multiply(ImageChops.multiply(m, fine), inside).point(lambda v: int(v * .42)))
    for c, (n1, n2) in enumerate(((("GAIN", "2"), ("TONE", "2")), (("VOL", "2"), ("VOL", "1")), (("GAIN", "1"), ("TONE", "1")))):
        name(pr, cx(c), K1Y + NAME_DY, *n1, 22.5, PRINT)
        name(pr, cx(c), K2Y + NAME_DY, *n2, 22.5, PRINT)
    pr.text((mid, CAP_Y), "TREBLE BOOSTER", SEMI, 17.5, PRINT, track=1.0)
    # rings and name
    f = ImageFont.truetype(SEMI, 41 * K)
    tw = f.getlength("Twinz") / K
    r = 16
    x0 = mid - (3 * r + 9 + tw) / 2
    a, b = two_rings(x0 + 1.5 * r, LOGO_Y, r, 4.4)
    stamp(pr, ramp(LOGO_Y - r, LOGO_Y + r, (255, 222, 116), GOLD_LO), a)
    stamp(pr, ramp(LOGO_Y - r, LOGO_Y + r, (255, 170, 190), PINK_LO), b)
    pr.note("rings", (x0, LOGO_Y - r, x0 + 3 * r, LOGO_Y + r))
    tx = x0 + 3 * r + 9 + tw / 2
    word = Image.new("L", pr.im.size, 0)
    stomp3d.ImageDraw.Draw(word).text((tx * K, (LOGO_Y + 1) * K), "Twinz", font=f, fill=255, anchor="mm")
    shade = word.filter(ImageFilter.GaussianBlur(1.6 * K)).point(lambda v: int(v * .55))
    stamp(pr, Image.new("RGBA", word.size, (50, 8, 40, 255)), ImageChops.offset(shade, 0, int(1.4 * K)))
    stamp(pr, ramp(LOGO_Y - 15, LOGO_Y + 15, (255, 250, 242), (236, 214, 204)), word)
    pr.note("Twinz", (tx - tw / 2, LOGO_Y - 14, tx + tw / 2, LOGO_Y + 14), 41, BONE)
    pr.raise_mask(ImageChops.lighter(word, ImageChops.lighter(a, b)), 80, 1.3)
    # channel numbers over the footswitches (channel 2 is the left half of the pedal, channel 1 the right)
    for c, num, hi, lo in ((0, "2", (255, 170, 190), PINK_LO), (2, "1", (255, 222, 116), GOLD_LO)):
        x = cx(c)
        disc = canvas_mask(lambda q: q.ellipse([x - 19, BADGE_Y - 19, x + 19, BADGE_Y + 19], fill=255))
        stamp(pr, Image.new("RGBA", disc.size, (72, 18, 60, 255)), disc)
        m = ring_mask(x, BADGE_Y, 20, 3.4)
        stamp(pr, ramp(BADGE_Y - 20, BADGE_Y + 20, hi, lo), m)
        pr.raise_mask(m, 80, 1.3)
        pr.text((x, BADGE_Y), num, SEMI, 29, CH[num], track=0)
    pr.mark(gc_mark, BANK_X - 90, BANK_Y, 60, PRINT)


def hidden(pr):
    d = pr.d
    d.rounded_rectangle([HID[0] + 9, HID[1] + 9, HID[0] + HID[2] - 9, HID[1] + HID[3] - 9], radius=17, outline=(150, 84, 132), width=1.2)
    for x in (870, 1068):
        for y in range(28, 604, 9):
            d.ellipse([x - 1.1, y - 1.1, x + 1.1, y + 1.1], fill=(156, 92, 138))
    pr.text((HID[0] + 20, 314), "HIDDEN  +  INSIDE", SEMI, 18, HLINE, track=3.2, angle=90)
    board(pr)
    name(pr, HCX[0], HROW[0] + NAME_DY, "PRESENCE", "2", 20, HTEXT, 1.4)
    name(pr, HCX[2], HROW[0] + NAME_DY, "PRESENCE", "1", 20, HTEXT, 1.4)
    for r, n in enumerate(("IMPEDANCE", "OUTPUT", "BIAS", "LEVEL")):
        name(pr, HCX[1], HROW[r] + NAME_DY, n, "", 20, HTEXT, 1.6)


def board(pr):
    """The peek inside: a window in the panel with the booster's circuit board, its copper, solder and trimmers."""
    x0, y0, x1, y1 = BOARD
    mid = HCX[1]
    hole = canvas_mask(lambda q: q.rounded_rectangle([x0, y0, x1, y1], radius=13, fill=255))
    stamp(pr, Image.new("RGBA", hole.size, (10, 4, 10, 255)), hole)       # the cut edge
    top = canvas_mask(lambda q: q.rounded_rectangle([x0 + 3, y0 + 3.5, x1 - 3, y1 - 2.5], radius=11, fill=255))
    stamp(pr, ramp(y0, y1, (16, 60, 52), GREEN), top)
    traces = Image.new("L", pr.im.size, 0)
    t = stomp3d.ScaledDraw(traces)
    vias, pads = [], []
    for row in HROW[:3]:
        for s in (-1, 1):                                                 # each side of a trimmer: three legs fan out
            for k, dy in enumerate((-20, 0, 20)):
                xa, xb = mid + s * 38, mid + s * (52 + 9 * k)
                yb = row + dy + (24 if k == 0 else 34 if k == 1 else 26)
                t.line([(xa, row + dy), (xb - s * 4, row + dy), (xb, row + dy + 4), (xb, yb)], fill=255, width=2.6)
                pads.append((mid + s * 43, row + dy))
                vias.append((xb, yb))
    for s in (-1, 1):                                                     # supply rails down both edges
        t.line([(mid + s * 81, y0 + 34), (mid + s * 81, y1 - 34)], fill=255, width=4.2)
        for y in (104, 118, 252, 266, 398, 412):
            vias.append((mid + s * 81, y))
    for y in (148, 296):                                                  # and across, between the trimmers
        t.line([(mid - 81, y + 9), (mid - 60, y + 9), (mid - 56, y + 13), (mid + 56, y + 13), (mid + 60, y + 9), (mid + 81, y + 9)], fill=255, width=2.6)
    keep = canvas_mask(lambda q: [q.rounded_rectangle([mid - 60, r + NAME_DY - 11, mid + 60, r + WIN_DY + 16], radius=6, fill=255) for r in HROW[:3]])
    traces = ImageChops.multiply(ImageChops.subtract(traces, keep), top)
    stamp(pr, Image.new("RGBA", traces.size, GREEN_HI + (255,)), traces)
    pr.raise_mask(traces, 50, 1.0)
    d = pr.d
    for x, y in vias:
        d.ellipse([x - 3.6, y - 3.6, x + 3.6, y + 3.6], fill=(208, 160, 74))
        d.ellipse([x - 1.6, y - 1.6, x + 1.6, y + 1.6], fill=(14, 24, 22))
    blob = canvas_mask(lambda q: [q.ellipse([x - 5.4, y - 5, x + 5.4, y + 5], fill=255) for x, y in pads])
    for x, y in pads:                                                     # copper pad, then a bright solder joint
        d.ellipse([x - 6.4, y - 5.8, x + 6.4, y + 5.8], fill=PAD)
        d.ellipse([x - 4.5, y - 4.1, x + 4.5, y + 4.1], fill=(178, 182, 190))
        d.ellipse([x - 2.9, y - 3.0, x + .6, y - .3], fill=(236, 239, 245))
    pr.raise_mask(blob, 100, 1.6)
    for x in (x0 + 13, x1 - 13):                                          # plated mounting holes under the screws
        for y in (y0 + 13, y1 - 13):
            if y0 + 3 < y:
                d.ellipse([x - 10.5, y - 10.5, x + 10.5, y + 10.5], fill=PAD)
    for row in HROW[:3]:                                                  # white outline round each case
        d.rounded_rectangle([mid - 39.5, row - 39.5, mid + 39.5, row + 39.5], radius=3, outline=(206, 226, 216), width=1.1)

#!/usr/bin/env python3
"""Twinz skin: writes Plugin Skins (TUI.json, Q-Links.json, every PNG) from code, plus screen previews.

Five tabs (function keys), the same plan as MoodRing:
  PEDAL   the pedal's face, upright as on the floor, three strips that are one Q-Link column (bank) each:
            left    channel 2: GAIN, TONE, BOOST / OD / DIST, footswitch 2 (+ LED)
            middle  VOL 2, VOL 1, treble booster toggle (sun / OFF / half sun), preset toggle L / LIVE / R
            right   channel 1: GAIN, TONE, DIST / OD / BOOST, footswitch 1 (+ LED)
          Beside it the HIDDEN panel (same screen), three more strips:
            left    PRESENCE 2, HI GAIN 2, PRES LINK 2, MOTOBYP 2
            middle  the treble booster's trimmers IMPEDANCE, OUTPUT, BIAS, and LEVEL (plugin output)
            right   PRESENCE 1, HI GAIN 1, PRES LINK 1, MOTOBYP 1
          Plum enclosure, maroon knurled knobs with a gold (channel 1) or pink (channel 2) line, chrome toggles.
  HIDDEN  the same screen; the Q-Links drive the HIDDEN panel instead.
  DIPS    the two red dip banks as on the pedal's top edge (photo order: CUSTOMIZE left, CONTROL right), with notes;
          four Q-Link banks of four adjacent switches.
  MIDI    EXPRESSION and MIDI channel (one Q-Link row), EXP ON, SAVE L / SAVE R, the pedal's CC chart.
  BENT    the circuit-bent board (tools/bent_board.py + tools/bent_spec.py).

One layout table per tab drives both the TUI.json and the preview renders, so the previews show exactly the geometry
the MPC gets (text is approximate: the MPC draws live labels in Titillium Web).

Usage:  make_skin.py <build/params.json> <out skins dir> [--preview <dir>]
"""
import argparse
import json
import math
import os
import shutil
import sys

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.environ.get("MPC_SDK") or os.path.join(HERE, "..", "..", ".."), "tools"))
from gen_ui import (Obj, obj, dump_json, entry, component_definition, action, knob_filmstrip_data,  # noqa: E402
                    button_data, knob_overlay_data, overlay_component)
import bent_board  # noqa: E402  the BENT page, shared look across the GreasyCratez family
import bent_spec   # noqa: E402
import face3d      # noqa: E402  the PEDAL / HIDDEN page as a 3D scene (tools/stomp3d)
import stomp3d     # noqa: E402
import skin        # noqa: E402  (tools/stomp3d/skin.py)

CHASSIS = os.path.join(HERE, "chassis")
CH = None           # stomp3d.Chassis, loaded in main()
PAGE = []           # pedal_widgets() as they landed on the baked page, filled in main()

FONT_SEMI = os.path.join(HERE, "fonts", "BarlowSemiCondensed-SemiBold.ttf")
FONT_MED = os.path.join(HERE, "fonts", "BarlowSemiCondensed-Medium.ttf")

# ------------------------------------------------------------------------------------------------------------------
# Parameters: a mirror of src/twinz_params.h (checked against build/params.json)
# ------------------------------------------------------------------------------------------------------------------
PARAMS = ["Level", "Gain 1", "Tone 1", "Vol 1", "Mode 1", "Gain 2", "Tone 2", "Vol 2", "Mode 2",
          "Presence 1", "Presence 2", "Treble", "Ch 1 On", "Ch 2 On", "Preset",
          "Exp Vol 1", "Exp Vol 2", "Exp Gain 1", "Exp Gain 2", "Exp Tone 1", "Exp Tone 2", "Sweep", "Polarity",
          "Hi Gain 1", "Hi Gain 2", "MotoByp 1", "MotoByp 2", "Pres Link 1", "Pres Link 2", "Master", "Bank",
          "Impedance", "TB Output", "TB Bias", "Expression", "Exp Active", "MIDI Ch", "Save Left", "Save Right",
          "Ch 1 Hold", "Ch 2 Hold",
          "Starve", "Velcro", "Octave", "Squeal", "Touch", "Cold Joint", "Diodes", "Bend"]
P = {n: i for i, n in enumerate(PARAMS)}
CHOICES = {"Mode 1": ["Dist", "OD", "Boost"], "Mode 2": ["Boost", "OD", "Dist"], "Treble": ["Bright", "Off", "Classic"],
           "Preset": ["Left", "Live", "Right"], "Sweep": ["Bottom", "Top"], "Polarity": ["Fall", "Rise"],
           "Diodes": ["Si", "Ge", "LED"]}
BOOLS = ["Ch 1 On", "Ch 2 On", "Exp Vol 1", "Exp Vol 2", "Exp Gain 1", "Exp Gain 2", "Exp Tone 1", "Exp Tone 2",
         "Hi Gain 1", "Hi Gain 2", "MotoByp 1", "MotoByp 2", "Pres Link 1", "Pres Link 2", "Master", "Bank",
         "Exp Active", "Save Left", "Save Right", "Ch 1 Hold", "Ch 2 Hold", "Bend"]


def H(name):
    return "Parameter %d" % P[name]


# ------------------------------------------------------------------------------------------------------------------
# Palette (from photos of the purple pedal)
# ------------------------------------------------------------------------------------------------------------------
BODY_HI = (132, 50, 108)       # plum enclosure, light from the top
BODY = (114, 40, 94)
BODY_LO = (90, 28, 74)
EDGE = (64, 18, 54)
PRINT = (255, 206, 190)        # peach-pink print
PRINT_SOFT = (232, 170, 168)
GOLD = (250, 196, 64)          # channel 1
PINK = (244, 116, 148)         # channel 2
BONE = (240, 232, 222)
CAP = (112, 22, 42)            # maroon knob
CAP_HI = (168, 58, 76)
CAP_LO = (58, 8, 22)
DIP_RED = (206, 50, 56)
DIP_RED_HI = (228, 82, 84)
DIP_RED_LO = (150, 28, 36)
LED_STD = (255, 236, 196)
LED_HI = (255, 54, 48)
BG_DARK = (30, 10, 26)
W, HT = 1280, 628
SS = 4

FACE_X, STRIP = face3d.FACE[0], face3d.STRIP
FS_Y, FS = face3d.FS_Y, face3d.FS
NAME_DY, PILL_DY = 10, 22      # MIDI page: printed name centre / value pill top, below the knob's bottom edge
VAL_H = 22
VALUE_COL = (255, 242, 246)


def cx_of(panel_x, col):
    return panel_x + STRIP // 2 + STRIP * col


def font(path, size):
    return ImageFont.truetype(path, size)


def rgba(rgb, a=255):
    return tuple(rgb) + (a,)


def argb(rgb, a=255):
    return "%02x%02x%02x%02x" % (a, rgb[0], rgb[1], rgb[2])


def mix(c1, c2, t):
    return tuple(int(round(c1[i] + (c2[i] - c1[i]) * t)) for i in range(3))


def layer(size=(W, HT)):
    return Image.new("RGBA", size, (0, 0, 0, 0))


def tracked(d, xy, text, fnt, fill, track=1.5, anchor="mm"):
    """Text with letter spacing. anchor 'mm' = centred on xy, 'lm' = left edge, 'rm' = right edge."""
    widths = [d.textlength(ch, font=fnt) for ch in text]
    total = sum(widths) + track * (len(text) - 1)
    x = xy[0] - total / 2 if anchor[0] == "m" else (xy[0] - total if anchor[0] == "r" else xy[0])
    asc, desc = fnt.getmetrics()
    y = xy[1] - (asc + desc) / 2 + desc * 0.35 if anchor[1] == "m" else xy[1]
    for ch, w_ in zip(text, widths):
        d.text((x, y), ch, font=fnt, fill=fill)
        x += w_ + track
    return total


def rotated_text(text, fnt, fill, track=1.5, pad=4):
    """Text rotated 90 degrees counter-clockwise (reads bottom to top), as an RGBA image."""
    tmp = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    widths = [tmp.textlength(ch, font=fnt) for ch in text]
    total = int(sum(widths) + track * (len(text) - 1)) + 2 * pad
    asc, desc = fnt.getmetrics()
    im = Image.new("RGBA", (total, asc + desc + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    tracked(d, (pad, pad), text, fnt, fill, track, anchor="lt")
    return im.rotate(90, expand=True, resample=Image.BICUBIC)


def downsample(im, w, h):
    return im.resize((w, h), Image.LANCZOS)


def radial(size, inner, outer, centre=(0.5, 0.5), power=1.0):
    im = Image.new("RGB", (size, size))
    px = im.load()
    cx, cy = centre[0] * size, centre[1] * size
    r = size / 2
    for y in range(size):
        for x in range(size):
            t = min(1.0, math.hypot(x - cx, y - cy) / r) ** power
            px[x, y] = mix(inner, outer, t)
    return im


def linear(w, h, c1, c2, angle_deg=90):
    """Linear gradient; angle 90 = top to bottom, 0 = left to right."""
    a = math.radians(angle_deg)
    dx, dy = math.cos(a), math.sin(a)
    proj = [x * dx + y * dy for x, y in ((0, 0), (w, 0), (0, h), (w, h))]
    lo, hi = min(proj), max(proj)
    if abs(dx) < 1e-6:                      # vertical: build one column and stretch it (fast)
        col = Image.new("RGB", (1, h))
        for y in range(h):
            col.putpixel((0, y), mix(c1, c2, (y * dy - lo) / (hi - lo)))
        return col.resize((w, h))
    if abs(dy) < 1e-6:
        row = Image.new("RGB", (w, 1))
        for x in range(w):
            row.putpixel((x, 0), mix(c1, c2, (x * dx - lo) / (hi - lo)))
        return row.resize((w, h))
    im = Image.new("RGB", (w, h))
    px = im.load()
    for y in range(h):
        for x in range(w):
            px[x, y] = mix(c1, c2, (x * dx + y * dy - lo) / (hi - lo))
    return im


def circle_mask(size, r, cx=None, cy=None):
    m = Image.new("L", (size, size), 0)
    cx = size / 2 if cx is None else cx
    cy = size / 2 if cy is None else cy
    ImageDraw.Draw(m).ellipse([cx - r, cy - r, cx + r, cy + r], fill=255)
    return m


# ------------------------------------------------------------------------------------------------------------------
# Hardware pieces
# ------------------------------------------------------------------------------------------------------------------
def knob_strip(size, line_col, frames=127, sweep=300.0):
    """The pedal's knob: a maroon knurled cylinder seen from above, a coloured line across its top and down its side."""
    big = size * SS
    c, cy = big / 2, big * 0.48
    base = Image.new("RGBA", (big, big), (0, 0, 0, 0))
    sh = layer((big, big))
    ImageDraw.Draw(sh).ellipse([big * 0.05, big * 0.10, big * 0.97, big * 1.0], fill=(20, 0, 14, 150))
    base = Image.alpha_composite(base, sh.filter(ImageFilter.GaussianBlur(big * 0.035)))
    # knurled skirt
    rim_r = big * 0.465
    skirt = linear(big, big, mix(CAP_HI, CAP, 0.4), CAP_LO, 60)
    base.paste(skirt, (0, 0), circle_mask(big, rim_r, c, cy))
    knurl = layer((big, big))
    dk = ImageDraw.Draw(knurl)
    for k in range(72):
        a = 2 * math.pi * k / 72
        r0, r1 = big * 0.372, rim_r * 0.995
        lit = math.cos(a + 2.3)              # light from the top left
        col = (255, 210, 210, int(40 + 50 * max(0.0, lit))) if k % 2 == 0 else (20, 0, 8, 110)
        dk.line([(c + math.cos(a) * r0, cy + math.sin(a) * r0), (c + math.cos(a) * r1, cy + math.sin(a) * r1)],
                fill=col, width=int(SS * 1.6))
    base = Image.alpha_composite(base, knurl)
    d = ImageDraw.Draw(base)
    d.ellipse([c - rim_r, cy - rim_r, c + rim_r, cy + rim_r], outline=rgba(CAP_LO), width=int(SS * 1.2))
    # flat top
    top_r = big * 0.365
    top = radial(big, CAP_HI, CAP, centre=(0.40, 0.36), power=0.85)
    base.paste(top, (0, 0), circle_mask(big, top_r, c, cy))
    d = ImageDraw.Draw(base)
    d.ellipse([c - top_r, cy - top_r, c + top_r, cy + top_r], outline=rgba(CAP_LO, 200), width=int(SS * 1.0))
    hl = layer((big, big))
    ImageDraw.Draw(hl).arc([c - top_r + SS * 3, cy - top_r + SS * 3, c + top_r - SS * 3, cy + top_r - SS * 3], 190, 300,
                           fill=(255, 220, 220, 90), width=SS * 2)
    base = Image.alpha_composite(base, hl)
    strip = Image.new("RGBA", (size, size * frames), (0, 0, 0, 0))
    lw = big * 0.06
    for fi in range(frames):
        v = fi / (frames - 1)
        ang = math.radians(-90 - sweep / 2 + sweep * v)
        im = base.copy()
        dd = ImageDraw.Draw(im)
        p0 = (c + math.cos(ang) * top_r * 0.10, cy + math.sin(ang) * top_r * 0.10)
        p1 = (c + math.cos(ang) * top_r * 0.98, cy + math.sin(ang) * top_r * 0.98)
        p2 = (c + math.cos(ang) * rim_r * 0.99, cy + math.sin(ang) * rim_r * 0.99)
        dd.line([p0, p1], fill=rgba(line_col), width=int(lw))
        dd.line([p1, p2], fill=rgba(mix(line_col, (60, 10, 20), 0.35)), width=int(lw * 0.9))   # down the side
        dd.ellipse([p0[0] - lw / 2, p0[1] - lw / 2, p0[0] + lw / 2, p0[1] + lw / 2], fill=rgba(line_col))
        strip.paste(downsample(im, size, size), (0, fi * size))
    return strip


def strip_of(images):
    w, h = images[0].size
    s = Image.new("RGBA", (w, h * len(images)), (0, 0, 0, 0))
    for k, im in enumerate(images):
        s.paste(im, (0, k * h))
    return s


def pill_button(text, on, w, h, colour, text_off=None):
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    d.rounded_rectangle([SS, SS, w * SS - SS, h * SS - SS], radius=h * SS / 2 - SS,
                        fill=rgba(colour) if on else (255, 255, 255, 30), outline=rgba(colour), width=int(SS * 2))
    tracked(d, (w * SS / 2, h * SS / 2), text, font(FONT_SEMI, int(h * SS * 0.46)),
            rgba(BG_DARK) if on else rgba(text_off or colour), track=SS * 1.2)
    return downsample(big, w, h)


def dip_switch(on, w, h):
    """One slot of a red dip bank: a dark recess with a white slider (ON = slider down, as on the pedal)."""
    big = Image.new("RGBA", (w * SS, h * SS), (0, 0, 0, 0))
    d = ImageDraw.Draw(big)
    bw, bh = w * SS, h * SS
    d.rounded_rectangle([0, 0, bw - 1, bh - 1], radius=SS * 4, fill=rgba(DIP_RED_LO))
    d.rounded_rectangle([SS * 2, SS * 2, bw - SS * 2, bh - SS * 2], radius=SS * 3, fill=(104, 16, 26, 255))
    sh = int(bh * 0.46)
    y0 = bh - SS * 3 - sh if on else SS * 3
    d.rounded_rectangle([SS * 4, y0 + SS * 2, bw - SS * 4, y0 + sh + SS * 2], radius=SS * 3, fill=(50, 6, 12, 160))
    d.rounded_rectangle([SS * 4, y0, bw - SS * 4, y0 + sh], radius=SS * 3, fill=(248, 246, 244, 255))
    for k in range(3):
        yy = y0 + sh * (0.35 + 0.15 * k)
        d.line([(SS * 8, yy), (bw - SS * 8, yy)], fill=(200, 196, 196, 255), width=SS)
    return downsample(big, w, h)


# ------------------------------------------------------------------------------------------------------------------
# Backgrounds
# ------------------------------------------------------------------------------------------------------------------
def enclosure(im, x0, y0, w, h, top, bot, outline, radius=34):
    sh = layer(im.size)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 6, x0 + w + 3, y0 + h + 6], radius=radius, fill=(0, 0, 0, 130))
    im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(7)))
    body = linear(w, h, top, bot, 90).convert("RGBA")
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(body, (x0, y0), m)
    ln = layer(im.size)
    d = ImageDraw.Draw(ln)
    d.rounded_rectangle([x0, y0, x0 + w - 1, y0 + h - 1], radius=radius, outline=rgba(outline, 220), width=2)
    d.rounded_rectangle([x0 + 3, y0 + 3, x0 + w - 4, y0 + h - 4], radius=radius - 3, outline=(255, 255, 255, 34), width=1)
    im.alpha_composite(ln)


# --- DIPS ---------------------------------------------------------------------------------------------------------
DIP_W, DIP_H, DIP_PITCH = 50, 104, 60
DIP_Y = 236
# photo order (the pedal's back edge): left bank CUSTOMIZE, right bank CONTROL, switch 8 .. 1 left to right
DIP_BANKS = [
    ("CUSTOMIZE", ["Bank", "Master", "Pres Link 2", "Pres Link 1", "MotoByp 2", "MotoByp 1", "Hi Gain 2", "Hi Gain 1"],
     ["BANK", "MASTER", "PRES LINK 2", "PRES LINK 1", "MOTOBYP 2", "MOTOBYP 1", "HI GAIN 2", "HI GAIN 1"]),
    ("CONTROL", ["Polarity", "Sweep", "Exp Tone 2", "Exp Tone 1", "Exp Gain 2", "Exp Gain 1", "Exp Vol 2", "Exp Vol 1"],
     ["POLARITY", "SWEEP", "TONE 2", "TONE 1", "GAIN 2", "GAIN 1", "VOL 2", "VOL 1"]),
]
BLOCK_W = 8 * DIP_PITCH + 22
BLOCK_X = [(W - 2 * BLOCK_W - 56) // 2, (W - 2 * BLOCK_W - 56) // 2 + BLOCK_W + 56]


def dip_x(bank, k):
    return BLOCK_X[bank] + 11 + k * DIP_PITCH + (DIP_PITCH - DIP_W) // 2


DIP_NOTES = [
    ("HI GAIN 1 / 2", "About 25 % more gain in every mode; the LED turns red"),
    ("MOTOBYP 1 / 2", "Footswitch becomes momentary: held = flipped (on if off, off if on)"),
    ("PRES LINK 1 / 2", "TONE also turns the hidden PRESENCE up (open, synth-friendly)"),
    ("MASTER", "VOL 2 sets the output always; VOL 1 counts only with both channels on"),
    ("BANK", "The preset toggle reaches slots 3 and 4 instead of 1 and 2"),
    ("VOL ... TONE", "Knobs that follow EXPRESSION (MIDI tab, EXP ON)"),
    ("SWEEP", "B: expression moves between 0 and the knob.  T: between the knob and max"),
    ("POLARITY", "R: rises as the pedal goes down.  F: falls"),
]


def draw_dips_tab():
    im = Image.new("RGBA", (W, HT), rgba(BG_DARK))
    im.alpha_composite(linear(W, HT, BODY, mix(BODY_LO, (0, 0, 0), 0.35), 90).convert("RGBA"))
    ink = layer()
    d = ImageDraw.Draw(ink)
    tracked(d, (W / 2, 28), "DIP SWITCHES", font(FONT_SEMI, 24), rgba(BONE), track=4)
    tracked(d, (W / 2, 52), "THE PEDAL'S TOP EDGE  -  SAVED WITH EACH PRESET", font(FONT_MED, 14), rgba(PRINT, 200), track=2)
    im.alpha_composite(ink)
    lab = font(FONT_SEMI, 16)
    for b, (bank, _, legends) in enumerate(DIP_BANKS):
        bx = BLOCK_X[b]
        sh = layer()
        ImageDraw.Draw(sh).rounded_rectangle([bx + 4, DIP_Y - 18 + 8, bx + BLOCK_W + 4, DIP_Y + DIP_H + 40 + 8], radius=8, fill=(20, 0, 10, 150))
        im.alpha_composite(sh.filter(ImageFilter.GaussianBlur(6)))
        body = linear(BLOCK_W, DIP_H + 58, DIP_RED_HI, DIP_RED, 90).convert("RGBA")
        m = Image.new("L", body.size, 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, body.size[0] - 1, body.size[1] - 1], radius=8, fill=255)
        im.paste(body, (bx, DIP_Y - 18), m)
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([bx, DIP_Y - 18, bx + BLOCK_W - 1, DIP_Y + DIP_H + 39], radius=8, outline=rgba(DIP_RED_LO), width=2)
        for k in range(8):
            x = dip_x(b, k)
            tracked(d, (x + DIP_W / 2, DIP_Y - 8), str(8 - k), font(FONT_SEMI, 14), (255, 225, 220, 255), track=0)
            t = rotated_text(legends[k], lab, rgba(PRINT), track=1.4)
            im.alpha_composite(t, (int(x + DIP_W / 2 - t.width / 2), DIP_Y - 26 - t.height))
            d = ImageDraw.Draw(im)
        tracked(d, (bx + BLOCK_W / 2, DIP_Y + DIP_H + 22), "ON", font(FONT_SEMI, 13), (255, 225, 220, 255), track=3)
        d.text((bx - 40, DIP_Y + 4), "OFF", font=font(FONT_SEMI, 15), fill=rgba(BONE))
        d.text((bx - 34, DIP_Y + DIP_H - 22), "ON", font=font(FONT_SEMI, 15), fill=rgba(BONE))
        yy = DIP_Y + DIP_H + 58
        d.line([(bx + 10, yy), (bx + BLOCK_W - 10, yy)], fill=rgba(PRINT), width=2)
        tracked(d, (bx + BLOCK_W / 2, yy + 18), bank, font(FONT_SEMI, 18), rgba(PRINT), track=4)
        if bank == "CONTROL":
            for k, txt in ((1, "B / T"), (0, "F / R")):
                tracked(d, (dip_x(b, k) + DIP_W / 2, DIP_Y + DIP_H + 44), txt, font(FONT_SEMI, 12), (255, 225, 220, 255), track=1)
    d = ImageDraw.Draw(im)
    nf, bf = font(FONT_MED, 15), font(FONT_SEMI, 15)
    y0 = DIP_Y + DIP_H + 100
    for i, (k, txt) in enumerate(DIP_NOTES):
        col, row = i // 5, i % 5
        x = 40 + col * 624
        y = y0 + row * 21
        d.text((x, y), k, font=bf, fill=rgba(BONE))
        d.text((x + 126, y), txt, font=nf, fill=rgba(PRINT, 230))
    return im


# --- MIDI ---------------------------------------------------------------------------------------------------------
MIDI_ROW_Y = 150
MIDI_X = [140, 330]
MIDI_KNOB = 90

CC_ROWS = [("14", "GAIN 2"), ("15", "VOL 2"), ("16", "GAIN 1"), ("17", "TONE 2"), ("18", "VOL 1"), ("19", "TONE 1"),
           ("21", "MODE 2  BOOST 0/OD 2/DIST 3+"), ("22", "TREBLE  SUN 0/OFF 2/HALF 3+"), ("23", "MODE 1  DIST 0/OD 2/BOOST 3+"),
           ("27", "PRESENCE 2"), ("29", "PRESENCE 1"), ("61-68", "CONTROL dips (VOL 1 .. POLARITY)"),
           ("71-77", "CUSTOMIZE dips (HI GAIN 1 .. MASTER)"), ("100", "EXPRESSION"), ("102", "CH 1 footswitch"),
           ("103", "CH 2 footswitch"), ("111", "SAVE to slot 1-122"), ("PC", "0 live, 1 = R slot, 2 = L slot")]


def draw_midi_tab():
    im = Image.new("RGBA", (W, HT), rgba(BG_DARK))
    im.alpha_composite(linear(W, HT, (44, 16, 38), (18, 6, 16), 90).convert("RGBA"))
    enclosure(im, 8, 8, 600, HT - 16, BODY_HI, BODY_LO, EDGE)
    enclosure(im, 624, 8, W - 632, HT - 16, (52, 18, 46), (32, 10, 28), (120, 60, 100))
    ink = layer()
    d = ImageDraw.Draw(ink)
    tracked(d, (308, 32), "EXPRESSION  &  MIDI", font(FONT_SEMI, 22), rgba(BONE), track=4)
    lab = font(FONT_SEMI, 19)
    for x, n in zip(MIDI_X, ("EXPRESSION", "MIDI CH")):
        tracked(d, (x, MIDI_ROW_Y + MIDI_KNOB // 2 + NAME_DY), n, lab, rgba(PRINT), track=1.5)
    tracked(d, (500, 112), "EXPRESSION INPUT", font(FONT_SEMI, 14), rgba(PRINT), track=2)
    cap = font(FONT_SEMI, 15)
    tracked(d, (308, 330), "SAVE THE SOUND TO THE PRESET TOGGLE", cap, rgba(PRINT), track=2)
    tiny = font(FONT_MED, 13)
    notes = ["EXP ON: the knobs picked by the CONTROL dips follow EXPRESSION (SWEEP and POLARITY set how).",
             "SAVE L / SAVE R store what you hear in the toggle's L or R slot (BANK dip: slots 3 / 4).",
             "Flip the toggle to L or R to play a slot; touch a control and it takes over again.",
             "Footswitch on / off states are not part of a slot, as on the pedal.",
             "MIDI CH is the pedal's channel, kept for the CC map: the MPC sends effects no MIDI."]
    for i, t in enumerate(notes):
        d.text((26, 470 + i * 20), t, font=tiny, fill=rgba(PRINT, 230))
    tracked(d, (944, 32), "PEDAL CC MAP", font(FONT_SEMI, 20), rgba(BONE), track=3)
    tracked(d, (944, 54), "MIDI CH 2 BY DEFAULT  -  VALUE = PLUGIN VALUE", font(FONT_MED, 12), rgba(PRINT, 200), track=1.5)
    cf, nf = font(FONT_SEMI, 15), font(FONT_MED, 15)
    for i, (c, n) in enumerate(CC_ROWS):
        x, y = 648, 78 + i * 29
        d.rounded_rectangle([x, y, x + 54, y + 23], radius=6, fill=(255, 255, 255, 34))
        tracked(d, (x + 27, y + 11), c, cf, rgba(BONE), track=0.5)
        d.text((x + 64, y + 2), n, font=nf, fill=rgba(PRINT, 240))
    im.alpha_composite(ink)
    return im


# ------------------------------------------------------------------------------------------------------------------
# Layout tables: every live control, shared by TUI.json and the previews
# ------------------------------------------------------------------------------------------------------------------
def draw_sun(half):
    def f(d, w, h, col):
        face3d.sun(d, w / 2, h / 2, h * .185, col, half, SS * 1.8)
    return f


def draw_card(title, num, lines, col):
    """A HIDDEN-panel dip switch as a big lit key: title with the channel ring, what it does, its state."""
    def f(d, cx, cy, s, on):
        fg = rgba((48, 10, 34)) if on else rgba(face3d.HTEXT)
        sub = fg if on else rgba((226, 186, 212))
        w, h = face3d.CARD_W * .94 - 12, face3d.CARD_H * .94 - 11
        d.rounded_rectangle([cx - w * s / 2, cy - h * s / 2, cx + w * s / 2, cy + h * s / 2], radius=8 * s,
                            outline=rgba((48, 10, 34), 120) if on else rgba(col, 225), width=int(1.7 * s))
        tf, sf, bf = (font(p, int(z * s)) for p, z in ((FONT_SEMI, 20), (FONT_MED, 16), (FONT_SEMI, 17)))
        track, r = 1.3 * s, 9.6 * s
        tw = sum(tf.getlength(c) for c in title) + track * (len(title) - 1)
        x, y = cx - (tw + 5 * s + 2 * r) / 2, cy - 29.5 * s
        for c in title:
            d.text((x, y), c, font=tf, fill=fg, anchor="lm")
            x += tf.getlength(c) + track
        x += 5 * s - track + r
        d.ellipse([x - r, y - r, x + r, y + r], outline=fg if on else rgba(col), width=int(1.8 * s))
        d.text((x, y), num, font=font(FONT_SEMI, int(16.5 * s)), fill=fg if on else rgba(col), anchor="mm")
        for i, t in enumerate(lines):
            d.text((cx, cy + (-7.5 + 17.5 * i) * s), t, font=sf, fill=sub, anchor="mm")
        d.text((cx, cy + 33 * s), "ON" if on else "OFF", font=bf, fill=fg if on else rgba(col), anchor="mm")
    return f


def face_widgets():
    """The PEDAL side in FLAT page positions: tools/face3d.py builds the 3D scene from this table and place() moves every
    control to where it landed on the baked page."""
    F, wg = face3d, []
    knobs = [("Gain 2", "Tone 2"), ("Vol 2", "Vol 1"), ("Gain 1", "Tone 1")]
    for c in range(3):
        for r, ky in enumerate((F.K1Y, F.K2Y)):
            p = knobs[c][r]
            wg.append(dict(kind="knob", param=p, cx=cx_of(FACE_X, c), cy=ky, wy=ky + F.WIN_DY, size=F.KNOB, style="wine" + p[-1], ww=F.WIN_W, wh=F.WIN_H))
    # mode toggles (channel 2 left, channel 1 right) and the treble booster in the middle: lever + legends
    toggles = [(0, "Mode 2", (("BOOST", -89, 62), ("OD", -22, 44), ("DIST", 28, 46)), F.PINK, "lg_m2"),
               (1, "Treble", (("full", -76, 48), ("OFF", -24, 48), ("half", 28, 48)), BONE, "lg_tb"),
               (2, "Mode 1", (("DIST", -79, 52), ("OD", -22, 44), ("BOOST", 27, 62)), F.GOLD, "lg_m1")]
    for c, p, legends, hi, img in toggles:
        cx = cx_of(FACE_X, c)
        wg.append(dict(kind="lever", param=p, cx=cx, cy=F.LEV_Y, pos=(-1, 0, 1), frames=3))
        for k, (t, dx, w) in enumerate(legends):
            art = dict(draw=draw_sun(t == "half")) if t in ("full", "half") else dict(text=t, track=.8)
            wg.append(dict(kind="legend", param=p, idx=k, n=3, x=cx + dx, y=F.LEG_Y - 14, w=w, h=28, img="%s_%d" % (img, k),
                           fg=F.PRINT, hi=hi, on_fg=BG_DARK, size=18.5, **art))
    # footswitches (latching, or momentary while MOTOBYP is on) and their LEDs
    for c, r in ((0, "2"), (2, "1")):
        cx, on, moto = cx_of(FACE_X, c), "Ch %s On" % r, "MotoByp " + r
        wg.append(dict(kind="led", param=on, cx=cx, cy=F.LED_Y, colors=[LED_STD, LED_HI], strip="led_ch%s.png" % r, frames=2))
        wg.append(dict(kind="ledover", param="Hi Gain " + r, also=on, base=on, cx=cx, cy=F.LED_Y, img="led_hi%s.png" % r))
        wg.append(dict(kind="stomp", param=on, cx=cx, cy=F.FS_Y, size=F.FS, moto=moto))
        wg.append(dict(kind="hold", param="Ch %s Hold" % r, cx=cx, cy=F.FS_Y, moto=moto, on="hold%s_on.png" % r, off="hold%s_off.png" % r, col=F.CH[r]))
    # preset toggle L / LIVE / R + the slot bank readout
    mid = cx_of(FACE_X, 1)
    wg.append(dict(kind="lever", param="Preset", cx=mid, cy=F.PRE_Y, pos=(-1, 0, 1), s=0.8, frames=3))
    for k, (t, x, y, w) in enumerate((("L", -84, F.PRE_Y - 14, 36), ("LIVE", -30, F.PRE_Y - 57, 60), ("R", 48, F.PRE_Y - 14, 36))):
        wg.append(dict(kind="legend", param="Preset", idx=k, n=3, x=mid + x, y=y, w=w, h=27, img="lg_pr_%d" % k, text=t, fg=F.PRINT, hi=BONE,
                       on_fg=BG_DARK, size=18.5))
    wg.append(dict(kind="readout", param="Bank", cx=F.BANK_X, cy=F.BANK_Y, w=F.BANK_W - 4, h=22, strip="bank.png", frames=2))
    return wg


CARDS = {"Hi Gain": ("HI GAIN", ["about 25 % more gain", "LED turns red"]),
         "Pres Link": ("PRES LINK", ["TONE also opens", "the PRESENCE"]),
         "MotoByp": ("MOTOBYP", ["footswitch works", "while held"])}


def hidden_widgets():
    F, wg = face3d, []

    def knob(p, x, y, style, size=F.KNOB):
        wg.append(dict(kind="knob", param=p, cx=x, cy=y, wy=y + F.WIN_DY, size=size, style=style, ww=F.WIN_W, wh=F.WIN_H))
    for c, ch in ((0, "2"), (2, "1")):
        knob("Presence " + ch, F.HCX[c], F.HROW[0], "wine" + ch)
        for y, base in zip(F.CARD_Y, ("Hi Gain", "Pres Link", "MotoByp")):
            img = "card_%s%s" % (base.replace(" ", "").lower(), ch)
            wg.append(dict(kind="button", param="%s %s" % (base, ch), cx=F.HCX[c], cy=y, w=F.CARD_W, h=F.CARD_H, lit=((255, 194, 88), (255, 172, 196))[c == 0],
                           glow=.62, pad_y=22, draw=draw_card(CARDS[base][0], ch, CARDS[base][1], F.CH[ch]), on=img + "_on.png", off=img + "_off.png"))
    for r, p in enumerate(("Impedance", "TB Output", "TB Bias")):
        knob(p, F.HCX[1], F.HROW[r], "trim", F.TRIM)
    knob("Level", F.HCX[1], F.HROW[3], "wine0")
    return wg


def pedal_widgets():
    return face_widgets() + hidden_widgets()


def place():
    """pedal_widgets() with their places on the baked page."""
    out = skin.place(CH, pedal_widgets())
    stomps = {w["cx"]: w["box"] for w in out if w["kind"] == "stomp"}
    for w in out:
        if w["kind"] == "hold":                              # the switch's own place, with room for its coloured ring
            x, y, bw, bh = stomps[w["cx"]]
            w["box"] = [x - 6, y - 4, bw + 12, bh + 12]
        elif w["kind"] == "readout":
            w["box"] = [*CH.centred(w["cx"], w["cy"], w["w"], w["h"]), w["w"], w["h"]]
    return out


def hold_ring(w, on):
    """MOTOBYP on: a ring in the channel's colour round the footswitch, brighter while it is held."""
    x0, y0, bw, bh = w["box"]
    im = layer((bw * SS, bh * SS))
    r = FS / 2 + 5
    pts = [CH.at(w["cx"] + r * math.cos(math.tau * k / 90), w["cy"] + r * math.sin(math.tau * k / 90)) for k in range(91)]
    pts = [((x - x0) * SS, (y - y0) * SS) for x, y in pts]
    ImageDraw.Draw(im).line(pts, fill=rgba(w["col"]), width=int(SS * (4 if on else 2.8)), joint="curve")
    if on:
        g = im.filter(ImageFilter.GaussianBlur(3 * SS))
        g.alpha_composite(im)
        im = g
    return downsample(im, bw, bh)


def dips_widgets():
    wg = []
    for b, (_, params, _) in enumerate(DIP_BANKS):
        for k, p in enumerate(params):
            wg.append(dict(kind="dip", param=p, x=dip_x(b, k), y=DIP_Y, w=DIP_W, h=DIP_H))
    return wg


def midi_widgets():
    wg = [dict(kind="knob", param=p, cx=x, cy=MIDI_ROW_Y, size=MIDI_KNOB, strip="knob_midi.png", pill=PILL_DY + 22)
          for x, p in zip(MIDI_X, ("Expression", "MIDI Ch"))]
    wg.append(dict(kind="pill", param="Exp Active", idx=1, n=1, x=448, y=134, w=104, h=40, img="pill_exp", text="EXP ON"))
    wg.append(dict(kind="pill", param="Save Left", idx=1, n=1, x=186, y=364, w=110, h=48, img="pill_savel", text="SAVE L"))
    wg.append(dict(kind="pill", param="Save Right", idx=1, n=1, x=320, y=364, w=110, h=48, img="pill_saver", text="SAVE R"))
    return wg


# ------------------------------------------------------------------------------------------------------------------
# TUI
# ------------------------------------------------------------------------------------------------------------------
FONT_NAME = "Titillium Web"


def value_label(colour, height):
    return Obj([("version", 1),
                ("textStyle", obj(("version", 1),
                                  ("font", obj(("version", 1), ("name", FONT_NAME), ("style", "SemiBold"), ("height", float(height)))),
                                  ("colour", colour), ("justification", "horizontallyCentred verticallyCentred"),
                                  ("case", "Original"))),
                ("type", "Value"), ("handleName", "Data")])


def focus_child(w, h):
    return entry("focus", "Focus", obj(("version", 1), ("backgroundColour", "18ffffff"), ("outlineColour", "ffffffff"),
                                       ("backgroundInset", 2.0), ("outlineThickness", 1.0)),
                 "0 0 %d %d" % (w, h), "No", "Show", "WhenFocussed")


def knob_acts():
    return [action("Mouse Down", "Q-Link", "Data", ""), action("Double Click", "Show Overlay", "Data", "knob overlay"),
            action("Enter Pressed", "Show Overlay", "Data", "knob overlay")]


def cell_name(wd):
    return "knob_%s_%d_%d" % (wd["strip"].split(".")[0], wd["size"], wd["pill"])


def cell_size(wd):
    return max(wd["size"] + 40, 140), wd["size"] + wd["pill"] + VAL_H


def knob_cell_def(wd, vcol):
    w, h = cell_size(wd)
    size = wd["size"]
    kx = (w - size) // 2
    children = [focus_child(w, h),
                entry("knob", "Knob", knob_filmstrip_data(wd["strip"], 127), "%d 0 %d %d" % (kx, size, size), "No", "Show", "Always"),
                entry("value", "Label", value_label(argb(vcol), 20.0), "%d %d %d %d" % ((w - 96) // 2, size + wd["pill"] - 1, 96, VAL_H),
                      "No", "Show", "Always")]
    return component_definition(knob_acts(), children, "00000000")


def hold_button_data(on_image, off_image):
    """A momentary footswitch: acts on press, the bound handle springs back when the finger lifts."""
    return obj(("version", 2), ("onImage", on_image), ("offImage", off_image), ("buttonId", 1), ("numButtonsInGroup", 1),
               ("handleName", "Data"), ("gestureBehaviour", "Hold"))


def children_for(widgets, vcol=BONE):
    ch = []
    for wd in widgets:
        p = wd["param"]
        remap = [("Data", H(p))]
        k = wd["kind"]
        if k == "stomp":
            ch.append(entry(p, "Button", button_data("clear.png", "clear.png", 1, 1), "%d %d %d %d" % tuple(wd["box"]), "No", "Hide", "Always",
                            remap=remap, invalidating=["IndexedEnabling/0/2/%s" % H(wd["moto"])]))
        elif k == "hold":
            ch.append(entry(p, "Button", hold_button_data(wd["on"], wd["off"]), "%d %d %d %d" % tuple(wd["box"]), "No", "Hide", "Always",
                            remap=[("Data", "ResetOnGestureEnd/%s" % H(p))],
                            invalidating=["IndexedEnabling/1/2/%s" % H(wd["moto"])]))
        elif k == "readout":
            strip = obj(("version", 2), ("imageType", "FilmStrip"), ("colour", "0"), ("image", wd["strip"]),
                        ("numFrames", wd["frames"]), ("handleName", "Data"))
            ch.append(entry(p + " " + k, "Image", strip, "%d %d %d %d" % tuple(wd["box"]), "No", "Hide", "Always", remap=remap))
        elif skin.baked(wd):
            ch.append(skin.entry_for(wd, H, remap))
        elif k == "knob":
            cw, chh = cell_size(wd)
            ch.append(entry(p, cell_name(wd), obj(("version", 1), ("handleName", "Data")),
                            "%d %d %d %d" % (wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh), "Yes", "Hide", "Always", remap=remap))
        elif k in ("legend", "pill"):
            bid, n = (wd["idx"], wd["n"]) if wd["n"] > 1 else (1, 1)
            ch.append(entry("%s %d" % (p, wd["idx"]), "Button", button_data(wd["img"] + "_on.png", wd["img"] + "_off.png", bid, n),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
        elif k == "dip":
            ch.append(entry(p, "Button", button_data("dip_on.png", "dip_off.png", 1, 1),
                            "%d %d %d %d" % (wd["x"], wd["y"], wd["w"], wd["h"]), "No", "Hide", "Always", remap=remap))
    return ch


def page_qrects(cols):
    """One frame per column; a footswitch's MOTOBYP half ("Ch 1 Hold") is a little larger than the switch itself."""
    return [skin.qrect(PAGE, c + [p.replace(" On", " Hold") for p in c if p.endswith(" On")], ch=CH) for c in cols]


def dip_qrect(g):
    b, k0 = g // 2, (g % 2) * 4
    x0 = dip_x(b, k0) - 6
    x1 = dip_x(b, k0 + 3) + DIP_W + 6
    return "%d %d %d %d" % (x0, DIP_Y - 6, x1 - x0, DIP_H + 12)


def midi_qrect():
    return "%d %d %d %d" % (MIDI_X[0] - 84, MIDI_ROW_Y - 58, MIDI_X[1] - MIDI_X[0] + 168, MIDI_KNOB + PILL_DY + 22 + VAL_H + 24)


def build_tui(cell_defs):
    defs = list(cell_defs.items())
    bgc = argb(BG_DARK)
    defs.append(("knob overlay", overlay_component("KnobOverlay", knob_overlay_data(False), bgc)))
    tabs = []
    specs = [("PEDAL", 0, "bg_pedal.png", PAGE, page_qrects(FACE_COLS)),
             ("HIDDEN", 1, "bg_pedal.png", PAGE, page_qrects(HID_COLS)),
             ("DIPS", 2, "bg_dips.png", dips_widgets(), [dip_qrect(g) for g in range(4)]),
             ("MIDI", 3, "bg_midi.png", midi_widgets(), [midi_qrect()])]
    for name, fk, bg, widgets, rects in specs:
        tabs.append(obj(("version", 1), ("tabName", name), ("fnKeyIndex", fk), ("fnKeySubIndex", 0),
                        ("componentDefinition", component_definition([], children_for(widgets), bgc, bg_image=bg)),
                        ("qlinkBoundsData", rects)))
    bdefs, bchildren, brects = bent_board.tui_page(bent_spec.SPEC, H)
    defs.extend(bdefs.items())
    tabs.append(obj(("version", 1), ("tabName", "BENT"), ("fnKeyIndex", 4), ("fnKeySubIndex", 0),
                    ("componentDefinition", component_definition([], bchildren, bgc, bg_image="bg_bent.png")),
                    ("qlinkBoundsData", brects)))
    replacements = [obj(("key", H(n)), ("value", list(ch))) for n, ch in CHOICES.items()]
    replacements += [obj(("key", H(n)), ("value", ["Off", "On"])) for n in BOOLS]
    page = obj(("version", 1),
               ("componentDefinitions", obj(("version", 2), ("importFiles", []),
                                            ("localComponentDefinitions", [obj(("key", k), ("value", v)) for k, v in defs]))),
               ("replacementStrings", replacements),
               ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("tabs", tabs))
    return obj(("pageData", page))


def qmap_rows(rows):
    m = {}
    for r, params in enumerate(rows):
        for c, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


def qmap_cols(cols):
    """Column banks: column c, top to bottom, is Q-Links 13+c, 9+c, 5+c, 1+c (the Key 61's four knobs per bank)."""
    m = {}
    for c, params in enumerate(cols):
        for r, p in enumerate(params):
            m[13 + c - 4 * r] = P[p]
    return Obj(("Q-Link %d" % q, m.get(q, -1)) for q in range(1, 17))


FACE_COLS = [["Gain 2", "Tone 2", "Mode 2", "Ch 2 On"], ["Vol 2", "Vol 1", "Treble", "Preset"],
             ["Gain 1", "Tone 1", "Mode 1", "Ch 1 On"]]
HID_COLS = [["Presence 2", "Hi Gain 2", "Pres Link 2", "MotoByp 2"], ["Impedance", "TB Output", "TB Bias", "Level"],
            ["Presence 1", "Hi Gain 1", "Pres Link 1", "MotoByp 1"]]


def build_qlinks():
    dips = [DIP_BANKS[0][1][0:4], DIP_BANKS[0][1][4:8], DIP_BANKS[1][1][0:4], DIP_BANKS[1][1][4:8]]
    entries = [obj(("Tab", 1), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(FACE_COLS))),
               obj(("Tab", 2), ("SubTab", 1), ("Bank Direction", "Column"), ("Q-Links", qmap_cols(HID_COLS))),
               obj(("Tab", 3), ("SubTab", 1), ("Bank Direction", "RowTopDown"), ("Q-Links", qmap_rows(dips))),
               obj(("Tab", 4), ("SubTab", 1), ("Bank Direction", "RowTopDown"), ("Q-Links", qmap_rows([["Expression", "MIDI Ch"]]))),
               obj(("Tab", 5), ("SubTab", 1), ("Bank Direction", "RowTopDown"),
                   ("Q-Links", qmap_rows(bent_board.qlink_rows(bent_spec.SPEC))))]
    prog = qmap_cols(FACE_COLS + [["Presence 2", "Presence 1", "Level", "Expression"]])
    return obj(("version", 4), ("info", obj(("version", 1), ("type", "CompleteDescription"))),
               ("Screen Mode Q-Links", obj(("version", 4), ("map", entries))),
               ("Program Mode Q-Links", prog))


# ------------------------------------------------------------------------------------------------------------------
# Layout check: rows aligned, frames enclose their rows, nothing off the page, no overlaps
# ------------------------------------------------------------------------------------------------------------------
def boxes(widgets):
    out = []
    for wd in widgets:
        k = wd["kind"]
        if skin.baked(wd):
            out.append((wd["param"], k, *(wd.get("cell") or wd["box"])))
        elif k == "knob":
            cw, chh = cell_size(wd)
            out.append((wd["param"], k, wd["cx"] - cw // 2, wd["cy"] - wd["size"] // 2, cw, chh))
        elif k in ("legend", "pill", "dip"):
            out.append((wd["param"], k, wd["x"], wd["y"], wd["w"], wd["h"]))
    return out


def check_layout():
    errors = []
    pages = [("PEDAL", PAGE, page_qrects(FACE_COLS), FACE_COLS),
             ("HIDDEN", PAGE, page_qrects(HID_COLS), HID_COLS),
             ("MIDI", midi_widgets(), [midi_qrect()], [["Expression", "MIDI Ch"]]),
             ("DIPS", dips_widgets(), [dip_qrect(g) for g in range(4)], None)]
    for name, wg, rects, rows in pages:
        bx = boxes(wg)
        for (p, k, x, y, w, h) in bx:
            if x < 0 or y < 0 or x + w > W or y + h > HT:
                errors.append("%s: %s (%s) is off the page" % (name, p, k))
        for i in range(len(bx)):
            for j in range(i + 1, len(bx)):
                a, b = bx[i], bx[j]
                if {a[1], b[1]} & {"led", "ledover", "lever"} or {a[1], b[1]} == {"stomp", "hold"}:
                    continue                                 # soft-edged pictures; the two halves of one footswitch
                if a[2] < b[2] + b[4] and b[2] < a[2] + a[4] and a[3] < b[3] + b[5] and b[3] < a[3] + a[5]:
                    errors.append("%s: %s (%s) overlaps %s (%s)" % (name, a[0], a[1], b[0], b[1]))
        if rows:
            for rect, row in zip(rects, rows):
                rx, ry, rw, rh = map(int, rect.split())
                for (p, k, x, y, w, h) in bx:
                    inside = rx <= x and x + w <= rx + rw and ry <= y and y + h <= ry + rh
                    touches = x < rx + rw and rx < x + w and y < ry + rh and ry < y + h
                    if p in row and k in ("knob", "lever", "button") and not inside:
                        errors.append("%s: %s is not inside its Q-Link frame" % (name, p))
                    if p not in row and touches and not inside and k not in ("legend", "led", "ledover", "hold"):
                        errors.append("%s: the Q-Link frame of %s cuts %s (%s)" % (name, row[0], p, k))
            ys = {}
            for (p, k, x, y, w, h) in bx:
                if k == "knob":
                    for ri, row in enumerate(rows):
                        if p in row:
                            ys.setdefault(ri, set()).add(y + h // 2 if False else y)
            for ri, s in ys.items():
                if len(s) > 1 and name not in ("PEDAL", "HIDDEN"):
                    errors.append("%s: row %d knobs are not aligned" % (name, ri + 1))
    if errors:
        sys.exit("make_skin: layout check failed:\n  " + "\n  ".join(errors))


# ------------------------------------------------------------------------------------------------------------------
# Previews
# ------------------------------------------------------------------------------------------------------------------
DEMO = {"Level": 0, "Gain 1": 34, "Tone 1": 72, "Vol 1": 84, "Mode 1": 2, "Gain 2": 52, "Tone 2": 60, "Vol 2": 70,
        "Mode 2": 1, "Presence 1": 0, "Presence 2": 30, "Treble": 2, "Ch 1 On": 1, "Ch 2 On": 1, "Preset": 1,
        "Hi Gain 1": 1, "Exp Gain 2": 1, "Master": 1, "Impedance": 127, "TB Output": 64, "TB Bias": 64,
        "Expression": 0, "Exp Active": 0, "MIDI Ch": 2}
DEMO_TEXT = {"Level": "+0.0 dB", "Impedance": "None", "TB Output": "Noon", "TB Bias": "Noon"}
KNOB_RANGE = {"MIDI Ch": (1, 16), "Level": (-24, 12)}


def norm_of(p):
    v = DEMO.get(p, 0)
    if p in CHOICES:
        return v / max(1, len(CHOICES[p]) - 1)
    if p in BOOLS:
        return float(v)
    lo, hi = KNOB_RANGE.get(p, (0, 127))
    return (v - lo) / (hi - lo)


def frame(img, k, frames):
    hh = img.height // frames
    return img.crop((0, k * hh, img.width, (k + 1) * hh))


def render_preview(bg, widgets, assets, qrects=()):
    im = bg.copy().convert("RGBA")
    ov = layer()
    d = ImageDraw.Draw(ov)
    vf = font(FONT_SEMI, 17)
    for wd in widgets:
        p, k = wd["param"], wd["kind"]
        if k == "hold":
            if DEMO.get(wd["moto"], 0):
                im.alpha_composite(assets[wd["off"]], tuple(wd["box"][:2]))
        elif k == "readout":
            im.alpha_composite(frame(assets[wd["strip"]], int(DEMO.get(p, 0)), wd["frames"]), tuple(wd["box"][:2]))
        elif skin.baked(wd):
            skin.preview(im, wd, assets, norm_of, DEMO_TEXT.get(p, str(DEMO.get(p, ""))), font(FONT_SEMI, 21), VALUE_COL)
        elif k == "knob":
            s = wd["size"]
            fi = int(round(norm_of(p) * 126))
            im.alpha_composite(frame(assets[wd["strip"]], fi, 127), (wd["cx"] - s // 2, wd["cy"] - s // 2))
            py_ = wd["cy"] - s // 2 + s + wd["pill"]
            tracked(d, (wd["cx"], py_ + VAL_H / 2), DEMO_TEXT.get(p, str(DEMO.get(p, ""))), vf, rgba(BONE), track=0.5)
        elif k in ("legend", "pill"):
            on = (int(round(norm_of(p) * (wd["n"] - 1))) == wd["idx"]) if wd["n"] > 1 else norm_of(p) >= 0.5
            if wd["kind"] == "pill" and wd["param"] in ("Save Left", "Save Right"):
                on = False
            im.alpha_composite(assets[wd["img"] + ("_on.png" if on else "_off.png")], (wd["x"], wd["y"]))
        elif k == "dip":
            im.alpha_composite(assets["dip_on.png" if DEMO.get(p, 0) else "dip_off.png"], (wd["x"], wd["y"]))
    for qr in qrects:
        x, y, w, h = map(int, qr.split())
        d.rounded_rectangle([x, y, x + w, y + h], radius=10, outline=(255, 162, 26, 255), width=3)
    im.alpha_composite(ov)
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
    ap.add_argument("--scene", help="only write the 3D scene for tools/stomp3d/bake.py into this folder")
    ap.add_argument("--marker-font", default="sedgwick", help="sedgwick (ships) or a path to a font for mock-ups only")
    a = ap.parse_args()
    if a.marker_font != "sedgwick":
        bent_board.set_marker_font("slopdogz", a.marker_font)
    check_params(a.params)
    if a.scene:
        face3d.build(pedal_widgets()).export(a.scene)
        return
    global CH
    CH = stomp3d.Chassis(CHASSIS)
    PAGE[:] = place()
    check_layout()
    if os.path.isdir(a.out):
        shutil.rmtree(a.out)
    os.makedirs(a.out)
    assets = {}

    def save(name, im):
        assets[name] = im
        im.save(os.path.join(a.out, name), optimize=True)

    save("knob_midi.png", knob_strip(MIDI_KNOB, BONE))
    pointer = lambda c: dict(color=c, width=4.8, edge=(44, 4, 18, 190))  # noqa: E731
    skin.save_parts(CH, PAGE, save, {"wine1": pointer(GOLD), "wine2": pointer(PINK), "wine0": pointer(BONE), "trim": dict(slot=True)}, FONT_SEMI)
    for wd in PAGE:
        if wd["kind"] == "hold":
            save(wd["off"], hold_ring(wd, False))
            save(wd["on"], hold_ring(wd, True))
    # slot bank readout (BANK dip): frame 0 = slots 1 / 2, frame 1 = slots 3 / 4
    bank, (bw, bh) = [], next((w["w"], w["h"]) for w in PAGE if w["kind"] == "readout")
    for t in ("SLOTS 1 / 2", "SLOTS 3 / 4"):
        big = layer((bw * SS, bh * SS))
        tracked(ImageDraw.Draw(big), (bw * SS / 2, bh * SS / 2), t, font(FONT_SEMI, 18 * SS), rgba(face3d.PRINT), track=SS * .5)
        bank.append(downsample(big, bw, bh))
    save("bank.png", strip_of(bank))
    for wd in midi_widgets():
        if wd["kind"] == "pill":
            momentary = wd["param"] in ("Save Left", "Save Right")
            save(wd["img"] + "_on.png", pill_button(wd["text"], not momentary, wd["w"], wd["h"], PRINT))
            save(wd["img"] + "_off.png", pill_button(wd["text"], False, wd["w"], wd["h"], PRINT))
    save("dip_on.png", dip_switch(True, DIP_W, DIP_H))
    save("dip_off.png", dip_switch(False, DIP_W, DIP_H))
    big = Image.new("RGBA", (96 * SS, VAL_H * SS), (0, 0, 0, 0))
    ImageDraw.Draw(big).rounded_rectangle([0, 0, 96 * SS - 1, VAL_H * SS - 1], radius=VAL_H * SS // 2, fill=(20, 4, 16, 110))
    pill = downsample(big, 96, VAL_H)

    bgs = {"pedal": CH.background(), "dips": draw_dips_tab(), "midi": draw_midi_tab()}
    # value pills are printed into the backgrounds (an Image widget under a value label was not drawn on the MPC)
    for key, widgets in (("midi", midi_widgets()),):
        for wd in widgets:
            if wd["kind"] == "knob":
                bgs[key].alpha_composite(pill, (wd["cx"] - 48, wd["cy"] - wd["size"] // 2 + wd["size"] + wd["pill"]))
    for key, im in bgs.items():
        im.convert("RGB").save(os.path.join(a.out, "bg_%s.png" % key), optimize=True)

    bg_bent = bent_board.render_page(bent_spec.SPEC)
    bg_bent.save(os.path.join(a.out, "bg_bent.png"), optimize=True)
    for n, im in bent_board.make_assets(bent_spec.SPEC).items():
        save(n, im)

    cell_defs = skin.defs(PAGE, VALUE_COL, toggle_overlay="knob overlay")
    for wd in midi_widgets():
        if wd["kind"] == "knob":
            cell_defs.setdefault(cell_name(wd), knob_cell_def(wd, BONE))
    with open(os.path.join(a.out, "TUI.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_tui(cell_defs)) + "\n")
    with open(os.path.join(a.out, "Q-Links.json"), "w", encoding="utf-8", newline="\n") as f:
        f.write(dump_json(build_qlinks()) + "\n")

    if a.preview:
        os.makedirs(a.preview, exist_ok=True)
        for name, key, wg, qr in (("PEDAL (clean)", "pedal", PAGE, []),
                                  ("PEDAL", "pedal", PAGE, page_qrects(FACE_COLS)[:1]),
                                  ("HIDDEN", "pedal", PAGE, page_qrects(HID_COLS)[:1]),
                                  ("DIPS", "dips", dips_widgets(), [dip_qrect(0)]),
                                  ("MIDI", "midi", midi_widgets(), [midi_qrect()])):
            render_preview(bgs[key], wg, assets, qr).convert("RGB").save(os.path.join(a.preview, "Twinz - %s.png" % name))
        bent_board.page_with_widgets(bg_bent, bent_spec.SPEC, assets, bent_spec.DEMO).convert("RGB").save(
            os.path.join(a.preview, "Twinz - BENT.png"))
    total = sum(os.path.getsize(os.path.join(a.out, n)) for n in os.listdir(a.out))
    print("make_skin: %d files, %.1f KB" % (len(os.listdir(a.out)), total / 1024))


if __name__ == "__main__":
    main()

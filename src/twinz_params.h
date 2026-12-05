// twinz_params.h - Twinz parameter list and its map onto the original pedal's MIDI CCs.
//
// SPDX-License-Identifier: MIT
//
// PARAMETER ORDER IS FROZEN once released (saved projects, the skin and the Q-Links depend on it). Only ever append.
//
// Every pedal knob holds the pedal's own MIDI value (0..127) and every toggle / dip the pedal's step, so a plugin
// value is the CC value the real pedal wants (its MIDI manual: channel 2 by default). kCC is that map; it is also
// printed on the MIDI page and in docs/CC-MAP.md. -1 = plugin only (no pedal CC).

#pragma once

namespace twzp {

enum P
{
    kLevel,                                    // plugin output trim (dB). Parameter 0: the MPC nudges it on load
    // --- pedal face, channel 1 then channel 2 (knobs first, the mode toggle last) --------------------------------
    kGain1, kTone1, kVol1, kMode1,             // channel 1: GAIN, TONE, VOL, DIST / OD / BOOST
    kGain2, kTone2, kVol2, kMode2,             // channel 2: GAIN, TONE, VOL, BOOST / OD / DIST
    kPres1, kPres2, kTreble,                   // hidden PRESENCE per channel (hold + TONE on the pedal), treble booster
    kOn1, kOn2, kPreset,                       // footswitches, preset toggle (L / LIVE / R)
    // --- dip switches: CONTROL bank (expression targets, sweep, polarity) ----------------------------------------
    kXVol1, kXVol2, kXGain1, kXGain2, kXTone1, kXTone2, kSweep, kPolarity,
    // --- dip switches: CUSTOMIZE bank -----------------------------------------------------------------------------
    kHiGain1, kHiGain2, kMoto1, kMoto2, kPLink1, kPLink2, kMaster, kBank,
    // --- internal trimmers of the treble booster -----------------------------------------------------------------
    kImped, kTbOut, kTbBias,
    // --- expression / MIDI / preset slots / momentary footswitches -----------------------------------------------
    kExpr, kExpOn, kMidiCh, kSaveL, kSaveR, kHold1, kHold2,
    // --- BENT page: circuit bends, all inert while Bend is down ---------------------------------------------------
    kBStarve, kBVelcro, kBOctave, kBSqueal, kBTouch, kBCold, kBDiodes, kBend,
    kNumParams
};

constexpr int kCC[kNumParams] = {
    -1,
    16, 19, 18, 23,
    14, 17, 15, 21,
    29, 27, 22,
    102, 103, -1,
    61, 62, 63, 64, 65, 66, 67, 68,
    71, 72, 73, 74, 75, 76, 77, -1,
    -1, -1, -1,
    100, -1, -1, -1, -1, -1, -1,
    -1, -1, -1, -1, -1, -1, -1, -1,
};

// Three-way toggles: the CC value sent for each position (left, middle, right), and how a received value is read
// (MIDI manual: "0, 1" / "2" / "3 or >").
constexpr int kTriOut[3] = { 0, 2, 127 };
inline int triFromCC(int v) { return v <= 1 ? 0 : (v == 2 ? 1 : 2); }

// Expression on one knob (0..127): the knob splits the range; SWEEP picks the top or bottom half, POLARITY says
// whether the pedal's travel rises or falls through it (w = expression 0..1).
inline float applyExp(float knob, float w, bool top, bool rise)
{
    const float lo = top ? knob : 0.0f, hi = top ? 127.0f : knob;
    const float t = rise ? w : 1.0f - w;
    return lo + (hi - lo) * t;
}

}  // namespace twzp

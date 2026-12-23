# Twinz engineering notes

These notes describe the signal flow, the algorithms, the files, the CPU load and the limits of Twinz.

## Sources

* The manual and the quick-start guide of the original pedal (control set, signal order, dip switches, trimmer
  defaults, CC map, preset toggle).
* Public product pages and photos of the pedal (panel layout, dip-switch order).

No circuit or code was copied. Every DSP block is an original model of the documented behaviour.

## Files

| File | Contents |
|---|---|
| `src/twinz_engine.h` | The DSP. It does not depend on the framework. Its top comment shows the signal flow. |
| `src/twinz_params.h` | The frozen parameter order (49 parameters), the CC map, the three-way switch decode, `applyExp`. |
| `src/Twinz.cpp` | Parameters, expression, MOTOBYP, the four preset slots with held values, the deferred reset, the state chunk "TWZ1", the programs. |
| `tools/make_skin.py` | The skin, from code. One layout table per page makes TUI.json, Q-Links.json and the previews. `check_layout()` stops the build on overlaps, controls off the page, or a Q-Link frame that does not enclose its controls. |
| `tools/bent_board.py` | The shared BENT board renderer of the GreasyCratez plugins (identical in every plugin). |
| `tools/bent_spec.py` | The Twinz BENT board: parts, traces, notes, mask and mascot. |
| `tests/dsp_test.cpp` | The engine tests that `tools/build_all.py` runs. |

## Engine

**Rate.** All processing runs at 2x the host rate. The halfband filter is a 47-tap polyphase design. Its delay is
exactly 23 samples at the host rate. The tests check this delay and a flat response to 18 kHz. The pedal is mono, so
Twinz runs two mono chains.

**Channel.**
1. A 25 Hz input high-pass.
2. The gain applies only above approximately 720 Hz: a high-pass split, multiplied by G, then added back.
3. A feedback low-pass that closes as the gain increases: 18 kHz / (1 + G/10), limited to 3.2-18 kHz.
4. The gain law is 1 + gmax * t^2 * (0.35 + 0.65 t). gmax is 30 for BOOST and 64 for OD and DIST. HI GAIN
   multiplies the gain by 1.25.
5. Clipping uses curves that need only a square root:
   * BOOST: the supply rails only (soft, +/-4).
   * OD: the clean signal plus soft-clipped diode gain (vd 0.55), then the rails.
   * DIST: the rails, then hard diodes to ground (vd 0.5).
6. A top low-pass: 16 kHz for BOOST, 12 kHz for OD and DIST.
7. TONE blends the signal with a 1.1 kHz low-pass. Counter-clockwise is dark. Above noon is brighter than flat.
8. PRESENCE adds a 3.5 kHz high-shelf boost. PRES LINK uses max(presence, tone).
9. An 8 Hz DC blocker.
10. VOL is 3 t^2. Noon is approximately 0.75.

**Treble booster.** It operates only when channel 1 is on and the toggle is not OFF.
* A steep input high-pass: approximately 1.6 kHz for CLASSIC and 3 kHz for BRIGHT. A lower IMPEDANCE moves it down.
* A low-frequency mix-back: 0.24 (CLASSIC) or 0.16 (BRIGHT).
* A high-frequency boost: 5.5 or 7, scaled by IMPEDANCE.
* A 90 Hz high-pass.
* Asymmetric saturation. BIAS sets the headroom and the offset. Noon is asymmetric; fully clockwise is symmetric.
* A low-pass at 7.5 kHz (CLASSIC) or 11 kHz (BRIGHT).
* OUTPUT gain from x0.25 to x4.

**MASTER.**
* Channel 2 off and channel 1 on: VOL 2 sets the output and VOL 1 has no effect.
* Both channels on: the volumes operate as usual.
* Both channels off: unity gain.

**Fades.** The footswitches and the modes crossfade in 12 ms. Gains ramp per chunk of 256 frames. Filter
coefficients are calculated once per chunk.

**BENT.** The bends operate only while Bend is on. With Bend off, the output is bit-identical to the stock path
(tested).
* Starve: a sag follower on the rails, then a gate.
* Velcro: a dead zone.
* Octave: a rectifier mix.
* Squeal: feedback through a short delay, tuned by a state-variable filter. TONE 2 sets the pitch.
* Touch: hum, noise and gain movement.
* Cold Joint: random drop-outs and crackle.
* Diodes: vd x1 (Si), x0.5 (Ge) or x2.8 (LED).
* A final 2 * softSat(x / 2) keeps every bend bounded.

## Interpretations

The documentation of the pedal does not give these values. Twinz uses its own calibration:
* **Taper and gain amounts.** BOOST is the loudest mode. Low-gain OD is nearly clean (both tested). The default sound
  is approximately +6 dB.
* **TONE range.** Approximately +14 dB at full travel. PRESENCE adds approximately +8.7 dB (measured in the tests).
* **Treble booster voicing.** CLASSIC is the half-sun position and BRIGHT is the full-sun position. The effect of the
  trimmers is an interpretation.
* **MOTOBYP.** A momentary flip of the footswitch state. The skin uses `ResetOnGestureEnd` on the hold buttons. This
  is not verified on MPC hardware.
* **Factory slots.** The four preset slots contain Twinz sounds, not the factory sounds of the pedal.
* **Expression.** EXP ON makes the knobs that the CONTROL dips select follow Expression. SWEEP sets the range:
  Bottom is 0 to the knob value, Top is the knob value to 127. POLARITY sets the direction.

## Skin

* **PEDAL / HIDDEN.** One screen. The pedal stands upright on the left in three 204 px strips: GAIN 2 / VOL 2 / GAIN 1
  and TONE 2 / VOL 1 / TONE 1 (CC order 14-19), then the toggles and the footswitches. Each strip is one Q-Link
  column. The HIDDEN panel on the right has its own three columns.
  * Each channel strip of the HIDDEN panel holds the PRESENCE knob and the HI GAIN, PRES LINK and MOTOBYP dips of
    that channel, as lit cards.
  * The middle strip holds the treble booster trimmers on a dark board, and LEVEL.
* **DIPS.** The two dip banks in the order of the pedal. Four Q-Link rows of four adjacent switches.
* **MIDI.** One Q-Link row: EXPRESSION, MIDI CH. EXP ON, SAVE L and SAVE R are touch buttons.
* **BENT.** Two rows of four panels, one Q-Link bank per row. The top row is Starve, Velcro, Octave, Squeal. The
  bottom row is Touch, Cold Joint, Diodes, Bend.
* **Look.** Plum body, peach print, maroon knurled knobs. Channel 1 is gold and channel 2 is pink. The logo is an
  original twin-rings mark. The BENT board has a teal solder mask, a cherries mascot and the label "REV GC-9".

## CPU

Measured on a desktop x86 CPU, stereo at 44.1 kHz, as a share of one core:

| Setting | CPU |
|---|---|
| Default (channel 2 only) | approximately 1 % |
| All stages on | approximately 2.5 % |
| All bends on | approximately 3.3 % |

The load on the ARM processor of the MPC is higher. It is not measured.

## 3D face (0.2.0, 2026-12-22)

Skin only; `skins/Q-Links.json` is byte-identical to 0.1.3's. PEDAL and HIDDEN are one baked page: `tools/face3d.py` holds the
artwork and the flat positions, `tools/stomp3d/` is the family kit (its README has the loop), `tools/chassis/` the checked-in
results. Re-bake with `python tools/stomp3d/bake.py` (Blender 5.1); `build_all.py` never needs Blender.

* The dip cards are push keys that light in the channel's colour. The trimmers are the kit's `trimmer` knob shape; the slot in
  each brass screw is a live film strip.
* While MOTOBYP is on, the footswitch gets a ring in the channel's colour, brighter while it is held.
* "HIDDEN + INSIDE" is printed on the panel's left edge, not in the gap between the two boxes, which is now the desk.

# Twinz manual

Twinz is a two-channel overdrive insert effect for Akai MPC standalones, in the style of the Brothers AM pedal.
This manual describes every page, every control, the programs and the limits.

Not affiliated with or endorsed by the makers of the original hardware.

* [Signal flow](#signal-flow)
* [Pages](#pages)
* [PEDAL page](#pedal-page)
* [HIDDEN page](#hidden-page)
* [DIPS page](#dips-page)
* [MIDI page](#midi-page)
* [BENT page](#bent-page)
* [Preset toggle](#preset-toggle)
* [Programs](#programs)
* [MPC Sample (Knob FX)](#mpc-sample-knob-fx)
* [Procedures](#procedures)
* [Limits and CPU](#limits-and-cpu)

## Signal flow

The signal goes through these stages in this order:

1. Treble booster. It operates only when channel 1 is on and the Treble switch is not Off.
2. Channel 1.
3. Channel 2.
4. Level (the output trim of the plugin).

The pedal is mono. Twinz processes the left and right channels with two identical mono chains.

When a channel is off, its signal passes through without change. When both channels are off, the pedal stages have
unity gain. Level still applies.

## Pages

| Function key | Page | Q-Link layout |
|---|---|---|
| F1 | PEDAL | 3 columns of 4 |
| F2 | HIDDEN | 3 columns of 4 (same screen as PEDAL) |
| F3 | DIPS | 4 rows of 4 (horizontal dip-switch strips) |
| F4 | MIDI | 1 row of 2 |
| F5 | BENT | 2 rows of 4 |

On the PEDAL and HIDDEN pages, each Q-Link bank is one column, read from top to bottom. The top Q-Link knob turns
the top control. On the DIPS, MIDI and BENT pages, each bank is one row, read from left to right. Touch a control
to select its bank.

Touch controls:
* Drag a knob up or down to change it.
* Double-tap a knob to open the large editor.
* Tap a mode legend (BOOST, OD, DIST) to select that mode.
* Tap a footswitch to turn its channel on or off.

## PEDAL page

The left part of the screen shows the pedal face. Channel 2 is the left half and channel 1 is the right half, as
on the pedal.

Knob values are 0 to 127. These are the CC values of the pedal.

| Control | Range | Default | Function |
|---|---|---|---|
| Gain 2 | 0-127 | 50 | Sets the drive of channel 2. |
| Tone 2 | 0-127 | 64 | Sets the tone of channel 2. Below noon is darker. Above noon is brighter than flat. |
| Mode 2 | Boost, OD, Dist | OD | Selects the clipping type of channel 2. |
| Ch 2 On | Off, On | On | The channel 2 footswitch. The LED is on when the channel is on. |
| Vol 2 | 0-127 | 64 | Sets the output level of channel 2. |
| Vol 1 | 0-127 | 64 | Sets the output level of channel 1. |
| Treble | Bright, Off, Classic | Off | Selects the treble booster voicing. |
| Preset | Left, Live, Right | Live | Plays a stored slot or the live controls. See [Preset toggle](#preset-toggle). |
| Gain 1 | 0-127 | 40 | Sets the drive of channel 1. |
| Tone 1 | 0-127 | 64 | Sets the tone of channel 1. |
| Mode 1 | Dist, OD, Boost | Boost | Selects the clipping type of channel 1. |
| Ch 1 On | Off, On | Off | The channel 1 footswitch. |

The modes:

| Mode | Function |
|---|---|
| Boost | No diodes. Only the supply rails clip the signal. This mode is the loudest and the cleanest. |
| OD | Soft clipping in the feedback loop. The clean signal stays on top of the clipped signal. |
| Dist | Hard clipping with diodes to ground. The sound is harder and more compressed. |

The treble booster voicings:

| Treble | Icon | Function |
|---|---|---|
| Classic | half sun | Boosts the upper mids. |
| Off | | The booster is off. |
| Bright | full sun | Boosts higher frequencies. The sound is more cutting. |

The LED of a channel is red when the Hi Gain dip of that channel is on.

The SLOTS readout under the preset toggle shows "SLOTS 1 / 2" or "SLOTS 3 / 4" (the Bank dip).

## HIDDEN page

The HIDDEN page uses the same screen as the PEDAL page. The Q-Links control the panel at the right.

| Control | Range | Default | Function |
|---|---|---|---|
| Presence 2 | 0-127 | 0 | Adds a high-shelf boost at 3.5 kHz to channel 2. Full travel adds approximately 8.7 dB. |
| Hi Gain 2 | Off, On | Off | Adds approximately 25 % more gain to channel 2 in every mode. |
| Pres Link 2 | Off, On | Off | Tone 2 also opens Presence 2. The plugin uses the higher of the two values. |
| MotoByp 2 | Off, On | Off | Makes the channel 2 footswitch momentary. |
| Impedance | 0-127 | 127 (None) | Treble booster input impedance. Turn it down to move the booster lower in frequency. |
| TB Output | 0-127 | 64 (Noon) | Treble booster output gain, from x0.25 to x4. |
| TB Bias | 0-127 | 64 (Noon) | Treble booster bias. Noon gives asymmetric clipping. Fully clockwise gives symmetric clipping. |
| Level | -24 to +12 dB | 0 dB | The output trim of the plugin. It is not a pedal control. |
| Presence 1 | 0-127 | 0 | Presence for channel 1. |
| Hi Gain 1 | Off, On | Off | Hi Gain for channel 1. |
| Pres Link 1 | Off, On | Off | Presence link for channel 1. |
| MotoByp 1 | Off, On | Off | Makes the channel 1 footswitch momentary. |

The Hi Gain, Pres Link and MotoByp cards on this page are the same parameters as the dip switches on the DIPS page.

With MotoByp on, the footswitch changes the channel state only while you hold it. If the channel is off, it is on
while you hold the footswitch. If the channel is on, it is off while you hold the footswitch.

## DIPS page

The DIPS page shows the two dip banks in the order of the pedal. CUSTOMIZE is on the left and CONTROL is on the right.
Each switch is Off or On. All switches are Off by default.

CUSTOMIZE bank:

| Switch | Function |
|---|---|
| Hi Gain 1 / Hi Gain 2 | Approximately 25 % more gain in every mode. The LED of the channel is red. |
| MotoByp 1 / MotoByp 2 | The footswitch of the channel is momentary. |
| Pres Link 1 / Pres Link 2 | Tone also opens Presence on the channel. |
| Master | Vol 2 sets the output level when channel 2 is off and channel 1 is on. Vol 1 then has no effect. With both channels on, the volumes operate as usual. |
| Bank | The preset toggle uses slots 3 and 4 instead of slots 1 and 2. |

CONTROL bank:

| Switch | Function |
|---|---|
| Exp Vol 1, Exp Vol 2, Exp Gain 1, Exp Gain 2, Exp Tone 1, Exp Tone 2 | Selects the knobs that follow Expression when EXP ON is on. |
| Sweep | Bottom: Expression moves the knob between 0 and its set value. Top: between its set value and 127. |
| Polarity | Fall: the knob value decreases as Expression increases. Rise: the knob value increases with Expression. |

## MIDI page

| Control | Range | Default | Function |
|---|---|---|---|
| Expression | 0-127 | 0 | The expression input. It moves the knobs that the CONTROL dips select. |
| MIDI Ch | 1-16 | 2 | The MIDI channel of the pedal, for the CC map. The plugin itself sends no MIDI. |
| EXP ON (Exp Active) | Off, On | Off | Turns the expression input on. |
| SAVE L | button | | Stores the current sound in the L slot of the preset toggle. |
| SAVE R | button | | Stores the current sound in the R slot of the preset toggle. |

The right side of the page shows the CC map of the pedal. [CC-MAP.md](CC-MAP.md) has the full map.

The MPC sends no MIDI to effect plugins, and it discards MIDI from plugins. Twinz cannot control the pedal. Use an
MPC MIDI track for that (see [CC-MAP.md](CC-MAP.md)).

## BENT page

The BENT page shows the circuit board of the pedal with circuit bends. The bends exist only in the plugin. They have
no pedal CC. While Bend is Off, all bends have no effect, and the output is the same as the stock pedal sample for
sample.

The bend knobs show "Off" at 0 and a percentage above 0. All bend knobs are 0 by default.

| Control | Range | Function |
|---|---|---|
| Starve | Off-100 % | Lowers the 9 V supply. The rails sag as you play. At high settings the sound sputters and gates. |
| Velcro | Off-100 % | Adds a crossover dead zone. The fuzz becomes gated and splatty. |
| Octave | Off-100 % | Mixes in a rectified signal between the channels. This gives an octave-up fuzz. |
| Squeal | Off-100 % | Feeds the output back to the input. It howls at a pitch that Tone 2 sets. |
| Touch | Off-100 % | Adds the effect of a finger on the circuit: hum, hiss and gain that wanders. |
| Cold Joint | Off-100 % | Adds drop-outs and crackle. |
| Diodes | Si, Ge, LED | Selects the clipping diodes. Si is the stock part. Ge clips softer and earlier. LED clips louder and later. |
| Bend | Off, On | Turns all bends on. Off is the stock pedal. |

## Preset toggle

The preset toggle has three positions: L, LIVE and R.
* L and R play the sound that is stored in that slot. The controls on the screen do not move.
* When you move a control, that control takes over from the stored value. The other stored values stay.
* LIVE plays the controls as they are on the screen.

The slots and the held values are saved with the project. These items are not part of a slot: the footswitch
states, Level and the MIDI page settings.

A new instance of Twinz starts with factory sounds in the four slots.

## Programs

| Group | Programs |
|---|---|
| Basics | Init, Edge of Breakup, Clean Push |
| Two channels | Double Boost, Boost Into Drive, Drive Lifter |
| Treble booster | Treble Cleans, Treble Snarl |
| Heavy | Wall of Drive, Overflow |
| MPC sources | Synth Sheen, Drum Crunch |
| BENT | Bent: Dying Battery, Bent: Feedback Howl, Bent: Cold Solder |

## MPC Sample (Knob FX)

Twinz runs on the MPC Sample as a Knob FX (firmware 1.4.0 or later). The MPC Sample shows no plugin screen. These six
knobs are the full control set:

| | Knob 1 | Knob 2 | Knob 3 |
|---|---|---|---|
| Normal | Gain (Gain 2) | Tone (Tone 2) | Volume (Vol 2) |
| Shift | Mode (Mode 2) | Boost (Ch 1 On) | Treble |

Boost turns on channel 1, which is in BOOST mode by default. Treble has an effect only when channel 1 is on.

## Procedures

**Use the treble booster in front of a clean boost**
1. Turn on Ch 1 On.
2. Set Mode 1 to Boost.
3. Set Treble to Classic.
4. Turn Gain 1 to set the amount of drive.
5. Turn TB Output on the HIDDEN page to set the booster level.

**Stack two channels**
1. Turn on Ch 1 On and Ch 2 On.
2. Set Mode 1 to Boost and set Gain 1 low.
3. Set Mode 2 to OD or Dist.
4. Turn Vol 1 to push channel 2 harder.

**Store a sound in a slot**
1. Set the controls.
2. Go to the MIDI page.
3. Push SAVE L or SAVE R.
4. On the PEDAL page, set Preset to L or R to play the slot.

**Use the expression input**
1. On the DIPS page, turn on the CONTROL dips of the knobs that must follow Expression.
2. Set Sweep and Polarity.
3. On the MIDI page, turn on EXP ON.
4. Turn Expression, or automate it in a track.

**Return to the stock sound from the BENT page**
1. Go to the BENT page.
2. Set Bend to Off.

## Limits and CPU

* The plugin runs at 2x oversampling. It adds a latency of 23 samples.
* Measured on a desktop x86 CPU, stereo at 44.1 kHz, as a share of one core:
  * default (channel 2 only): approximately 1 %;
  * all stages on: approximately 2.5 %;
  * all bends on: approximately 3.3 %.
* Expect a higher CPU load on the ARM processor of the MPC. The CPU load on the MPC is not measured.
* The MOTOBYP hold buttons are not verified on MPC hardware.
* The factory slots, the gain taper, the tone range and the treble booster voicing are approximations of the
  pedal. [DESIGN.md](DESIGN.md) gives the details.

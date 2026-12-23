# Twinz for MPC

Twinz is a two-channel overdrive insert effect for Akai MPC standalones, in the style of the Brothers AM pedal.

![Twinz](docs/screenshots/twinz.png)

* Two drive channels in series. Channel 1 feeds channel 2.
* Each channel has GAIN, TONE, VOL and a mode switch: BOOST, OD or DIST.
* A treble booster sits in front of channel 1, with three internal trimmers.
* Each channel has a hidden PRESENCE control.
* The plugin has all 16 dip switches of the pedal, an expression input and a preset toggle with two slots.
* Every control uses the pedal's own MIDI CC values.
* A BENT page adds six circuit bends and a diode swap.

Not affiliated with or endorsed by the makers of the original hardware.

## Requirements

* MPC OS 3.10.1 or later.
* On the MPC, go to **Preferences > Enhancements (Beta)**. Turn on **Enable Enhancements** and
  **External Plugin Support**.

## Install

**OpenMPC Plugin Manager.** The [OpenMPC catalog](https://open-mpc.github.io/) lists Twinz (id `twinz`).
1. Install the Plugin Manager on the MPC ([instructions](https://open-mpc.github.io/install.html)).
2. Open the Plugin Manager on a plugin track.
3. Select Twinz, then push **Apply**. The MPC restarts one time.

**By hand.**
1. Download `Twinz-<version>-mpc-sdk.zip` from the [Releases](../../releases) page.
2. Unzip it.
3. Copy the folder `GreasyCratez - VST - Twinz` into a folder named `VST2 Plugins` at the root of an MPC drive.
4. Restart the MPC.
5. On an audio, drum or plugin track, add an insert effect: **External VST Plugins > GreasyCratez > Twinz**.

The same folder works on 32-bit and 64-bit MPCs. To remove Twinz, delete the folder.

## MPC Sample (Knob FX)

Twinz runs on the MPC Sample as a Knob FX. It needs firmware 1.4.0 or later.
1. Go to **MIDI Config > Dev Enhancements (Beta)**. Turn on **Custom Plug-In Support**.
2. Put the MPC Sample in SD Card Access mode.
3. Copy the plugin folder into `VST2 Plugins` at the root of the microSD card.

The MPC Sample shows no screen for a plugin. These six knobs are the full control set:

| | Knob 1 | Knob 2 | Knob 3 |
|---|---|---|---|
| Normal | Gain (Gain 2) | Tone (Tone 2) | Volume (Vol 2) |
| Shift | Mode (Mode 2) | Boost (Ch 1 On) | Treble |

Boost turns on channel 1. Its default mode is BOOST. Treble works only when channel 1 is on.

## Pages and Q-Links

On the PEDAL and HIDDEN pages, each Q-Link bank is one column of four controls. Read each column from top to
bottom. The top Q-Link knob turns the top control. The DIPS, MIDI and BENT pages use rows of four, from left to
right. Touch a control to select its bank.

**PEDAL** (the pedal face). Channel 2 is the left half of the pedal, as on the hardware.

| Bank 1 (channel 2) | Bank 2 (centre) | Bank 3 (channel 1) |
|---|---|---|
| Gain 2 | Vol 2 | Gain 1 |
| Tone 2 | Vol 1 | Tone 1 |
| Mode 2 | Treble | Mode 1 |
| Ch 2 On | Preset | Ch 1 On |

**HIDDEN** (the panel at the right of the same screen).

| Bank 1 (channel 2) | Bank 2 (inside) | Bank 3 (channel 1) |
|---|---|---|
| Presence 2 | Impedance | Presence 1 |
| Hi Gain 2 | TB Output | Hi Gain 1 |
| Pres Link 2 | TB Bias | Pres Link 1 |
| MotoByp 2 | Level | MotoByp 1 |

**DIPS** (the two dip-switch banks). This page uses rows, because each bank is a horizontal strip of switches.
Each Q-Link bank is four adjacent switches, from left to right.

| Bank | Switches |
|---|---|
| 1 | Bank, Master, Pres Link 2, Pres Link 1 |
| 2 | MotoByp 2, MotoByp 1, Hi Gain 2, Hi Gain 1 |
| 3 | Polarity, Sweep, Exp Tone 2, Exp Tone 1 |
| 4 | Exp Gain 2, Exp Gain 1, Exp Vol 2, Exp Vol 1 |

**MIDI** (one row).

| Bank | Controls |
|---|---|
| 1 | Expression, MIDI Ch |

**BENT** (the circuit board, two rows). All bends have no effect while Bend is Off.

| Bank | Controls |
|---|---|
| 1 (top row) | Starve, Velcro, Octave, Squeal |
| 2 (bottom row) | Touch, Cold Joint, Diodes, Bend |

**Program mode Q-Links:** the three PEDAL banks, then bank 4: Presence 2, Presence 1, Level, Expression.

<p>
<img src="docs/skin-preview/Twinz%20-%20PEDAL.png" width="49%" alt="PEDAL">
<img src="docs/skin-preview/Twinz%20-%20DIPS.png" width="49%" alt="DIPS">
<img src="docs/skin-preview/Twinz%20-%20MIDI.png" width="49%" alt="MIDI">
<img src="docs/skin-preview/Twinz%20-%20BENT.png" width="49%" alt="BENT">
</p>

The full manual is [docs/MANUAL.md](docs/MANUAL.md). The CC map is [docs/CC-MAP.md](docs/CC-MAP.md).

## Tested on

From [tested.json](tested.json):

| Version | Device | MPC OS | Date |
|---|---|---|---|
| 0.1.0 | MPC Key 61 | 3.10.1.12 | 2026-12-05 |
| 0.1.1 | MPC Key 61 | 3.10.1.12 | 2026-12-06 |
| 0.1.2 | MPC Key 61 | 3.10.1.12 | 2026-12-12 |
| 0.1.3 | MPC Key 61 | 3.11.0.12 | 2026-12-18 |
| 0.2.0 | MPC Key 61 | 3.11.0.12 | 2026-12-22 |

## Build from source

Put this folder in the `plugins/` folder of Akai's MPC Plugin SDK. With Python and Pillow installed, run
`python tools/build_all.py`. The output is `build/GreasyCratez - VST - Twinz`.

## Contact

Found a bug? Open an issue here with the plugin version, your MPC model and MPC OS version.
Anything else: [support@greasy.wtf](mailto:support@greasy.wtf). New releases and announcements:
[Discord](https://greasy.wtf/discord). Made something with it? We love being tagged:
[X @GreasyCratez](https://x.com/GreasyCratez) · [Instagram @greasy.wtf](https://instagram.com/greasy.wtf),
or post it in #show-and-tell on [Discord](https://greasy.wtf/discord).
All GreasyCratez plugins: [greasy.wtf/cratez](https://greasy.wtf/cratez).

## Licence

MIT, see [LICENSE](LICENSE). All DSP is original. The skin fonts use the SIL Open Font License:
Barlow Semi Condensed ([tools/fonts/OFL.txt](tools/fonts/OFL.txt)) and Sedgwick Ave
([tools/fonts/OFL-SedgwickAve.txt](tools/fonts/OFL-SedgwickAve.txt)). Built with Akai's MPC Plugin SDK.

## Changes

* **0.2.0** (2026-12-22): the PEDAL and HIDDEN pages in 3D: the plum pedal and its hidden panel on a wooden desk, a peek at the circuit board with its trimmers, bigger print, glass value windows. Sound, parameters and Q-Links unchanged. Tested on the MPC Key 61 (MPC OS 3.11.0.12) on 2026-12-22.
* **0.1.3** (2026-12-14): stops the bent squeal loop running away to NaN (stress-tested); the Greasy.wtf mark replaces the old logo.
* **0.1.2** (2026-12-12): picking a preset in the MPC's PRESET menu now moves the knobs on the screen to the preset's values. Before, the sound changed but the knobs kept showing the old settings. Sound and parameters unchanged.
* **0.1.1** (2026-12-06): Level-matched: switching it on no longer jumps in volume against the dry signal (default Level -1 dB; Boost Into Drive, Drive Lifter and Synth Sheen carry their own Level). Bent: Feedback Howl is a howl program and exempt.
* **0.1.0** First release.

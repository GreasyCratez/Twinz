# Twinz CC map

Source: the MIDI section of the original pedal's manual. The default MIDI channel is 2. Each Twinz parameter value is
the value that the pedal expects on that CC. You can send a value from the plugin to the pedal without change.

| Plugin parameter | CC | Values the pedal reads | Twinz value |
|---|---|---|---|
| Gain 2 | 14 | 0-127 | value |
| Vol 2 | 15 | 0-127 | value |
| Gain 1 | 16 | 0-127 | value |
| Tone 2 | 17 | 0-127 | value |
| Vol 1 | 18 | 0-127 | value |
| Tone 1 | 19 | 0-127 | value |
| Mode 2 (GAIN 2 TYPE) | 21 | Boost 0-1, OD 2, Dist 3+ | 0 / 2 / 127 |
| Treble | 22 | Full sun (Bright) 0-1, Off 2, Half sun (Classic) 3+ | 0 / 2 / 127 |
| Mode 1 (GAIN 1 TYPE) | 23 | Dist 0-1, OD 2, Boost 3+ | 0 / 2 / 127 |
| Presence 2 (hidden) | 27 | 0-127 | value |
| Presence 1 (hidden) | 29 | 0-127 | value |
| CONTROL dips: Exp Vol 1, Exp Vol 2, Exp Gain 1, Exp Gain 2, Exp Tone 1, Exp Tone 2, Sweep (B 0 / T 1+), Polarity (F 0 / R 1+) | 61-68 | off 0, on 1+ | 0 / 127 |
| CUSTOMIZE dips: Hi Gain 1, Hi Gain 2, MotoByp 1, MotoByp 2, Pres Link 1, Pres Link 2, Master | 71-77 | off 0, on 1+ | 0 / 127 |
| Expression | 100 | 0-127 | value |
| Ch 1 On (footswitch) | 102 | off 0, on 1+ | 0 / 127 |
| Ch 2 On (footswitch) | 103 | off 0, on 1+ | 0 / 127 |
| (pedal only) Preset save | 111 | slot 1-122 | not a parameter |
| Preset | PC | PC 0 = live, PC 1 = right slot, PC 2 = left slot | toggle L / LIVE / R |

Plugin only, no pedal CC: Level, Bank dip (on the pedal it is a switch with no CC; it selects slots 3/4), the three
treble booster trimmers (inside the pedal), Exp Active, MIDI Ch, Save L/R, the hold buttons and the BENT page.

## Controlling the real pedal from the MPC

The MPC sends no MIDI to insert effects and discards MIDI from plugins (SDK host contract). Twinz on an MPC track
cannot control the pedal. To control the pedal with the same layout:

1. Connect the MIDI output of the MPC to the MIDI jack of the pedal (TRS; use an adapter for 5-pin). Set the pedal
   to channel 2.
2. Make a MIDI track that sends to that port on channel 2.
3. Assign its Q-Links to the CCs in the same columns as the Twinz PEDAL page (bank direction Column, top to bottom):
   * column 1: 14, 17, 21, 103 (channel 2);
   * column 2: 15, 18, 22, (PC);
   * column 3: 16, 19, 23, 102 (channel 1);
   * column 4: 27, 29, -, 100 (presence 2, presence 1, expression).
4. Record or draw CC automation on that track. A value in Twinz is the same number on the pedal.

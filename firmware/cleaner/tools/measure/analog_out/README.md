# Analog output test (one MIDI file for a volunteer with a real unit)

Goal: the reference's analog output stage (DAC, reconstruction filter, output amplifier): frequency response,
distortion versus level, intermodulation, noise. A volunteer plays **one** standard MIDI file into a real unit and
records outputs 1/2; the same stream rendered on the digital measuring instrument is the twin; the difference is the
analog stage. An optional loop-back recording takes the interface's own response out.

| file | what |
| --- | --- |
| `make_midi.py` | the MIDI file (all sound states as single dumps into the edit buffer, notes, a few controllers); also writes each state as a 256-byte patch and `sections.json` (every note with its time) |
| `mid2ref.py` | any MIDI file to the lab's renderer command line (`preset` for each single dump, `midi` for channel messages), and the render |
| `verify_ref.py` | checks the render section by section (frequencies, levels, harmonics, steps, peaks, noise flatness, silence) |
| `make_loopback.py` | the loop-back WAV for the interface (48 kHz, 24 bit, pure test signals) |
| `analyse_rec.py` | a volunteer's recording against the digital twin: faults of the recording chain, clocks, levels, harmonics, response, noise |
| `plot_rec.py` | the pictures of that analysis |

## Regenerate (outputs stay under `build/`, never committed)

    python3 cleaner/tools/measure/analog_out/make_midi.py            # base: work/bank/init.raw (private)
    python3 cleaner/tools/measure/analog_out/make_loopback.py
    python3 cleaner/tools/measure/analog_out/mid2ref.py build/analog-out/package/analog_out_test.mid \
        build/analog-out/ref/analog_out_test_ref.wav --patches build/analog-out/ref/dumps
    python3 cleaner/tools/measure/analog_out/verify_ref.py build/analog-out/ref/analog_out_test_ref.wav \
        build/analog-out/ref/states/sections.json --plot build/analog-out/ref/verify.png --json build/analog-out/ref/verify.json

The package for the volunteer: `build/analog-out/package/` (`analog_out_test.mid`, `loopback_test.wav`, `README.txt`).
Render, state patches, logs and plot: `build/analog-out/ref/`. The render takes about 36 s.

## The stream

Type 0, channel 1, 480 ticks a quarter at 120 BPM, explicit status bytes. Each section starts with a reset (CC 7 =
127, CC 11 = 127, CC 1 = 0, CC 64 = 0, pitch bend centre) and its own dump, so it does not depend on what came before.
Each dump is sent twice: device id 10h (omni), then 00h (device id 1); bank 00h, program 40h (the single edit buffer);
0.4 s after each (at least 0.315 s free line after the 85 ms a dump takes at 31,250 baud). At most 267 bytes in any
100 ms (the line carries 312). 3:11.2 in all (the last event, CC 123, at 3:10.7). The patch name in every dump is `AnalogTest`.

The measurement patch: the init patch with osc 1 = wave 0 (sine), osc 2/3, sub, noise, ring, FM, sync off; filters LP
at cutoff 127, resonance, envelope amounts and key follow neutral; saturation off; chorus, delay/reverb, phaser,
distortion, boost off, EQ gains flat; LFO, matrix and velocity amounts neutral (velocity has no effect on level:
checked); amp envelope attack 0, decay 127, sustain 127, release 4; pan centre; portamento 0; arp off; osc phase 64
(a fixed start phase). The sine states use **coherent unison** (unison 3, detune 0, spread 0, LFO phase 64): the
voices of one key start in phase and sum to one sine (rendered: H2..H5 as for a single voice), 10.2 dB louder than a
single voice at the same patch volume, so the loudest sine reaches -0.34 dBFS. A real unit that did not keep the
voices in phase would still give one sine (same frequency), only at another level; the analysis uses the recorded
level.

| # | section | time (s) | content |
| --- | --- | --- | --- |
| 1 | start | 0.00 - 2.11 | dump `saw` at 0.9; marker: saw C6 (key 84), 12 ms, at 1.100 (sound from 1.107, peak -11.5 dBFS) |
| 2 | silence | 2.11 - 13.01 | dump `sine_mid` at 3.01, no notes until 13.01 |
| 3 | sweep | 13.01 - 101.21 | `sine_lo` (semi -48): keys 24, 36, 48 = 2.04, 4.09, 8.18 Hz, 6 / 4 / 2 s, from 14.11; `sine_mid`: keys 12-96 every 2 (16.35 Hz - 2.09 kHz), 1 s on / 0.2 s off from 28.11; `sine_hi` (semi +48): keys 50-80 every 2 and 81 (2.35 - 14.08 kHz) from 80.81. Patch volume 103 (-6.4 dBFS) |
| 4 | steps | 101.21 - 150.01 | 8 dumps `step0`-`step7` (semi +24; patch volume 127, 103, 79, 55, 41, 31, 21, 15) at 102.11 + 6.1 k; after each: keys 19, 60, 87 (98.0 Hz, 1046.5 Hz, 4978 Hz), 1.5 s each, 0.2 s apart |
| 5 | imd | 150.01 - 163.21 | `imd0` (patch volume 97) at 150.91: keys 60+62 (1046.5 + 1174.7 Hz) at 151.01, 2.5 s; keys 11+84 (61.7 + 4186 Hz) at 153.81; `imd1` (patch volume 49, -12 dB) at 157.51: the same pairs at 157.61 and 160.41 |
| 6 | saw | 163.21 - 177.11 | `saw` at 164.11; keys 24, 36, 48, 60, 72, 84, 96 (32.7 Hz - 2.09 kHz), 1 s each from 164.21; chord keys 36, 43, 48, 52 at 172.61, 4 s |
| 7 | noise | 177.11 - 188.61 | `noise` (osc volume 0, noise 127) at 178.01; key 60 from 178.11 for 10 s |
| 8 | end | 188.61 - 191.22 | `saw` at 189.51; marker at 189.712; CC 123 at 190.72 |

## Measured on the render (digital domain, 46,875 Hz; `verify_ref.py`)

- L = R everywhere. Peak of the whole file -0.33 dBFS (step 0, 1 kHz). Timing: events land on 128-frame blocks, at
  most 1.36 ms from their file time; sound (above -60 dBFS) 6.7 / 7.3 ms after the markers'
  note-on times (block placement included).
- Silence: 0 or +1 LSB (2,442 of 937,500 samples at 1 LSB): max -138.5 dBFS, rms -164 dBFS. Gaps between sweep tones:
  at most -138.5 dBFS 0.1 s after a note-off.
- Sine purity (the stimulus' own): up to 2.1 kHz THD -66 to -81 dB (H3 mostly the largest, -71 to -84 dB; most tones
  below 45 Hz -66 dB, H2 -70 / H3 -72); non-harmonic rest -71 to -77 dB up to 830 Hz, rising to -53 dB at 1.9 kHz.
  From 2.35 kHz (sine_hi) the sine carries non-harmonic lines (images) at -45 dB (4.2 kHz), -31 dB (7.5 kHz) to -25 dB
  (13.3 kHz) against the fundamental; harmonics stay below -74 dB. The render is about 1.8 cents sharp (1047.59 Hz
  for 1046.50 Hz).
- Sweep levels: -6.30 to -6.43 dBFS from 2.04 Hz to 2.35 kHz; above, the oscillator rolls off: -6.9 (2.64 kHz),
  -9.4 (4.19 kHz), -12.0 (5.92 kHz), -16.1 (8.37 kHz), -21.0 (10.55 kHz), -25.3 (11.84 kHz), -32.9 (13.29 kHz),
  -39.6 dBFS (14.08 kHz). Above 14.1 kHz the oscillator gives no sine (silent at 14.9 kHz in a probe); 22 kHz is
  covered by the noise and the saw only.
- Steps: 98 Hz / 1047 Hz at -0.37 / -0.34 dBFS down to -42.90 / -42.87; steps -6.04, -6.05, -6.05, -5.81, -6.09,
  -6.04, -6.45 dB (the same for all three keys; 4978 Hz 4.25 dB lower, -4.59 to -47.12 dBFS). THD per key constant
  over the steps: -77.8 (98 Hz), -79.9 (1047 Hz), -76.9 dB (4978 Hz; non-harmonic rest -40 dB).
- Patch volume law (coherent unison, 1 kHz): 0.25 dB a step from 48 to 127 (127: -0.34, 103: -6.38, 79: -12.43,
  55: -18.47 dBFS), steeper below (41: -24.28, 31: -30.38, 21: -36.42, 15: -42.87, 1: -68.5 dBFS, 0: silent).
- IMD: two tones each -7.9 dBFS (peak -1.34 dBFS) and 12.1 dB lower; digital products below -121 dB. The 4186 Hz tone
  of the 61.7 + 4186 Hz pair is 3.6 dB weaker than the 61.7 Hz one (oscillator roll-off).
- Saw: rms -18.9 to -19.0 dBFS, peak -11.1 to -11.7 dBFS; chord peak -1.89 dBFS, rms -12.18 dBFS, no sample at full
  scale (a fifth voice clipped in a probe).
- Noise: rms -17.9 dBFS, peak -5.6 dBFS; third-octave bands 31 Hz - 20 kHz within 2.02 dB (std 0.34 dB; the 20 kHz
  band highest), density 21-23 kHz +0.5 dB against 1-2 kHz, falling steeply only right at the top of the band. The
  real unit's noise is not the render's sample for sample: compare spectra, not waveforms.

## Analysing a recording

    A="REC.wav build/analog-out/ref/analog_out_test_ref.wav build/analog-out/ref/states/sections.json build/analog-out/analysis"
    python3 cleaner/tools/measure/analog_out/analyse_rec.py $A        # 2-3 minutes; tables on stdout, results.json
    python3 cleaner/tools/measure/analog_out/plot_rec.py $A           # overview, clicks, response, distortion, silence, timing

The recording, `results.json` and the pictures stay under `build/` (never committed). `analyse_rec.py` first looks for
stretches that are bit for bit copies of the samples just before them: converter noise never repeats, so a copy
proves a fault in the recording chain (a capture buffer that was overwritten before it was read), not overload. It
lays the copies' block grid over every tone, masks the bad blocks (also those that left no copy) and fits all levels
on the remaining samples. Alignment is per note, sub-sample, by a null against the resampled twin. Known limits: for
some tones above 5 kHz the note time can be off by whole periods (levels are not affected; the timing statistics only
use notes on the unit's 128-frame lattice); waveform nulls of the saw notes are poor, their harmonics are fitted.

## First recording (one unit, one unknown interface, no loop-back)

- The clicks were 682 copied blocks of 192 samples (4 ms) in the recording chain, at least 1.4 % of the time,
  independent of level. The unit did not clip. Between the bad blocks the recording is continuous and usable.
- All dumps were taken and every section was played with its intended state. The coherent unison holds on the real
  unit: one clean sine, tone levels equal to the twin's within 0.003 dB over eight level steps.
- Unit and interface together: -6.3 dB at 2 Hz, -3.0 dB at 4.1 Hz, -0.36 dB at 16 Hz, within 0.13 dB from 32 Hz to
  18 kHz, about -0.2 dB at 20 kHz; added harmonics below -90 dB at the loudest step; noise -143.8 dBFS/Hz, no hum.

## Not tested here

The renderer takes no SysEx: `mid2ref.py` decodes each dump (checksum checked; the 36 decoded patches are byte for
byte the state files) and loads it with `preset`. The first recording shows that a real unit takes the dumps; which of
the two device ids it answered to is not known. The volume knob's position and kind (analog or digital), the unit's OS
version, the split of the response, distortion and noise between unit and interface (needs the loop-back), and
everything above 24 kHz (needs a 96 kHz recording) are unknown.

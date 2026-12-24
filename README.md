# InfeKt-FM1

*A virtual analog synthesizer firmware for the M-VAVE FM-1, by J0KERPACK.* Version 1.32.2 (beta): still in development and tested on only a few devices, so errors are possible; please report them in the [issues](https://github.com/j0kerpack/InfeKt-FM1/issues).

It was about time: the InfeKt-FM1 is finally released. It turns the small FM-1 into a full virtual analog
synthesizer whose sound comes very close to the original, and it is **compatible with Virus patches**.

What the InfeKt-FM1 cannot give you is the incomparable hands-on feel and the unmatched sound quality of the original. That is why I very much hope
the Virus will be available again in the future.

## What is new in this beta · v1.32.2

- **Step recording**: enter patterns note by note, on a new sequencer screen.
- **Drum machine**: new kick, snare and clap models (among them a third bass drum, SKT: short and snappy), a mute for every instrument, clearer kit pages.
- **Sound fixes**: analog filter modes, LFOs, delay and the colour of the noise.
- **Swing, metronome switch** and sequencers that catch up after a dropout.
- **TRS MIDI input**: its reader is rewritten.
- **MIDI**: dumps from the FM-1, MIDI learn for the four screen knobs, TRANSPORT switch for an external clock.
- **Key lights** show the notes that are sounding.
- **HOLD** for MIDI notes too, with a choice of LATCH or SUSTAIN.
- **RANDOMIZE** varies the patch you chose.
- **m-bootloader 3.1** (optional), now also for newer FM-1 units.
- **Screen reader support** (experimental).

The full list: [changelog](https://j0kerpack.github.io/InfeKt-FM1/changelog.html)

**Website, installer and guide: https://j0kerpack.github.io/InfeKt-FM1/**  
**Repository and downloads: https://github.com/j0kerpack/InfeKt-FM1**

The firmware's source code is in [`firmware/`](firmware/) under the GNU GPL version 3 with an additional permission
for the platform's binary libraries: see [`README-SOURCE.md`](README-SOURCE.md), [`LICENSE`](LICENSE) and
[`LICENSE-ADDITIONAL-PERMISSION.md`](LICENSE-ADDITIONAL-PERMISSION.md).

Runs on both FM-1 hardware versions, including the newer one (another flash chip, UC25HQ80; GLO > ABOUT shows
FLASH B36014).

## Features

**Sound engine**
- Oscillators: three oscillators per voice, plus sub oscillator, noise with colour control and ring modulator.
  Oscillators 1 and 2 morph continuously from sine through saw to pulse with pulse width. Sync and FM in several modes.
- Wavetables: the built-in wavetables are original designs made for this project and can be replaced by the user.
- Filters: two multimode filters (low pass, high pass, band pass, band stop) in four routings from serial to
  parallel, four analog modes, saturation with several curves, keyfollow.
- Envelopes: filter and amplifier envelope.
- LFOs: three LFOs with sine, triangle, saw, square, sample & hold, sample & glide and the wavetables as LFO shapes.
- Modulation matrix: six slots with up to three destinations each, and a very large number of destinations.
- Voices: up to 16 voices, unison, mono and glide modes, two parts as layer or split.

**Effects**
- Distortion in several characters, chorus, phaser, equalizer
- Delay and reverb, also tempo-synced
- Particles Shimmer: octave layers, modulation and an adjustable tail

**Play and arrange**
- Arpeggiator
- Hybrid Sequencer: transposable from the keys, with live and step recording, swing, optional finger
  assignment for steps and chord steps
- Drum machine with 11 instruments, several models for kick, snare, clap and hi-hats, and a mute for each
- Second sequencer as a MIDI-only sequencer
- MIDI over USB, Bluetooth and the TRS jack; USB host for a MIDI keyboard (with Bluetooth off)
- Sustain pedal, MIDI learn for any parameter and for the four screen knobs (GLO > MIDI > MIDI CC)
- Drum hits out over MIDI
- Clock lock to an external MIDI clock
- MIDI dumps of patches and banks
- Web editor and patch manager for your own banks

## Install

The web installer is the preferred way.

1. Open the website's Install page ([install.html](install.html) in this repository) in Chrome or Edge, or download
   the installer package and double-click `infekt-fm1.html` from it.
2. Connect the FM-1 with a USB data cable, click *Connect* and allow MIDI.
3. Back up your banks first if you already use InfeKt-FM1 (*Patches* tab, *Back up all banks*).
4. Keep or untick the two options (the factory banks into banks A and B, Sete's nine wavetables), click *Install* and
   leave the cable in until the page says it is done.

The way back to the original firmware is on the installer's first tab.

## Thank you

Special thanks go to three sound designers. With their sound designs a synth like this is particularly great fun:

- Manuel Schleis ([Vengeance Sound](https://www.vengeance-sound.com/)), known worldwide for his legendary soundsets,
  producer sound packs and VST plug-ins
- [Alan Marcero](https://alanmarcero.com/), sound designer and trance producer
- [Sete](https://www.ownsound.space/setednb), sound designer

Further thanks go to: WAVERAZER, who made and provided measurements for me · Tom (Synth Anatomy) · Subtronik ·
DJTheDarksider · fxj · rextatic · BassFatCat · synthtweak · romandesign · fenderberg · efthymik · TheSynthMaster · and all
people who supported me

## Downloads

See the [downloads](downloads/) folder (also linked from the website's Home page):

| File | What |
| --- | --- |
| [`infekt-fm1_installer_1.32.2.zip`](downloads/infekt-fm1_installer_1.32.2.zip) | the installer package: firmware, installer page for offline use, quickstart PDFs, rescue tools, licences |
| [`infekt-fm1-1.32.2-multi-ble.fwsc`](downloads/infekt-fm1-1.32.2-multi-ble.fwsc) | the firmware alone: no factory banks or wavetables inside (they are included in the installer package and the Install page). For other flashing tools; the web installer is preferred. It carries the sampled hi-hat, but some tools may not write that part; the hats then play the synthesized model. |
| [`InfeKt-FM1_Quickstart_EN.pdf`](downloads/InfeKt-FM1_Quickstart_EN.pdf), [`InfeKt-FM1_Quickstart_DE.pdf`](downloads/InfeKt-FM1_Quickstart_DE.pdf) | the two-page quickstart (English, German) |
| [`LICENSES/`](downloads/LICENSES/README.txt), [`CREDITS.txt`](downloads/CREDITS.txt) | licences and credits |
| [`infekt-fm1-1.32.2-fm1-base-src.tar.gz`](downloads/infekt-fm1-1.32.2-fm1-base-src.tar.gz) | the source of the MPL-2.0 platform files (fm1-base, felucca-bsp) as built ([SOURCE.txt](downloads/SOURCE.txt)) |

The website itself: `index.html`, `guide.html`, `changelog.html`, `install.html` and `app.html` (the installer page) in this repository.

## From the community

Others have taken the synth further:

- **Plug-in (VST3 / CLAP):** efthymik has released the synth as a plug-in for your DAW:
  [InfeKt-FM1-plugin](https://github.com/efthymik/InfeKt-FM1-plugin)
- **SMK-37 Elite:** Fenderberg has released a fork for the SMK-37 Elite:
  [infekt-elite](https://fenderberg.github.io/infekt-elite/)

These are independent community projects; for questions about them please ask their authors.

## Support

Want to support this project? Want more synths? → **https://ko-fi.com/j0kerpack**

## Credits and licences

- **fm1-base** (Charles Vestal, with code by Leo Kuroshita and Chris Farrell), <https://github.com/charlesvestal/fm1-base>,
  and **felucca-bsp** (Leo Kuroshita), <https://github.com/hugelton/felucca-bsp>: the firmware's platform layer and the
  web installer's core, under the Mozilla Public License 2.0. Their source as used in this build, with the changes made
  to them: [`infekt-fm1-1.32.2-fm1-base-src.tar.gz`](downloads/infekt-fm1-1.32.2-fm1-base-src.tar.gz).
- **JieLi AC79 SDK** parts and Bluetooth libraries (Zhuhai Jieli Technology Co., Ltd.), Apache License 2.0
  ([text](downloads/LICENSES/Apache-2.0.txt)).
- **m-bootloader 3.1** by Julius Vitkauskas, <https://github.com/jvitkauskas/m-bootloader>, MIT licence
  ([text](downloads/LICENSES/MIT-m-bootloader.txt)).
- Display font: **Barlow Semi Condensed** (The Barlow Project Authors), SIL Open Font License 1.1
  ([text](downloads/LICENSES/OFL-1.1-Barlow.txt)); the only font in the firmware.
- Details: [CREDITS.txt](downloads/CREDITS.txt) and [LICENSES](downloads/LICENSES/README.txt).

Not affiliated with or endorsed by the manufacturer of the original; all trademarks belong to their owners.

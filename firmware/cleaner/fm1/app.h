/* SPDX-License-Identifier: GPL-3.0-only */
/* Copyright (C) 2026 J0KERPACK */
/* The development engine on fm1-base: the app's half of the contract with the platform (fm1-base device/unity.c). */
#pragma once
#include <stdint.h>
#include "plat.h"

#define HYB_VERSION "1.32.2"            /* the firmware's version, shown in GLO > ABOUT: the one place to change it (the
                                          * 1.19.7: OCT- / OCT+ the octave while RECORD is armed.
                                          * release package script reads it from here for build_multi_ble.sh --release,
                                          * the page's --version and the file names). 1.19: the first public
                                          * release, 1.18C49's firmware with the version and ABOUT's strings changed.
                                          * 1.19.1: GLO's order, B CHANNEL under MIDI.
                                          * 1.19.3: SEQ B in SINGLE (MIDI only), DRUM OUT.
                                          * 1.19.4: A / B CHANNEL's IN and OUT, CLK OFFSET.
                                          * 1.19.5: CLK LOCK, phase lock to an external clock.
                                          * 1.19.9: PRESET changes the patch on the sequencers' pages.
                                          * 1.19.10: the external clock read over windows of ticks (no delay crackle).
                                          * 1.19.11: PLAY mode: any control takes PRESET, TEMPO, VOLUME too.
                                          * 1.19.12: PLAY acts on the release of a short press.
                                          * 1.19.13: the TRS jack's ring read by its content (an even clock).
                                          * 1.19.14: the patch arpeggiator locked to an external clock, the clock's
                                          * tempo always recovers; HOLD on the ARP page, HOME's part in PLAY mode.
                                          * 1.19.15: the ARP page's HOLD knob works (the patch's arp hold).
                                          * 1.19.16: USB MIDI after the USB audio interface (macOS 13-15 audio input).
                                          * 1.19.17: GLO > AUDIO > USB LEVEL (KNOB / FIXED: USB audio at full level).
                                          * 1.19.18: USB LEVEL FIXED keeps the USB tap at the play time, as KNOB.
                                          * 1.19.19: osc 3 mode 1 sounds with one voice per note; FM mode byte 13-127 = mode 0.
                                          * 1.19.20: LFO 3 destination 1 moves osc 2 too; decay / release 114-127 measured.
                                          * 1.19.21: GLO > VELOCITY > FIXED defaults to 127 (was 100).
                                          * 1.19.22: osc 3 band-limited by the polyBLEP alone, after the mix's roll-off.
                                          * 1.19.23: the load state's onset refitted: v6_on, effects and chorus as part costs.
                                          * 1.19.24: FM index law refitted; LFO 2 / velocity add FM indices; LFO key-trigger byte as start phase.
                                          * 1.19.25: tuning step counter start, LFO rate time base, chorus swing / mix law, osc 3 detune.
                                          * 1.19.26: portamento glide law and key modes; start phases of fresh voices drawn per block.
                                          * 1.19.27: split routing panned per side and the pan law; LFO rates by the note's tuning step; matrix random sources per voice; patch versions 5 / 6 load defaults.
                                          * 1.19.28: a saving round (no change of sound); MIDI Program Change and Bank Select received.
                                          * 1.19.29: USER 1-4 blocks (four knobs each, any parameter), K1-K4 on HOME go to page 1; empty slots load as INIT.
                                          * 1.19.30: GLO > ALGO KNOB (TEMPO or any parameter); MASTER assignable in PLAY mode, with pick-up.
                                          * 1.19.31: GLO > TEMPO (the global tempo, whatever ALGO KNOB is set to).
                                          * 1.19.32: a test build: GLO > BLOCK VIEW (STACK / TABS, a row of the list's names under the lit block).
                                          * 1.19.33: a test build: BLOCK VIEW TABS in short names, five equal cells, no arrows.
                                          * 1.19.34: a test build: PLAY mode's page as bar cells with a status area (MASTER's pick-up shown).
                                          * 1.19.35: the Bluetooth libraries' own log output off (platform patch; -16 kB of flash).
                                          * 1.19.36: a test build: ENV's SLOPES a block after AMP ENV and FILT ENV (no EDIT list in ENV).
                                          * 1.19.37: a test build: the parameters' lists alphabetical (OCT- / OCT+ by letter); dead destinations hidden.
                                          * 1.19.38: a test build: fm1-base's screen mirror on (FM-1 Big Screen; FM1B_MIRROR=0 builds without).
                                          * 1.19.39: SEQ EDIT > PLAY OVER: the keys play the part over its running sequence.
                                          * 1.19.40: a test build: the LFO menu's blocks LFO n SET (MODE, KEYF, CLK, TRIG / FADE) and LFO 1 / 2 MOD.
                                          * 1.19.41: a test build: 1.19.38's mirror, 1.19.39's PLAY OVER, 1.19.40's LFO blocks and the idle-cost fix in one.
                                          * 1.19.42: a test build: LATENCY one block deeper each (LOW 1, MED 2: the default, HIGH 3 blocks ahead).
                                          * 1.19.43: a test build: SINGLE after a two-part mode: no stale part B send into A's effects (they rest again).
                                          * 1.19.44: a test build: the effects' rest robust to the lent memory's old content; HOME held shows why they are awake.
                                          * 1.19.45: a test build: the effects rest with the shimmer on once it is silent (no more G0 from power-on).
                                          * 1.26.0: the public beta, 1.19.70's code; the new numbering (the owner's): one digit at
                                          * the right, every ten the middle number up (1.19.70 = 1.26.0, 1.19.71 would be 1.26.1).
                                          * 1.26.1: a test build: POT 1 .. POT 4 in GLO > MIDI > MIDI CC (K1-K4 of the page shown by MIDI learn).
                                          * 1.26.2: a test build: GLO > MIDI > CLOCK > TRANSPORT ON / OFF (OFF: MIDI START / STOP start no sequencer).
                                          * 1.26.3: a test build: TRANSPORT OFF, a sequencer running: the clock's last tempo held when its ticks stop.
                                          * 1.26.4: a test build: the screen reader, stage 1 (pages, tabs, knobs, lists, menus, "say everything").
                                          * 1.26.5: a test build: the screen reader, stage 2 (HOME, PLAY mode, the sequencers, the drums, the kit, the launcher).
                                          * Before it the cleaner's test builds "1.18Cnn" ("C": the cleaner build of 1.18;
                                          * C3: the own reverb and shimmer; a build with the own reverb in the development engine's
                                          * place shows an "R" after it, app.c HYB_RVTAG) */
#define APP_NAME "INFEKT-FM1"            /* the product name (the splash, GLO > ABOUT; a former name until 0.97) */
#if FM1B_MIRROR                          /* (1.19.38) fm1-base's screen mirror (device/mirror.c: the screen and the panel
                                          * over USB-MIDI to a viewer, e.g. FM-1 Big Screen; build_multi_ble.sh turns it
                                          * on, FM1B_MIRROR=0 builds without). RAM and the pool have no room for it: */
#ifndef FM1B_MIRROR_HI
#define FM1B_MIRROR_HI 1                 /* its ring, buffers and state in the NOINIT region's free end (PLAT_HIRAM,
                                          * zeroed at boot), past the crash record and the boot guard */
#endif
#ifndef MRQ
#define MRQ 2048u                        /* the frame ring (4096 upstream): a power of two, above the largest frame
                                          * (1,134 B); a frame finding it full waits for room (MR_PACE_MS) */
#endif
#ifndef MR_SEGW
#define MR_SEGW 240u                     /* one hash a row (30 upstream: eight): the UI draws rows in part (x 4, w 232),
                                          * which the segments' cache never matches anyway */
#endif
#define APP_REDRAW                       /* app_redraw (app.c): the mirror starts, a refresh, or a part was dropped */
void app_redraw(void);
#endif
#define APP_SPLASH                       /* the boot image (splash.c: since 1.19.63 the built-in logo, held 1.5 s); the */
#define APP_SPLASH_RGB RGB(232, 28, 20)  /* platform's name fallback (never drawn: app_splash answers 1): red on the dark */
#define APP_SPLASH_BG RGB(14, 8, 10)
int app_splash(void);
#define APP_BLOCK 128u                   /* frames per audio block = the engine's block (2.9 ms at 44.1 kHz) */
#define FM1B_UAC_TAP_PLAY 1              /* (after 1.05) the USB audio input fed as the I2S plays each block (fm1-base
                                          * main_fm1.c uac_tap_play), not when its render ends: the renders' load (often
                                          * past the ~40 % the ring's band allows at the render) no longer runs it dry,
                                          * the recording's clicks. 1.19.18: so with USB LEVEL FIXED too (the speaker's
                                          * MASTER applied where the half goes to the I2S: main_fm1.c uac_full_out) */
#define FM1B_UAC_PAT 1                   /* (1.18C35) the USB audio input's packets 44 or 45 frames only (fm1-base usb.c
                                          * uac_packet: never 43 or 46, the sizes a 44.1 kHz clock gives; a host that
                                          * measures the rate from them, an iPhone, sees no steps) */
#define APP_CANVAS_PX (232u * 16u)      /* the largest canvas drawn (a row of knobs and the LCD strip in bands of 16: ui.c
                                          * UI_BAND; the profile line's 16 rows): pool */
#define APP_TOUCH                        /* velocity from the keys (lib/touch.h) */
#define APP_BTDEV                        /* Bluetooth MIDI devices (lib/btdev.h) */
#define APP_SYSEX                        /* single dumps and the bank upload page's handshake over USB, the user waves'
                                          * messages over USB and Bluetooth (app.c app_sysex, waves.c) */
#define APP_BLE_AT_BOOT (!hybrid_ble_off())   /* Bluetooth at power-on: as the player left it (REC held) */
int hybrid_ble_off(void);
extern volatile uint32_t app_mfz;        /* (1.19.30) MASTER's volume held: the position it holds + 1, 0 none (the pot's
                                          * own). Set by the app's main loop (app.c mst_poll: PLAY mode's MASTER assigned
                                          * to a parameter freezes the volume; once left, the pot picks it up again) */
static inline uint32_t app_gain(uint32_t m)   /* the render's gain from MASTER's position m: the square (fm1-base's
                                          * default), of the held position while one is held */
{
    const uint32_t f = app_mfz;
    if (f) m = f - 1u;
    return m * m >> 12;
}
#define APP_GAIN(m) app_gain(m)
#ifndef HYB_SYNCOUT                      /* (1.31.7, the owner) GLO > AUDIO > SYNC OUT: the analog jack as mono audio left and
                                          * sync pulses right, two a quarter note while the shared clock runs (app.c so_block,
                                          * app_out; the platform's hook APP_OUT, below). 0: 1.31.6's output path, no line, the
                                          * hook not built in; a stored ON reads OFF. 0 since 1.31.8 (the owner: later) */
#define HYB_SYNCOUT 0
#endif
#if HYB_SYNCOUT
#define APP_OUT                          /* (1.31.7) GLO > AUDIO > SYNC OUT: app_render leaves a word with each block
                                          * (app_outw, 0 none), and the platform hands the half going to the I2S to app_out
                                          * with it, after MASTER; the USB audio input takes the half before it (main_fm1.c
                                          * uac_full_out) */
extern uint16_t app_outw;
void app_out(int32_t *d, uint32_t w);
#endif

/* the store: the settings, the panel calibration (the platform's), Bluetooth's address and pairing; until 1.18C29 the
 * user banks C, D, E (app.c ub_*): 9 objects a bank, 15 patches of 256 bytes an object (the ninth holds 8), 27 objects
 * of two 4 KiB sectors each from 0xA6000 up to the panel's at 0xDC000 (0xA6000..0xDBFFF, 216 KiB). Since 1.18C30 the
 * six user banks C .. H are the app's own bank store in 0xA5000..0xDBFFF (bankstore.c: 55
 * sectors, 54 logical ones and a spare), which reads the objects OBJ_UB0 .. OBJ_UB0 + 26 as its first 27 sectors where
 * they are: the platform no longer reads or writes them (their entries below stay, the numbers keep their meaning in
 * the sectors' headers); the arp sequencer's patterns
 * (steps 1-16) at 0x97000, the drum sequencer's (block 1) and the kit at 0x99000, the rest of the arp sequencer's
 * (steps 17-64) at 0x9B000 and 0x9D000, of the drum sequencer's (blocks 2-4) at 0x9F000, 0xA1000, 0xA3000
 * (0xA5000..0xA5FFF was free; the bank store's since 1.18C30). The pattern launcher's sets (1.18C27, OBJ_LSET) in the sector pair at 0xE5000 (felucca-bsp's
 * "autosave" pair, FL_AUTO_LO..FL_AUTO_HI, a store region of its flash policy; unused by this firmware before): the
 * update loader looks for a record in bytes 0xF00..0xF07 of each sector from 0xE0000 up, so the object stays shorter
 * than 3584 bytes (its payload from byte 256: those bytes never written, app.c LS_MAXB). The numbers and offsets of the objects never change (an object's number is in its
 * record): new ones go at the end */
enum { OBJ_SETTINGS, OBJ_PANEL, OBJ_BLE, OBJ_UB0, OBJ_SEQ = OBJ_UB0 + 27, OBJ_DRUM, OBJ_SEQX, OBJ_DRUMX = OBJ_SEQX + 2,
       OBJ_LSET = OBJ_DRUMX + 3, OBJ_NOBJ };   /* (OBJ_SEQ: the arp sequencer's 32 patterns' heads, app.c sq_*;
                                          * OBJ_DRUM: the drum sequencer's 16, dr_*, and after them the drum kit, kit_*;
                                          * OBJ_SEQX, OBJ_DRUMX: the rest of their steps, 16 and 6 patterns an object;
                                          * OBJ_LSET (1.18C27): the pattern launcher's sets, app.c ls_*) */
#define APP_STORE_MAP {0xFC000u, 0xDC000u, 0xDE000u,                                         \
    /* C */ 0xA6000u, 0xA8000u, 0xAA000u, 0xAC000u, 0xAE000u, 0xB0000u, 0xB2000u, 0xB4000u, 0xB6000u,  \
    /* D */ 0xB8000u, 0xBA000u, 0xBC000u, 0xBE000u, 0xC0000u, 0xC2000u, 0xC4000u, 0xC6000u, 0xC8000u,  \
    /* E */ 0xCA000u, 0xCC000u, 0xCE000u, 0xD0000u, 0xD2000u, 0xD4000u, 0xD6000u, 0xD8000u, 0xDA000u,  \
    /* the sequencer's patterns */ 0x97000u, /* the drum sequencer's */ 0x99000u,                       \
    /* the rest of their steps */ 0x9B000u, 0x9D000u, 0x9F000u, 0xA1000u, 0xA3000u,   \
    /* the launcher's sets */ 0xE5000u}

/* the contract: the platform calls these */
void app_init(void);
void app_render(int32_t *lr, uint32_t n, uint32_t master_q12);   /* audio interrupt: n stereo frames, 24-bit */
void app_panic(void);
void app_ui_init(void);
void app_frame(void);
void app_input_only(void);
void app_say(const char *a, const char *b);
int app_sysex(const uint8_t *p, uint32_t n);   /* main loop: a SysEx frame from USB (the bytes between F0 and F7); 1 = ours */

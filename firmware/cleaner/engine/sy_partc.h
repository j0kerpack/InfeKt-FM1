/* SPDX-License-Identifier: GPL-3.0-only */
/* Part C (1.26.6, a TEST BUILD's feature): one monophonic melody voice beside parts A and B, the project's own
 * design. One oscillator (saw or pulse: the engine's own band-limited osc_run), a lean 4-pole ladder of its own
 * (filter 1 mode 7's loop: the input's saturation from LADSAT and four linear one-poles, its coefficients from the
 * engine's lad_set), a decay envelope on the cutoff with an ENV MOD amount, a gate on the amp (one block's ramp in and
 * out), ACCENT (louder, more envelope) and SLIDE (no retrigger, a fixed glide of PC_GLIDE_S) per note. No LFO, no
 * matrix, no unison, no second oscillator. Its dry signal goes to the mix, its send into part A's delay / reverb on
 * the drums' bus fields (dr_b, dr_w, dr_on: sy_fx.c unchanged). From the sizing build of 1.19.44 (V2), ported.
 *
 * The hook (no line of the audio path changed): while Part C is on, the profiling clock the engine reads at fixed
 * marks of every block (sy_prof_clock, SY_PROF) points to pc_clock, which renders Part C at the block's last mark
 * (PROF(6), after s->block++) and puts its send on part A's drum fields at the next block's first mark (PROF0), then
 * returns the platform's clock. Part C off: the pointer is the platform's clock again, the engine's code runs exactly
 * as without Part C. Compiled with HYB_MULTI and SY_PROF only (the two-part firmware and its host simulator), and
 * since 1.27.22 only with HYB_PARTC given to every unit (off by default: the owner's decision; app.c's switch). */
#ifndef SY_PARTC_H
#define SY_PARTC_H
#if defined(HYB_MULTI) && defined(HYB_PARTC) && (defined(SY_PROF) || defined(PARTC_APP)) && !defined(PARTC_NONE)
                                        /* (the app: PARTC_APP; 1.27.22: off unless HYB_PARTC is given to every unit) */
#define PARTC 2
#endif
#ifdef PARTC
#include "synth.h"

#ifndef PC_ATTR                         /* Part C's state: the FM-1's .hiram (zero at boot); the host: .bss */
#if defined(SY_HOT_RAM) && !defined(PLAT_HOST)
#define PC_ATTR __attribute__((section(".hiram")))
#else
#define PC_ATTR
#endif
#endif

typedef struct {                        /* Part C's small parameter set (not stored in this build: defaults at boot) */
    uint8_t wave;                       /* 0 saw, 1 pulse */
    uint8_t pw;                         /* pulse width 0..127 (64: square) */
    uint8_t cut, reso;                  /* the ladder's cutoff and resonance, 0..127 (filter 1's scale) */
    uint8_t env;                        /* ENV MOD: cutoff steps the envelope adds at its top, 0..127 */
    uint8_t dec;                        /* the envelope's decay, 0..127 (30 ms .. 1.9 s) */
    uint8_t acc;                        /* ACCENT's amount, 0..127 */
    uint8_t vol;                        /* level, 0..127 */
    uint8_t send;                       /* into part A's delay / reverb, 0..127 */
    uint8_t ch;                         /* its MIDI channel: 0 OFF (Part C off), 1 .. 16 (the app's) */
} sy_pc_par_t;
#define PC_NPAR 9

extern sy_pc_par_t sy_pc_par;           /* (.hiram; sy_pc_defaults at boot) */
typedef struct {                        /* the lean ladder: its state, this block's coefficients (synth.c sets them) */
    float z[4];
    float a0, g0;                       /* the stages' coefficient and the gain at the last block's end */
    float a1, g1, k, gin;               /* this block's: the coefficient, the gain (amp x output), feedback, input */
} sy_pc2_t;
#define PC_ACC_VEL 112                  /* a note's velocity from which it is accented */
void sy_pc_defaults(void);              /* main loop, at boot: the parameters' defaults */
void sy_pc_enable(sy_multi_t *m, int on);   /* main loop: Part C on (the clock hooked) / off (its note let go;
                                         * the clock given back by the audio interrupt once it is silent) */
void sy_pc_key(int on, int key, int vel);   /* audio interrupt: a note on (vel > 0) / off on Part C's channel; mono,
                                         * the last note; an on while a note is held glides (SLIDE), vel >= PC_ACC_VEL
                                         * accents */
void sy_pc_kill(void);                  /* audio interrupt: the gate off, no note held (PANIC, a mode's change) */
int sy_pc_held(void);                   /* the key held (0..127), -1 none */
#endif
#endif

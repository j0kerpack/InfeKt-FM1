/* SPDX-License-Identifier: GPL-3.0-only */
/* Part C's control (sy_partc.h). Included at the end of synth.c's two-part code under PARTC (it uses synth.c's own
 * helpers: osc_setup, lad_set, out_zero, sy_work). Once a block, in the flash (cold code: noinline); the per-sample
 * loop is sy_voice.c's sy_pc_run2 (in the flash too); only the clock's wrapper pc_clock is RAM code (it is called at
 * every mark of the engine's profile, also from the voices' path in RAM). */
#ifdef PARTC
#define PC_GLIDE_S 0.06f                /* SLIDE: a fixed glide, linear in semitones */
#define PC_FL __attribute__((noinline)) /* (the flash, cold: the per-block control) */
#define PC_G1 1.f                       /* the oscillator into the ladder (filter 1 mode 7 driven as at osc volume 64) */
#define PC_GO 4.f                       /* the output gain (the sizing build's test pattern near -12 dBFS rms) */
#if defined(SY_HOT_RAM) && !defined(PLAT_HOST)
#define PC_RAM __attribute__((section(".ram_text"), noinline))
#else
#define PC_RAM __attribute__((noinline))
#endif

PC_ATTR sy_pc_par_t sy_pc_par;          /* (zero at boot: sy_pc_defaults) */
static PC_ATTR float pc_bus[2 * SY_BLOCK];   /* the send bus, L then R, as the drums' (synth.h dr_b: the space's units,
                                         * at the wet); part A's space takes it through the drums' fields (pc_pre) */
static PC_ATTR float pc_w;              /* its wet (the send law's) */
static PC_ATTR uint8_t pc_snd_on;       /* the bus holds a block for the next render */
static PC_ATTR struct { const float *b; float w, wp; uint8_t on, act; } pc_sv;   /* (the drums' fields while Part C's
                                         * bus stands in for them: sy_fx.c unchanged) */
static PC_ATTR struct {
    uint32_t (*base)(void);             /* the platform's clock (sy_prof_clock without Part C) */
    sy_multi_t *m;
    uint32_t seen;                      /* part A's block count when Part C last rendered */
    volatile uint8_t en;                /* on (main loop) */
    uint16_t hold;                      /* blocks part A's space stays open for Part C's send after its last sound */
} pck;
#define PC_HOLD 2756u                   /* (8 s: a delay's / reverb's tail; after it a patch whose own send is 0 closes its
                                         * space again, as without Part C) */
static PC_ATTR struct {
    uint8_t gate, acc, snd;             /* the gate; this note's accent; sounding (the amp not yet back at 0) */
    uint8_t kp;                         /* the key held + 1, 0 none */
    float note, tgt, gps;               /* the pitch (semitones), its target and its glide (semitones a second) */
    float fe;                           /* the filter envelope, 1 .. 0 */
    float amp;                          /* the amp's gain at the end of the last block */
    uint32_t ph;                        /* the oscillator's phase */
    osc_sc_t sc;                        /* (osc_setup's cache) */
    float mv;                           /* (lad_set's E(OSC_VOL) = part A's pv + this: Part C's osc volume 64; lad_set
                                         * reads m[OSC_VOL] alone, so m is &mv - OSC_VOL: no 148-byte array) */
    sy_pc2_t v2;                        /* the ladder's state and this block's coefficients (sy_voice.c) */
} pc;

SY_COLD void sy_pc_defaults(void)
{
    static const sy_pc_par_t D = {0, 64, 40, 88, 60, 60, 90, 100, 30, 0};   /* (saw, cutoff 40, reso 88, ENV MOD 60, DECAY
                                         * 60, ACCENT 90, LEVEL 100, SEND 30: the sizing build's test sound) */
    sy_pc_par = D;
}
PC_FL void sy_pc_key(int on, int key, int vel)
{
    key &= 127;
    if (!on || !vel) {                  /* an off: the gate closes only for the key that sounds (a legato line's
                                         * earlier key let go later changes nothing) */
        if (pc.kp == (uint8_t)(key + 1)) { pc.gate = 0; pc.kp = 0; }
        return;
    }
    pc.tgt = (float)key;
    if (pc.gate) pc.gps = (pc.tgt - pc.note) * (1.f / PC_GLIDE_S);   /* SLIDE: a key held, no retrigger */
    else { pc.note = pc.tgt; pc.gps = 0.f; pc.fe = 1.f; pc.acc = (uint8_t)(vel >= PC_ACC_VEL); }
    pc.kp = (uint8_t)(key + 1);
    pc.gate = 1;
    pc.snd = 1;
}
PC_FL void sy_pc_kill(void) { pc.gate = 0; pc.kp = 0; }
int sy_pc_held(void) { return (int)pc.kp - 1; }

/* before parts A and B render: Part C's bus (and the drums', when they send this block too) on the drums' fields of
 * part A (dr_b, dr_w, dr_on); pc_post puts the drums' back. With no block of Part C's to send (its tail, PC_HOLD) only
 * the wet, so that part A's space stays open (sy_fx.c FX_SEND_ON: a patch whose own send is 0 runs its space only for
 * a send) and its echo rings out; the space rests once quiet (dr_on as the drums left it). (A SEND changed on the drum
 * kit's page during the one render in between is taken at the next change) */
PC_FL static void pc_pre(sy_synth *a)
{
    int i;
    pc_sv.b = a->dr_b; pc_sv.w = a->dr_w; pc_sv.on = a->dr_on; pc_sv.act = 1;
    pc_sv.wp = pc_w > pc_sv.w ? pc_w : pc_sv.w;
    a->dr_w = pc_sv.wp;
    if (!pc_snd_on) return;
    if (a->dr_on && a->dr_b) for (i = 0; i < 2 * SY_BLOCK; i++) pc_bus[i] += a->dr_b[i];
    a->dr_b = pc_bus;
    a->dr_on = 1;
}
PC_FL static void pc_post(sy_synth *a)
{
    pc_sv.act = 0;
    if (a->dr_b == pc_bus) a->dr_b = pc_sv.b;
    if (a->dr_w == pc_sv.wp) a->dr_w = pc_sv.w;   /* (unless the main loop set a new one meanwhile) */
    a->dr_on = pc_sv.on;
}

/* after parts A and B (the block's last mark): Part C's block added to l, r (dry) and its send kept for part A's
 * space in the next block (pc_pre). z: l, r not written (the effects at rest: zeros known, out_zero). 1: it wrote */
PC_FL static int pc_block(const sy_synth *s, float *l, float *r, int z)
{
    const sy_pc_par_t *p = &sy_pc_par;
    float fe, c1, amp, w, wet, *o = sy_work.vw[0].wrapf;   /* (the output, mono: a block buffer no voice path uses
                                         * after the voices) */
    const float *m = &pc.mv - OSC_VOL;
    int i;
    pc_snd_on = 0;
    if (pc.snd && !pc.gate && pc.amp == 0.f) pc.snd = 0;   /* (the ramp out done) */
    if (!pc.snd) return 0;              /* (silent: nothing runs) */
    /* the pitch, the envelope, the cutoff, the amp's target */
    if (pc.gps != 0.f) {
        pc.note += pc.gps * s->bdt;
        if ((pc.gps > 0.f) == (pc.note >= pc.tgt)) { pc.note = pc.tgt; pc.gps = 0.f; }
    }
    fe = pc.fe;
    pc.fe *= sy_exp2(-s->bdt / (0.03f * sy_exp2((float)p->dec * (6.f / 127.f))) * 1.44269504f);
    c1 = (float)p->cut + (float)p->env * fe * (pc.acc ? 1.f + (float)p->acc * (1.f / 127.f) : 1.f);
    amp = pc.gate ? (float)p->vol * (PC_GO / 127.f) * (pc.acc ? 1.f + 0.6f * (float)p->acc * (1.f / 127.f) : 1.f) : 0.f;
    {   /* the engine's oscillator (osc_run), then the lean ladder and amp (sy_pc_run2) */
        sy_vblk_t b;                    /* (lad_set's frame; only its ladder fields are kept) */
        sy_osc_t q;
        SY_FAR(osc_setup)(s, &q, &pc.sc, p->wave ? 127.f : 64.f, ((float)p->pw - 64.f) * 1.9f, 0, 0,
                          440.f * sy_exp2((pc.note - 69.f) * (1.f / 12.f)));
        if (!p->wave) q.c = 0.f;        /* (the saw alone: osc_run's one-saw loop) */
        b.m1 = 7; b.g2e = 0.f;
        pc.mv = 64.f - s->pv[OSC_VOL];
        SY_FAR(lad_set)(s, &b, m, SY_MAX_VOICES, c1, (float)p->reso, 0.f);
        pc.v2.a1 = b.lad_a; pc.v2.k = b.lad_k; pc.v2.gin = b.lad_gin * PC_G1;   /* (lad_c, mode 7's quench, left
                                         * out: no stage saturation to limit the loop) */
        pc.v2.g1 = amp * b.lad_gout;
        SY_FAR(sy_pc_run2)(&q, pc.ph, &pc.v2, o);
        pc.ph += q.inc * (uint32_t)SY_BLOCK;
    }
    pc.amp = amp;
    /* the dry part (full) and the send (the drums' law: sy_fx.c sends at the wet) */
    w = (float)p->send * (1.f / 127.f);
    wet = w * 0.7f;
    if (z) for (i = 0; i < SY_BLOCK; i++) l[i] = r[i] = 0.f;
    for (i = 0; i < SY_BLOCK; i++) { const float x = o[i]; l[i] += x; r[i] += x; }
    if (wet > 0.f) {
        const float k = wet * (1.f / -0.86f);   /* (the wet and 1 / the route's gain, as the drums' dr_sends) */
        for (i = 0; i < SY_BLOCK; i++) pc_bus[i] = pc_bus[SY_BLOCK + i] = o[i] * k;
        pc_w = wet;
        pc_snd_on = 1;
    }
    return 1;
}

/* the clock's wrapper, at a mark (the audio interrupt's core, or the second core's voices: those never see part A's
 * block count change or a bus not yet put on, the first core's marks come first and last in a block) */
PC_FL static void pc_tick(void)
{
    sy_synth *a = pck.m->p[0];
    if (a->block != pck.seen) {         /* (the block's last mark, PROF(6): s->block++ just before) */
        pck.seen = a->block;
        if (pc_sv.act) pc_post(a);
        if (!pck.en) pc.gate = 0, pc.kp = 0;
        if (pc_block(a, sy_work.l, sy_work.r, out_zero)) out_zero = 0;
        if (pc_snd_on) pck.hold = PC_HOLD;
        else if (pck.hold) pck.hold--;
        if (!pck.en && !pc.snd && !pck.hold) sy_prof_clock = pck.base;   /* (off, silent and its tail's time over:
                                         * the platform's clock again, the engine as without Part C) */
    } else pc_pre(a);                   /* (the next block's first mark, PROF0: the send of the last block) */
}
PC_RAM static uint32_t pc_clock(void)
{
    if (pck.m->p[0]->block != pck.seen || (pck.hold && !pc_sv.act)) SY_FAR(pc_tick)();
    return pck.base();
}
SY_COLD void sy_pc_enable(sy_multi_t *m, int on)
{
    pck.en = (uint8_t)(on != 0);
    if (!on || sy_prof_clock == pc_clock || !sy_prof_clock) return;   /* (off: pc_tick gives the clock back once
                                         * silent; no clock (a build without one): nothing) */
    pck.m = m;
    pck.base = sy_prof_clock;
    pck.seen = m->p[0]->block;
    sy_prof_clock = pc_clock;
}
#endif

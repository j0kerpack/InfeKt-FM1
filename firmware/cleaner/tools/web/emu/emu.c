/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 J0KERPACK */
/* The web emulator's glue (emulator.html, docs/web-emulator.md): the firmware's app and engine on fm1-base's host
 * platform (host/plat_host.c, compiled with PLAT_WEB: the simulated FM-1 without its script, files and console), as a
 * freestanding WebAssembly module (clang --target=wasm32, wasm-ld; no Emscripten, no imports: libc/ has the few C
 * library functions the units use). The same idea as fm1-base's web/emu/emu_web.c, with the exports the page's worklet
 * calls (emu_*). The page asks for audio; producing it advances the device's clock one millisecond at a time
 * (plat_host.c run_ms: the app's render every APP_BLOCK frames, its UI every 16 ms, as on the FM-1): the emulator's
 * clock is the rendered audio's.
 *
 * Exports (all called from the audio worklet's thread):
 *   emu_boot()                  power on (after the flash image is written: emu_store / emu_data)
 *   emu_render(n)               n frames (<= 1024) into emu_out_l() / emu_out_r() (float, -1..1, 44100 Hz)
 *   emu_run_ms(ms)              ms milliseconds without taking the audio: the frames made (and the waiting ones),
 *                               then dropped (the tests' fast forward)
 *   emu_hash(), emu_blocks(), emu_hash_reset()   the output's FNV-1a over its 24-bit words (L, R, L, R...) as the app
 *                               rendered them, and the blocks, since the reset: the host simulator's "ohreset" hash
 *   emu_buttons(mask)           the buttons held (bit B_*: plat.h)
 *   emu_key(k, vel)             key k (0 = F3 .. 26 = G5) down at velocity 1..127, or up (0): the readings the key's
 *                               sensing would give (lib/touch.c app_host_key, APP_KEY_SENSE)
 *   emu_enc(role, n)            n detents on encoder EN_* (+ clockwise)
 *   emu_master(v)               MASTER 0..4096
 *   emu_midi(pkt)               a USB-MIDI packet in on the USB port (cable/CIN, status, data 1, data 2: bytes 0..3)
 *   emu_sx_buf(), emu_sysex(n)  a SysEx frame (the n bytes between F0 and F7) written to emu_sx_buf() handed to the
 *                               app as from USB (app_sysex: 1 = taken); what it answers is not kept
 *   emu_fb(), emu_blits()       the screen (240 x 240 RGB565, bytes swapped as the panel takes them), blits so far
 *   emu_lights()                six words: lit buttons, glowing buttons, lit keys, glowing keys, keys at the middle
 *                               level, keys fading (plat_lights, plat_lights_mid, plat_lights_fade)
 *   emu_now()                   the device's milliseconds
 *   emu_data(), emu_data_len()  the simulated flash's data area (0x93000 .. 0xFBFFF: plat.h's windows) to write the
 *                               baked sectors into before boot (sector k at emu_data() + k * 4096 = 0x93000 + k * 4096)
 *   emu_store(o), emu_store_len(o), emu_store_set_len(o, n), emu_nobj(), emu_store_max(), emu_store_writes()
 *                               the store's objects as plat_host.c keeps them (-1: none saved)
 */
#include <stdint.h>

#define PLAT_WEB 1                       /* (plat_host.c: no script, no files; each block to web_audio) */
static void web_audio(const int32_t *blk, uint32_t n);
#include "plat_host.c"

#undef __attribute__
#define EMU_EXPORT __attribute__((used, visibility("default")))

/* the screen reader's frames (plat_host.c ann_wire_send under PLAT_WEB): no reader on this page */
static void web_said(const uint8_t *p, uint32_t n) { (void)p, (void)n; }

/* the output: a ring filled by run_ms (stereo float), drained by emu_render; the hash over the app's own words */
#define RING 4096u
static float ring[RING * 2];
static uint32_t ring_w, ring_r, emu_oh = 2166136261u, emu_on;
static void web_audio(const int32_t *blk, uint32_t n)
{
    uint32_t k;
    for (k = 0; k < 2u * n; k++)
        emu_oh = (emu_oh ^ (uint32_t)blk[k]) * 16777619u;
    emu_on++;
    for (k = 0; k < n; k++) {
        uint32_t i = (ring_w++ % RING) * 2u;
        ring[i] = (float)blk[2 * k] / 8388608.0f;
        ring[i + 1] = (float)blk[2 * k + 1] / 8388608.0f;
    }
    if (ring_w - ring_r > RING)             /* (never with emu_render; emu_run_ms over 92 ms: the oldest dropped) */
        ring_r = ring_w - RING;
}

static float out_l[1024], out_r[1024];
EMU_EXPORT float *emu_out_l(void) { return out_l; }
EMU_EXPORT float *emu_out_r(void) { return out_r; }
EMU_EXPORT void emu_render(uint32_t n)
{
    uint32_t k;
    if (n > 1024u)
        n = 1024u;
    while (ring_w - ring_r < n)
        run_ms(1);
    for (k = 0; k < n; k++) {
        uint32_t i = (ring_r++ % RING) * 2u;
        out_l[k] = ring[i];
        out_r[k] = ring[i + 1];
    }
}
EMU_EXPORT uint32_t emu_run_ms(uint32_t ms)
{
    uint32_t n;
    run_ms(ms);
    n = ring_w - ring_r;
    ring_r = ring_w;
    return n;
}
EMU_EXPORT uint32_t emu_hash(void) { return emu_oh; }
EMU_EXPORT uint32_t emu_blocks(void) { return emu_on; }
EMU_EXPORT void emu_hash_reset(void) { emu_oh = 2166136261u; emu_on = 0; }

EMU_EXPORT void emu_boot(void) { boot(); }
EMU_EXPORT void emu_buttons(uint32_t m) { held_btn = m; }
EMU_EXPORT void emu_key(uint32_t k, uint32_t vel)
{
    if (k >= NKEYS)
        return;
#ifdef APP_KEY_SENSE
    app_host_key(k, vel > 127u ? 127u : vel, 0);
#endif
    if (vel)
        held_keys |= 1u << k;
    else
        held_keys &= ~(1u << k);
}
EMU_EXPORT void emu_enc(int role, int32_t n)
{
    if (role >= 0 && role < NE)
        enc_acc[role] += n;
}
EMU_EXPORT void emu_master(uint32_t v) { master = v > 4096u ? 4096u : v; }
EMU_EXPORT void emu_midi(uint32_t pkt)
{
    if (mi_w - mi_r < MQ) {
        min_q[mi_w % MQ] = pkt;
        min_port[mi_w++ % MQ] = PORT_USB;
    }
}
static uint8_t sx_in[4096];
EMU_EXPORT uint8_t *emu_sx_buf(void) { return sx_in; }
EMU_EXPORT int emu_sysex(uint32_t n)
{
#ifdef APP_SYSEX
    return app_sysex(sx_in, n > sizeof sx_in ? (uint32_t)sizeof sx_in : n);
#else
    (void)n;
    return 0;
#endif
}
EMU_EXPORT uint16_t *emu_fb(void) { return fb; }
EMU_EXPORT uint32_t emu_blits(void) { return blits; }
static uint32_t lights[6];
EMU_EXPORT uint32_t *emu_lights(void)
{
    lights[0] = lit_btn;
    lights[1] = dim_btn;
    lights[2] = lit_keys;
    lights[3] = dim_keys;
    lights[4] = mid_keys;
    lights[5] = fade_keys;
    return lights;
}
EMU_EXPORT uint32_t emu_now(void) { return now_ms; }
EMU_EXPORT uint8_t *emu_data(void) { data_init(); return data_area; }
EMU_EXPORT uint32_t emu_data_len(void) { return (uint32_t)sizeof data_area; }

/* the store's objects: the page writes the baked ones before boot */
EMU_EXPORT uint8_t *emu_store(uint32_t obj) { store_ready(); return obj < OBJ_NOBJ ? store[obj] : 0; }
EMU_EXPORT int emu_store_len(uint32_t obj) { store_ready(); return obj < OBJ_NOBJ ? store_len[obj] : -1; }
EMU_EXPORT void emu_store_set_len(uint32_t obj, int n)
{
    store_ready();
    if (obj < OBJ_NOBJ)
        store_len[obj] = n < 0 ? -1 : n > (int)PLAT_STORE_MAX ? (int)PLAT_STORE_MAX : n;
}
EMU_EXPORT uint32_t emu_nobj(void) { return OBJ_NOBJ; }
EMU_EXPORT uint32_t emu_store_max(void) { return PLAT_STORE_MAX; }
EMU_EXPORT uint32_t emu_store_writes(void) { return store_writes; }

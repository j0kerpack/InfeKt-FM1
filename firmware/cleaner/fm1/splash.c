/* SPDX-License-Identifier: GPL-3.0-only */
/* Copyright (C) 2026 J0KERPACK */
/* splash.c (included by app.c after waves.c): the boot image, 0.99; since 1.19.63 the built-in logo only.
 *
 * At power-on fm1-base calls app_splash (APP_SPLASH) before app_init: the built-in logo (BI_LOGO, splash_logo.h: the
 * project's logo as the web page carries it, made by cleaner/tools/splash/mk_splash.py, const in the flash) with the
 * version under it. Until 1.19.62 an image uploaded over SysEx (commands 20-22) and stored at 0xF7000..0xFBFFF
 * (PLAT_XDATA1's last five sectors) won over the logo; 1.19.63 (the owner's decision) took the upload out: the
 * commands 20-22 are unknown commands now (waves.c answers them as any other: UWS_CMD), nothing reads the area, and
 * the boot never erases or writes it (a unit that still holds an old image shows the logo; the sectors stay unused).
 * GLO > ABOUT's "SPLASH OK / NONE / BAD" went with it.
 *
 * The stream (mk_splash.py): "IKSP", version 1, k (the bits of a colour's index), ncol, 0, w and h (240, 240: u16),
 * len (u32: the runs' bytes), the palette (ncol RGB565 values, high byte first: the panel's order, as the canvas holds
 * them), the runs in raster order (a byte r << k | index; r = rmax = 255 >> k: the run rmax + 1 + the next byte, else
 * r + 1), then the CRC-32 (zlib) of all before it (checked by mk_splash.py when it makes the header; the firmware
 * draws its own const copy unchecked). Decoded a band of BI_ROWS rows at a time into the canvas (no RAM of its own).
 *
 * (1.19.63, the owner's decision) The hold: the logo stays at least BI_HOLD_MS after it is up. app_splash notes the
 * time (bi_t0); the rest of the boot runs (the inputs, the second core, app_init, the audio, USB, Bluetooth's start);
 * app_ui_init, before it draws the first screen at power-on, waits only for what is left of BI_HOLD_MS (bi_hold). A
 * button pressed during that wait ends it at once (one held since before the wait does not: REC, OCT- + OCT+ at
 * power-on are the platform's, taken before app_ui_init as before). Safe mode and the update mode (REC held, USB)
 * never reach app_ui_init's wait; the crash notice has passed BI_HOLD_MS by then (the notice alone is 2.5 s).
 * (1.27.23) A key or an encoder ends it too, and the press is no action: the wait goes on until everything is let go
 * (bi_wait). Then the boot animation (bi_anim, GLO > BOOT ANIM), at power-on alone: app_ui_init's later calls (an
 * update that did not take, a restore) and the host (no logo: bi_t0 ~0) never play it; every chip reset (a crash
 * included) draws the logo, so it plays after each, the platform does not tell the app why it started */
#define BI_ROWS 15u                       /* rows a band (the canvas holds 15 rows of 240) */
#define BI_PX (240u * BI_ROWS)
_Static_assert(CV_MAX >= BI_PX && 240u % BI_ROWS == 0u, "the canvas holds a band");
#ifndef BI_HOLD_MS
#define BI_HOLD_MS 1500u                  /* (1.19.63, the owner's decision) the logo's least time on the screen */
#endif
#ifndef BI_FEED
#ifdef PLAT_HOST
#define BI_FEED() ((void)0)
#else
#define BI_FEED() fm1_wdt_feed()          /* (the watchdog, armed at 8 s by fm1_cstart; fm1-base's, the unity's) */
#endif
#endif
static uint32_t bi_t0 = ~0u;              /* (1.19.63) when the logo was up (plat_ticks24); ~0: not drawn, no hold owed.
                                           * The 4 bytes of 1.19.62's bi_st (the stored image's check), in .data */

/* (1.19.62) the built-in logo: the IKSP stream compiled in (splash_logo.h, BI_LOGO; mk_splash.py --page
 * cleaner/tools/web/infekt-fm1.html; 1.19.70, the owner's artwork with "j0kerpack's" above the left word: mk_splash.py
 * cleaner/tools/splash/boot_logo.png, the command in splash_logo.h); the version under it (BI_VER_Y, FONT_B) */
#include "splash_logo.h"
_Static_assert(sizeof BI_LOGO > 20u + 2u * BI_LOGO_NCOL && BI_LOGO_K <= 6u && BI_LOGO_NCOL <= 64u, "BI_LOGO: an IKSP stream");
#define BI_VER_Y 178                      /* the version's top row (the logo: rows 56 .. 154) */
#define BI_VER_RGB RGB(150, 150, 156)     /* (the logo's chrome, darker) */

#ifdef HYB_BOOTANIM
/* (1.27.24) the logo and the version in the bands m (bit y / BI_ROWS): all of them at power-on (app_splash), the
 * bands the boot animation's noise covered last frame (bi_under). The whole stream is decoded each time (the runs are
 * read in order), only m's bands are sent */
static UI_LATE void bi_logo(uint32_t m)
#else
UI_LATE int app_splash(void)              /* fm1-base at power-on: the built-in logo and the version (1: drawn) */
#endif
{
    uint32_t h[4 + BI_LOGO_NCOL / 2u + 1u];   /* (the header and the palette, word-aligned: the palette as u16) */
    const uint16_t *pal = (const uint16_t *)(const void *)(h + 4);
    const uint8_t *r = BI_LOGO + 16u + 2u * BI_LOGO_NCOL;   /* (the runs) */
    const uint32_t k = BI_LOGO_K;
    uint32_t i, y, run = 0, col = 0;
    for (i = 0; i < 16u + 2u * BI_LOGO_NCOL; i++) ((uint8_t *)h)[i] = BI_LOGO[i];
    for (y = 0; y < 240u; y += BI_ROWS) {
        cv_begin(240, BI_ROWS, 0);        /* (its last band out first) */
        for (i = 0; i < BI_PX; i++) {
            if (!run) {
                const uint32_t v = *r++;
                run = (v >> k) + 1u;
                if (run == (255u >> k) + 1u) run += *r++;
                col = pal[v & ((1u << k) - 1u)];
            }
            run--;
            cv_px[i] = (uint16_t)col;
        }
        if (y + BI_ROWS > (uint32_t)BI_VER_Y && y < (uint32_t)BI_VER_Y + FONT_B.h) {
            cv_text((240 - text_w(&FONT_B, HYB_VERSION)) / 2, BI_VER_Y - (int32_t)y, &FONT_B, HYB_VERSION,
                    BI_VER_RGB);                 /* (the version, in the bands it crosses: the band's rows clip it) */
        }
#ifdef HYB_BOOTANIM
        if (m >> (y / BI_ROWS) & 1u)
#endif
        cv_blit(0, y);
    }
#ifdef HYB_BOOTANIM
}
UI_LATE int app_splash(void)              /* fm1-base at power-on: the built-in logo and the version (1: drawn) */
{
    bi_logo(~0u);
#endif
    bi_t0 = plat_ticks24();               /* (1.19.63) the logo is up: the hold counts from here (bi_hold) */
    return *(volatile const uint8_t *)&BI_LOGO[0] != 0u;   /* 1 (the stream's first byte, 'I'). Read so that the compiler
                                          * cannot know the answer: a constant 1 let it drop the platform's name
                                          * fallback and then fold fm1_main into fm1_cstart, ahead of the boot's own
                                          * clearing of .bss and .hiram (1.19.62); kept out, the start and the main loop
                                          * stay separate as in 1.19.61 */
}

#ifdef HYB_BOOTANIM
/* (1.19.63; 1.27.23 with the keys and the encoders) the inputs while the boot logo and its animation wait: h holds
 * the buttons and keys down when the wait began (b, k), less each one let go since */
typedef struct { uint32_t b, k; } bi_in_t;
#define BI_TK(ms) ((ms) * 1000u * PLAT_TICKS_PER_US)   /* (plat_ticks24's count of ms) */
#ifndef BI_GO_MS
#define BI_GO_MS 2000u                    /* (1.27.23) after a cut: the keys let go waited for at most this long */
#endif
#define BI_QUIET_MS 200u                  /* (1.27.23) after a cut by a turn: its further detents taken this long */
/* (1.27.23) wait ms from t0 (plat_ticks24), the watchdog fed: 1 a button or a key pressed or an encoder turned (one
 * held since before does not cut it; pressed again, it does). The turn's detents are taken here (plat_enc, until
 * BI_QUIET_MS pass without one) and the press waits until every button and key is let go (BI_GO_MS at most for
 * both): neither acts on the page that follows */
static UI_LATE int bi_wait(bi_in_t *h, uint32_t t0, uint32_t ms)
{
    uint32_t b, k, r;
    do {
        b = plat_buttons();
        k = plat_keys();
        for (r = 0; r < (uint32_t)NE; r++) b |= plat_enc((int)r) ? 1u << 31 : 0u;   /* (no button on bit 31) */
        if ((b & ~h->b) | (k & ~h->k)) {  /* (cut: until let go and, after a turn, BI_QUIET_MS without a detent) */
            const uint32_t c0 = plat_ticks24();
            t0 = b >> 31 ? c0 : c0 - BI_TK(BI_QUIET_MS);
            while (plat_ticks24() - c0 < BI_TK(BI_GO_MS)) {
                BI_FEED();
                for (r = 0; r < (uint32_t)NE; r++)
                    if (plat_enc((int)r)) t0 = plat_ticks24();
                if (!(plat_buttons() | plat_keys()) && plat_ticks24() - t0 >= BI_TK(BI_QUIET_MS)) break;
            }
            return 1;
        }
        h->b &= b;
        h->k &= k;
        BI_FEED();
    } while (plat_ticks24() - t0 < BI_TK(ms));
    return 0;
}

/* (1.19.63) app_ui_init at power-on, before the first screen: what is left of BI_HOLD_MS since the logo went up, the
 * watchdog fed (1: cut by an input, bi_wait). None if the logo was not drawn (bi_t0 ~0), or the platform's clock
 * (plat_ms: from the key scan's start, after the logo) already passed BI_HOLD_MS: a long way here (the panel's setup,
 * user-paced) has held it long enough, and the 24 MHz count's difference stays trusted (it wraps at 179 s). The crash
 * notice (2.5 s, before the key scan starts) passes BI_HOLD_MS on the count itself: the first look ends the wait */
static UI_LATE int bi_hold(bi_in_t *h)
{
    h->b = plat_buttons();
    h->k = plat_keys();
    if (bi_t0 == ~0u || plat_ms() >= BI_HOLD_MS) return 0;
    return bi_wait(h, bi_t0, BI_HOLD_MS);
}

/* (1.27.23, the owner's script) the boot animation after the logo (GLO > BOOT ANIM, ON as shipped; power-on only: a
 * logo drawn, bi_t0; 1.27.24, the owner's change: the noise over the logo after its hold, 0.5 s, and over black,
 * 1.0 s, the step that was plain black; a few short lines of noise on the blue screen): a blue crash screen, "** HARD BRICKED **" and an error code on a grey bar the screen
 * wide, two rows (its hex red), 2.5 s; a green terminal, its cursor blinking twice, 0.6 s; "INFEKT <version>" and a
 * loading bar of 10 blocks with its percentage, 1.1 s, held at 100 % 0.2 s; "SYSTEM" / "COMPROMISED" and the cursor
 * blinking, 0.8 s; picture noise over the terminal, 0.4 s. Then app_ui_init flashes HOME up, 0.1 s, black with the
 * noise, 0.2 s, HOME again, 0.1 s, and the noise over it, 0.3 s. Drawn with fills and the fonts alone (the canvas a
 * band at a time; nothing stored, no flash written); the audio runs on. Any button, key or encoder cuts it (bi_wait):
 * HOME at once. 1: cut */
#define BA_BLUE RGB(0, 0, 170)
#define BA_GREY RGB(184, 184, 192)
#define BA_RED RGB(208, 16, 16)                   /* (the error code's hex) */
#define BA_GREEN RGB(64, 255, 64)
#define BA_TX 12                          /* (the terminal's left edge and first line) */
#define BA_TY 16
#define BA_LH 30                          /* (its lines, FONT_M) */
#define BA_CX (BA_TX + 17)                /* (the cursor's left edge: after "> ") */
/* s in colour c, then s2 in c2, centred in a box w x h of bg at x, y (w 0: the text's own width); in bands of
 * BI_ROWS rows (the canvas may hold no more of 240) */
static UI_LATE void ba_txt(int32_t x, int32_t y, int32_t w, int32_t h, uint16_t bg, const felucca_font_t *f,
                           const char *s, uint16_t c, const char *s2, uint16_t c2)
{
    const int32_t tw = text_w(f, s) + text_w(f, s2);
    int32_t r;
    if (!w) w = tw;
    for (r = 0; r < h; r += (int32_t)BI_ROWS) {
        cv_begin((uint32_t)w, (uint32_t)(h - r < (int32_t)BI_ROWS ? h - r : (int32_t)BI_ROWS), bg);
        cv_text(cv_text((w - tw) / 2, (h - (int32_t)f->h) / 2 - r, f, s, c), (h - (int32_t)f->h) / 2 - r, f, s2, c2);
        cv_blit((uint32_t)x, (uint32_t)(y + r));
    }
}
/* (1.27.23; 1.27.24 thinner, the picture under it restored) picture noise over what is on the screen: n frames, each
 * BA_NOISE_MS, of bands (BI_ROWS rows) of grey grain with coloured streaks (a row in eight); a band in four is noise
 * in a frame (1.27.23: three in four, and nothing restored: the screen was all noise after a few frames), the others
 * show the picture (u: BN_*), drawn again where the frame before had noise (bi_under). A small PRNG (xorshift) on the
 * stack. 1: cut (bi_wait) */
#define BA_NOISE0 10u                     /* (1.27.24: over the logo, after its hold: 0.5 s) */
#define BA_NOISE4 20u                     /* (1.27.24: over black, the step that was plain black: 1.0 s) */
#define BA_NOISE1 8u                      /* (over the terminal: 0.4 s) */
#define BA_FLASH_MS 100u                  /* (then HOME up this long, app_ui_init) */
#define BA_NOISE3 4u                      /* (then black with the noise: 0.2 s; HOME again, BA_FLASH_MS) */
#define BA_NOISE2 6u                      /* (and the noise over HOME: 0.3 s) */
#define BA_NOISE_MS 50u
#define BN_BLACK 0u                       /* (1.27.24) the picture under the noise: black, */
#define BN_LOGO 1u                        /* the logo (bi_logo), */
#define BN_TERM 2u                        /* the terminal's last state (ba_term), */
#define BN_HOME 3u                        /* HOME (all of it: home_all, draw), */
#define BN_BRICK 4u                       /* the blue crash screen (ba_brick); sparse: in a band of noise a short line
                                          * alone (2 rows, 48-111 px wide), a few a frame */
#define BA_NOISE5 50u                     /* (1.27.24: over the blue screen, sparse: its 2.5 s) */
static UI_LATE void home_all(void);
static UI_LATE void ba_term(void);
static UI_LATE void ba_brick(void);
static UI_LATE void bi_under(uint32_t u, uint32_t m)   /* (1.27.24) the picture u again in the bands m */
{
    uint32_t y;
    if (!m) return;
    if (u == BN_LOGO) { bi_logo(m); return; }
    if (u == BN_HOME) { home_all(); draw(); return; }
    for (y = 0; y < 240u / BI_ROWS; y++)
        if (m >> y & 1u) lcd_fill(0, y * BI_ROWS, 240, BI_ROWS, u == BN_BRICK ? BA_BLUE : 0u);
    if (u == BN_TERM) ba_term();
    if (u == BN_BRICK) ba_brick();
}
static UI_LATE int bi_noise(bi_in_t *h, uint32_t n, uint32_t u)
{
    uint32_t f, y, i, x = plat_ticks24() | 1u, c = 0, m = 0;
    for (f = 0; f < n; f++) {
        const uint32_t t0 = plat_ticks24();
        bi_under(u, m);                   /* (last frame's noise away) */
        m = 0;
        for (y = 0; y < 240u; y += BI_ROWS) {
            x ^= x << 13; x ^= x >> 17; x ^= x << 5;
            if (x & 3u) continue;         /* (this band: the picture) */
            uint32_t w = 240u, r = BI_ROWS, x0 = 0, y0 = y;
            m |= 1u << (y / BI_ROWS);
            if (u == BN_BRICK) {          /* (sparse: a short line, 2 rows, somewhere in the band) */
                w = 48u + (x >> 26);
                x0 = (x >> 8) % (241u - w);
                y0 += (x >> 4) % (BI_ROWS - 1u);
                r = 2u;
            }
            cv_begin(w, r, 0);
            for (i = 0; i < w * r; i++) {
                x ^= x << 13; x ^= x >> 17; x ^= x << 5;
                if (!(c & 0xFFFFu)) c = w | ((x & 7u) ? 0u : x & 0xFFFF0000u);   /* (a row: grain, or a streak
                                          * in the high half's colour; the low half counts the row's pixels left) */
                c--;
                cv_px[i] = swap16(c >> 16 ? c >> 16 : (x >> 27) * 0x0841u);   /* (grain: a grey of 32) */
            }
            cv_blit(x0, y0);
        }
        if (bi_wait(h, t0, BA_NOISE_MS)) return 1;
    }
    return 0;
}
static UI_LATE int ba_blink(bi_in_t *h, int32_t y, uint32_t n, uint32_t ms)   /* the cursor on the terminal's
                                          * line at y: n halves of ms, lit first (n even: dark at the end); 1: cut */
{
    uint32_t i;
    for (i = 0; i < n; i++) {
        lcd_fill(BA_CX, (uint32_t)y + 4u, 13, 22, i & 1u ? 0 : BA_GREEN);
        if (bi_wait(h, plat_ticks24(), ms)) return 1;
    }
    return 0;
}
static UI_LATE int bi_anim(bi_in_t *h)
{
    uint32_t i;
    char pc[6];
    if (bi_noise(h, BA_NOISE0, BN_LOGO)) return 1;   /* (1.27.24: the noise over the logo, 0.5 s, then over black,
                                          * 1.0 s: the step that was plain black) */
    lcd_fill(0, 0, 240, 240, 0);
    if (bi_noise(h, BA_NOISE4, BN_BLACK)) return 1;
    lcd_fill(0, 0, 240, 240, BA_BLUE);
    ba_brick();
    if (bi_noise(h, BA_NOISE5, BN_BRICK)) return 1;   /* (1.27.24: a few short lines of noise, 2.5 s) */
    lcd_fill(0, 0, 240, 240, 0);
    ba_txt(BA_TX, BA_TY, 0, BA_LH, 0, &FONT_M, ">", BA_GREEN, "", 0);
    if (ba_blink(h, BA_TY, 4u, 150u)) return 1;   /* (two blinks, 0.6 s) */
    ba_txt(BA_TX, BA_TY, 0, BA_LH, 0, &FONT_M, "> INFEKT " HYB_VERSION, BA_GREEN, "", 0);
    for (i = 0; i <= 10u; i++) {          /* (the loading bar: 10 blocks, an empty one a thin line; the percentage) */
        uint32_t k;
        for (k = i ? i - 1u : 0u; k < (i ? i : 10u); k++)   /* (0: the empty bar; then block i) */
            lcd_fill(BA_TX + 15u * k, BA_TY + BA_LH + (i ? 4u : 22u), 12, i ? 20u : 2u, BA_GREEN);
        pc[0] = i == 10u ? '1' : (char)('0' + i);
        pc[1] = pc[2] = '0';
        pc[i == 10u ? 3 : i ? 2 : 1] = '%';
        pc[i == 10u ? 4 : i ? 3 : 2] = 0;
        ba_txt(BA_TX + 156, BA_TY + BA_LH, 0, BA_LH, 0, &FONT_M, pc, BA_GREEN, "", 0);
        if (bi_wait(h, plat_ticks24(), i == 10u ? 200u : 110u)) return 1;
    }
    ba_term();
    return ba_blink(h, BA_TY + 4 * BA_LH, 4u, 200u) || bi_noise(h, BA_NOISE1, BN_TERM);
}
static UI_LATE void ba_brick(void)       /* (1.27.24) the blue screen's texts (over the blue) */
{
    ba_txt(0, 76, 240, 28, BA_BLUE, &FONT_M, "** HARD BRICKED **", 0xFFFFu, "", 0);
    ba_txt(0, 120, 240, 28, BA_GREY, &FONT_M, "ERR INFEKT", BA_BLUE, "", 0);   /* (the bar: two rows) */
    ba_txt(0, 148, 240, 28, BA_GREY, &FONT_M, "ADR: ", BA_BLUE, "0x1AFEC7ED", BA_RED);
}
static UI_LATE void ba_term(void)        /* (1.27.24) the terminal's last state, all its lines (over what is there:
                                          * the same picture; bi_under draws it again under the noise) */
{
    uint32_t k;
    ba_txt(BA_TX, BA_TY, 0, BA_LH, 0, &FONT_M, "> INFEKT " HYB_VERSION, BA_GREEN, "", 0);
    for (k = 0; k < 10u; k++) lcd_fill(BA_TX + 15u * k, BA_TY + BA_LH + 4u, 12, 20, BA_GREEN);
    ba_txt(BA_TX + 156, BA_TY + BA_LH, 0, BA_LH, 0, &FONT_M, "100%", BA_GREEN, "", 0);
    ba_txt(BA_TX, BA_TY + 2 * BA_LH, 0, BA_LH, 0, &FONT_M, "SYSTEM", BA_GREEN, "", 0);
    ba_txt(BA_TX, BA_TY + 3 * BA_LH, 0, BA_LH, 0, &FONT_M, "COMPROMISED", BA_GREEN, "", 0);
    ba_txt(BA_TX, BA_TY + 4 * BA_LH, 0, BA_LH, 0, &FONT_M, ">", BA_GREEN, "", 0);
}
#else
/* (1.19.63) the hold's question, once a pass: wait on? now: plat_ticks24(); b: the buttons down (plat_buttons); held:
 * those down when the wait began, less each one let go since (pressed again, it ends the wait) */
static UI_LATE int bi_hold_on(uint32_t now, uint32_t b, uint32_t *held)
{
    if (b & ~*held) return 0;             /* a button pressed: at once */
    *held &= b;
    return now - bi_t0 < BI_HOLD_MS * 1000u * PLAT_TICKS_PER_US;
}

/* (1.19.63) app_ui_init at power-on, before the first screen: what is left of BI_HOLD_MS since the logo went up, the
 * watchdog fed. None if the logo was not drawn (bi_t0 ~0), or the platform's clock (plat_ms: from the key scan's
 * start, after the logo) already passed BI_HOLD_MS: a long way here (the panel's setup, user-paced) has held it long
 * enough, and the 24 MHz count's difference stays trusted (it wraps at 179 s). The crash notice (2.5 s, before the key
 * scan starts) passes BI_HOLD_MS on the count itself: the first look ends the wait */
static UI_LATE void bi_hold(void)
{
    uint32_t held;
    if (bi_t0 == ~0u || plat_ms() >= BI_HOLD_MS) return;
    held = plat_buttons();
    while (bi_hold_on(plat_ticks24(), plat_buttons(), &held))
        BI_FEED();
}
#endif

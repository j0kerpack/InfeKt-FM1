/* SPDX-License-Identifier: GPL-3.0-only */
/* the emulator's C library: no clock (the emulator's time is the audio's: plat_ms) */
#pragma once
#include <stddef.h>
typedef long long time_t;
typedef int clockid_t;
struct timespec { time_t tv_sec; long tv_nsec; };
#define CLOCK_REALTIME 0
#define CLOCK_MONOTONIC 1
int clock_gettime(clockid_t id, struct timespec *t);   /* (always 0 s: the host's render timing reads no load) */
time_t time(time_t *t);

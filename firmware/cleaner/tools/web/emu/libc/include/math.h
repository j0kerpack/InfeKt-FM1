/* SPDX-License-Identifier: GPL-3.0-only */
/* the emulator's C library: the functions WebAssembly has as instructions (exact, as the host's), the others in
 * libc.c (correctly rounded where the host's are: see there) */
#pragma once
#define HUGE_VALF __builtin_huge_valf()
#define HUGE_VAL __builtin_huge_val()
#define INFINITY __builtin_inff()
#define NAN __builtin_nanf("")
#define M_PI 3.14159265358979323846
#define M_SQRT2 1.41421356237309504880
#define M_LN2 0.69314718055994530942
#define isnan(x) __builtin_isnan(x)
#define isinf(x) __builtin_isinf(x)
#define isfinite(x) __builtin_isfinite(x)
#define signbit(x) __builtin_signbit(x)
#define fabsf(x) __builtin_fabsf(x)
#define fabs(x) __builtin_fabs(x)
#define sqrtf(x) __builtin_sqrtf(x)
#define sqrt(x) __builtin_sqrt(x)
#define floorf(x) __builtin_floorf(x)
#define floor(x) __builtin_floor(x)
#define ceilf(x) __builtin_ceilf(x)
#define ceil(x) __builtin_ceil(x)
#define truncf(x) __builtin_truncf(x)
#define trunc(x) __builtin_trunc(x)
#define rintf(x) __builtin_rintf(x)
#define rint(x) __builtin_rint(x)
#define nearbyintf(x) __builtin_nearbyintf(x)
#define copysignf(x, y) __builtin_copysignf(x, y)
#define copysign(x, y) __builtin_copysign(x, y)
#define fminf(x, y) __builtin_fminf(x, y)
#define fmaxf(x, y) __builtin_fmaxf(x, y)
#define fmin(x, y) __builtin_fmin(x, y)
#define fmax(x, y) __builtin_fmax(x, y)
float roundf(float x);
double round(double x);
long lrintf(float x);
long lroundf(float x);
float fmodf(float x, float y);
double fmod(double x, double y);
float expf(float x);
double exp(double x);
float exp2f(float x);
double exp2(double x);
float logf(float x);
double log(double x);
float log2f(float x);
double log2(double x);
float log10f(float x);
double log10(double x);
float powf(float x, float y);
double pow(double x, double y);
float sinf(float x);
double sin(double x);
float cosf(float x);
double cos(double x);
float tanf(float x);
double tan(double x);
float tanhf(float x);
double tanh(double x);
float atanf(float x);
double atan(double x);
float atan2f(float y, float x);
double atan2(double y, double x);
float ldexpf(float x, int e);
double ldexp(double x, int e);
float frexpf(float x, int *e);
double frexp(double x, int *e);

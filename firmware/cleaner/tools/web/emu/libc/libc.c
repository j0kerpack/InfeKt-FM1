/* SPDX-License-Identifier: GPL-3.0-only
 * Copyright (C) 2026 J0KERPACK */
/* The web emulator's C library (emu.c, build.sh): freestanding WebAssembly, no imports. Only what the app, the engine
 * and fm1-base's host platform reference under PLAT_WEB: memory and strings, number parsing, the printf family into
 * a buffer (the console and files are nowhere: fopen gives 0, printf writes nothing), a clock that stands still, and
 * the few libm functions referenced (see the end: none of them is on the audio path, build.sh lists the module's
 * libm references). memcpy / memset: the bulk-memory instructions (-mbulk-memory) where the compiler emits them. */
#include <stddef.h>
#include <stdint.h>
#include <stdarg.h>
#include "string.h"
#include "stdlib.h"
#include "stdio.h"
#include "time.h"
#include "math.h"

/* ---- memory and strings */
void *memcpy(void *d, const void *s, size_t n) { __builtin_memcpy(d, s, n); return d; }
void *memmove(void *d, const void *s, size_t n) { __builtin_memmove(d, s, n); return d; }
void *memset(void *d, int c, size_t n) { __builtin_memset(d, c, n); return d; }
int memcmp(const void *a, const void *b, size_t n)
{
    const unsigned char *p = a, *q = b;
    for (; n; n--, p++, q++)
        if (*p != *q)
            return *p - *q;
    return 0;
}
void *memchr(const void *s, int c, size_t n)
{
    const unsigned char *p = s;
    for (; n; n--, p++)
        if (*p == (unsigned char)c)
            return (void *)p;
    return 0;
}
size_t strlen(const char *s) { const char *p = s; while (*p) p++; return (size_t)(p - s); }
size_t strnlen(const char *s, size_t n) { size_t k = 0; while (k < n && s[k]) k++; return k; }
int strcmp(const char *a, const char *b)
{
    while (*a && *a == *b) a++, b++;
    return (unsigned char)*a - (unsigned char)*b;
}
int strncmp(const char *a, const char *b, size_t n)
{
    for (; n; n--, a++, b++) {
        if (*a != *b) return (unsigned char)*a - (unsigned char)*b;
        if (!*a) return 0;
    }
    return 0;
}
char *strcpy(char *d, const char *s) { char *r = d; while ((*d++ = *s++)) ; return r; }
char *strncpy(char *d, const char *s, size_t n)
{
    size_t k = 0;
    for (; k < n && s[k]; k++) d[k] = s[k];
    for (; k < n; k++) d[k] = 0;
    return d;
}
char *strcat(char *d, const char *s) { strcpy(d + strlen(d), s); return d; }
char *strncat(char *d, const char *s, size_t n)
{
    char *e = d + strlen(d);
    while (n-- && *s) *e++ = *s++;
    *e = 0;
    return d;
}
char *strchr(const char *s, int c)
{
    for (;; s++) {
        if (*s == (char)c) return (char *)s;
        if (!*s) return 0;
    }
}
char *strrchr(const char *s, int c)
{
    const char *r = 0;
    for (;; s++) {
        if (*s == (char)c) r = s;
        if (!*s) return (char *)r;
    }
}
char *strstr(const char *h, const char *n)
{
    size_t k = strlen(n);
    for (; *h; h++)
        if (!strncmp(h, n, k)) return (char *)h;
    return k ? 0 : (char *)h;
}

/* ---- numbers */
int abs(int x) { return x < 0 ? -x : x; }
long labs(long x) { return x < 0 ? -x : x; }
static int digit(int c, int base)
{
    int v = c >= '0' && c <= '9' ? c - '0' : c >= 'a' && c <= 'z' ? c - 'a' + 10 : c >= 'A' && c <= 'Z' ? c - 'A' + 10 : 99;
    return v < base ? v : -1;
}
unsigned long strtoul(const char *s, char **end, int base)
{
    const char *p = s;
    unsigned long v = 0;
    int neg = 0, any = 0, d;
    while (*p == ' ' || (*p >= '\t' && *p <= '\r')) p++;
    if (*p == '+' || *p == '-') neg = *p++ == '-';
    if ((base == 0 || base == 16) && p[0] == '0' && (p[1] == 'x' || p[1] == 'X') && digit(p[2], 16) >= 0) p += 2, base = 16;
    else if (base == 0) base = *p == '0' ? 8 : 10;
    for (; (d = digit(*p, base)) >= 0; p++, any = 1) v = v * (unsigned long)base + (unsigned long)d;
    if (end) *end = (char *)(any ? p : s);
    return neg ? -v : v;
}
long strtol(const char *s, char **end, int base) { return (long)strtoul(s, end, base); }
int atoi(const char *s) { return (int)strtol(s, 0, 10); }
long atol(const char *s) { return strtol(s, 0, 10); }
double strtod(const char *s, char **end)
{
    const char *p = s;
    double v = 0, f = 1;
    int neg = 0, any = 0;
    while (*p == ' ' || (*p >= '\t' && *p <= '\r')) p++;
    if (*p == '+' || *p == '-') neg = *p++ == '-';
    for (; *p >= '0' && *p <= '9'; p++, any = 1) v = v * 10 + (*p - '0');
    if (*p == '.')
        for (p++; *p >= '0' && *p <= '9'; p++, any = 1) v += (*p - '0') * (f *= 0.1);
    if (any && (*p == 'e' || *p == 'E')) {
        char *q;
        long e = strtol(p + 1, &q, 10);
        if (q != p + 1) {
            p = q;
            for (; e > 0; e--) v *= 10;
            for (; e < 0; e++) v /= 10;
        }
    }
    if (end) *end = (char *)(any ? p : s);
    return neg ? -v : v;
}
double atof(const char *s) { return strtod(s, 0); }
char *getenv(const char *name) { (void)name; return 0; }
void *malloc(size_t n) { (void)n; return 0; }
void *calloc(size_t n, size_t m) { (void)n, (void)m; return 0; }
void free(void *p) { (void)p; }
void abort(void) { __builtin_trap(); }
void exit(int code) { (void)code; __builtin_trap(); }
static unsigned rnd = 1;
int rand(void) { rnd = rnd * 1103515245u + 12345u; return (int)(rnd >> 16 & 0x7FFFu); }
void srand(unsigned s) { rnd = s; }
void qsort(void *base, size_t n, size_t sz, int (*cmp)(const void *, const void *))
{
    unsigned char *b = base, t;
    size_t i, j, k;
    for (i = 1; i < n; i++)                /* insertion sort: stable, small arrays */
        for (j = i; j > 0 && cmp(b + (j - 1) * sz, b + j * sz) > 0; j--)
            for (k = 0; k < sz; k++) t = b[(j - 1) * sz + k], b[(j - 1) * sz + k] = b[j * sz + k], b[j * sz + k] = t;
}

/* ---- formatting (C99's conversions but %n and %a; %f %e %g to 9 significant digits of a double, enough for a
 * display: no file of the host's is written here) */
typedef struct { char *b; size_t n, k; } out_t;
static void put(out_t *o, char c) { if (o->k + 1 < o->n) o->b[o->k] = c; o->k++; }
static void pad(out_t *o, char c, int n) { while (n-- > 0) put(o, c); }
static int utoa(char *t, unsigned long long v, int base, int up)
{
    int n = 0;
    do { int d = (int)(v % (unsigned)base); t[n++] = (char)(d < 10 ? '0' + d : (up ? 'A' : 'a') + d - 10); v /= (unsigned)base; } while (v);
    return n;                            /* (reversed) */
}
static int ftoa(char *t, double v, int prec)   /* fixed, v >= 0: into t (not reversed), its length */
{
    int n = 0, k, d;
    unsigned long long ip;
    double fp, r = 0.5;
    char tmp[32];
    if (prec > 17) prec = 17;
    for (k = 0; k < prec; k++) r /= 10;
    v += r;
    if (v >= 1e19) { t[0] = 'b'; t[1] = 'i'; t[2] = 'g'; return 3; }
    ip = (unsigned long long)v;
    fp = v - (double)ip;
    k = utoa(tmp, ip, 10, 0);
    while (k) t[n++] = tmp[--k];
    if (prec > 0) {
        t[n++] = '.';
        for (k = 0; k < prec; k++) { fp *= 10; d = (int)fp; t[n++] = (char)('0' + d); fp -= d; }
    }
    return n;
}
int vsnprintf(char *b, size_t n, const char *f, va_list ap)
{
    out_t o = {b, n, 0};
    for (; *f; f++) {
        int left = 0, zero = 0, plus = 0, space = 0, alt = 0, width = 0, prec = -1, lng = 0, len, neg = 0, i;
        char t[72], c;
        const char *s;
        unsigned long long u = 0;
        if (*f != '%') { put(&o, *f); continue; }
        for (f++;; f++) {
            if (*f == '-') left = 1; else if (*f == '0') zero = 1; else if (*f == '+') plus = 1;
            else if (*f == ' ') space = 1; else if (*f == '#') alt = 1; else break;
        }
        if (*f == '*') { width = va_arg(ap, int); if (width < 0) left = 1, width = -width; f++; }
        else while (*f >= '0' && *f <= '9') width = width * 10 + (*f++ - '0');
        if (*f == '.') {
            prec = 0;
            f++;
            if (*f == '*') { prec = va_arg(ap, int); f++; }
            else while (*f >= '0' && *f <= '9') prec = prec * 10 + (*f++ - '0');
        }
        for (;; f++) {
            if (*f == 'l') lng++; else if (*f == 'h') ; else if (*f == 'z' || *f == 't' || *f == 'j') lng = 2; else break;
        }
        c = *f;
        if (!c) break;
        switch (c) {
        case 'd': case 'i': {
            long long v = lng >= 2 ? va_arg(ap, long long) : lng ? va_arg(ap, long) : va_arg(ap, int);
            neg = v < 0;
            u = neg ? 0ull - (unsigned long long)v : (unsigned long long)v;
            goto num;
        }
        case 'u': case 'x': case 'X': case 'o':
            u = lng >= 2 ? va_arg(ap, unsigned long long) : lng ? va_arg(ap, unsigned long) : va_arg(ap, unsigned);
        num: {
            int base = c == 'x' || c == 'X' ? 16 : c == 'o' ? 8 : 10, nd, sign;
            char pre[3] = {0};
            nd = prec == 0 && u == 0 ? 0 : utoa(t, u, base, c == 'X');
            if (neg) pre[0] = '-'; else if (plus && (c == 'd' || c == 'i')) pre[0] = '+';
            else if (space && (c == 'd' || c == 'i')) pre[0] = ' ';
            else if (alt && base == 16 && u) pre[0] = '0', pre[1] = c;
            sign = (int)strlen(pre);
            len = (prec > nd ? prec : nd) + sign;
            if (!left && !(zero && prec < 0)) pad(&o, ' ', width - len);
            for (i = 0; i < sign; i++) put(&o, pre[i]);
            if (!left && zero && prec < 0) pad(&o, '0', width - len);
            pad(&o, '0', prec - nd);
            while (nd) put(&o, t[--nd]);
            if (left) pad(&o, ' ', width - len);
            break;
        }
        case 'p':
            u = (unsigned long long)(uintptr_t)va_arg(ap, void *);
            len = utoa(t, u, 16, 0);
            put(&o, '0'); put(&o, 'x');
            while (len) put(&o, t[--len]);
            break;
        case 'c':
            if (!left) pad(&o, ' ', width - 1);
            put(&o, (char)va_arg(ap, int));
            if (left) pad(&o, ' ', width - 1);
            break;
        case 's':
            s = va_arg(ap, const char *);
            if (!s) s = "(null)";
            len = (int)(prec >= 0 ? strnlen(s, (size_t)prec) : strlen(s));
            if (!left) pad(&o, ' ', width - len);
            for (i = 0; i < len; i++) put(&o, s[i]);
            if (left) pad(&o, ' ', width - len);
            break;
        case 'f': case 'F': case 'e': case 'E': case 'g': case 'G': {
            double v = va_arg(ap, double);
            if (v != v) { s = "nan"; len = 3; }
            else {
                neg = v < 0 || (v == 0 && 1 / v < 0);
                if (neg) v = -v;
                if (v > 1.7e308) { t[0] = 'i'; t[1] = 'n'; t[2] = 'f'; len = 3; }
                else len = ftoa(t, v, prec < 0 ? 6 : prec);   /* (%e, %g as %f: not used by the units) */
                s = t;
            }
            {
                int sign = neg || plus || space;
                if (!left && !zero) pad(&o, ' ', width - len - sign);
                if (neg) put(&o, '-'); else if (plus) put(&o, '+'); else if (space) put(&o, ' ');
                if (!left && zero) pad(&o, '0', width - len - sign);
                for (i = 0; i < len; i++) put(&o, s[i]);
                if (left) pad(&o, ' ', width - len - sign);
            }
            break;
        }
        case '%': put(&o, '%'); break;
        default: put(&o, '%'); put(&o, c); break;
        }
    }
    if (n) b[o.k < n ? o.k : n - 1] = 0;
    return (int)o.k;
}
int snprintf(char *b, size_t n, const char *f, ...)
{
    va_list ap;
    int r;
    va_start(ap, f);
    r = vsnprintf(b, n, f, ap);
    va_end(ap);
    return r;
}
int vsprintf(char *b, const char *f, va_list ap) { return vsnprintf(b, (size_t)-1 >> 1, f, ap); }
int sprintf(char *b, const char *f, ...)
{
    va_list ap;
    int r;
    va_start(ap, f);
    r = vsprintf(b, f, ap);
    va_end(ap);
    return r;
}
int printf(const char *f, ...) { (void)f; return 0; }
int fprintf(FILE *o, const char *f, ...) { (void)o, (void)f; return 0; }
int vfprintf(FILE *o, const char *f, va_list ap) { (void)o, (void)f, (void)ap; return 0; }
int puts(const char *s) { (void)s; return 0; }
int putchar(int c) { return c; }
int fputs(const char *s, FILE *o) { (void)s, (void)o; return 0; }
int fputc(int c, FILE *o) { (void)o; return c; }
int fflush(FILE *o) { (void)o; return 0; }
FILE *fopen(const char *p, const char *m) { (void)p, (void)m; return 0; }
int fclose(FILE *o) { (void)o; return 0; }
size_t fwrite(const void *p, size_t sz, size_t n, FILE *o) { (void)p, (void)sz, (void)o; return n; }
size_t fread(void *p, size_t sz, size_t n, FILE *o) { (void)p, (void)sz, (void)n, (void)o; return 0; }
int fseek(FILE *o, long off, int wh) { (void)o, (void)off, (void)wh; return -1; }
long ftell(FILE *o) { (void)o; return -1; }
char *fgets(char *s, int n, FILE *o) { (void)s, (void)n, (void)o; return 0; }
void perror(const char *s) { (void)s; }
int remove(const char *p) { (void)p; return -1; }
int sscanf(const char *s, const char *f, ...)
{
    va_list ap;
    int n = 0;
    va_start(ap, f);
    for (; *f; f++) {
        if (*f == ' ') { while (*s == ' ' || *s == '\t' || *s == '\n') s++; continue; }
        if (*f != '%') { if (*s != *f) break; s++; continue; }
        f++;
        {
            int w = 0;
            char *e;
            while (*f >= '0' && *f <= '9') w = w * 10 + (*f++ - '0');
            if (*f == 'd' || *f == 'u' || *f == 'x' || *f == 'i') {
                long v = (long)strtoul(s, &e, *f == 'x' ? 16 : *f == 'i' ? 0 : 10);
                if (e == s) break;
                *va_arg(ap, int *) = (int)v;
                s = e;
            } else if (*f == 's') {
                char *d = va_arg(ap, char *);
                int k = 0;
                while (*s == ' ' || *s == '\t' || *s == '\n') s++;
                if (!*s) break;
                while (*s && *s != ' ' && *s != '\t' && *s != '\n' && (!w || k < w)) d[k++] = *s++;
                d[k] = 0;
            } else if (*f == 'c') {
                if (!*s) break;
                *va_arg(ap, char *) = *s++;
            } else break;
            n++;
        }
    }
    va_end(ap);
    return n;
}

/* ---- time: none (plat_host.c's render timing and plat_ticks24 read 0: the load figures are the page's) */
int clock_gettime(clockid_t id, struct timespec *t) { (void)id; t->tv_sec = 0; t->tv_nsec = 0; return 0; }
time_t time(time_t *t) { if (t) *t = 0; return 0; }

/* ---- libm: what is referenced (build.sh prints the list). Each is the plain series, double precision inside and
 * rounded once: the results may differ in the last bit from the host's glibc. None of them is in the sound's path
 * (the engine has its own float math, sy_math.h; the platform's fastmath.h): the null test against the host simulator
 * (docs/web-emulator.md) shows the output bit-identical */
#undef fabs
#undef floor
static double d_floor(double x) { return __builtin_floor(x); }
static double ex(double x)               /* e^x */
{
    double k = d_floor(x / 0.69314718055994530942 + 0.5), r = x - k * 0.69314718055994530942, s = 1, t = 1;
    int i;
    for (i = 1; i < 30; i++) { t *= r / i; s += t; if (t < 1e-17 * s && t > -1e-17 * s) break; }
    return ldexp(s, (int)k);
}
static double ln(double x)               /* ln x, x > 0 */
{
    int e;
    double m, z, z2, s = 0, t;
    int i;
    if (!(x > 0)) return x == 0 ? -__builtin_inf() : __builtin_nan("");
    if (__builtin_isinf(x)) return x;
    m = frexp(x, &e);
    if (m < 0.70710678118654752440) m *= 2, e--;
    z = (m - 1) / (m + 1);
    z2 = z * z;
    t = z;
    for (i = 1; i < 60; i += 2) { s += t / i; t *= z2; if (t < 1e-18 && t > -1e-18) break; }
    return 2 * s + e * 0.69314718055994530942;
}
static double sn(double x)               /* sin x */
{
    double k = d_floor(x / 6.283185307179586477 + 0.5), r = x - k * 6.283185307179586477, s = 0, t = r;
    int i;
    for (i = 1; i < 40; i += 2) { s += t; t *= -r * r / ((i + 1) * (i + 2)); if (t < 1e-18 && t > -1e-18) break; }
    return s;
}
double exp(double x) { return x > 709.8 ? __builtin_inf() : x < -745.2 ? 0 : ex(x); }
float expf(float x) { return (float)exp(x); }
double exp2(double x) { return exp(x * 0.69314718055994530942); }
float exp2f(float x) { return (float)exp2(x); }
double log(double x) { return ln(x); }
float logf(float x) { return (float)ln(x); }
double log2(double x) { return ln(x) / 0.69314718055994530942; }
float log2f(float x) { return (float)log2(x); }
double log10(double x) { return ln(x) / 2.30258509299404568402; }
float log10f(float x) { return (float)log10(x); }
double pow(double x, double y)
{
    if (y == 0) return 1;
    if (x == 0) return y > 0 ? 0 : __builtin_inf();
    if (x < 0) {
        double yi = d_floor(y);
        if (yi != y) return __builtin_nan("");
        return (((long long)yi) & 1) ? -exp(y * ln(-x)) : exp(y * ln(-x));
    }
    return exp(y * ln(x));
}
float powf(float x, float y) { return (float)pow(x, y); }
double sin(double x) { return sn(x); }
float sinf(float x) { return (float)sn(x); }
double cos(double x) { return sn(x + 1.57079632679489661923); }
float cosf(float x) { return (float)cos(x); }
double tan(double x) { return sn(x) / cos(x); }
float tanf(float x) { return (float)tan(x); }
double tanh(double x)
{
    double e;
    if (x > 20) return 1;
    if (x < -20) return -1;
    e = ex(2 * x);
    return (e - 1) / (e + 1);
}
float tanhf(float x) { return (float)tanh(x); }
double atan(double x)
{
    int inv = 0, neg = x < 0, i;
    double s = 0, t, z, z2;
    if (neg) x = -x;
    if (x > 1) x = 1 / x, inv = 1;
    z = x / (1 + __builtin_sqrt(1 + x * x));   /* (atan x = 2 atan z) */
    z2 = z * z;
    t = z;
    for (i = 1; i < 200; i += 2) { s += (((i >> 1) & 1) ? -t : t) / i; t *= z2; if (t < 1e-18) break; }
    s *= 2;
    if (inv) s = 1.57079632679489661923 - s;
    return neg ? -s : s;
}
float atanf(float x) { return (float)atan(x); }
double atan2(double y, double x)
{
    if (x > 0) return atan(y / x);
    if (x < 0) return y >= 0 ? atan(y / x) + 3.14159265358979323846 : atan(y / x) - 3.14159265358979323846;
    return y > 0 ? 1.57079632679489661923 : y < 0 ? -1.57079632679489661923 : 0;
}
float atan2f(float y, float x) { return (float)atan2(y, x); }
double fmod(double x, double y) { return y == 0 ? __builtin_nan("") : x - __builtin_trunc(x / y) * y; }
float fmodf(float x, float y) { return (float)fmod(x, y); }
double round(double x) { return x < 0 ? -d_floor(-x + 0.5) : d_floor(x + 0.5); }
float roundf(float x) { return (float)round(x); }
long lrintf(float x) { return (long)__builtin_rintf(x); }
long lroundf(float x) { return (long)roundf(x); }
double ldexp(double x, int e)             /* (bit by bit: no libcall) */
{
    while (e > 1000) x *= 0x1p1000, e -= 1000;
    while (e < -1000) x *= 0x1p-1000, e += 1000;
    {
        union { double d; uint64_t u; } m;
        m.u = (uint64_t)(e + 1023) << 52;   /* 2^e, e in -1000 .. 1000: a normal number */
        return x * m.d;
    }
}
float ldexpf(float x, int e) { return (float)ldexp(x, e); }
double frexp(double x, int *e)
{
    union { double d; uint64_t u; } m = {x};
    int k = (int)(m.u >> 52 & 0x7FF);
    if (!k) {                            /* zero or subnormal */
        if (x == 0) { *e = 0; return x; }
        m.d = x * 0x1p64;
        k = (int)(m.u >> 52 & 0x7FF) - 64;
    } else if (k == 0x7FF) { *e = 0; return x; }
    *e = k - 1022;
    m.u = (m.u & ~(0x7FFull << 52)) | (1022ull << 52);
    return m.d;
}
float frexpf(float x, int *e) { return (float)frexp(x, e); }

/* SPDX-License-Identifier: GPL-3.0-only */
/* the emulator's C library (freestanding WebAssembly, no imports) */
#pragma once
#include <stddef.h>
int abs(int x);
long labs(long x);
int atoi(const char *s);
long atol(const char *s);
long strtol(const char *s, char **end, int base);
unsigned long strtoul(const char *s, char **end, int base);
double strtod(const char *s, char **end);
double atof(const char *s);
char *getenv(const char *name);           /* (none: always 0) */
void *malloc(size_t n);                    /* (none: always 0; the app allocates nothing) */
void *calloc(size_t n, size_t m);
void free(void *p);
void abort(void);
void exit(int code);
void qsort(void *base, size_t n, size_t sz, int (*cmp)(const void *, const void *));
int rand(void);
void srand(unsigned s);
#define RAND_MAX 0x7FFF
#define EXIT_SUCCESS 0
#define EXIT_FAILURE 1

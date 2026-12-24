/* SPDX-License-Identifier: GPL-3.0-only */
/* the emulator's C library (freestanding WebAssembly, no imports): no files, no console; the formatting is real */
#pragma once
#include <stddef.h>
#include <stdarg.h>
typedef struct emu_file FILE;
#define stdin ((FILE *)0)
#define stdout ((FILE *)0)
#define stderr ((FILE *)0)
#define EOF (-1)
#define SEEK_SET 0
#define SEEK_CUR 1
#define SEEK_END 2
int vsnprintf(char *b, size_t n, const char *f, va_list ap);
int snprintf(char *b, size_t n, const char *f, ...);
int sprintf(char *b, const char *f, ...);
int vsprintf(char *b, const char *f, va_list ap);
int printf(const char *f, ...);            /* (nowhere) */
int fprintf(FILE *o, const char *f, ...);
int vfprintf(FILE *o, const char *f, va_list ap);
int puts(const char *s);
int putchar(int c);
int fputs(const char *s, FILE *o);
int fputc(int c, FILE *o);
int fflush(FILE *o);
FILE *fopen(const char *p, const char *m);  /* (always 0) */
int fclose(FILE *o);
size_t fwrite(const void *p, size_t sz, size_t n, FILE *o);
size_t fread(void *p, size_t sz, size_t n, FILE *o);
int fseek(FILE *o, long off, int wh);
long ftell(FILE *o);
char *fgets(char *s, int n, FILE *o);
void perror(const char *s);
int sscanf(const char *s, const char *f, ...);   /* (%d %u %x %s %c only) */
int remove(const char *p);

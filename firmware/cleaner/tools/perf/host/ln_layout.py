#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# ln_layout.py SHOT.png [X0 CW]: the launcher page's cells in a host-simulator screenshot (240x240, the "shot" of
# tests/ln_layout_c12735.txt), each text's ink measured: its rows and columns against its cell's filled area (a
# pattern's or the mode's cell: the fill from row 1 to 26 of the row's 28, columns 2 .. w - 3; the row number's: the
# whole cell), printed as top / bottom / left / right margins in pixels, and the bottom strip's tempo and battery
# against the strip (rows 141 .. 170 of the page). The column widths: X0 (the row numbers, 40 since 1.27.35, 28
# before) and CW (a pattern column, 44; 50 before); the mode's what is left of 232. Ink: a pixel that differs from the
# cell's fill (its colour at the fill's top left corner, the row number's and the strip's: the background) by more
# than 60 in the sum of its R, G, B.
import sys
from PIL import Image

PX, PY, RH = 4, 66, 28                   # the page's left edge and its first row on the screen; a row's height


def ink_box(im, x0, y0, x1, y1, bg, skip=None):
    """the inked pixels' bounds in [x0, x1) x [y0, y1): (top, bottom, left, right), or None"""
    t = b = l = r = None
    for y in range(y0, y1):
        for x in range(x0, x1):
            p = im.getpixel((x, y))
            if skip and skip(p):
                continue
            if sum(abs(p[i] - bg[i]) for i in range(3)) > 60:
                t = y if t is None else t
                b = y
                l = x if l is None or x < l else l
                r = x if r is None or x > r else r
    return None if t is None else (t, b, l, r)


def main():
    im = Image.open(sys.argv[1]).convert('RGB')
    x0 = int(sys.argv[2]) if len(sys.argv) > 2 else 40
    cw = int(sys.argv[3]) if len(sys.argv) > 3 else 44
    xs = [0, x0, x0 + cw, x0 + 2 * cw, x0 + 3 * cw, 232]
    bg = im.getpixel((PX + 1, PY + 5 * RH + 2))
    print('row col  cell (x, w)   ink rows / cols   margins top bottom left right')
    for r in range(5):
        y = PY + r * RH
        for c in range(5):
            x, w = PX + xs[c], xs[c + 1] - xs[c]
            if c == 0:                   # the number: margins from the row's edges (no fill)
                a, b2, fx0, fx1 = y, y + RH, x, x + w
                fb = bg
            else:                        # a filled cell: rows 1 .. 26, columns 2 .. w - 3; the frame's and rims'
                a, b2, fx0, fx1 = y + 1, y + RH - 1, x + 2, x + w - 2
                fb = im.getpixel((x + 4, y + 4))
                # (the fill's colour at a corner free of text; a next-row rim (green) or the frame: inside them)
                for yy in range(y + 1, y + 6):
                    q = im.getpixel((x + 4, yy))
                    if min(q) < 225 and not (q[1] > 180 and q[0] < 100):
                        fb = q
                        break
            e = 2 if not r else 1 if c else 0
            box = ink_box(im, fx0 + (2 if c == 4 or (c == 0 and not r) else 0), y + e, fx1 - (2 if c == 4 else 0),
                          y + RH - e, fb,
                          skip=(lambda p: p[1] > 200 and p[0] < 80 and p[2] < 110) if c == 4 else None)
            # (the selected row: rows 2 .. 25 scanned, its frame covers rows 0, 1, 26, 27, the number's columns 0, 1; a waiting row's green rim
            # in the mode's cell skipped; the margins counted from the fill's rows 1 and 26)
            if r and c:                  # (a row not selected: its gap rows 0 and 27 the background, nothing drawn there)
                sp = ink_box(im, x, y, x + w, y + 1, bg) or ink_box(im, x, y + RH - 1, x + w, y + RH, bg)
                if sp:
                    print('%d   %d    ink in the gap rows (row %d, columns %d..%d)' % (r, c, sp[0] - y, sp[2] - x, sp[3] - x))
            if box is None:
                print('%d   %d    (%3d, %2d)   empty' % (r, c, x, w))
                continue
            t, b, l, rr = box
            print('%d   %d    (%3d, %2d)   %3d..%3d %3d..%3d   %2d %2d %2d %2d' % (
                r, c, x, w, t - y, b - y, l - x, rr - x, t - a, b2 - 1 - b, l - fx0, fx1 - 1 - rr))
    y = PY + 5 * RH + 1
    h = 171 - 5 * RH - 1
    for name, x, w in (('tempo', PX, x0), ('battery', PX + 3 * cw + x0, 232 - x0 - 3 * cw)):
        box = ink_box(im, x, y, x + w, y + h, bg)
        if box:
            t, b, l, rr = box
            print('%-8s rows %d..%d of %d (top %d, bottom %d), cols %d..%d of %d (left %d, right %d)' % (
                name, t - y, b - y, h, t - y, y + h - 1 - b, l - x, rr - x, w, l - x, x + w - 1 - rr))


if __name__ == '__main__':
    main()

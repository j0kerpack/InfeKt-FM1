# SPDX-License-Identifier: GPL-3.0-only
"""lfo_pitch2.py: LFO pitch depths read on the reference and the engine as black boxes (renders only), 1.27.15.
A sine on osc 1 alone (key 60), a slow square LFO (rate 40, ~2.8 s a cycle): the carrier's line frequency in each
half (a fine search for the windowed DFT's peak: a second method besides the analytic phase of the 2026-12 sweep),
half the difference in cents.
  l1    LFO 1 -> osc 1 pitch (A 74), the amounts given
  l3    LFO 3 -> osc 1 pitch (destination 0, B 140), the amounts (unipolar) given
Usage: [AMTS='..'] lfo_pitch2.py l1|l3 ENGINE [ENGINE ..]   (ENGINE: ref or a path)"""
import sys, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import mlab

WORK = os.path.join(mlab.ROOT, 'work')
REFENG = os.path.join(WORK, 'ref_engine.sh')
FS = mlab.FS
PB = 128
KEY = 60
WIN = ((0.45, 1.15), (1.85, 2.55))


def base():
    p = bytearray(open(os.path.join(WORK, 'bank', 'init.raw'), 'rb').read())
    for b, v in ((17, 0), (18, 64), (19, 0), (22, 0), (20, 64), (25, 64), (26, 0), (27, 0), (28, 0), (29, 64), (30, 64),
                 (33, 0), (34, 0), (35, 0), (36, 64), (37, 0), (38, 0), (40, 127), (41, 127), (42, 0), (43, 0), (44, 64),
                 (45, 64), (54, 0), (56, 127), (57, 64), (59, 0), (60, 0), (61, 127), (63, 0), (105, 0), (113, 0),
                 (94, 0), (97, 0), (PB + 12, 0), (PB + 11, 7), (PB + 13, 0), (PB + 80, 64), (PB + 82, 64)):
        p[b] = v
    for b in (74, 75, 76, 77, 78, 86, 87, 88, 89, 90):
        p[b] = 64
    for b, v in ((67, 40), (68, 3), (69, 0), (70, 0), (71, 64), (72, 0), (73, 1),
                 (PB + 7, 40), (PB + 8, 3), (PB + 9, 0), (PB + 10, 0)):
        p[b] = v
    return p


def line_hz(x, f0):
    n = np.arange(len(x)); w = np.hanning(len(x))
    def mag(f): return abs(np.sum(x * w * np.exp(-2j * np.pi * f * n / FS)))
    lo, hi = f0 * 2 ** (-40 / 12), f0 * 2 ** (40 / 12)
    fs = np.geomspace(lo, hi, 4000); m = [mag(f) for f in fs]; f = fs[int(np.argmax(m))]
    for st in (2 ** (1 / 2400), 2 ** (1 / 48000), 2 ** (1 / 960000)):
        g = f * st ** np.arange(-30, 31); m = [mag(q) for q in g]; f = g[int(np.argmax(m))]
    return f


def depth(e, which, amt):
    p = base()
    if which == 'l1': p[74] = 64 + amt
    else: p[PB + 11] = 0; p[PB + 12] = amt
    y = mlab.render(REFENG if e == 'ref' else e, p, [('on', KEY, 100), ('run', mlab.units(3.0))])
    f0 = 440 * 2 ** ((KEY - 69) / 12)
    h, l = (line_hz(y[int(a * FS):int(b * FS), 0], f0) for a, b in WIN)
    return 600 * np.log2(h / l)


if __name__ == '__main__':
    which = sys.argv[1]
    amts = [int(v) for v in os.environ.get('AMTS', '8 16 32 58 64 96 127').split()]
    for e in sys.argv[2:]:
        with ThreadPoolExecutor(4) as ex:
            r = list(ex.map(lambda a: depth(e, which, a), amts))
        print('%s %s: ' % (e, which) + '  '.join('%d: %.2f' % (a, v) for a, v in zip(amts, r)))

# SPDX-License-Identifier: GPL-3.0-only
"""lfo_filt2.py: LFO depths on the filters, read on the reference and the engine as black boxes (renders only), 1.27.15.
  resoN   LFO 1 -> resonance (A 77) on filter N: a sine tone at filter N's peak, parallel routing, the filter
          balance to N (the other filter not heard, its resonance 0), link off; ROUTE: another routing (A 53). The tone's level against a static calibration of
          resonance N (same patch, LFO amount 0) gives the resonance's swing in steps. Square LFO 1 (rate 40), the two
          halves' levels.
  cut     LFO 2 -> cutoff 1 / 2 (A 88 / 89): white noise through filter N alone (the other open, parallel, balance to
          it), resonance 100: the peak's frequency of each half of a square LFO 2 (rate 40), in semitones; the
          amounts given (default -16 -12 -8 -4 -2 2 4 8 12 16)
Usage: [AMTS='..'] [ROUTE=n] [CUTB=n] lfo_filt2.py reso1|reso2|cut1|cut2 ENGINE [ENGINE ..]   (ENGINE: ref or a path)"""
import sys, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.signal import welch
import mlab

WORK = os.path.join(mlab.ROOT, 'work')
REFENG = os.path.join(WORK, 'ref_engine.sh')
FS = mlab.FS
SEC = 3.0
WIN = ((0.45, 1.15), (1.85, 2.55))       # square LFO 1 / 2 at rate 40 (0.36 Hz): the high and the low half


def base():
    p = bytearray(open(os.path.join(WORK, 'bank', 'init.raw'), 'rb').read())
    for b, v in ((17, 0), (18, 64), (19, 0), (22, 0), (20, 64), (25, 64), (26, 0), (27, 0), (28, 0), (29, 64), (30, 64),
                 (33, 0), (34, 0), (35, 0), (36, 64), (37, 0), (38, 0), (44, 64), (45, 64), (54, 0), (56, 127), (57, 64),
                 (59, 0), (60, 0), (61, 127), (63, 0), (105, 0), (113, 0), (94, 0), (97, 0), (128 + 12, 0), (128 + 11, 7),
                 (128 + 80, 64), (128 + 82, 64), (51, 0), (52, 0), (53, 2), (128 + 32, 0)):
        p[b] = v
    for b in (74, 75, 76, 77, 78, 86, 87, 88, 89, 90):
        p[b] = 64
    for b, v in ((67, 40), (68, 3), (69, 0), (70, 0), (71, 64), (72, 0), (73, 1),
                 (79, 40), (80, 3), (81, 0), (82, 0), (83, 64), (84, 0), (85, 1)):
        p[b] = v
    return p


def exe(e):
    return REFENG if e == 'ref' else e


def seg(y, w):
    return y[int(w[0] * FS):int(w[1] * FS)]


def tone_db(y, key):
    f0 = 440 * 2 ** ((key - 69) / 12)
    x = y[:, 0] + y[:, 1]; n = np.arange(len(x)); w = np.hanning(len(x))
    # the strongest line within +-60 cents (the tuning's stretch), by a fine search
    best = 0
    for c in np.linspace(-60, 60, 121):
        f = f0 * 2 ** (c / 1200)
        best = max(best, abs(np.sum(x * w * np.exp(-2j * np.pi * f * n / FS))) / np.sum(w) * 2)
    return 20 * np.log10(max(best, 1e-12))


def peak_st(y):
    f, P = welch(y[:, 0] + y[:, 1], FS, nperseg=8192)
    m = (f > 60) & (f < 16000)
    i = int(np.argmax(np.where(m, P, 0)))
    a, b, c = np.log(P[i - 1:i + 2])
    d = 0.5 * (a - c) / (a - 2 * b + c)
    return 12 * np.log2((f[i] + d * (f[1] - f[0])) / 440.0)


def pmap(fn, xs):
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(fn, xs))


def reso(engines, f, amts):
    """LFO 1 -> resonance on filter f (1 or 2): the other filter open, resonance 0, balance to filter f"""
    CUT = 24
    def pt(r, amt):
        p = base(); p[40] = CUT if f == 1 else 127; p[41] = CUT if f == 2 else 127
        p[42] = r if f == 1 else 0; p[43] = r if f == 2 else 0; p[48] = 0 if f == 1 else 127; p[77] = amt
        p[53] = int(os.environ.get('ROUTE', 2)); return p
    for e in engines:
        # the filter's peak: noise at resonance 110, the tone placed there
        q = pt(110, 64); q[36] = 0; q[37] = 127
        y = mlab.render(exe(e), q, [('on', 60, 100), ('run', mlab.units(1.2))])
        key = int(round(69 + peak_st(y[int(0.3 * FS):])))
        cal_r = list(range(0, 128, 4)) + [127]
        def stat(r):
            y = mlab.render(exe(e), pt(r, 64), [('on', key, 100), ('run', mlab.units(1.0))])
            return tone_db(y[int(0.4 * FS):], key)
        cal = pmap(stat, cal_r)
        def dyn(a):
            y = mlab.render(exe(e), pt(64, 64 + a), [('on', key, 100), ('run', mlab.units(SEC))])
            return [tone_db(seg(y, w), key) for w in WIN]
        res = pmap(dyn, amts)
        cr, cv = np.array(cal_r, float), np.array(cal)
        o = np.argsort(cv)
        def inv(v): return np.interp(v, cv[o], cr[o]) - 64
        print('%s: filter %d peak at key %d; static level at resonance 0 / 64 / 127: %.2f / %.2f / %.2f dB'
              % (e, f, key, cal[0], cal[16], cal[-1]))
        for a, (h, l) in zip(amts, res):
            print('  amount %+3d: tone %.2f / %.2f dB -> resonance %d %+.1f / %+.1f steps (half swing %.2f)'
                  % (a, h, l, f, inv(h), inv(l), (inv(h) - inv(l)) / 2))


def cut(engines, f, amts):
    def pt(amt):
        p = base(); p[36] = 0; p[37] = 127; p[42 if f == 1 else 43] = 100; p[42 if f == 2 else 43] = 0
        CB = int(os.environ.get("CUTB", 64))
        p[40] = CB if f == 1 else 127; p[41] = CB if f == 2 else 127; p[48] = 0 if f == 1 else 127
        p[88 if f == 1 else 89] = 64 + amt
        return p
    for e in engines:
        def dyn(a):
            y = mlab.render(exe(e), pt(a), [('on', 60, 100), ('run', mlab.units(SEC))])
            return [peak_st(seg(y, w)) for w in WIN]
        res = pmap(dyn, amts)
        print('%s, LFO 2 -> cutoff %d (peak, semitones re A4; half swing)' % (e, f))
        for a, (h, l) in zip(amts, res):
            print('  amount %+3d: %+.3f / %+.3f -> %+.3f' % (a, h, l, (h - l) / 2))


if __name__ == '__main__':
    w = sys.argv[1]; es = sys.argv[2:]
    if w.startswith('reso'):
        reso(es, int(w[-1]), [int(v) for v in os.environ.get('AMTS', '-32 -16 -8 8 16 32').split()])
    else:
        cut(es, int(w[-1]), [int(v) for v in os.environ.get('AMTS', '-16 -12 -8 -4 -2 2 4 8 12 16').split()])

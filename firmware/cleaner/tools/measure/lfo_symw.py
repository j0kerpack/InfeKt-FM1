# SPDX-License-Identifier: GPL-3.0-only
"""lfo_symw.py CMD SYS [SHAPES] [SYMS]: the LFO symmetry byte (A 71) on the shapes other than the square, read on SYS
(ref: the reference, MLAB_REFENG or work/ref_engine.sh; or a path to an engine) as a black box, 1.27.19.
The base: lfo_pitch2.base() (a sine on osc 1 alone, key 60, filters open, no effects); LFO 1 (key trigger 1) on osc 1's
pitch (A 74 = 96), its rate 40.
    free   the free LFO: its period and the contour of the cycles after the note folded on the period, at 16 phases
           (normalised: -1 .. 1 by the swing of symmetry 64's contour)
    env    envelope mode (A 69 = 127): the contour over the first 1.5 s at 16 points (normalised the same way)
    mx     (free) the symmetry moved through the matrix: slot 1 the mod wheel (at 127) on destination 44 (LFO 1's
           symmetry), the static byte 64 and the slot's amount SYMS-64 (B 64-66)
    cmp    SYS is a second engine (SYS2 = argv 5, default the reference): the contours of both over 0.2-3 s, free,
           envelope mode (ENV=1) or through the matrix (MX=1): rms / max difference in cents (swing 400)
    l2     (1.27.21) LFO 2's symmetry (A 83): LFO 2 (rate 40, key trigger 1) on the panorama (A 90 = 127), SYS
           against the reference (SYS2 = argv 5): the pan contour per block ((L - R) / (L + R)) over 0.2-3 s, both
           normalised by the reference's swing at symmetry 64: rms / max difference (% of that swing)
Output printed; the readings in build/lfo_symw/ as .npy"""
import sys, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import mlab
from lfo_pitch2 import base, REFENG
from lfo_gaps import contour

FS, PB = mlab.FS, 128
OUT = os.path.join(mlab.ROOT, 'build', 'lfo_symw')
os.makedirs(OUT, exist_ok=True)
RATE = int(os.environ.get('LS_RATE', 40))


def patch(sh, s, envm=False, mx=False):
    p = base(); p[67] = RATE; p[68] = sh; p[73] = 1; p[74] = 96; p[69] = 127 if envm else 0
    if mx: p[71] = 64; p[PB + 64], p[PB + 65], p[PB + 66] = 3, 44, s
    else: p[71] = s
    return p


def run(e, p, sec):
    return contour(mlab.render(e, p, [('midi', 0xB0, 1, 127), ('on', 60, 100), ('run', mlab.units(sec))]))


def free(e, shapes, syms, mx=False):
    jobs = [(sh, s) for sh in shapes for s in syms]
    with ThreadPoolExecutor(8) as ex:
        cs = list(ex.map(lambda j: run(e, patch(j[0], j[1], mx=mx), 6.0), jobs))
    t = np.arange(len(cs[0])) * 128 / FS
    res = {}
    for (sh, s), c in zip(jobs, cs):
        c = c[8:]; tt = t[8:]          # (the note's onset left out)
        # the period: the autocorrelation's first peak
        d = c - c.mean(); ac = np.correlate(d, d, 'full')[len(d) - 1:]
        lag = 20 + int(np.argmax(ac[20:len(ac) // 2])); T = lag * 128 / FS
        ph = ((tt - tt[0]) / T) % 1
        prof = np.array([c[(ph >= k / 16) & (ph < (k + 1) / 16)].mean() for k in range(16)])
        res[sh, s] = (T, prof)
    for sh in shapes:
        ref = res[sh, 64][1] if (sh, 64) in res else res[sh, syms[0]][1]
        mid, sw = (ref.max() + ref.min()) / 2, (ref.max() - ref.min()) / 2
        for s in syms:
            T, prof = res[sh, s]
            print('shape %d sym %3d period %.3f s: %s' % (sh, s, T, ' '.join('%+5.2f' % ((q - mid) / sw) for q in prof)))
    return res


def env(e, shapes, syms):
    jobs = [(sh, s) for sh in shapes for s in syms]
    with ThreadPoolExecutor(8) as ex:
        cs = list(ex.map(lambda j: run(e, patch(j[0], j[1], envm=True), 2.0), jobs))
    t = np.arange(len(cs[0])) * 128 / FS
    idx = [int(round(q * FS / 128)) for q in np.arange(1, 17) * 0.09]
    print('t (s): ' + ' '.join('%5.2f' % t[i] for i in idx))
    for (sh, s), c in zip(jobs, cs):
        print('shape %d sym %3d: %s' % (sh, s, ' '.join('%+5.0f' % c[i] for i in idx)))
    return dict(zip(jobs, cs))


def cmp(e, e2, shapes, syms):
    envm, mx = os.environ.get('ENV') == '1', os.environ.get('MX') == '1'
    jobs = [(q, sh, s) for sh in shapes for s in syms for q in (e, e2)]
    with ThreadPoolExecutor(8) as ex:
        cs = list(ex.map(lambda j: run(j[0], patch(j[1], j[2], envm=envm, mx=mx), 3.0), jobs))
    a, b = int(0.2 * FS / 128), int(3.0 * FS / 128)
    for k in range(0, len(jobs), 2):
        d = cs[k][a:b] - cs[k + 1][a:b]
        print('shape %2d sym %3d: rms %6.1f c, max %6.1f c' % (jobs[k][1], jobs[k][2], np.sqrt((d ** 2).mean()), np.abs(d).max()))
    return {}


def l2(e, e2, shapes, syms):
    def pan(x):
        n = len(x) // 128; y = x[:n * 128].reshape(n, 128, 2)
        r = np.sqrt((y ** 2).mean(1)); return (r[:, 0] - r[:, 1]) / (r[:, 0] + r[:, 1] + 1e-12)
    def p2(sh, s):
        p = base(); p[79], p[80], p[81], p[83], p[85], p[90] = RATE, sh, 0, s, 1, 127; return p
    jobs = [(q, sh, s) for sh in shapes for s in sorted(set(syms) | {64}) for q in (e, e2)]
    with ThreadPoolExecutor(8) as ex:
        cs = list(ex.map(lambda j: pan(mlab.render(j[0], p2(j[1], j[2]), [('on', 60, 100), ('run', mlab.units(3.0))])), jobs))
    C = {(j[0], j[1], j[2]): c for j, c in zip(jobs, cs)}
    a, b = int(0.2 * FS / 128), int(3.0 * FS / 128)
    for sh in shapes:
        r = C[e2, sh, 64][a:b]; sw = (r.max() - r.min()) / 2
        for s in syms:
            d = (C[e, sh, s][a:b] - C[e2, sh, s][a:b]) / sw
            print('shape %2d sym %3d: rms %5.1f %%, max %5.1f %% of the swing' % (sh, s, 100 * np.sqrt((d ** 2).mean()), 100 * np.abs(d).max()))
    return {}


if __name__ == '__main__':
    cmd, sysn = sys.argv[1], sys.argv[2]
    e = REFENG if sysn == 'ref' else sysn
    shapes = [int(q) for q in (sys.argv[3] if len(sys.argv) > 3 else '0,1,2').split(',')]
    syms = [int(q) for q in (sys.argv[4] if len(sys.argv) > 4 else '0,16,48,64,80,105,127').split(',')]
    r = {'free': lambda: free(e, shapes, syms), 'env': lambda: env(e, shapes, syms),
         'mx': lambda: free(e, shapes, syms, mx=True),
         'l2': lambda: l2(e, REFENG if len(sys.argv) < 6 or sys.argv[5] == 'ref' else sys.argv[5], shapes, syms),
         'cmp': lambda: cmp(e, REFENG if len(sys.argv) < 6 or sys.argv[5] == 'ref' else sys.argv[5], shapes, syms)}[cmd]()
    np.save(os.path.join(OUT, '%s_%s.npy' % (cmd, 'ref' if sysn == 'ref' else os.path.basename(sysn))),
            np.array([list(k) + [0] for k in r], dtype=float))

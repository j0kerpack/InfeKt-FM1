# SPDX-License-Identifier: GPL-3.0-only
"""lfo_envmono.py [ENGINE ...]: LFO 1 in envelope mode with the LFO mode 1 / 2 (1.27.22), each ENGINE a black box
(default: the reference, MLAB_REFENG or work/ref_engine.sh, and the cleaner's host engine, CLN). The init saw, LFO 1 at
rate 31, envelope mode (A 69 127) on osc 1's pitch (A 74 126, the second run 100), osc 2 off:
    one note (48) held 2.4 s, LFO mode 0 / 1 / 2: the pitch every 0.1 s (Hz, the strongest partial)
    two notes, 36 at 0 and 60 at 0.8 s (amount 100): the pitch of each voice (60's from the render minus 36's alone)
    null   the reference's own null, mode 1 / 2 against mode 0, two overlapping notes, shapes 0 / 2 / 3 (dB)"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REFENG = os.environ.get('MLAB_REFENG', os.path.join(ROOT, 'work', 'ref_engine.sh'))
INIT = os.path.join(ROOT, 'work', 'bank', 'init.raw')


def P(**kw):
    p = bytearray(open(INIT, 'rb').read())
    for k, v in kw.items(): p[int(k[1:])] = v
    return p


def ptrack(x, step=0.1, win=4096):
    m = x.mean(1); out = []
    for i in range(0, len(m) - win, int(step * mlab.FS)):
        s = m[i:i + win] - m[i:i + win].mean()
        if (s ** 2).mean() < 1e-12: out.append(0.); continue
        S = np.abs(np.fft.rfft(s * np.hanning(win), 8 * win)); f = np.fft.rfftfreq(8 * win, 1 / mlab.FS)
        S[(f < 15) | (f > 12000)] = 0; out.append(f[np.argmax(S)])
    return out


def main():
    a = sys.argv[1:]
    null = 'null' in a
    engs = [x for x in a if x != 'null'] or [REFENG, mlab.CLN]
    n8, n12 = mlab.units(0.8), mlab.units(1.2)
    if null:
        ev = [('on', 48, 100), ('run', n8), ('on', 60, 100), ('run', n8), ('off', 48), ('run', mlab.units(0.5)), ('off', 60),
              ('run', mlab.units(0.6)), ('on', 55, 100), ('run', mlab.units(1.0))]
        for sh in (0, 2, 3):
            R = mlab.render_many(engs[0], [(P(a67=31, a68=sh, a69=127, a70=m, a74=126), ev) for m in (0, 1, 2)])
            print('shape %d: mode 1 %.1f dB, mode 2 %.1f dB' % ((sh,) + tuple(
                10 * np.log10(((R[k] - R[0]) ** 2).mean() / (R[0] ** 2).mean() + 1e-30) for k in (1, 2))))
        return
    for e in engs:
        print('==', os.path.basename(e))
        for m in (0, 1, 2):
            r = mlab.render(e, P(a67=31, a68=2, a69=127, a70=m, a74=126), [('on', 48, 100), ('run', mlab.units(2.4))])
            print('one note, mode %d:' % m, ' '.join('%5.0f' % v for v in ptrack(r)))
        for m in (0, 1):
            p = P(a67=31, a68=2, a69=127, a70=m, a74=100, a33=0)
            r2, r1 = (mlab.render(e, p, ev) for ev in ([('on', 36, 100), ('run', n8), ('on', 60, 100), ('run', n12)],
                                                        [('on', 36, 100), ('run', n8 + n12)]))
            print('two notes, mode %d, 36:' % m, ' '.join('%4.0f' % v for v in ptrack(r1)))
            print('two notes, mode %d, 60:' % m, ' '.join('%4.0f' % v for v in ptrack(r2 - r1)))


if __name__ == '__main__':
    main()

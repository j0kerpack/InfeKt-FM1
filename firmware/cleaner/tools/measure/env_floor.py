# SPDX-License-Identifier: GPL-3.0-only
"""env_floor.py [ENGINE ...]: the amp envelope's floor while the key is held (1.27.22), each ENGINE a black box (default:
the reference, MLAB_REFENG or work/ref_engine.sh, and the cleaner's host engine, CLN).
    floor  the init saw (key 36 / 60 / 84, velocity 100) held 2.5 s: the fundamental at 1.6 s against the same note at
           sustain 127 / time 64 (dB), for decay 20 and 5 to sustain 0, sustain 127 with time 0, sustain 64 with time 10
    dist   the held rest (1.0-1.9 s, 20 Hz high pass, dBFS) of the init saw at decay 20 / sustain 0 against its full level,
           distortion types 0 / 4 / 5 / 7 at intensities 40 / 92 / 127 (the rest lifted by the distortion's gain)"""
import os, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REFENG = os.environ.get('MLAB_REFENG', os.path.join(ROOT, 'work', 'ref_engine.sh'))
INIT = os.path.join(ROOT, 'work', 'bank', 'init.raw')
AE_D, AE_S, AE_ST = 60, 61, 62


def P(**kw):
    p = bytearray(open(INIT, 'rb').read())
    for k, v in kw.items(): p[int(k[1:])] = v
    return p


def fund(x, a, key):
    m = x[int(a * mlab.FS):int(a * mlab.FS) + 32768].mean(1)
    S = np.abs(np.fft.rfft(m * np.hanning(len(m)))); f = np.fft.rfftfreq(len(m), 1 / mlab.FS)
    i = int(np.argmin(abs(f - 440 * 2 ** ((key - 69) / 12))))
    return 20 * np.log10(S[i - 2:i + 3].max() + 1e-30)


def hpl(x, a, b):
    sos = butter(4, 20 / (mlab.FS / 2), 'high', output='sos')
    v = sosfiltfilt(sos, x, axis=0)[int(a * mlab.FS):int(b * mlab.FS)].mean(1)
    return 10 * np.log10((v ** 2).mean() + 1e-30)


def floor(engs):
    cs = [('full', dict(a61=127, a62=64)), ('d20 s0', dict(a60=20, a61=0)), ('d5 s0', dict(a60=5, a61=0)),
          ('s127 t0', dict(a60=0, a61=127, a62=0)), ('s64 t10', dict(a60=0, a61=64, a62=10))]
    for e in engs:
        print('==', os.path.basename(e))
        for k in (36, 60, 84):
            ev = [('on', k, 100), ('run', mlab.units(2.5)), ('off', k), ('run', 60)]
            R = mlab.render_many(e, [(P(**c), ev) for _, c in cs])
            f0 = fund(R[0], 1.6, k)
            print('key %d: ' % k + '  '.join('%s %.2f' % (n, fund(r, 1.6, k) - f0) for (n, _), r in zip(cs[1:], R[1:])))


def dist(engs):
    ev = [('on', 60, 100), ('run', mlab.units(2.0)), ('off', 60), ('run', 60)]
    cs = [(t, it) for t, it in ((0, 0), (4, 92), (5, 40), (5, 92), (5, 127), (7, 92))]
    for e in engs:
        print('==', os.path.basename(e))
        R = mlab.render_many(e, [(P(a61=127, a62=64, b228=t, b229=it), ev) for t, it in cs]
                             + [(P(a60=20, a61=0, b228=t, b229=it), ev) for t, it in cs])
        for j, (t, it) in enumerate(cs):
            print('type %d int %3d: full %.1f rest %.1f dBFS' % (t, it, hpl(R[j], 1.0, 1.9), hpl(R[j + len(cs)], 1.0, 1.9)))


if __name__ == '__main__':
    cmd = sys.argv[1] if len(sys.argv) > 1 else 'floor'
    engs = sys.argv[2:] or [REFENG, mlab.CLN]
    {'floor': floor, 'dist': dist}[cmd](engs)

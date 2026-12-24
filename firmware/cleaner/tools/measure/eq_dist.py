# SPDX-License-Identifier: GPL-3.0-only
"""eq_dist.py CMD [ENGINE ...]: two readings of 1.27.22 behind the third-party test set's screening, each ENGINE a black
box (default: the reference, MLAB_REFENG or work/ref_engine.sh, and the cleaner's host engine, CLN).
    eqdc   the init saw (key 60, held 0.55 s) with the EQ's mid band (B 92 gain, B 93 frequency, B 94 Q) set: the mean
           (DC) of each side 1.5-1.9 s (after the note) and the held level through a 20 Hz high pass (dBFS)
    dist   distortion types 4 / 5 / 7 static: a sine (80 periods in 2^14 frames, amplitudes 0.01 .. 1) straight into the
           effects (input mode 3, select right; meas_dist14.py's path): the fundamental and the peak per intensity, dB
    set DIR [IDX ...]  a folder of 256-byte patches (index = file number): key 60 held 0.95 s, the level per 0.1 s through
           a 20 Hz high pass, per engine (indices only)"""
import os, sys
import numpy as np
from scipy.signal import butter, sosfiltfilt
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REFENG = os.environ.get('MLAB_REFENG', os.path.join(ROOT, 'work', 'ref_engine.sh'))
INIT = os.path.join(ROOT, 'work', 'bank', 'init.raw')
N = 1 << 14


def P(**kw):
    p = bytearray(open(INIT, 'rb').read())
    for k, v in kw.items(): p[int(k[1:])] = v
    return p


def hp(x):
    return sosfiltfilt(butter(4, 20 / (mlab.FS / 2), 'high', output='sos'), x, axis=0)


def prof(x, step=0.1):
    m = x.mean(1); w = int(step * mlab.FS); k = len(m) // w
    return 10 * np.log10((m[:k * w].reshape(k, w) ** 2).mean(1) + 1e-20)


def eqdc(engs):
    cs = [(86, 0, 109), (86, 10, 109), (64, 0, 109), (100, 0, 109), (86, 0, 30), (127, 0, 64)]
    ev = [('on', 60, 100), ('run', 200), ('off', 60), ('run', 500)]
    for e in engs:
        print('==', os.path.basename(e))
        R = mlab.render_many(e, [(P(b220=g, b221=f, b222=q), ev) for g, f, q in cs])
        for c, r in zip(cs, R):
            m = r[int(1.5 * mlab.FS):int(1.9 * mlab.FS)]
            print('gain %3d freq %3d Q %3d: DC %.4f %.4f, held (high pass) %.1f dBFS'
                  % (c + (m[:, 0].mean(), m[:, 1].mean(), prof(hp(r), 0.5)[0])))


def dist(engs):
    its, amps = (0, 16, 24, 32, 48, 64, 96, 112, 122, 125, 127), (0.01, 0.1, 0.3, 0.6, 1.0)
    f = 46875 / N * 80
    n = np.arange(N * 3)
    for e in engs:
        print('==', os.path.basename(e))
        for t in (4, 5, 7):
            jobs = [(P(a101=3, a102=2, a105=0, a113=0, a112=0, b228=t, b229=it), [('run', N * 3 // 128)],
                     np.stack([a * np.sin(2 * np.pi * f * n / 46875)] * 2, 1)) for it in its for a in amps]
            R = mlab.render_many(e, jobs)
            for i, it in enumerate(its):
                row = []
                for j in range(len(amps)):
                    y = R[i * len(amps) + j][N:2 * N, 1]
                    row.append('%6.1f/%6.1f' % (20 * np.log10(np.abs(np.fft.rfft(y))[80] / (N / 2) + 1e-12),
                                                 20 * np.log10(np.abs(y).max() + 1e-12)))
                print('type %d int %3d: ' % (t, it) + ' '.join(row))


def pset(engs, d, idx):
    ev = [('on', 60, 100), ('run', 350), ('off', 60), ('run', 350)]
    for i in idx:
        p = bytearray(open(os.path.join(d, '%03d.raw' % int(i)), 'rb').read())
        for e in engs:
            print('%3d %-14s' % (int(i), os.path.basename(e)[:14]), ' '.join('%4.0f' % v for v in prof(hp(mlab.render(e, p, ev)))))


if __name__ == '__main__':
    a = sys.argv[1:]
    if a[0] == 'set':
        pset([x for x in a[3:] if not x.isdigit()] or [REFENG, mlab.CLN], a[1], [x for x in a[2:] if x.isdigit()])
    else:
        {'eqdc': eqdc, 'dist': dist}[a[0]](a[1:] or [REFENG, mlab.CLN])

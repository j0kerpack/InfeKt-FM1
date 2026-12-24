# SPDX-License-Identifier: GPL-3.0-only
"""f1m46.py CMD [ENGINE ...]: filter 1's modes 4 and 6 against the analog modes 5 and 7, each ENGINE a black box
(default: the reference, MLAB_REFENG or work/ref_engine.sh, and the cleaner's host engine, CLN). 1.27.19.
    resp    the static path (input mode 2, filter 1 alone: balance 0, saturation off, input select 2): a periodic
            noise in, H = Y / X per bin of the second period; per mode 4-7, cutoff 30 / 64 / 100, resonance 0 / 64 / 110:
            the level at 0.1 / 0.5 / 1 / 2 / 4 / 8 x the corner frequency of mode 7 (dB re the passband at 30 Hz),
            the slope between 2 and 8 x the corner (dB / octave)
    sat     the saturation stage: a saw (key 48, osc volume 100, cutoff 80, resonance 40) through modes 0 / 4-7 with
            saturation types 1 / 3 / 5 / 9 / 13 against type 0: '=' sample-identical, else the null (dB)
    order PATCH  the patch's level (dB per 0.5 s) over two notes, and loaded after a mode-5 patch (the old finding's
            conditions of noise, distortion and routing: f1stale.py)
    voice   a held saw (key 48, osc volume 64 / 110): modes 4-7 at cutoffs 20-127 x resonances 0-127: level (dB) and the
            spectrum's slope; mode 4 / 6 against 5 / 7 (same note): the null and the level difference
    trim    (1.27.21) modes 4-6 against the reference: the level difference (engine - reference, dB) of a held saw over
            resonance 100-127 (osc volume 64 / 84 / 110, cutoff 40 / 64 / 90) and mode 6's over osc volume 64-127 at
            resonance 0-80 (cutoff 40-127); fits the high-resonance slope per mode (dB per step above 106, faded by
            the osc volume as mode 7's) and mode 6's level line (dB at osc volume 64, slope to 127)
    clip    (1.27.21) the loop's ceiling: a sine (80 periods in 2^15 frames) through the static path, -30 .. 0 dBFS,
            modes 0 / 4-7, cutoff 127 and 64: the fundamental (dB) and the harmonics 2-9 re it (dB) per engine
    set DIR a folder of 256-byte patches: those with filter 1 in mode 4 or 6, a held note 60 (1 s): the level per engine
            and the null against the first engine (no names are printed: indices only)"""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab

ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..'))
REFENG = os.environ.get('MLAB_REFENG', os.path.join(ROOT, 'work', 'ref_engine.sh'))
INIT = os.path.join(ROOT, 'work', 'bank', 'init.raw')
F1, ROUTE, FBAL, NVOL, NCOL, OVOL, CUT1, RES1, KF1, SAT, DIST = 51, 53, 48, 37, 39, 36, 40, 42, 46, 49, mlab.PB + 100


def base(**kw):
    p = bytearray(open(INIT, 'rb').read())
    for k, v in kw.items(): p[int(k[1:])] = v
    return p


def lvl(x, a=0.2, b=0.9):
    v = x[int(a * mlab.FS):int(b * mlab.FS)]
    return 10 * np.log10((v ** 2).mean() + 1e-20)


def spec(x, a=0.3, n=16384):
    v = x[int(a * mlab.FS):int(a * mlab.FS) + n].mean(1)
    return np.abs(np.fft.rfft(v * np.hanning(n))) ** 2, np.fft.rfftfreq(n, 1 / mlab.FS)


def resp(engs):
    N = 1 << 15
    nz = np.clip(np.random.default_rng(1).standard_normal(N) * 0.05, -0.95, 0.95)
    x = np.tile(nz, 2)
    X = np.fft.rfft(nz); f = np.fft.rfftfreq(N, 1 / mlab.FS)
    cases = [(m, c, r) for c in (30, 64, 100) for r in (0, 64, 110) for m in (4, 5, 6, 7)]
    for e in engs:
        print('==', os.path.basename(e))
        jobs = []
        for m, c, r in cases:
            p = base(b101=2, b102=2, b36=64, b105=0, b113=0, b41=64, b43=0, b48=0, b49=0, b51=m, b40=c, b42=r)
            jobs.append((p, [('run', 2 * N // 128 + 4)], np.stack([x, x], 1)))
        ys = mlab.render_many(e, jobs)
        fc7 = {}
        for (m, c, r), y in zip(cases, ys):
            H = np.abs(np.fft.rfft(y[N:2 * N, 0]) / X)
            Hd = 20 * np.log10(H + 1e-12)
            def at(fr, bw=0.06):
                s = (f > fr * (1 - bw)) & (f < fr * (1 + bw))
                return 10 * np.log10((H[s] ** 2).mean() + 1e-24)
            p0 = at(30, 0.3)
            # the corner: where the response is 3 dB under the passband (first crossing)
            i = np.argmax((f > 30) & (Hd < p0 - 3))
            fc = f[i]
            if m == 7: fc7[c, r] = fc
            pts = [at(k * fc) - p0 for k in (0.5, 1, 2, 4, 8) if k * fc < 20000]
            sl = (at(min(8 * fc, 18000)) - at(min(2 * fc, 4500))) / np.log2(min(8 * fc, 18000) / min(2 * fc, 4500))
            pk = Hd[(f > 30) & (f < 20000)].max() - p0
            print('m%d c%3d r%3d  pass %6.1f dB  f-3 %7.0f Hz  peak %+5.1f  at .5/1/2/4/8 fc %s  slope %6.1f dB/oct' %
                  (m, c, r, p0, fc, pk, ' '.join('%6.1f' % q for q in pts), sl))


def bands(x):
    return np.nan_to_num(mlab.band_db(x[int(0.2 * mlab.FS):int(0.9 * mlab.FS)])[1], nan=-200.0)


def voice(engs, modes=(4, 5, 6, 7), vols=(64, 110), cuts=(20, 40, 64, 90, 127), ress=(0, 40, 80, 110, 127), route=0):
    """the level (dB) per engine; for each engine after the first: its level minus the first's and the mean absolute
    third-octave band difference over the bands within 40 dB of the loudest (dB)"""
    EV = [('on', 48, 100), ('run', mlab.units(1.0)), ('off', 48), ('run', 2)]
    cases = [(m, v, c, r) for m in modes for v in vols for c in cuts for r in ress]
    xs = [mlab.render_many(e, [(base(b51=m, b36=v, b40=c, b42=r, b53=route), EV) for m, v, c, r in cases]) for e in engs]
    S = {}
    for j, (m, v, c, r) in enumerate(cases):
        l0 = lvl(xs[0][j]); B0 = bands(xs[0][j]); ok = B0 > B0.max() - 40
        row = []
        for k in range(1, len(engs)):
            B = bands(xs[k][j])
            d = (lvl(xs[k][j]) - l0, np.abs(B - B0)[ok].mean())
            S.setdefault((m, k), []).append(d)
            row.append('%+6.2f %5.2f' % d)
        print('m%d v%3d c%3d r%3d  %7.2f  %s' % (m, v, c, r, l0, '   '.join(row)))
    for (m, k), d in sorted(S.items()):
        d = np.array(d)
        print('mode %d engine %d: level diff mean %+.2f, |level| mean %.2f max %.2f; band diff mean %.2f max %.2f' %
              (m, k, d[:, 0].mean(), np.abs(d[:, 0]).mean(), np.abs(d[:, 0]).max(), d[:, 1].mean(), d[:, 1].max()))


def trim(engs):
    """the fits of 1.27.21's trims for modes 4-6 (lad_set: M46_HS, M6_G0 / M6_GV)"""
    HR = (100, 104, 108, 112, 116, 120, 124, 127)
    EV = [('on', 48, 100), ('run', mlab.units(1.0)), ('off', 48), ('run', 2)]
    cs = [(m, v, c, r) for m in (4, 5, 6) for v in (64, 84, 110) for c in (40, 64, 90) for r in HR]
    cs += [(6, v, c, r) for v in (64, 90, 110, 127) for c in (40, 64, 90, 127) for r in (0, 40, 80)]
    xs = [mlab.render_many(e, [(base(b51=m, b36=v, b40=c, b42=r), EV) for m, v, c, r in cs]) for e in engs[:2]]
    d = {k: lvl(x) - lvl(y) for k, y, x in zip(cs, xs[0], xs[1])}
    for m in (4, 5, 6):
        for v in (64, 84, 110):
            print('mode %d v%3d  r %s:' % (m, v, '/'.join(map(str, HR))),
                  '  '.join(' '.join('%+5.2f' % d[m, v, c, r] for r in HR) for c in (40, 64, 90)))
        # the excess over resonance 104, against max(0, r - 106) x the fade 1 - (v - 64) / 46 (as mode 7's LAD_HIR)
        X, Y = [], []
        for v in (64, 84, 110):
            fd = max(0., 1. - (v - 64) / 46.)
            for c in (40, 64, 90):
                for r in HR[2:]:
                    X.append(max(0., r - 106.) * fd); Y.append(d[m, v, c, r] - d[m, v, c, 104])
        X, Y = np.array(X), np.array(Y)
        s = (X * Y).sum() / (X * X).sum()
        print('mode %d: slope %.4f dB a step above 106 (rms residual %.2f dB, before %.2f)' %
              (m, s, np.sqrt(((Y - s * X) ** 2).mean()), np.sqrt((Y ** 2).mean())))
    v6 = (64, 90, 110, 127)
    for v in v6:
        print('mode 6 v%3d r 0/40/80:' % v, '  '.join(' '.join('%+5.2f' % d[6, v, c, r] for r in (0, 40, 80))
                                                       for c in (40, 64, 90, 127)))
    X = np.array([(v - 64) / 63. for v in v6 for c in (40, 64, 90, 127) for r in (0, 40, 80)])
    Y = np.array([d[6, v, c, r] for v in v6 for c in (40, 64, 90, 127) for r in (0, 40, 80)])
    A = np.stack([np.ones_like(X), X], 1); g = np.linalg.lstsq(A, Y, rcond=None)[0]
    print('mode 6 level: %+.3f %+.3f x (v - 64) / 63 dB (rms residual %.2f, before %.2f)' %
          (g[0], g[1], np.sqrt(((Y - A @ g) ** 2).mean()), np.sqrt((Y ** 2).mean())))


def clip(engs):
    N = 1 << 15
    t = np.arange(2 * N)
    amps = (-30, -20, -14, -10, -6, -3, 0)
    for cut in (127, 64):
        for m in (0, 4, 5, 6, 7):
            jobs = []
            for a in amps:
                x = 10 ** (a / 20.) * 0.95 * np.sin(2 * np.pi * 80 * t / N)
                p = base(b101=2, b102=2, b36=64, b105=0, b113=0, b41=127, b43=0, b48=0, b49=0, b51=m, b40=cut, b42=0)
                jobs.append((p, [('run', 2 * N // 128 + 4)], np.stack([x, x], 1)))
            rows = []
            for e in engs:
                r = []
                for y in mlab.render_many(e, jobs):
                    Y = np.abs(np.fft.rfft(y[N:2 * N, 0])) / (N / 2)
                    h1 = Y[80]; hr = np.sqrt((Y[160:800:80] ** 2).sum())
                    r.append('%6.1f/%6.1f' % (20 * np.log10(h1 + 1e-12), 20 * np.log10(hr / h1 + 1e-12)))
                rows.append(r)
            for j, a in enumerate(amps):
                print('cut %3d m%d in %+3d  ' % (cut, m, a) + '   '.join(r[j] for r in rows))


def pset(engs, d):
    """the patches of folder d with filter 1 in mode 4 or 6 (indices only): level per engine, the distance of each later
    engine to the first (mean absolute third-octave band difference, dB)"""
    EV = [('on', 60, 100), ('run', mlab.units(1.0)), ('off', 60), ('run', 2)]
    ps = []
    for fn in sorted(os.listdir(d)):
        p = bytearray(open(os.path.join(d, fn), 'rb').read())
        if len(p) == 256 and p[F1] in (4, 6): ps.append((fn.split('.')[0], p))
    xs = [mlab.render_many(e, [(p, EV) for _, p in ps]) for e in engs]
    for j, (n, p) in enumerate(ps):
        B0 = bands(xs[0][j]); ok = B0 > B0.max() - 40
        print('%-5s mode %d route %d  ' % (n, p[F1], p[ROUTE]) + '  '.join(
            '%7.1f dB' % lvl(xs[k][j]) + ('' if k == 0 else ' (bands %5.1f)' % np.abs(bands(xs[k][j]) - B0)[ok].mean())
            for k in range(len(engs))))


def sat(engs):
    EV = [('on', 48, 100), ('run', mlab.units(0.6)), ('off', 48), ('run', 2)]
    for e in engs:
        print('==', os.path.basename(e))
        for m in (0, 4, 5, 6, 7):
            xs = mlab.render_many(e, [(base(b51=m, b49=t, b36=100, b40=80, b42=40), EV) for t in (0, 1, 3, 5, 9, 13)])
            print('mode %d' % m, ' '.join('=' if np.array_equal(xs[0], x) else '%.1f' % mlab.diff_db(xs[0], x)
                                          for x in xs[1:]))


def order(engs, pf):
    p = bytearray(open(pf, 'rb').read()); u = mlab.units
    seq = [('on', 60, 100), ('run', u(1)), ('off', 60), ('run', u(.5)), ('on', 60, 100), ('run', u(1)), ('off', 60),
           ('run', u(.3))]
    for e in engs:
        for name, pre, ev in (('first notes', p, seq), ('after mode 5', base(b51=5), [('on', 60, 100), ('run', u(1)),
                              ('off', 60), ('run', u(.5)), ('preset', p), ('run', u(.2))] + seq)):
            x = mlab.render(e, pre, ev)
            print('%-12s %-14s' % (os.path.basename(e), name),
                  ' '.join('%.1f' % lvl(x, a, a + 0.5) for a in np.arange(0, len(x) / mlab.FS - 0.4, 0.5)))


if __name__ == '__main__':
    cmd = sys.argv[1]
    engs = [REFENG if a == 'ref' else a for a in sys.argv[2:]] or [REFENG, mlab.CLN]
    if cmd == 'voice':
        ev = lambda k, d: tuple(int(q) for q in os.environ.get(k, d).split(','))
        voice(engs, ev('MODES', '4,5,6,7'), ev('VOLS', '64,110'), route=int(os.environ.get('ROUTE', 0)))
    elif cmd == 'sat': sat(engs)
    elif cmd == 'trim': trim(engs)
    elif cmd == 'clip': clip(engs)
    elif cmd == 'order': order([REFENG if a == 'ref' else a for a in sys.argv[3:]] or [REFENG], sys.argv[2])
    elif cmd == 'set': pset([REFENG if a == 'ref' else a for a in sys.argv[3:]] or [REFENG, mlab.CLN], sys.argv[2])
    else: {'resp': resp}[cmd](engs)

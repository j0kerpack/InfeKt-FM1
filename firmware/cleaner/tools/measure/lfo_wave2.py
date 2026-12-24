# SPDX-License-Identifier: GPL-3.0-only
"""lfo_wave2.py: the LFO waves 6-67 (engine/sy_hyb_lfow.c, one cycle in 64 points) re-read on the reference and the
engine as black boxes (renders only), through two independent observables (1.27.15):
  pitch  LFO 1 -> osc 1's pitch (amount -24, byte 74 = 40), rate 55, key 82: the log of the carrier's frequency
  pan    LFO 2 -> pan (amount +16, byte 90 = 80), rate 70, key 93: the L/R level ratio in dB (small: linear)
Each system's chain is calibrated by its own sine (shape 0): period T, phase (the sine's low point = phase 0), mean and
amplitude are FITTED on that render (the measured period, not the nominal one: a 0.5 % error in T drifts the fold by
1.5 nodes over 5 cycles). Every wave is then folded with that T over the cycles after the first and read at the 64
nodes (a mean over +-0.12 node), in the sine's units (= the table's).
Usage:
  lfo_wave2.py meas OBS SYS [SHAPES]   OBS pitch|pan, SYS ref|PATH-TO-ENGINE; saves OUT/OBS_SYS.npy (OUT: $LW_OUT)
  lfo_wave2.py cmp A.npy B.npy         per wave: fractional shift of A against B (nodes), mean offset A - B, rms after
  lfo_wave2.py write A.npy [B.npy ..]  writes engine/sy_hyb_lfow.c from the mean of the reference's readings"""
import sys, os, json
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import mlab

HERE = os.path.dirname(os.path.abspath(__file__))
WORK = os.path.join(mlab.ROOT, 'work')
REFENG = os.path.join(WORK, 'ref_engine.sh')
OUT = os.environ.get('LW_OUT', os.path.join(mlab.ROOT, 'build', 'lfo_wave2'))
TAB = os.path.join(mlab.ROOT, 'cleaner', 'engine', 'sy_hyb_lfow.c')
FS, N, CYC = mlab.FS, 64, 5
RATES = json.load(open(os.path.join(HERE, 'lfo_rate.json')))
OBS = {'pitch': dict(rate=55, key=82), 'pan': dict(rate=70, key=93)}
if os.environ.get('LW_RATE'):
    for o in OBS.values(): o['rate'] = int(os.environ['LW_RATE'])


def patch(obs, shape):
    p = bytearray(open(os.path.join(WORK, 'bank', 'init.raw'), 'rb').read())
    # a sine on osc 1 alone, filters open, no envelopes' movement, no effects
    for b, v in ((17, 0), (18, 64), (19, 0), (22, 0), (20, 64), (25, 64), (26, 0), (27, 0), (28, 0), (29, 64), (30, 64),
                 (33, 0), (34, 0), (35, 0), (36, 64), (37, 0), (38, 0), (40, 127), (41, 127), (42, 0), (43, 0), (44, 64),
                 (45, 64), (54, 0), (56, 127), (57, 64), (59, 0), (60, 0), (61, 127), (63, 0), (105, 0), (113, 0),
                 (94, 0), (97, 0), (128 + 12, 0), (128 + 11, 7), (128 + 80, 64), (128 + 82, 64)):
        p[b] = v
    for b in (74, 75, 76, 77, 78, 86, 87, 88, 89, 90):
        p[b] = 64
    r = OBS[obs]['rate']
    if obs == 'pitch':      # LFO 1: rate, shape, env mode, mode (poly), symmetry, keyfollow, trigger (phase 0)
        for b, v in ((67, r), (68, shape), (69, 0), (70, 0), (71, 64), (72, 0), (73, 2), (74, 40)): p[b] = v
    else:                   # LFO 2
        for b, v in ((79, r), (80, shape), (81, 0), (82, 0), (83, 64), (84, 0), (85, 2), (90, 80)): p[b] = v
    return p


def render(exe, obs, shape):
    nb = int((CYC + 0.5) / RATES[OBS[obs]['rate']] * 1.04 * FS / mlab.BLOCK) + 40
    y = mlab.render(exe, patch(obs, shape), [('on', OBS[obs]['key'], 100), ('run', nb)])
    return observe(y, obs)


def observe(y, obs):
    x = y[:, 0] + y[:, 1]
    sp = np.abs(np.fft.rfft(x[len(x) // 4:] * np.hanning(len(x) - len(x) // 4)))
    k = int(np.argmax(sp[5:])) + 5
    f0 = (k + 0.5 * (sp[k - 1] - sp[k + 1]) / (sp[k - 1] - 2 * sp[k] + sp[k + 1])) * FS / (len(x) - len(x) // 4) / 2 * 2
    n = np.arange(len(x)); c = np.exp(-2j * np.pi * f0 * n / FS)
    W = 201 if obs == 'pitch' else 256
    w = np.hanning(W); w /= w.sum()
    if obs == 'pitch':
        z = np.convolve(y[:, 0] * c, w, 'same')
        f = np.gradient(np.unwrap(np.angle(z + 1e-30))) * FS / (2 * np.pi) + f0
        return np.log(np.maximum(f, 1.0))
    zl = np.abs(np.convolve(y[:, 0] * c, w, 'same')); zr = np.abs(np.convolve(y[:, 1] * c, w, 'same'))
    return 20 * np.log10(np.maximum(zl, 1e-12) / np.maximum(zr, 1e-12))


def fit_sine(x, T0):
    """x = M + a cos + b sin at the period T (grid, then refined): T, t0 (the sine's low point in the LFO's sense), M, A"""
    t = np.arange(len(x)); lo = int(T0 * 0.6); hi = len(x) - 300
    def score(T):
        A = np.c_[np.cos(2 * np.pi * t[lo:hi] / T), np.sin(2 * np.pi * t[lo:hi] / T), np.ones(hi - lo)]
        c, *_ = np.linalg.lstsq(A, x[lo:hi], rcond=None)
        return np.sqrt(np.mean((A @ c - x[lo:hi]) ** 2)), c
    Ts = np.linspace(T0 * 0.95, T0 * 1.05, 401)
    e = [score(T)[0] for T in Ts]; T = Ts[int(np.argmin(e))]
    for d in (T0 * 0.00025, T0 * 0.00002):
        g = np.linspace(T - 12 * d, T + 12 * d, 25); e = [score(q)[0] for q in g]; T = g[int(np.argmin(e))]
    err, (a, b, M) = score(T)
    A = np.hypot(a, b); th = np.arctan2(b, a)       # x - M = A cos(theta - th)
    t0 = ((th - np.pi) / (2 * np.pi) * T) % T       # the low point of x: theta = th + pi
    s = 1.0
    # LFO phase 0 (its low point) is at the note-on (trigger byte 2): when x's low point is far from t = 0 the chain
    # runs against the LFO's sign
    if min(t0, T - t0) > T / 4:
        s = -1.0; t0 = (t0 + T / 2) % T
    return dict(T=T, t0=t0, M=M, A=A, s=s, err=err)


def fold(x, cal):
    T, t0 = cal['T'], cal['t0']
    v = cal['s'] * (x - cal['M']) / cal['A']
    rows = []
    for k in range(1, CYC + 1):
        r = []
        for i in range(N):
            a = t0 + (k + i / N) * T; h = T / N * 0.12
            lo, hi = int(round(a - h)), int(round(a + h))
            r.append(v[lo:hi + 1].mean() if hi < len(v) - 300 else np.nan)
        rows.append(r)
    rows = np.array(rows); rows = rows[~np.isnan(rows).any(1)]
    return rows.mean(0), rows.std(0).max(), len(rows)


def meas(obs, sysn, shapes):
    exe = REFENG if sysn == 'ref' else sysn
    T0 = FS / RATES[OBS[obs]['rate']] * 1.03
    with ThreadPoolExecutor(4) as ex:
        xs = list(ex.map(lambda sh: render(exe, obs, sh), [0] + shapes))
    cal = fit_sine(xs[0], T0)
    print('%s %s: T %.1f samples, t0 %.1f, sign %+d, sine fit rms %.4f of A' % (obs, sysn, cal['T'], cal['t0'], cal['s'],
                                                                             cal['err'] / cal['A']))
    res = {'cal': cal, 'shapes': shapes}
    for sh, x in zip(shapes, xs[1:]):
        m, sd, n = fold(x, cal); res[sh] = m
    tag = 'ref' if sysn == 'ref' else 'eng'
    os.makedirs(OUT, exist_ok=True)
    np.save(os.path.join(OUT, '%s_%s.npy' % (obs, tag)), np.array(res, dtype=object), allow_pickle=True)


def load_table():
    import re
    s = re.sub(r'(?<=\d)f', '', open(TAB).read().split('= {', 1)[1])
    return np.array([[float(x) for x in r.split(',') if x.strip()] for r in re.findall(r'\{([^{}]*)\}', s)]).reshape(62, 64)


def shift_fit(a, b):
    """a ~ g * b(x - s) + o: s in nodes (b circularly interpolated), o, g, rms"""
    x = np.arange(N); best = None
    for s in np.linspace(-3, 3, 601):
        bb = np.interp((x - s) % N, x, b, period=N)
        A = np.c_[bb, np.ones(N)]; c, *_ = np.linalg.lstsq(A, a, rcond=None)
        e = np.sqrt(np.mean((A @ c - a) ** 2))
        if best is None or e < best[3]: best = (s, c[1], c[0], e)
    return best


def get(p):
    if p == 'table':
        t = load_table(); d = {sh: t[sh - 6] for sh in range(6, 68)}; d['shapes'] = list(range(6, 68)); return d
    return np.load(p, allow_pickle=True).item()


def cmp(pa, pb):
    a, b = get(pa), get(pb)
    rows = []
    for sh in a['shapes']:
        if sh not in b: continue
        s, o, g, e = shift_fit(a[sh], b[sh])
        r1 = np.roll(b[sh], 1)
        d = a[sh] - r1
        rows.append((sh, s, o, g, e, np.mean(d), np.sqrt(np.mean((d - d.mean()) ** 2)), np.abs(d - d.mean()).max(),
                     np.sqrt(np.mean((a[sh] - b[sh]) ** 2))))
        print('%2d shift %+.3f off %+.4f gain %.3f rms %.4f | roll1: mean %+.4f rms %.4f max %.4f | raw rms %.4f' % rows[-1])
    r = np.array(rows)
    print('median: shift %+.3f (range %+.3f..%+.3f) offset %+.4f (range %+.4f..%+.4f) gain %.3f; roll1 rms %.4f '
          '(max %.4f), raw rms %.4f' % (np.median(r[:, 1]), r[:, 1].min(), r[:, 1].max(), np.median(r[:, 2]),
                                         r[:, 2].min(), r[:, 2].max(), np.median(r[:, 3]), np.median(r[:, 6]),
                                         r[:, 6].max(), np.median(r[:, 8])))


def write(paths):
    ds = [get(p) for p in paths]
    tab = np.array([np.mean([d[sh] for d in ds], 0) for sh in range(6, 68)])
    tab = np.clip(tab, -1.0, 1.0)
    head = ("/* SPDX-License-Identifier: GPL-3.0-only */\n/* Copyright (C) 2026 J0KERPACK */\n"
            "/* The LFO shapes 6-67 (the waves): one cycle in 64 points, MEASURED on the reference's renders (1.27.15,\n"
            " * tools/measure/lfo_wave2.py write: the mean of LFO 1 -> osc 1's pitch at rate 55 and LFO 2 -> pan at rate\n"
            " * 70, each folded with its own sine's fitted period); phase 0 where the sine (shape 0) is at its low point,\n"
            " * in the sine's units (its mean 0, amplitude 1) */\n#include \"sy_hyb_lfow.h\"\n"
            "const float sy_hyb_lfow[62][64] = {\n")
    body = ',\n'.join('    {' + ', '.join(('%.3ff' % v).replace('-0.000f', '0.000f') for v in row) + '}' for row in tab)
    open(TAB, 'w').write(head + body + '\n};\n')
    print('written', TAB)


if __name__ == '__main__':
    c = sys.argv[1]
    if c == 'meas':
        sh = [int(v) for v in sys.argv[4].split(',')] if len(sys.argv) > 4 else list(range(6, 68))
        meas(sys.argv[2], sys.argv[3], sh)
    elif c == 'cmp':
        cmp(sys.argv[2], sys.argv[3])
    elif c == 'write':
        write(sys.argv[2:])

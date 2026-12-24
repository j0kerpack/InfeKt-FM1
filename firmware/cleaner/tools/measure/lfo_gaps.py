# SPDX-License-Identifier: GPL-3.0-only
"""lfo_gaps.py: four LFO laws read on the reference and the engine as black boxes (renders only), 1.27.16.
The base: lfo_pitch2.base() (a sine on osc 1 alone, key 60, filters open, no effects; LFO 1 and LFO 3 slow squares).
  cal  SYS                 static pulse width 0..127 on osc 1 and osc 2 (a pulse at key 48): the duty per byte
  pw   SYS [DESTS] [AMTS]  LFO 3 (square, rate 40) -> its destinations: each oscillator's pulse width in LFO 3's low and
                           its high half (WPW), read through SYS's own static duty curve (cal), as bytes.
                           PW_BASE: the pulse width byte (default 64)
  dir  SYS                 LFO 3's (and LFO 1's) start phase: a saw on osc 1's pitch at rates 20 / 40 / 70 and three
                           note times; LFO 3 shapes 0-3 at rate 40 (the square's first half)
  sym  SYS [SYMS]          LFO 1 square -> osc 1 pitch, the symmetry byte (A 71) static, or (SYM_SRC=2) LFO 1's
                           symmetry moved by the LFO 2 assign (dest 44, B 81 = 80 + ...): share of the high half, period
  envt SYS [RATES]         the envelope mode's cycle against the free LFO's period (saws); ENV_CLK: clocked
  envc SYS                 clocked in envelope mode against clocked free (saws, clock 17, tempo byte 90); ENVC_ARP=1:
                           under the arpeggiator
  env  SYS [SHAPES]        LFO 1 in envelope mode (A 69 = 1) -> osc 1 pitch (A 74 = 96): the contour over 2.5 s
SYS: ref or a path to an engine. Output: printed, and the readings in OUT (build/lfo_gaps/, $LG_OUT) as .npy"""
import sys, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy.signal import hilbert
import mlab
from lfo_pitch2 import base, REFENG, WIN
import json
RATES = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lfo_rate.json')))

FS, PB = mlab.FS, 128
# LFO 3 runs free from the instrument's start (not from the note, not from a patch load): in both systems the first
# window lies in its low half (square -1), the second in its high half (+1), at rate 40 with the start phase of
# 1.27.16 (`dir`; the reference at the lab's frame 0: 0.61 of a cycle)
WPW = ((0.10, 0.80), (1.30, 2.30))
OUT = os.environ.get('LG_OUT', os.path.join(mlab.ROOT, 'build', 'lfo_gaps'))
os.makedirs(OUT, exist_ok=True)


def exe(sysn):
    return REFENG if sysn == 'ref' else sysn


def tag(sysn):
    return 'ref' if sysn == 'ref' else os.path.basename(sysn)


def pmap(fn, xs):
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(fn, xs))


def pulse(osc, pw):
    """a pulse on one oscillator alone (osc 2: balance 127), key 48"""
    p = base()
    if osc == 1: p[17], p[18], p[19] = 127, pw, 0
    else: p[33], p[22], p[23], p[24], p[26] = 127, 127, pw, 0, 0
    return p


def duty(x):
    mid = (x.max() + x.min()) / 2
    return float(np.mean(x > mid))


def cal(sysn):
    pws = list(range(0, 128, 4)) + [127]
    jobs = [(o, w) for o in (1, 2) for w in pws]
    def one(j):
        y = mlab.render(exe(sysn), pulse(*j), [('on', 48, 100), ('run', mlab.units(0.6))])
        return duty(y[int(0.2 * FS):, 0])
    r = np.array(pmap(one, jobs)).reshape(2, -1)
    np.save(os.path.join(OUT, 'cal_%s.npy' % tag(sysn)), np.vstack([pws, r]))
    for o in (0, 1):
        print('%s osc %d duty: ' % (tag(sysn), o + 1) + ' '.join('%d:%.3f' % (w, d) for w, d in zip(pws, r[o])))


def tobyte(c, osc, d):
    """a duty through the static curve back to the byte: the line fitted on 0..124 (straight in both systems; 127 is
    nearly silent), extended below 0 (a duty under 0.5)"""
    k, b = np.polyfit(c[osc][:-1], c[0][:-1], 1)
    return float(k * d + b)


def pw(sysn, dests, amts, pwb):
    c = np.load(os.path.join(OUT, 'cal_%s.npy' % tag(sysn)))
    jobs = [(d, a, o) for d in dests for a in amts for o in (1, 2)]
    def one(j):
        d, a, o = j
        p = pulse(o, pwb); p[PB + 11] = d; p[PB + 12] = a
        y = mlab.render(exe(sysn), p, [('on', 48, 100), ('run', mlab.units(3.0))])
        return [tobyte(c, o, duty(y[int(u * FS):int(v * FS), 0])) - pwb for u, v in WPW]
    r = pmap(one, jobs)
    R = {}
    for (d, a, o), v in zip(jobs, r): R[(d, a, o)] = v
    for d in dests:
        print('%s dest %2d: ' % (tag(sysn), d) + '  '.join('%d: o1 %+6.1f/%+6.1f o2 %+6.1f/%+6.1f' % (
            (a,) + tuple(R[(d, a, 1)]) + tuple(R[(d, a, 2)])) for a in amts))
    np.save(os.path.join(OUT, 'pw_%s_%d.npy' % (tag(sysn), pwb)), np.array([[d, a, o] + R[(d, a, o)] for d, a, o in jobs]))


def contour(y, key=60):
    """the carrier's pitch in cents against the key, a mean per block"""
    x = y[:, 0]
    f = np.diff(np.unwrap(np.angle(hilbert(x)))) * FS / 2 / np.pi
    n = len(f) // 128
    f = f[:n * 128].reshape(n, 128).mean(1)
    return 1200 * np.log2(np.maximum(f, 1) / (440 * 2 ** ((key - 69) / 12)))


def dirn(sysn):
    """a falling saw (shape 2) on osc 1's pitch (+-200 cents): its phase at the note, per rate and note time (the
    note at the lab's frame 0, or 0.3 s later, or after a patch load), and the start phase and time that fit them
    (phase = p0 + tau / T at the note: LFO 3 dest 0, and LFO 1 free, A 73 = 0); then shapes 0-3 of LFO 3 at rate 40
    printed (the square's first half low or high)"""
    def one(j):
        lfo, rate, pre = j
        p = base()
        if lfo == 3: p[PB + 7], p[PB + 8], p[PB + 11], p[PB + 12] = rate, 2, 0, 96
        else: p[67], p[68], p[73], p[74] = rate, 2, 0, 96
        if pre < 0:     # a patch load 0.1 s before the note
            ev = [('run', mlab.units(0.2)), ('preset', bytes(p)), ('run', mlab.units(0.1))]
        else:
            ev = [('run', mlab.units(pre))] if pre else []
        n0 = sum(e[1] for e in ev if e[0] == 'run')
        c = contour(mlab.render(exe(sysn), p, ev + [('on', 60, 100), ('run', mlab.units(1.6))]))[n0:]
        t = np.arange(len(c)) * 128 / FS
        ph = (1 - c / 200.) / 2
        m = (t > 0.04) & (t < 1.5)
        d = np.diff(ph[m]); q = ph[m].copy(); q[1:] += np.cumsum(np.where(d < -0.5, 1, 0))
        k, b = np.polyfit(t[m], q, 1)
        return b % 1, 1 / k
    jobs = [(l, r, pre) for l in (3, 1) for r, pre in ((20, 0), (40, 0), (70, 0), (40, 0.3), (40, -1))]
    R = dict(zip(jobs, pmap(one, jobs)))
    for l in (3, 1):
        for (ll, r, pre) in jobs:
            if ll == l: print('%s LFO %d rate %d note %s: phase at the note %.3f, period %.3f s' % (
                tag(sysn), l, r, 'after a patch load at 0.2 s, 0.3 s' if pre < 0 else '%.1f s' % pre, *R[(ll, r, pre)]))
        (a, ta), (b, tb) = R[(l, 20, 0)], R[(l, 40, 0)]
        tau = ((b - a + 0.5) % 1 - 0.5) / (1 / tb - 1 / ta)
        print('%s LFO %d: start phase %.3f, %.3f s before the note (rate 70 predicted %.3f)' % (
            tag(sysn), l, (a - tau / ta) % 1, tau, (a - tau / ta + tau / R[(l, 70, 0)][1]) % 1))
    def shp(sh):
        p = base(); p[PB + 8] = sh; p[PB + 11] = 0; p[PB + 12] = 96
        return contour(mlab.render(exe(sysn), p, [('on', 60, 100), ('run', mlab.units(3.2))]))
    r = pmap(shp, (0, 1, 2, 3))
    np.save(os.path.join(OUT, 'dir_%s.npy' % tag(sysn)), np.array(r))
    t = np.arange(len(r[0])) * 128 / FS
    for sh, c in zip((0, 1, 2, 3), r):
        print('%s l3 shape %d: ' % (tag(sysn), sh) + ' '.join('%.2f:%+.0f' % (tt, cc) for tt, cc in zip(t[4::22], c[4::22])))


def edges(c, t):
    m = (np.percentile(c, 2) + np.percentile(c, 98)) / 2     # (robust against the note's onset)
    h = c > m
    up = t[1:][h[1:] & ~h[:-1]]; dn = t[1:][~h[1:] & h[:-1]]
    return up, dn


def sym(sysn, syms):
    src = os.environ.get('SYM_SRC', '')
    def one(s):
        p = base(); p[67] = 70; p[74] = 72
        if src:     # the assign of LFO 2 (B 81 / 82) on LFO 1's symmetry (44); LFO 2 a free saw held? no: a square
            # LFO 2 very slow (rate 0) with symmetry 64: over the window nearly constant; the offset is read as the
            # difference to the static reading instead: here the matrix slot 1 with the mod wheel (src 3) at 127
            p[PB + 64], p[PB + 65], p[PB + 66] = 3, 44, s
            ev = [('midi', 0xB0, 1, 127), ('on', 60, 100), ('run', mlab.units(4.0))]
        else:
            p[71] = s
            ev = [('on', 60, 100), ('run', mlab.units(4.0))]
        c = contour(mlab.render(exe(sysn), p, ev))
        t = np.arange(len(c)) * 128 / FS
        up, dn = edges(c[40:], t[40:])
        if len(up) < 2 or len(dn) < 2: return (np.nan, float(np.mean(c[40:] > 0)), np.percentile(c, 98) - np.percentile(c, 2))
        T = np.median(np.diff(up))
        hi = np.median([(d - u) % T for u in up for d in dn if 0 < d - u < T])
        return (T, hi / T, np.percentile(c, 98) - np.percentile(c, 2))
    r = pmap(one, syms)
    for s, v in zip(syms, r):
        print('%s sym%s %3d: period %.4f s, high %.4f, swing %.0f c' % (tag(sysn), ' (mw slot)' if src else '', s, *v))


def env(sysn, shapes):
    def one(sh):
        p = base(); p[67] = int(os.environ.get('ENV_RATE', 60)); p[68] = sh; p[69] = 1; p[74] = 96
        return contour(mlab.render(exe(sysn), p, [('on', 60, 100), ('run', mlab.units(2.5))]))
    r = pmap(one, shapes)
    np.save(os.path.join(OUT, 'env_%s_%s.npy' % (tag(sysn), os.environ.get('ENV_RATE', 60))), np.array(r))
    t = np.arange(len(r[0])) * 128 / FS
    for sh, c in zip(shapes, r):
        print('%s env shape %d: ' % (tag(sysn), sh) + ' '.join('%.2f:%+.0f' % (tt, cc) for tt, cc in zip(t[4::20], c[4::20])))


CLK = int(os.environ.get('ENV_CLK', 0))


def envt(sysn, rates):
    """the envelope mode's cycle: a falling saw (shape 2) from +400 cents to 0, the line fitted over its middle (the
    cycle = 400 / slope), against the free LFO's period at the same rate (a saw too, A 69 = 0, the slope's wrap)"""
    def one(j):
        r, em = j
        p = base(); p[67] = r; p[68] = 2; p[69] = em; p[73] = 0 if not em else p[73]; p[74] = 96
        sec = min(1.3 / RATES[r] / (2 if em else 1) + 0.4, 20.0)   # (slow rates: a part of the line)
        if CLK:     # clocked (B 146 = CLK, the patch's tempo): the rate byte r stays, the clock sets the cycle
            p[PB + 18] = CLK; sec = 8.0
        c = contour(mlab.render(exe(sysn), p, [('on', 60, 100), ('run', mlab.units(sec))]))
        t = np.arange(len(c)) * 128 / FS
        m = (c > 40) & (c < 360) & (np.arange(len(c)) >= 3)   # (the note's first two blocks: the onset)
        if not em:      # the free saw: the first full falling stretch
            i = np.where(m)[0]; br = np.where(np.diff(i) > 1)[0]
            i = i[:br[0] + 1] if len(br) else i
            m = np.zeros(len(c), bool); m[i] = True
        if m.sum() < 3: return np.nan, np.nan
        k, b = np.polyfit(t[m], c[m], 1)
        return -400 / k, b / -k     # the cycle (s), the time it reaches 0
    ems = (1,) if os.environ.get('ENV_ONLY') else (1, 0)
    jobs = [(r, em) for r in rates for em in ems]
    res = dict(zip(jobs, pmap(one, jobs)))
    for r in rates:
        ce, te = res[(r, 1)]
        cf = res[(r, 0)][0] if (r, 0) in res else np.nan
        print('%s rate %3d: env cycle %.4f s (ends at %.4f s), free period %.4f s, ratio %.4f; the table\'s period %.4f s'
              ' / env cycle %.4f' % (tag(sysn), r, ce, te, cf, cf / ce, 1 / RATES[r], 1 / RATES[r] / ce))


def envc(sysn):
    """clocked in envelope mode: a saw (shape 2) on osc 1's pitch, clock 17 (4 quarters) at tempo byte 90, envelope
    mode off and on, the note at 0 and 0.5 s: the times the saw jumps up (its cycle starts) and the value at the note"""
    def one(j):
        env, pre = j
        p = base(); p[67], p[68], p[69], p[73], p[74], p[PB + 18], p[PB + 16] = 0, 2, env, 0, 96, 17, 90
        if os.environ.get('ENVC_ARP'):     # the arpeggiator on (mode 6, B 129-135 as a bank patch has them)
            p[PB + 1:PB + 8] = bytes((6, 29, 1, 0, 96, 0, 29))
        ev = ([('run', mlab.units(pre))] if pre else []) + [('on', 60, 100), ('run', mlab.units(4.0))]
        c = contour(mlab.render(exe(sysn), p, ev))[mlab.units(pre):]
        t = np.arange(len(c)) * 128 / FS
        j = np.where(np.diff(c) > 150)[0]
        return [t[i] + pre for i in j if i > 2], c[4], c[min(len(c) - 1, mlab.units(1.2))]
    jobs = [(0, 0), (127, 0), (0, 0.5), (127, 0.5)]
    for (env, pre), (js, c0, c1) in zip(jobs, pmap(one, jobs)):
        print('%s env %3d note at %.1f s: cycle starts %s s; at the note %+.0f c, at 1.2 s %+.0f c' % (
            tag(sysn), env, pre, ' '.join('%.3f' % v for v in js), c0, c1))


if __name__ == '__main__':
    cmd, sysn = sys.argv[1], sys.argv[2]
    a = sys.argv[3:]
    if cmd == 'cal': cal(sysn)
    elif cmd == 'pw':
        pw(sysn, [int(v) for v in (a[0] if a else '3 4 5 6 7 8 9 10 11 12').split()],
           [int(v) for v in (a[1] if len(a) > 1 else '32').split()], int(os.environ.get('PW_BASE', 64)))
    elif cmd == 'dir': dirn(sysn)
    elif cmd == 'sym': sym(sysn, [int(v) for v in (a[0] if a else '0 16 32 48 64 80 96 112 127').split()])
    elif cmd == 'envc': envc(sysn)
    elif cmd == 'envt': envt(sysn, [int(v) for v in (a[0] if a else '30 45 60 75 90').split()])
    elif cmd == 'env': env(sysn, [int(v) for v in (a[0] if a else '0 1 2 3 12').split()])

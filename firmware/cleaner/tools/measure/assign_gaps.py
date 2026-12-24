# SPDX-License-Identifier: GPL-3.0-only
"""assign_gaps.py: assign destinations and edges read on the reference and the engine as black boxes (renders only),
1.27.17. The base: lfo_pitch2.base() (a sine on osc 1 alone, key 60, filters open, no effects).
  vel  SYS [DEST]   destinations 80 (velocity -> amp, B 60) and 77 (velocity -> filter 2's envelope, B 55): the static
                    byte's curve (cal), then the matrix's offset as the equivalent static byte, from the mod wheel (slot
                    1, source 3) at note start, and over time: the wheel moved after the note, LFO 1 (assign) and LFO 2
                    (slot 1, source 22) as a square: the level per 0.1 s
  iph  SYS          destination 88 (osc init phase, B 35): osc 2 alone, its phase at the note against the static byte;
                    the offset from the mod wheel (slot 1) at amounts 56..80 and a wheel moved after the note
  samp3 SYS        (1.27.21) the held source value (dest 80) of a key-triggered LFO 1 (assign) / LFO 2 (slot 1, source
                   22), rate 40, shapes 0-3 at start bytes 1 / 33 / 65 / 97 (B 73 / A 85), the second note 2.2 s after
                   the first (and LFO 1's sine with the second note at 1.6 / 2.6 / 3.0 s; trigger 0): as samp2
  o2eq SYS         (1.27.21) velocity -> osc 2's shape as an equivalent static shape: osc 2 (key 48, osc 1 shape 64 / 0)
                   at static shapes 0-127 (step 2) against B 48 at 80 / 96 / 112 / 127 with velocity 127 and 64 from
                   static shapes 0 / 32 / 64: the nearest static shape by the harmonics' distance (hd)
SYS: ref or a path to an engine. Printed; the readings in build/assign_gaps/ ($AG_OUT) as .npy"""
import sys, os
import numpy as np
from concurrent.futures import ThreadPoolExecutor
import mlab
from lfo_pitch2 import base, REFENG

FS, PB = mlab.FS, 128
OUT = os.environ.get('AG_OUT', os.path.join(mlab.ROOT, 'build', 'assign_gaps'))
os.makedirs(OUT, exist_ok=True)


def exe(sysn):
    return REFENG if sysn == 'ref' else sysn


def tag(sysn):
    return 'ref' if sysn == 'ref' else os.path.basename(sysn)


def pmap(fn, xs):
    with ThreadPoolExecutor(4) as ex:
        return list(ex.map(fn, xs))


def lev(y, a, b):
    x = y[int(a * FS):int(b * FS)]
    return float(20 * np.log10(max(np.sqrt(np.mean((x[:, 0] + x[:, 1]) ** 2)), 1e-9)))


VB = {80: PB + 60, 77: PB + 55}
VEL = 40


def vbase(dest):
    p = base()
    p[PB + 79] = 0
    if dest == 77:      # the sine through filter 2 alone (balance 127), cutoff 2 at 0, its envelope +16 (sustain 127)
        p[48] = 127; p[53] = 0; p[51] = 0; p[52] = 0; p[41] = 0; p[45] = 80
        p[mlab.CUTOFF] = 127
    return p


def note(sysn, p, ev_after=(), pre=(), sec=2.0, vel=VEL):
    ev = list(pre) + [('run', 2), ('on', 60, vel)]
    t = 0.0
    for tt, e in ev_after:
        ev.append(('run', mlab.units(tt - t))); ev.append(e); t = tt
    ev.append(('run', mlab.units(sec - t)))
    y = mlab.render(exe(sysn), p, ev)
    return y[128 * (2 + sum(e[1] for e in pre if e[0] == 'run')):]


def vel(sysn, dests):
    for dest in dests:
        b = VB[dest]
        G = list(range(0, 128, 4)) + [127]
        def cal1(v):
            p = vbase(dest); p[b] = v
            return lev(note(sysn, p, sec=0.6), 0.25, 0.55)
        c = np.array(pmap(cal1, G))
        np.save(os.path.join(OUT, 'velcal_%d_%s.npy' % (dest, tag(sysn))), np.vstack([G, c]))
        print('%s dest %d static (byte: dB): ' % (tag(sysn), dest) + ' '.join('%d:%.2f' % (g, x) for g, x in zip(G, c)), flush=True)
        def eqb(x):     # the level back to a byte (the curve is monotonic; ties: the mean)
            o = np.argsort(c)
            return float(np.interp(x, c[o], np.array(G, float)[o]))
        # the mod wheel at note start: offsets
        rows = []
        for base_b in (64, 96, 32):
            for amt in (48, 56, 60, 68, 72, 80):
                rows.append((base_b, amt))
        def one(j):
            base_b, amt = j
            p = vbase(dest); p[b] = base_b; p[PB + 64], p[PB + 65], p[PB + 66] = 3, dest, amt
            y = note(sysn, p, pre=[('midi', 0xB0, 1, 127)], sec=0.6)
            return eqb(lev(y, 0.25, 0.55)) - eqb(lev(note(sysn, vb(dest, b, base_b), sec=0.6), 0.25, 0.55))
        def vb(dest, b, v):
            p = vbase(dest); p[b] = v; return p
        r = pmap(one, rows)
        for (base_b, amt), x in zip(rows, r):
            print('%s dest %d base %3d wheel 127 amount %+3d: offset %+6.1f bytes (%+.2f a step)' % (
                tag(sysn), dest, base_b, amt - 64, x, x / (amt - 64)), flush=True)
        # over time: 0.1 s levels
        cases = [
            ('wheel 0 -> 127 at 0.6 s, amt +16', lambda p: (p.__setitem__(PB + 64, 3), p.__setitem__(PB + 65, dest), p.__setitem__(PB + 66, 80)),
             [], [(0.6, ('midi', 0xB0, 1, 127))]),
            ('wheel 127 -> 0 at 0.6 s, amt +16', lambda p: (p.__setitem__(PB + 64, 3), p.__setitem__(PB + 65, dest), p.__setitem__(PB + 66, 80)),
             [('midi', 0xB0, 1, 127)], [(0.6, ('midi', 0xB0, 1, 0))]),
            ('LFO 1 square r55 trig, assign amt -16', lambda p: (p.__setitem__(67, 55), p.__setitem__(68, 3), p.__setitem__(73, 1),
                                                                 p.__setitem__(PB + 79, dest), p.__setitem__(PB + 80, 48)), [], []),
            ('LFO 2 square r55 trig, slot 1 amt -16', lambda p: (p.__setitem__(79, 55), p.__setitem__(80, 3), p.__setitem__(85, 1),
                                                                 p.__setitem__(81, 0), p.__setitem__(82, 0), p.__setitem__(83, 64),
                                                                 p.__setitem__(PB + 64, 22), p.__setitem__(PB + 65, dest),
                                                                 p.__setitem__(PB + 66, 48)), [], []),
        ]
        def two(cs):
            name, f, pre, aft = cs
            p = vbase(dest); p[b] = 64 if dest == 80 else 96; f(p)
            y = note(sysn, p, aft, pre, sec=2.4)
            return [lev(y, t, t + 0.1) for t in np.arange(0.1, 2.3, 0.1)]
        r = pmap(two, cases)
        for cs, x in zip(cases, r):
            print('%s dest %d %-40s levels: ' % (tag(sysn), dest, cs[0]) + ' '.join('%.1f' % v for v in x), flush=True)


F2 = 440 * 2 ** ((60 - 69) / 12)


def phase(y):
    x = y[int(0.01 * FS):int(0.06 * FS), 0]
    n = np.arange(len(x)) + int(0.01 * FS)
    return float(np.angle(np.sum(x * np.exp(-2j * np.pi * F2 * n / FS))) / (2 * np.pi))


def ibase():
    p = base(); p[mlab.OSC_BAL] = 127; p[22] = 0; p[24] = 0; p[PB + 79] = 0
    return p


def iph(sysn):
    G = list(range(0, 128, 4)) + [127]
    def cal1(v):
        p = ibase(); p[PB + 35] = v
        return phase(note(sysn, p, sec=0.1, vel=100))
    c = np.array(pmap(cal1, G))
    np.save(os.path.join(OUT, 'iphcal_%s.npy' % tag(sysn)), np.vstack([G, c]))
    print('%s static phase (byte: cycles): ' % tag(sysn) + ' '.join('%d:%.3f' % (g, x) for g, x in zip(G, c)), flush=True)
    k, d = np.polyfit(np.array(G[1:-1], float), np.unwrap(c[1:-1] * 2 * np.pi) / (2 * np.pi), 1)
    print('%s static: %.5f cycles a byte (1/128 = %.5f), at 0 %.3f' % (tag(sysn), k, 1 / 128, d))
    def eqb(ph):
        return ((ph - d) / k)
    rows = [(bb, a) for bb in (16, 64) for a in (56, 60, 62, 66, 68, 72, 80)]
    def one(j):
        bb, a = j
        p = ibase(); p[PB + 35] = bb; p[PB + 64], p[PB + 65], p[PB + 66] = 3, 88, a
        x = phase(note(sysn, p, pre=[('midi', 0xB0, 1, 127)], sec=0.1, vel=100))
        p = ibase(); p[PB + 35] = bb
        x0 = phase(note(sysn, p, sec=0.1, vel=100))
        return ((x - x0 + 0.5) % 1 - 0.5) / k
    r = pmap(one, rows)
    for (bb, a), x in zip(rows, r):
        print('%s init phase %3d, wheel 127, amount %+3d: offset %+6.2f bytes' % (tag(sysn), bb, a - 64, x), flush=True)
    # the wheel moved during a note, then a second note (the offset read at the note only?)
    def two(w):
        p = ibase(); p[PB + 35] = 16; p[PB + 64], p[PB + 65], p[PB + 66] = 3, 88, 72
        y = note(sysn, p, [(0.05, ('midi', 0xB0, 1, w))], sec=0.3, vel=100)
        x = y[int(0.1 * FS):int(0.2 * FS), 0]; n = np.arange(len(x)) + int(0.1 * FS)
        return float(np.angle(np.sum(x * np.exp(-2j * np.pi * F2 * n / FS))) / (2 * np.pi))
    r = pmap(two, [0, 127])
    print('%s wheel 0 -> 0 / 127 at 0.05 s, phase at 0.1-0.2 s: %.3f / %.3f' % (tag(sysn), r[0], r[1]))


def contour(y, a, b):
    """the carrier's pitch (cents re key 60) a mean per block, from a to b seconds"""
    from scipy.signal import hilbert
    x = y[int(a * FS):int(b * FS), 0]
    f = np.diff(np.unwrap(np.angle(hilbert(x)))) * FS / 2 / np.pi
    n = len(f) // 128
    return 1200 * np.log2(np.maximum(f[:n * 128].reshape(n, 128).mean(1), 1) / F2)


def samp(sysn, dest=80):
    """when the source is read: LFO 1 (a triangle, rate 40, also on osc 1's pitch, A 74 = 72: its live value) ->
    DEST through its assign (amount -16), the note at T = 0.3 .. 2.1 s, trigger off / on. The held offset (from the level
    through the static curve, as a source value) against the LFO's value read on the pitch at the note's first blocks"""
    c = np.load(os.path.join(OUT, 'velcal_%d_%s.npy' % (dest, tag(sysn))))
    G, L = c[0], c[1]
    def eqb(x):
        m = G <= 64 if dest == 80 else G >= 64
        o = np.argsort(L[m]); return float(np.interp(x, L[m][o], G[m][o]))
    b0 = 32 if dest == 80 else 96
    jobs = [(tr, T) for tr in (0, 1) for T in (0.3, 0.7, 1.1, 1.5, 1.9)]
    def one(j):
        tr, T = j
        p = vbase(dest); p[67], p[68], p[69], p[70], p[71], p[73], p[74] = 40, 1, 0, 0, 64, tr, 72
        p[VB[dest]] = b0
        p[PB + 79], p[PB + 80] = dest, 48
        y = note(sysn, p, pre=[('run', mlab.units(T))], sec=3.2)
        k = contour(y, 0.0, 3.2)
        lo, hi = np.percentile(k[10:], 1), np.percentile(k[10:], 99)
        v = (k - (hi + lo) / 2) / ((hi - lo) / 2)
        v = [float(np.mean(v[4:9])), float(np.mean(v[int(1.0 * FS / 128):int(1.1 * FS / 128)]))]
        held = [(eqb(lev(y, t, t + 0.1)) - b0) / -32 for t in (0.15, 1.0, 2.0)]
        return v[0], v[1], held
    r = pmap(one, jobs)
    for (tr, T), (v1, v3, h) in zip(jobs, r):
        print('%s dest %d trig %d note at %.1f s: LFO at the note (pitch, blocks 4-8) / at 1.0 s %+.2f %+.2f; source value from '
              'the level at 0.15 / 1.0 / 2.0 s: %+.2f %+.2f %+.2f' % (tag(sysn), dest, tr, T, v1, v3, h[0], h[1], h[2]), flush=True)


def samp2(sysn, dest=80):
    """the held source value of an LFO: LFO 1 (assign) and LFO 2 (slot 1) shapes 0-3, rate 40, trigger on, amount -16;
    two notes (the second 1.2 s after the first's release, the same key): the value from the level in each"""
    c = np.load(os.path.join(OUT, 'velcal_%d_%s.npy' % (dest, tag(sysn))))
    G, L = c[0], c[1]
    m = G <= 64 if dest == 80 else G >= 64
    o = np.argsort(L[m])
    b0 = 32 if dest == 80 else 96
    def eqb(x): return float(np.interp(x, L[m][o], G[m][o]))
    jobs = [(l, sh) for l in (1, 2) for sh in (0, 1, 2, 3)]
    def one(j):
        l, sh = j
        p = vbase(dest); p[VB[dest]] = b0
        if l == 1: p[67], p[68], p[69], p[70], p[71], p[73] = 40, sh, 0, 0, 64, 1; p[PB + 79], p[PB + 80] = dest, 48
        else: p[79], p[80], p[81], p[82], p[83], p[85] = 40, sh, 0, 0, 64, 1; p[PB + 64], p[PB + 65], p[PB + 66] = 22, dest, 48
        y = note(sysn, p, [(1.0, ('off', 60)), (2.2, ('on', 60, VEL))], sec=3.2)
        return [(eqb(lev(y, t, t + 0.1)) - b0) / -32 for t in (0.15, 0.6, 2.4, 2.9)]
    r = pmap(one, jobs)
    for (l, sh), h in zip(jobs, r):
        print('%s dest %d LFO %d shape %d: source value from the level, note 1 at 0.15 / 0.6 s, note 2 at 0.2 / 0.7 s: '
              '%+.2f %+.2f | %+.2f %+.2f' % ((tag(sysn), dest, l, sh) + tuple(h)), flush=True)


def fe2(sysns):
    """velocity -> filter 2's envelope (B 55), static: a second setup (cutoff 2 at 0, envelope +16, osc 1 a saw at key
    48, the level of harmonics 2-8) at velocities 10 / 64 / 110 and bytes 0..127; each SYS against the first"""
    G = [0, 16, 32, 48, 80, 96, 104, 112, 120, 127]
    jobs = [(v, b) for v in (10, 64, 110) for b in G]
    f0 = 440 * 2 ** ((48 - 69) / 12)
    def meas(y):
        x = y[int(0.25 * FS):int(0.55 * FS), 0]; n = np.arange(len(x)); w = np.hanning(len(x))
        h = [abs(np.sum(x * w * np.exp(-2j * np.pi * f0 * k * n / FS))) for k in range(2, 9)]
        return float(20 * np.log10(np.sqrt(np.sum(np.square(h))) / np.sum(w) + 1e-12))
    R = {}
    for sysn in sysns:
        def one(j):
            v, b = j
            p = vbase(77); p[17] = 64; p[41] = 0; p[45] = 80; p[PB + 55] = b
            return meas(mlab.render(exe(sysn), p, [('on', 48, v), ('run', mlab.units(0.6))]))
        R[sysn] = pmap(one, jobs)
    for i, (v, b) in enumerate(jobs):
        print('vel %3d byte %3d: %s %.2f dB' % (v, b, tag(sysns[0]), R[sysns[0]][i]) +
              ''.join('  %s %+.2f' % (tag(q), R[q][i] - R[sysns[0]][i]) for q in sysns[1:]))


def kf(sysn, osc=1):
    """osc 1's (osc 2's) keyfollow (A 21 / 31) at the top end, static and through the matrix (slot 1 from the mod wheel
    at 127, dest 10 / 19): the effective byte 64 + 32 (cents / 100) / (key - 60) from the line's frequency (keys 84, 36)"""
    from lfo_pitch2 import line_hz
    kb, dst = (21, 10) if osc == 1 else (31, 19)
    jobs = [('s', b, 0, k) for k in (84, 36) for b in (0, 32, 96, 112, 120, 124, 125, 126, 127)]
    jobs += [('m', b, a, k) for k in (84, 36) for b, a in ((96, 78), (96, 79), (96, 80), (96, 81), (120, 67), (120, 68),
                                                             (126, 65), (127, 64), (127, 65), (96, 96), (96, 127),
                                                             (32, 50), (32, 48), (32, 40), (32, 0))]
    def one(j):
        t, b, a, k = j
        p = base() if osc == 1 else ibase()
        p[kb] = b
        if t == 'm': p[PB + 64], p[PB + 65], p[PB + 66] = 3, dst, a
        y = mlab.render(exe(sysn), p, [('midi', 0xB0, 1, 127), ('run', 2), ('on', k, 100), ('run', mlab.units(0.5))])
        f = line_hz(y[int(0.2 * FS):int(0.5 * FS), 0], 440 * 2 ** ((k - 69) / 12) * 2 ** (((b - 64) / 32 - 1) * (k - 60) / 12))
        return 64 + 32 * 12 * np.log2(f / (440 * 2 ** ((60 - 69) / 12))) / (k - 60)
    r = pmap(one, jobs)
    for (t, b, a, k), x in zip(jobs, r):
        su = b + 2 * (a - 64 if a < 127 else 64) if t == 'm' else b
        print('%s osc %d key %d %s byte %3d amount %+3d (sum %4d): effective %7.2f' % (tag(sysn), osc, k, 'static' if t == 's' else 'matrix', b, a - 64 if t == 'm' else 0, su, x), flush=True)


def harm(y, f0, K=16):
    x = y[int(0.2 * FS):int(0.5 * FS), 0]; n = np.arange(len(x)); w = np.hanning(len(x))
    return np.array([abs(np.sum(x * w * np.exp(-2j * np.pi * f0 * k * n / FS))) for k in range(1, K + 1)]) / np.sum(w) * 2


def hd(a, b):
    """rms dB distance over the harmonics above -60 dB re the larger total"""
    t = max(np.sqrt(np.sum(a ** 2)), np.sqrt(np.sum(b ** 2)), 1e-9)
    da, db = 20 * np.log10(np.maximum(a / t, 1e-4)), 20 * np.log10(np.maximum(b / t, 1e-4))
    m = (da > -60) | (db > -60)
    return float(np.sqrt(np.mean((da[m] - db[m]) ** 2)))


def o2sh(sysn):
    """velocity -> osc 2's shape (B 48) against osc 1's shape (A 17; osc 1 not heard: balance 127): osc 2 (shape 32,
    key 48) at velocities 10 / 127, B 48 at 0 / 127 against 64 (none): the spectra's distance; and through the matrix
    (slot 1, the mod wheel at 127, dest 73, amount +16, B 48 at 64)"""
    f0 = 440 * 2 ** ((48 - 69) / 12)
    S1 = (0, 32, 62, 63, 64, 65, 96, 127)
    jobs = [(s1, v, b, a) for s1 in S1 for v in (10, 127) for b, a in ((64, 64), (127, 64), (0, 64), (64, 80))]
    def one(j):
        s1, v, b, a = j
        p = ibase(); p[22] = 32; p[17] = s1; p[PB + 48] = b
        if a != 64: p[PB + 64], p[PB + 65], p[PB + 66] = 3, 73, a
        return harm(mlab.render(exe(sysn), p, [('midi', 0xB0, 1, 127), ('run', 2), ('on', 48, v), ('run', mlab.units(0.5))]), f0)
    r = dict(zip(jobs, pmap(one, jobs)))
    for s1 in S1:
        print('%s osc 1 shape %3d: ' % (tag(sysn), s1) + '  '.join(
            'vel %3d B48 127 %.2f, 0 %.2f, matrix +16 %.2f dB' % (v, hd(r[(s1, v, 127, 64)], r[(s1, v, 64, 64)]),
                                                              hd(r[(s1, v, 0, 64)], r[(s1, v, 64, 64)]),
                                                              hd(r[(s1, v, 64, 80)], r[(s1, v, 64, 64)])) for v in (10, 127)), flush=True)


def samp3(sysn, dest=80):
    c = np.load(os.path.join(OUT, 'velcal_%d_%s.npy' % (dest, tag(sysn))))
    G, L = c[0], c[1]
    m = G <= 64; o = np.argsort(L[m]); b0 = 32
    def eqb(x): return float(np.interp(x, L[m][o], G[m][o]))
    jobs = [(l, sh, tr, 2.2) for l in (1, 2) for sh in (0, 1, 2, 3) for tr in (1, 33, 65, 97)]
    jobs += [(1, 0, 1, t2) for t2 in (1.6, 2.6, 3.0)] + [(l, 0, 0, 2.2) for l in (1, 2)]
    def one(j):
        l, sh, tr, t2 = j
        p = vbase(dest); p[VB[dest]] = b0
        if l == 1: p[67], p[68], p[69], p[70], p[71], p[73] = 40, sh, 0, 0, 64, tr; p[PB + 79], p[PB + 80] = dest, 48
        else: p[79], p[80], p[81], p[82], p[83], p[85] = 40, sh, 0, 0, 64, tr; p[PB + 64], p[PB + 65], p[PB + 66] = 22, dest, 48
        y = note(sysn, p, [(1.0, ('off', 60)), (t2, ('on', 60, VEL))], sec=t2 + 1.0)
        return [(eqb(lev(y, t, t + 0.1)) - b0) / -32 for t in (0.15, 0.6, t2 + 0.2, t2 + 0.7)]
    for j, h in zip(jobs, pmap(one, jobs)):
        print('%s LFO %d shape %d start byte %3d, note 2 at %.1f s: note 1 %+.2f %+.2f, note 2 %+.2f %+.2f' % (
            (tag(sysn),) + j + tuple(h)), flush=True)


def o2eq(sysn):
    f0 = 440 * 2 ** ((48 - 69) / 12)
    G = list(range(0, 128, 2)) + [127]
    for s1 in (64, 0):
        def st(g):
            p = ibase(); p[22] = g; p[17] = s1
            return harm(mlab.render(exe(sysn), p, [('run', 2), ('on', 48, 127), ('run', mlab.units(0.5))]), f0)
        H = pmap(st, G)
        jobs = [(s0, b, v) for s0 in (0, 32, 64) for b in (80, 96, 112, 127) for v in (127, 64)]
        def one(j):
            s0, b, v = j
            p = ibase(); p[22] = s0; p[17] = s1; p[PB + 48] = b
            return harm(mlab.render(exe(sysn), p, [('run', 2), ('on', 48, v), ('run', mlab.units(0.5))]), f0)
        R = pmap(one, jobs)
        for (s0, b, v), h in zip(jobs, R):
            d = [hd(h, x) for x in H]; k = int(np.argmin(d))
            print('%s osc 1 shape %3d: osc 2 shape %3d, B48 %3d, velocity %3d: as static shape %3d (%.2f dB)' % (
                tag(sysn), s1, s0, b, v, G[k], d[k]), flush=True)


def lst(sysn):
    """LFO 1's phase at the note over the rate: a falling saw (shape 2) on osc 1's pitch (A 74 = 108: +-600 cents, the
    measured LFO 1 -> pitch law, the same in both systems), trigger off / on (A 73), the note at the lab's block 2 or
    0.5 s later; the line a + b t fitted over the note's first 0.25 s: phase = (1 - a) / 2, and the square (shape 3)'s
    first half (+1 high / -1 low) as a check"""
    R = (0, 5, 10, 15, 20, 30, 40, 60)
    TR = [int(x) for x in os.environ.get('LST_TRIG', '0 1').split()]
    jobs = [(sh, tr, r, T) for sh in (2, 3) for tr in TR for r in R for T in (0.0, 0.5)]
    def one(j):
        sh, tr, r, T = j
        p = base(); p[67], p[68], p[69], p[70], p[71], p[73], p[74] = r, sh, 0, 0, 64, tr, 108
        y = note(sysn, p, pre=[('run', mlab.units(T))] if T else [], sec=0.4, vel=100)
        k = contour(y, 0.0, 0.3) / 600.
        t = (np.arange(len(k)) + 0.5) * 128 / FS
        m = (t > 0.02) & (t < 0.25)
        if sh == 3: return float(np.median(k[m]))
        b, a = np.polyfit(t[m], k[m], 1)
        return float(((1 - a) / 2) % 1), float(b)
    r = dict(zip(jobs, pmap(one, jobs)))
    for tr in TR:
        for T in (0.0, 0.5):
            print('%s trig %d note at +%.1f s: ' % (tag(sysn), tr, T) + '  '.join(
                'r%d ph %.4f T %.2f s sq %+.2f' % (q, r[(2, tr, q, T)][0], -2 / r[(2, tr, q, T)][1], r[(3, tr, q, T)]) for q in R), flush=True)


def clk(sysn):
    """a clocked LFO 1 (free, A 73 = 0; B 146 = clock) as a saw on osc 1's pitch (A 74 = 96): the times its cycles
    start (the saw jumps up) for clocks 9 / 13 / 17 at tempo bytes 90 / 120, the note at the lab's start"""
    from lfo_gaps import contour as cont
    jobs = [(ck, tb) for ck in (9, 13, 17) for tb in (90, 120)]
    def one(j):
        ck, tb = j
        p = base(); p[67], p[68], p[69], p[73], p[74], p[PB + 18], p[PB + 16] = 0, 2, 0, 0, 96, ck, tb
        c = cont(mlab.render(exe(sysn), p, [('on', 60, 100), ('run', mlab.units(5.0))]))
        t = np.arange(len(c)) * 128 / FS
        k = np.where(np.diff(c) > 150)[0]
        return [t[i] for i in k if i > 2]
    for (ck, tb), js in zip(jobs, pmap(one, jobs)):
        d = np.diff(js)
        print('%s clock %2d tempo %3d: cycle starts %s s (cycle %.3f s)' % (tag(sysn), ck, tb, ' '.join('%.3f' % v for v in js),
                                                                         float(np.median(d)) if len(d) else 0), flush=True)


def upan(sysn):
    """unison (A 97 = 3, detune 64) at the patch's pan 0 / 120 / 126 / 127 and spread 0 / 16 / 64 / 127: the left and
    the right channel's level (dB re full scale), the init saw at key 60"""
    jobs = [(pan, sp) for pan in (0, 120, 126, 127) for sp in (0, 16, 64, 127)]
    def one(j):
        pan, sp = j
        p = base(); p[17] = 64; p[97], p[98], p[99], p[10] = 3, 64, sp, pan
        y = mlab.render(exe(sysn), p, [('on', 60, 100), ('run', mlab.units(1.0))])[int(0.3 * FS):]
        return [float(20 * np.log10(max(np.sqrt(np.mean(y[:, c] ** 2)), 1e-9))) for c in (0, 1)]
    for (pan, sp), (l, r) in zip(jobs, pmap(one, jobs)):
        print('%s pan %3d spread %3d: left %7.1f right %6.1f dB' % (tag(sysn), pan, sp, l, r))


def fitf(k, t, f0):
    """the frequency of a sine fitted to k(t) near f0 (least squares, a fine grid)"""
    best = None
    for st in (0.002, 0.0001, 0.000005):
        fs = (best if best else f0) * (1 + st * np.arange(-40, 41))
        e = []
        for f in fs:
            A = np.vstack([np.sin(2 * np.pi * f * t), np.cos(2 * np.pi * f * t), np.ones_like(t)]).T
            r = np.linalg.lstsq(A, k, rcond=None)[1]
            e.append(r[0] if len(r) else 1e30)
        best = fs[int(np.argmin(e))]
    return best


def trate(sysn):
    """LFO 1 (a sine on osc 1's pitch, A 74 = 96) at rate 70, trigger on (A 73 = 2) and off: four notes one after
    another (6.0 s each, key 60): each note's LFO frequency, fitted on the pitch over 0.1-5.9 s"""
    def one(tr):
        p = base(); p[67], p[68], p[69], p[70], p[71], p[73], p[74] = 70, 0, 0, 0, 64, tr, 96
        ev = []
        for n in range(4): ev += [('on', 60, 100), ('run', mlab.units(6.0)), ('off', 60), ('run', mlab.units(0.3))]
        y = mlab.render(exe(sysn), p, ev)
        out = []
        for n in range(4):
            a = n * 6.3
            k = contour(y, a + 0.1, a + 5.9)
            t = np.arange(len(k)) * 128 / FS
            out.append(fitf(k, t, 1.44))
        return out
    r = pmap(one, (2, 0))
    for tr, fs in zip((2, 0), r):
        print('%s trigger %d: notes 1-4 LFO 1 %s Hz' % (tag(sysn), tr, ' '.join('%.5f' % f for f in fs)), flush=True)


if __name__ == '__main__':
    cmd, sysn = sys.argv[1], sys.argv[2]
    a = [int(x) for x in sys.argv[3:]] if cmd != 'fe2' else []
    if cmd == 'vel': vel(sysn, a or [80, 77])
    elif cmd == 'iph': iph(sysn)
    elif cmd == 'trate': trate(sysn)
    elif cmd == 'upan': upan(sysn)
    elif cmd == 'clk': clk(sysn)
    elif cmd == 'lst': lst(sysn)
    elif cmd == 'o2sh': o2sh(sysn)
    elif cmd == 'kf': kf(sysn, *(a or [1]))
    elif cmd == 'fe2': fe2(sys.argv[2:])
    elif cmd == 'samp2': samp2(sysn, *(a or [80]))
    elif cmd == 'samp': samp(sysn, *(a or [80]))
    elif cmd == 'o2eq': o2eq(sysn)
    elif cmd == 'samp3': samp3(sysn)
    else: raise SystemExit(__doc__)

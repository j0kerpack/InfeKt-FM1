# SPDX-License-Identifier: GPL-3.0-only
"""fm_law.py WHAT [ENGINE ...]: osc 2's FM (osc 1 -> osc 2) read on engines as black boxes (renders only), by
demodulating osc 2's instantaneous frequency (the analytic signal's phase) and by its spectral lines. The first ENGINE
is the reference (default: MLAB_REFENG, then the cleaner's host engine mlab.CLN). Base: fm_index.patch (osc 1 and osc 2
sines, osc 2 alone in the mix, filters open, no effects), FM mode 0 unless said.
The index is osc 2's frequency swing as a share of its own frequency: mode 0 moves osc 2 from f2 up to f2 (1 + index)
by a unipolar triangle (osc 1's); it is read from the demodulated frequency's fundamental at osc 1's period
(triangle: peak-to-peak = |c1| pi^2 / 4), checked against its mean (f2 (1 + index / 2)) and its 3rd harmonic (1/9).
  index [--write]  the amount's law at every amount 0-127 (osc 1 at -48 semitones, note 72) and three more pitch
                   setups every 8 amounts; modes 1 and 2 to 32; the filter envelope's FM amount 64-127 (envelope held).
                   --write regenerates cleaner/engine/sy_cln_fm.h from the first engine's nodes.
  lfo              LFO 2 -> FM (B 87): a slow square LFO (both halves held), depth x static amount; a triangle LFO's
                   index over time (linear or by the amount's law); the sum's limits (0, 32); the velocity (page B 50)
                   and the order of the clamp against the filter envelope's index.
  lines            the spectral lines of a sine carrier (deterministic: no line coincidences), amounts 4-127, four
                   pitch setups: per amount the largest and the RMS line difference against the first engine (lines
                   within 30 dB of the strongest; lines that coincide with a folded or aliased line of weight are left out).
  trig             the LFOs' key trigger byte (LFO 1 B 73, LFO 2 B 85, values 1-127) as a start phase: a triangle LFO
                   (rate 40 and 64) read through LFO 2 -> FM (the index, osc 2's demodulated frequency) and LFO 1 -> osc
                   2's pitch; the phase at the note-on fitted (the time origin 0.3 s after it taken out).
  bands            a saw/pulse mix carrier (shape 96) and a sine, detune 0 and 63, amounts 16-96, three note-ons each:
                   the power in bands of osc 1's frequency around each multiple (all lines that crowd there summed):
                   with detune 0 the lines of the carrier's harmonics coincide and their sum depends on osc 1's and
                   osc 2's phases at the note-on (the reference: a new relation at each note-on).
  shape            (1.27.21) the index against osc 2's shape (0-127) at amounts 8 and 16 (note 72, osc 1 at -48): osc 2's
                   fundamental cut out by an FFT mask (0.6-1.9 x f2) before the demodulation, so that a carrier with
                   harmonics reads as a sine does (the earlier tracker read the whole carrier: only a sine's reading
                   is the index)
Every number of sy_cln_fm.h and of synth.c's FM sum comes from here (PROVENANCE.md)."""
import os, sys, json
import numpy as np
from scipy.signal import hilbert
from concurrent.futures import ThreadPoolExecutor
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab, fm_index as F

FS = mlab.FS
JOBS = int(os.environ.get('JOBS', '4'))
O1_SEMI, O2_SEMI, O2_DET, O2_FM, O2_FENV_FM, O2_SHAPE = 20, 25, 26, 27, 30, 22
L2_RATE, L2_SHAPE, L2_ENV, L2_MODE, L2_SYM, L2_KF, L2_TRIG, L2_SHAPEAMT, L2_FM = 79, 80, 81, 82, 83, 84, 85, 86, 87
V_FM, FM_MODE = mlab.PB + 50, mlab.PB + 34
OUT_H = os.path.join(mlab.ROOT, 'cleaner', 'engine', 'sy_cln_fm.h')


def law(a):
    """the fitted amount law (straight lines; 127 = 16)"""
    a = float(a)
    if a >= 127: return 16.0
    return a / 32 if a < 32 else 1 + (a - 32) * 3 / 32 if a < 64 else 4 + (a - 64) / 8 if a < 96 else 8 + (a - 96) / 4


def pat(amt=0, s1=16, s2=64, bal=127, mode=0, fb=64, l2=64, l2rate=40, l2shape=3, vfm=64, shape2=0, det=0):
    p = F.patch(amt, 0, fb=fb, mode=mode, bal=bal)
    p[O1_SEMI] = s1; p[O2_SEMI] = s2; p[O2_SHAPE] = shape2; p[O2_DET] = det
    for b, v in ((L2_RATE, l2rate), (L2_SHAPE, l2shape), (L2_ENV, 0), (L2_MODE, 0), (L2_SYM, 64), (L2_KF, 0),
                 (L2_TRIG, 1), (L2_SHAPEAMT, 64), (L2_FM, l2), (V_FM, vfm)):
        p[b] = v
    if fb != 64: p[54] = 0; p[56] = 127           # (the filter envelope: attack 0, sustain 127: held at full)
    return p


def tone(e, p, note, sec=1.5, vel=100, pre=30):
    return mlab.render(e, p, [('on', note, vel), ('run', mlab.units(sec + 0.3))], pre=pre)[:, 0][-int(sec * FS):]


def freqs(e, note, s1, s2):
    """osc 1's and osc 2's frequencies on this engine (each alone, unmodulated)"""
    f1 = F.peak_freq(tone(e, pat(0, s1, s2, bal=0), note), 440 * 2 ** ((note + s1 - 64 - 69) / 12))
    f2 = F.peak_freq(tone(e, pat(0, s1, s2), note), 440 * 2 ** ((note + s2 - 64 - 69) / 12))
    return f1, f2


def demod(y, f1):
    """the instantaneous frequency over whole periods of osc 1: (mean, |c1|, |c3|)"""
    f = np.diff(np.unwrap(np.angle(hilbert(y)))) * FS / (2 * np.pi)
    f = f[2000:-2000]; P = FS / f1; f = f[:int(int(len(f) // P) * P)]
    z = np.exp(-2j * np.pi * np.arange(len(f)) / P)
    return f.mean(), abs(2 * np.mean(f * z)), abs(2 * np.mean(f * z ** 3))


def itrack(y, f1, f2):
    """the index per period of osc 1 (triangle: |c1| pi^2 / 4 / f2): times, indices"""
    f = np.diff(np.unwrap(np.angle(hilbert(y)))) * FS / 2 / np.pi
    P = FS / f1; t, I = [], []
    for i in range(1, int(len(f) / P) - 2):
        a = int(i * P); s = f[a:int(a + P)]
        t.append((a + P / 2) / FS); I.append(abs(2 * np.mean(s * np.exp(-2j * np.pi * np.arange(len(s)) / P))) * np.pi ** 2 / 4 / f2)
    return np.array(t), np.array(I)


def pmap(fn, xs):
    with ThreadPoolExecutor(JOBS) as ex:
        return list(ex.map(fn, xs))


def shape(engs):
    note, s1, s2 = SETUPS[0]
    cases = [(a, sh) for a in (8, 16) for sh in (0, 16, 32, 48, 64, 80, 96, 112, 127)]
    for e in engs:
        f1, f2 = freqs(e, note, s1, s2)
        def one(c):
            y = tone(e, pat(c[0], s1, s2, shape2=c[1]), note)
            Y = np.fft.rfft(y); fr = np.fft.rfftfreq(len(y), 1 / FS)
            Y[(fr < 0.6 * f2) | (fr > 1.9 * f2)] = 0
            return demod(np.fft.irfft(Y, len(y)), f1)[1] * np.pi ** 2 / 4 / f2
        r = pmap(one, cases)
        for a in (8, 16):
            print('%-10s amount %3d (law %.3f): index at osc 2 shape %s' % (os.path.basename(e)[:10], a, law(a), '  '.join(
                '%d:%.3f' % (sh, x) for (aa, sh), x in zip(cases, r) if aa == a)), flush=True)


# ---------------------------------------------------------------------------------------------------------- index
SETUPS = [(72, 16, 64), (60, 16, 76), (84, 40, 64), (48, 28, 88)]     # note, osc 1 semitone byte, osc 2 semitone byte


def index(engs, write):
    res = {}
    for e in engs:
        nm = os.path.basename(e)[:10]
        fr = {c: freqs(e, *c) for c in SETUPS}
        c0 = SETUPS[0]
        A = pmap(lambda a: demod(tone(e, pat(a, c0[1], c0[2]), c0[0]), fr[c0][0]), range(128))
        IA = np.array([r[1] * np.pi ** 2 / 4 / fr[c0][1] for r in A])
        print('%s: the amount\'s index (note %d, osc 1 %+d, osc 2 %+d semitones; f1 %.3f f2 %.3f), measured / fitted law:' % (
            nm, c0[0], c0[1] - 64, c0[2] - 64, *fr[c0]))
        for a0 in range(0, 128, 8):
            print('  ' + '  '.join('%3d %7.4f/%7.4f' % (a, IA[a], law(a)) for a in range(a0, a0 + 8)))
        dc = np.array([2 * (r[0] / fr[c0][1] - 1) for r in A]); h3 = np.array([r[2] / max(r[1], 1e-9) for r in A])
        print('  max |index - law| %.4f (relative %.3f %% above amount 3); mean-frequency index max deviation %.4f; '
              'h3/h1 %.3f..%.3f (triangle 0.111)' % (np.abs(IA - [law(a) for a in range(128)]).max(),
              100 * np.max(np.abs(IA[4:] / [law(a) for a in range(4, 128)] - 1)), np.abs(dc - IA).max(), h3[4:].min(), h3[4:].max()))
        for c in SETUPS[1:]:
            r = pmap(lambda a: demod(tone(e, pat(a, c[1], c[2]), c[0]), fr[c][0]), range(8, 128, 8))
            I = [x[1] * np.pi ** 2 / 4 / fr[c][1] for x in r]
            print('  note %d osc 1 %+d osc 2 %+d: max |index - law| at 8..120 %.4f' % (c[0], c[1] - 64, c[2] - 64,
                  max(abs(i - law(a)) for i, a in zip(I, range(8, 128, 8)))))
        for mode, k in ((1, np.pi ** 2 / 8), (2, 1.0)):       # (bipolar: triangle peak = |c1| pi^2 / 8; sine peak = |c1|)
            r = pmap(lambda a: demod(tone(e, pat(a, c0[1], c0[2], mode=mode), c0[0]), fr[c0][0]), range(4, 33, 4))
            print('  mode %d, amount 4..32: index %s (law %s)' % (mode, ' '.join('%.3f' % (x[1] * k / fr[c0][1]) for x in r),
                  ' '.join('%.3f' % law(a) for a in range(4, 33, 4))))
        fbs = list(range(64, 128, 4)) + [127]
        r = pmap(lambda b: demod(tone(e, pat(0, c0[1], c0[2], fb=b), c0[0]), fr[c0][0]), fbs)
        IB = np.array([x[1] * np.pi ** 2 / 4 / fr[c0][1] for x in r])
        print('  filter envelope FM amount (held at full), index / 2 x law(2 (amount - 64)):')
        print('  ' + '  '.join('%d %.3f/%.3f' % (b, i, 2 * law(2 * (b - 64)) if b < 127 else 32.0) for b, i in zip(fbs, IB)))
        res[e] = (IA, IB)
    if write:
        IA, IB = res[engs[0]]
        ta = [round(IA[4 * i] * 8) / 8 for i in range(32)]
        ta.append(round(ta[31] + (round(IA[127] * 8) / 8 - ta[31]) / 0.75, 5))      # (the node past 127: 127 exact)
        tb = [round(v * 8) / 8 for v in IB[:16]]
        tb.append(round(tb[15] + (round(IB[16] * 8) / 8 - tb[15]) / 0.75, 5))
        ip = np.interp(np.arange(128), np.arange(0, 129, 4), ta)
        ea = np.abs(ip - [law(a) for a in range(128)]).max()
        f = lambda t: ', '.join('%.5ff' % a for a in t)
        open(OUT_H, 'w').write("""/* SPDX-License-Identifier: GPL-3.0-only */
/* GENERATED by tools/measure/fm_law.py index --write (do not edit): the FM index law measured on black-box renders of
 * the reference (osc 2's demodulated frequency: its swing as a share of its own frequency, osc 1 a unipolar triangle
 * in mode 0). Amount: straight lines, 1 at 32, 4 at 64, 8 at 96, 15.5 at 126, 16 at 127 (the nodes in eighths; the node past 127 set for
 * 127 exact: 125 / 126 read %.3f above). Filter envelope's amount 64..127: 2 x the amount's law at 2 (amount - 64), 32 at
 * 127. Straight lines between nodes 4 steps apart (synth.c fm_law). FM_IA: the amount 0, 4 .. 124, 128; FM_IB: the
 * filter envelope's amount 64, 68 .. 124, 128 (and LFO 2's and the velocity's |byte - 64|: synth.c). */
static const float FM_IA[33] = {%s};
static const float FM_IB[17] = {%s};
""" % (ea, f(ta), f(tb)))
        print('wrote', OUT_H)


# ---------------------------------------------------------------------------------------------------------- lfo
def lfo(engs):
    note, s1, s2 = 60, 40, 64                              # (f1 65 Hz, f2 262 Hz: the index up to 32 fits below 9 kHz)
    for e in engs:
        nm = os.path.basename(e)[:10]
        f1, f2 = freqs(e, note, s1, s2)

        def halves(p, vel=100):
            t, I = itrack(tone(e, p, note, 3.0, vel), f1, f2)
            return np.median(I[(t > 0.2) & (t < 1.2)]), np.median(I[(t > 1.7) & (t < 2.6)])
        print('%s: LFO 2 square (rate 40, key trigger: +1 then -1), held index of each half (expected: law(amount) +- '
              'law(2 |d|) signed by d, the sum within 0..32)' % nm)
        cases = [(a, l2) for a in (0, 32, 64, 127) for l2 in (127, 112, 96, 80, 72, 68, 60, 48, 32, 0)]
        r = pmap(lambda c: halves(pat(c[0], s1, s2, l2=c[1])), cases)
        for (a, l2), (h, lo) in zip(cases, r):
            d = l2 - 64; dv = law(min(2 * abs(d), 128) if abs(d) < 63 else 128) * (1 if d > 0 else -1)
            ex = [min(max(law(a) + sg * dv, 0), 32) for sg in (1, -1)]
            print('  amount %3d B87 %3d: %7.3f %7.3f   expected %7.3f %7.3f' % (a, l2, h, lo, *ex))
        t, I = itrack(tone(e, pat(0, s1, s2, l2=127, l2shape=1), note, 3.0), f1, f2)
        up = (I > 1) & (I < 15) & (t < t[np.argmax(I)])         # (the first rise, clear of the clamp and the top)
        k = np.polyfit(t[up], I[up], 1); res = I[up] - np.polyval(k, t[up])
        print('  triangle LFO (amount 0, B87 127), rising half: slope %.2f / s, residual of a straight line %.3f rms '
              '(through the amount law it would bend: 4 at a quarter of the rise against 8 if straight)' % (k[0], np.sqrt(np.mean(res ** 2))))
        print('  velocity -> FM (page B 50), held: amount / B50 / velocity: index (expected law(amount) + 2 law(2 |d|) '
              'x velocity / 127, signed, within 0..32)')
        cv = [(a, vf, vel) for a in (0, 32, 96) for vf in (127, 96, 80, 48, 0) for vel in (127, 64, 32)]
        r = pmap(lambda c: np.median(itrack(tone(e, pat(c[0], s1, s2, vfm=c[1]), note, 1.0, c[2]), f1, f2)[1]), cv)
        for (a, vf, vel), i in zip(cv, r):
            d = vf - 64
            ex = min(max(law(a) + 2 * law(2 * abs(d) if abs(d) < 63 else 128) * (1 if d > 0 else -1) * vel / 127, 0), 32)
            print('    %3d %3d %3d: %7.3f  (%7.3f)' % (a, vf, vel, i, ex))
        print('  the clamp against the filter envelope\'s index (amount, envelope FM amount 72 = index 1, B87): halves')
        for a, l2 in ((0, 48), (0, 32), (16, 48)):
            h, lo = halves(pat(a, s1, s2, fb=72, l2=l2))
            print('    %3d %3d: %.3f %.3f' % (a, l2, h, lo))
        for a, fb in ((127, 127), (64, 127)):
            print('  amount %d + envelope FM %d: index %.3f (32: the sum\'s limit)' % (a, fb, np.median(itrack(
                tone(e, pat(a, s1, s2, fb=fb), note, 1.0), f1, f2)[1])))


# ---------------------------------------------------------------------------------------------------------- lines
def model(I, r, K):
    """|c_k| of a unit sine frequency-modulated by a unipolar triangle (index I, f2 / f1 = r), lines at the mean + k f1"""
    N = 1 << 14; t = np.arange(N) / N
    u = r * (1 + I * np.where(t < 0.5, 1 - 2 * t, 2 * t - 1))
    c = np.fft.fft(np.exp(1j * (2 * np.pi * np.cumsum(u) / N - 2 * np.pi * u.mean() * np.arange(1, N + 1) / N))) / N
    return {k: abs(c[k % N]) for k in range(-K, K + 1)}


def line_levels(y, f1, f2, K=40):
    ph = np.unwrap(np.angle(hilbert(y)))[3000:-3000]
    P = FS / f1; L = int(np.floor((len(ph) - 1) / P) * P)
    fcm = (np.interp(L, np.arange(len(ph)), ph) - ph[0]) / L * FS / 2 / np.pi       # (the mean, over whole periods)
    c = model(2 * (fcm / f2 - 1), f2 / f1, 4 * K)
    gs = [(abs(fcm + k * f1), c[k]) for k in c if fcm + k * f1 < 0] + [(FS - (fcm + k * f1), c[k]) for k in c if fcm + k * f1 > FS / 2]
    ghost = np.array([g for g, a in gs if a > 1e-3] + [1e9])
    n = np.arange(len(y)); w = np.hanning(len(y)); ref = np.sqrt(2 * np.sum(y ** 2) / len(y))
    out = {}
    for k in range(-K, K + 1):
        f = fcm + k * f1
        if 20 < f < 0.45 * FS and np.min(np.abs(ghost - f)) > 4.0:
            out[k] = 20 * np.log10(abs(np.sum(y * w * np.exp(-2j * np.pi * f * n / FS))) / np.sum(w) * 2 / ref + 1e-12)
    return out


def lines(engs):
    amts = [4, 8, 12, 16, 24, 32, 40, 48, 56, 64, 80, 96, 112, 127]
    for note, s1, s2 in [(48, 64, 76), (60, 64, 70), (72, 40, 64), (64, 64, 88)]:
        fr = {e: freqs(e, note, s1, s2) for e in engs}
        r = pmap(lambda j: line_levels(tone(j[0], pat(j[1], s1, s2), note, 2.0), *fr[j[0]]), [(e, a) for e in engs for a in amts])
        print('note %d, osc 1 %+d, osc 2 %+d (f1 %.1f Hz): lines within 30 dB of the strongest, max / rms difference '
              'against %s (dB; n lines)' % (note, s1 - 64, s2 - 64, fr[engs[0]][0], os.path.basename(engs[0])[:10]))
        for i, a in enumerate(amts):
            ref = r[i]; top = max(ref.values()); s = 'amount %3d' % a
            for j in range(1, len(engs)):
                o = r[j * len(amts) + i]; ks = [k for k in ref if ref[k] > top - 30 and k in o]
                d = np.array([o[k] - ref[k] for k in ks])
                s += '   %-10s %6.2f %5.2f (%2d)' % (os.path.basename(engs[j])[:10], np.abs(d).max(), np.sqrt(np.mean(d ** 2)), len(d))
            print(s)


def bands(engs):
    note = 52; f1 = 440 * 2 ** ((note - 69) / 12); PRE = (30, 53, 79)
    cases = [(a, sh, det) for sh in (0, 96) for det in (0, 63) for a in (16, 32, 48, 64, 96)]

    def one(j):
        e, (a, sh, det), pre = j
        x = mlab.render(e, pat(a, 64, 88, shape2=sh, det=det), [('on', note, 100), ('run', mlab.units(3.0))], pre=pre)
        s = x[int(0.5 * FS):int(2.95 * FS)]; w = np.hanning(len(s))
        S = sum(np.abs(np.fft.rfft(s[:, c] * w)) ** 2 for c in range(2)); f = np.fft.rfftfreq(len(s), 1 / FS)
        return np.array([10 * np.log10(S[np.abs(f - k * f1) < f1 / 2].sum() / S[f > 20].sum() + 1e-30) for k in range(1, 25)])
    r = pmap(one, [(e, c, p) for c in cases for e in engs for p in PRE])
    print('osc 2 at +24 semitones alone, E3, mode 0: power in bands osc 1 wide around k x osc 1 (k 1-24), dB re the total; '
          'the first engine\'s power mean over %d note-ons, its spread (max - min), the others\' mean minus it' % len(PRE))
    k = 0
    for c in cases:
        R = np.array(r[k:k + len(PRE)]); k += len(PRE)
        rm = 10 * np.log10(np.mean(10 ** (R / 10), 0)); sel = rm > -35
        fmt = lambda v: ' '.join(('%+5.1f' % x) if s else '    .' for x, s in zip(v, sel))
        print('amount %3d shape %3d detune %2d %-8s %s' % (c + ('level', fmt(rm))))
        print('%-31s %-8s %s' % ('', 'spread', fmt(R.max(0) - R.min(0))))
        for j in range(1, len(engs)):
            O = np.array(r[k:k + len(PRE)]); k += len(PRE)
            om = 10 * np.log10(np.mean(10 ** (O / 10), 0))
            print('%-31s %-8s %s' % ('', os.path.basename(engs[j])[:8], fmt(om - rm)))


def tri(x):
    x = np.mod(x, 1.0)
    return np.where(x < 0.5, -1 + 4 * x, 3 - 4 * x)


def fit_phase(t, y, model):
    from scipy.optimize import least_squares
    best = None
    for p0 in np.linspace(0, 1, 24, endpoint=False):
        for T0 in (0.9, 2.8):
            n = len(model.__defaults__[0])
            r = least_squares(lambda q: model(q, t) - y, [p0, T0, float(np.mean(y)), float(np.ptp(y)) / 2][:n],
                              bounds=([-2, 0.05, -np.inf, 0][:n], [3, 100, np.inf, np.inf][:n]))
            if best is None or r.cost < best.cost: best = r
    return best.x


def trig(engs):
    note, s1, s2 = 60, 40, 64; T0 = 0.3                    # (tone(): the window starts 0.3 s after the note-on)
    vals = [1, 2, 8, 16, 32, 48, 64, 80, 96, 112, 126, 127]
    for e in engs:
        nm = os.path.basename(e)[:10]
        f1, f2 = freqs(e, note, s1, s2)
        for rate in (40, 64):
            def two(b):
                p = pat(0, s1, s2, l2=127, l2rate=rate, l2shape=1); p[L2_TRIG] = b
                t, I = itrack(tone(e, p, note, 3.0), f1, f2)
                m2 = lambda q, t, d=(0, 0): 16 * np.maximum(0, tri(q[0] + t / q[1]))
                q2 = fit_phase(t, I, m2)
                p = pat(0, 64, 64); p[67] = rate; p[68] = 1; p[69] = 0; p[70] = 0; p[71] = 64; p[72] = 0; p[73] = b; p[75] = 80
                y = tone(e, p, note, 3.0)
                f = np.diff(np.unwrap(np.angle(hilbert(y)))) * FS / 2 / np.pi; k = 1024; n = len(f) // k
                tt = (np.arange(n) * k + k / 2) / FS; lf = np.log2([f[i * k:(i + 1) * k].mean() for i in range(n)])
                m1 = lambda q, t, d=(0, 0, 0, 0): q[2] + q[3] * tri(q[0] + t / q[1])
                q1 = fit_phase(tt[2:-2], lf[2:-2], m1)
                return [(q2[0] - T0 / q2[1]) % 1, q2[1], (q1[0] - T0 / q1[1]) % 1, q1[1]]
            r = pmap(two, vals)
            print('%s rate %d: start phase at the note-on (cycles) per trigger byte, LFO 2 / LFO 1 / (B - 2) / 128; '
                  'periods %.3f / %.3f s' % (nm, rate, np.median([x[1] for x in r]), np.median([x[3] for x in r])))
            print('  ' + '  '.join('%d: %.3f/%.3f/%.3f' % (b, x[0], x[2], ((b - 2) / 128) % 1) for b, x in zip(vals, r)))


if __name__ == '__main__':
    if sys.argv[1] == 'shape':
        shape([a if a != 'ref' else os.environ.get('MLAB_REFENG', os.path.join(mlab.ROOT, 'work', 'ref_engine.sh')) for a in sys.argv[2:]]); sys.exit(0)
    what = sys.argv[1]
    args = [a for a in sys.argv[2:] if not a.startswith('--')]
    engs = args or [os.environ['MLAB_REFENG'], mlab.CLN]
    if what == 'index': index(engs, '--write' in sys.argv)
    elif what == 'lfo': lfo(engs)
    elif what == 'lines': lines(engs)
    elif what == 'bands': bands(engs)
    elif what == 'trig': trig(engs)

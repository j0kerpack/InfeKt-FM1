# SPDX-License-Identifier: GPL-3.0-only
"""v6load.py: when the 6-voice state (synth.c v6_on, V6_LOAD; PROVENANCE.md 9g) sets in, and osc 2's taps in it, read
on the reference as a black box (its audio alone, MLAB_REFENG; MLAB_REFENG to point
elsewhere).

The method (as v6.py): one audible voice (key KEY, velocity 127, velocity -> amp 127, unison off, chorus and send 0)
held while k silent companions (keys 30.., velocity 1: -95 dB) are held too; the mean change of its 6.3-12.7 kHz
third-octave bands against k = 0 marks the state (|change| > 0.12 dB; the state moves them 0.4-2.3 dB). The voices
on when it first moves are the threshold of that patch variant.
    python3 v6load.py thr BASE.raw [ENGINE]   the thresholds of the variants below on a base patch (BASE.raw: the
                                              readings were made on a test patch, a player's patch, not in the repo,
                                              and on the init patch: BASE "init") -> v6load_<base>.json
    python3 v6load.py fit JSON...             the units: a voice's cost by its features, the part's fixed costs, the
                                              threshold; the linear program with the largest relative margin that
                                              puts every threshold read where it was read (6 voices: the count alone)
    python3 v6load.py taps [ENGINE]           osc 2 alone (init, osc balance 127, semitone 0 and +7) in the state, keys
                                              36-72: the third-octave difference engine - reference, 2-20 kHz
The readings (PROVENANCE 9g): 37 variants on a test patch and the init patch, and dev131 (test material) to check.

1.19.23 (the model in synth.c v6_on now; PROVENANCE 9g):
    python3 v6load.py onsets BANK OUT.json [ENGINE]   the onsets of the variants of design(): the init patch and its
                                              analog / analog + osc 2 bases, factory patch A 18 (BANK: the folder holding
                                              factory_*_A_001-128/ and _B_; the 256-byte patches) and its reduced bases,
                                              one feature at a time on and off, 15 factory patches with each feature they
                                              have off, all 256 factory patches as stored, unison
                                              1-3. Read on the 6.3-12.7 kHz bands and on their tilt against 0.9-2.6 kHz: the onset is the largest step that persists (0.12 dB
                                              at least); a reading is clear when that step is twice any other step
    python3 v6load.py fit2 BANK OUT.json...    the units (synth.c V6_*): the linear program with the least total
                                              violation at a 2 % margin; prints each reading against the new and the
                                              earlier model and the counts exact / one step off / more

1.27.21:
    python3 v6load.py modes INIT.raw [ENGINE]  the init patch (INIT.raw: the 256-byte init patch) with filter 1 in
                                              mode 0 / 4 / 5 / 6 / 7, 0-7 silent companions: the onset (voices on) on
                                              the 6.3-12.7 kHz bands and on their tilt, as onsets() reads it"""
import os, sys, json
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
import mlab

FS, BLOCK, PB = mlab.FS, mlab.BLOCK, mlab.PB
REFENG = os.environ['MLAB_REFENG']
KEY = int(os.environ.get('KEY', '48'))
# the variants (byte: value) and the features they have for the fit (per voice: o2 osc 2 heard, r1 routing 1, sat,
# mtx a voice's source in the matrix, an the analog modes, noise, ring, o3; per part: rv the reverb modes 2-4, eq, ph)
VAR = {'A': {}, 'B': {112: 0}, 'C': {53: 0}, 'D': {53: 0, 112: 0}, 'E': {33: 0}, 'F': {51: 5}, 'G': {33: 0, 53: 0, 112: 0},
       'H': {33: 0, 53: 0}, 'J': {33: 0, 112: 0}, 'K': {51: 5, 33: 0, 53: 0, 112: 0}, 'L': {51: 5, 53: 0, 112: 0},
       'P': {PB + 92: 64, PB + 96: 64, PB + 97: 0}, 'Q': {112: 0, 49: 1}, 'S': {51: 7, 33: 0, 53: 0, 112: 0},
       'nomtx': {PB + 64: 0, PB + 67: 0, PB + 72: 0}, 'nomtx_b': {PB + 64: 0, PB + 67: 0, PB + 72: 0, 112: 0},
       'src1': {PB + 72: 1}, 'src24': {PB + 72: 24}, 'L_noeq': {51: 5, 53: 0, 112: 0, PB + 92: 64, PB + 96: 64, PB + 97: 0},
       'noise': {112: 0, 37: 64}, 'ring': {112: 0, 38: 64}, 'o3': {112: 0, PB + 41: 2, PB + 42: 100},
       'ph': {112: 0, PB + 85: 64}, 'ph_noeq': {112: 0, PB + 85: 64, PB + 92: 64, PB + 96: 64, PB + 97: 0},
       'rt3': {112: 0, 53: 3}, 'm6': {112: 0, 51: 6}}
VAR_INIT = {'I0': {}, 'I_rv': {112: 2}, 'I_rvmid': {112: 2, PB + 92: 116}, 'I_an_rv': {51: 5, 112: 2}, 'I_m6': {51: 6},
            'I_rt3': {53: 3}, 'I_o2rt1_rv': {33: 64, 53: 1, 112: 2}}


def base(path):
    p = mlab.init_preset() if path == 'init' else bytearray(open(path, 'rb').read())
    p[mlab.CHORUS_MIX] = 0; p[mlab.FX_SEND] = 0; p[PB + 60] = 127; p[97] = 0
    return p


def thirds(x, segs):
    nf = 8192; f = np.fft.rfftfreq(nf, 1 / FS); w = np.hanning(nf); P = 0
    for a, b in segs:
        s = x[a:b]; k = max(1, (len(s) - nf) // (nf // 2) + 1)
        P = P + sum(np.abs(np.fft.rfft(s[i * nf // 2:i * nf // 2 + nf, c] * w)) ** 2 for i in range(k) for c in (0, 1)) / k
    C = 1000 * 2 ** (np.arange(-17, 14) / 3)
    return C, 10 * np.log10(np.array([P[(f >= c * 2 ** (-1 / 6)) & (f < c * 2 ** (1 / 6))].sum() for c in C]) + 1e-30)


def events(k, reps=6, on=1.6, off=4.0):
    ev, sl, t = [], [], 0
    for _ in range(reps):
        ev += [('on', 30 + j, 1) for j in range(k)] + [('run', 2), ('on', KEY, 127), ('run', mlab.units(on))]
        sl.append((t + 2 * BLOCK + int(0.25 * FS), t + (2 + mlab.units(on)) * BLOCK))
        ev += [('off', KEY)] + [('off', 30 + j) for j in range(k)] + [('run', mlab.units(off))]
        t += (2 + mlab.units(on) + mlab.units(off)) * BLOCK
    return ev, sl


def thr(path, eng, ks=range(0, 8)):
    V = VAR_INIT if path == 'init' else VAR
    jobs, keys = [], []
    for nm, mods in V.items():
        p = base(path)
        for b, v in mods.items(): p[b] = v
        for k in ks:
            ev, sl = events(k); jobs.append((p, ev)); keys.append((nm, k, sl))
    xs = mlab.render_many(eng, jobs, workers=4)
    T = {}
    for (nm, k, sl), x in zip(keys, xs): C, T[(nm, k)] = thirds(x, sl)
    hb = (C >= 6000) & (C < 13000); out = {}
    for nm in V:
        d = [float((T[(nm, k)] - T[(nm, 0)])[hb].mean()) for k in ks]
        t = next((k + 1 for k, x in zip(ks, d) if k and abs(x) > 0.12), None)
        out[nm] = {'mods': {str(b): v for b, v in V[nm].items()}, 'delta': d, 'thr': t}
        print('%-10s thr %s  ' % (nm, t) + ' '.join('%d:%+.2f' % (k, x) for k, x in zip(ks, d)), flush=True)
    return out


def feats(p):
    """the features of a patch as v6_on reads them (per voice, per part)"""
    an = p[51] in (5, 7)
    return {'o2': p[33] > 0 or p[38] > 0, 'r1': p[53] == 1, 'sat': p[49] > 0, 'noise': p[37] > 0, 'ring': p[38] > 0,
            'o3': p[PB + 41] > 0, 'mtx': any(p[PB + s] >= 19 for s in (64, 67, 72, 103, 106, 109)), 'an': an,
            'rv': 2 <= p[112] <= 4, 'eq': p[PB + 92] != 64 or p[PB + 95] != 64 or p[PB + 96] != 64 or p[PB + 97] > 0,
            'ph': p[PB + 85] > 0}


def fit(files):
    from scipy.optimize import linprog
    PV = ['b', 'o2', 'r1', 'sat', 'mtx', 'an']; FX = ['rv', 'eq']
    names = PV + FX
    A, bb = [], []
    for fn in files:
        J = json.load(open(fn)); bp = J.pop('_base')
        for nm, r in J.items():
            if r['thr'] is None or r['mods'].get('51') == 6 or r['mods'].get('53') == 3: continue
            if any(r['mods'].get(k) for k in ('37', '38', str(PB + 41), str(PB + 85))): continue   # (one reading each)
            p = base(bp)
            for b, v in r['mods'].items(): p[int(b)] = v
            f = feats(p); f['b'] = True
            def row(n): return np.array([n * f[k] if k in PV else float(f[k]) for k in names])
            t = r['thr']
            A.append(np.r_[row(t - 1), 1]); bb.append(1)                 # load(t - 1) <= 1 - m
            if t < 6: A.append(np.r_[-row(t), 1]); bb.append(-1)           # load(t) >= 1 + m
    A.append(np.r_[np.zeros(len(names)), 1]); bb.append(0.05)
    r = linprog(-np.r_[np.zeros(len(names)), 1], A_ub=np.array(A), b_ub=bb, bounds=[(0, None)] * len(names) + [(None, None)])
    u = r.x[0] / 3
    print('margin %.4f; in units of b / 3 (threshold %.2f): ' % (r.x[-1], 1 / u) + ', '.join('%s %.2f' % (k, x / u) for k, x in zip(names, r.x)))


def taps(eng):
    jobs, keys = [], []
    for key in (36, 48, 60, 72):
        global KEY
        KEY = key
        for semi in (64, 71):
            p = base('init'); p[33] = 127; p[25] = semi
            ev, sl = events(5, reps=6)
            for e in (REFENG, eng): jobs.append((p, ev)); keys.append((key, semi, e, sl))
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(4) as ex:
        xs = list(ex.map(lambda kj: mlab.render(kj[0][2], *kj[1]), zip(keys, jobs)))
    T = {}
    for (key, semi, e, sl), x in zip(keys, xs): C, T[(key, semi, e)] = thirds(x, sl)
    s = C >= 2000
    print('key semi  ' + ' '.join('%6.0f' % c for c in C[s]))
    for key in (36, 48, 60, 72):
        for semi in (64, 71):
            r, e = T[(key, semi, REFENG)], T[(key, semi, eng)]
            m = (r > r.max() - 60) & (C >= 2000) & (C < 4000)   # (aligned on 2-4 kHz: the shape above)
            d = e - r - np.mean((e - r)[m])
            print('%3d %4d  ' % (key, semi - 64) + ' '.join('%+6.2f' % x for x in d[s]))


# ---- 1.19.23: the onsets on many patches, the refit
EQ0 = {PB + 92: 64, PB + 95: 64, PB + 96: 64, PB + 97: 0}
ON = {'sh1_0': {17: 0}, 'sh1_32': {17: 32}, 'sh1_96': {17: 96}, 'sh1_127': {17: 127}, 'sh1_64': {17: 64},
      'sh2_0': {22: 0}, 'sh2_32': {22: 32}, 'sh2_127': {22: 127}, 'o2_127': {33: 127}, 'sub': {34: 64}, 'noise': {37: 64},
      'ring': {38: 64}, 'sync': {28: 1}, 'fm': {27: 64}, 'fmm1': {PB + 34: 1, 27: 64}, 'fmm3': {PB + 34: 3, 27: 64},
      'o3m1': {PB + 41: 1, PB + 42: 100}, 'o3m2': {PB + 41: 2, PB + 42: 100}, 'o3m3': {PB + 41: 3, PB + 42: 100},
      'o3m10': {PB + 41: 10, PB + 42: 100}, 'sat1': {49: 1}, 'sat5': {49: 5}, 'sat8': {49: 8}, 'sat11': {49: 11},
      'f1m1': {51: 1}, 'f1m2': {51: 2}, 'f1m3': {51: 3}, 'f1m4': {51: 4}, 'f1m5': {51: 5}, 'f1m7': {51: 7},
      'f2m1': {52: 1}, 'f2m2': {52: 2}, 'rt1': {53: 1}, 'rt2': {53: 2}, 'rt3': {53: 3},
      'l1osc': {74: 80}, 'l1pw': {76: 90}, 'l2cut': {88: 90}, 'l3': {PB + 11: 1, PB + 12: 60},
      'mx_vel': {PB + 64: 24, PB + 65: 24, PB + 66: 90}, 'mx_env': {PB + 64: 19, PB + 65: 24, PB + 66: 90},
      'mx_lfo': {PB + 64: 21, PB + 65: 24, PB + 66: 90}, 'mx_key': {PB + 64: 26, PB + 65: 24, PB + 66: 90},
      'mx_const': {PB + 64: 27, PB + 65: 24, PB + 66: 90}, 'mx_bend': {PB + 64: 1, PB + 65: 24, PB + 66: 90},
      'mx_cc': {PB + 64: 3, PB + 65: 24, PB + 66: 90}, 'mx_vel_nodest': {PB + 64: 24, PB + 65: 0, PB + 66: 64},
      'mx_vel2': {PB + 64: 24, PB + 65: 24, PB + 66: 90, PB + 103: 24, PB + 104: 24, PB + 105: 90},
      'mx_vel3': {PB + 64: 24, PB + 65: 24, PB + 66: 90, PB + 103: 24, PB + 104: 24, PB + 105: 90, PB + 106: 19, PB + 107: 22, PB + 108: 90},
      'mx_vel2b': {PB + 64: 24, PB + 65: 24, PB + 66: 90, PB + 67: 19, PB + 68: 22, PB + 69: 90},
      'eq': {PB + 96: 90}, 'eqboost': {PB + 97: 64}, 'ch': {105: 64}, 'ch20': {105: 20}, 'ph': {PB + 85: 64},
      'dist3': {PB + 100: 3, PB + 101: 64}, 'dist9': {PB + 100: 9, PB + 101: 64}, 'dl1': {112: 1, 113: 70},
      'dl1_s0': {112: 1, 113: 0}, 'rv2': {112: 2, 113: 70}, 'rv3': {112: 3, 113: 70}, 'rv4': {112: 4, 113: 70},
      'fx5': {112: 5, 113: 70}, 'fx7': {112: 7, 113: 70}}
SLOTS = ((64, (65,)), (67, (68, 70)), (72, (73, 75, 77)), (103, (104,)), (106, (107,)), (109, (110,)))
FAC = ['A:18', 'A:27', 'A:36', 'A:45', 'A:54', 'A:72', 'A:81', 'A:108', 'B:25', 'B:34', 'B:70', 'B:88', 'A:120', 'A:121', 'B:12']


def load2(bank, b):
    if b == 'init': return mlab.init_preset()
    a, n = b.split(':'); d = [x for x in os.listdir(bank) if x.endswith('_%s_001-128' % a)][0]
    return bytearray(open(os.path.join(bank, d, '%03d.raw' % int(n)), 'rb').read())


def prep(bank, b, mods, uni=0):
    p = load2(bank, b); p[PB + 60] = 127; p[97] = uni; p[94] = 0; p[PB + 1] = 0   # (velocity -> amp, poly, no arp)
    for k, v in mods.items(): p[int(k)] = v
    return p


def offs(p):
    o = {}
    if p[PB + 41]: o['o3'] = {PB + 41: 0}
    if p[PB + 92] != 64 or p[PB + 95] != 64 or p[PB + 96] != 64 or p[PB + 97]: o['eq'] = dict(EQ0)
    if p[112] and p[113]: o['send'] = {113: 0}
    if p[105]: o['ch'] = {105: 0}
    if p[PB + 85]: o['ph'] = {PB + 85: 0}
    if p[PB + 100]: o['dist'] = {PB + 100: 0}
    vs = [s for s, _ in SLOTS if p[PB + s] >= 19]
    if vs: o['mtx'] = {PB + s: 0 for s in vs}
    if len(vs) > 1:
        for s in vs: o['mtx%d' % s] = {PB + s: 0}
    if p[17] not in (0, 64, 127): o['sh1'] = {17: 64}
    if p[33] or p[38]: o['o2'] = {33: 0, 38: 0}
    for nm, b in (('sub', 34), ('noise', 37), ('ring', 38), ('sat', 49), ('rt', 53), ('sync', 28), ('fm', 27)):
        if p[b]: o[nm] = {b: 0}
    if p[51] in (5, 7): o['an'] = {51: 0}
    return o


def design(bank):
    I = {113: 0, 105: 0}; IA = {**I, 51: 5}; IAO = {**IA, 33: 64}; K5 = {**EQ0, PB + 41: 0, 113: 0}; c0 = {**K5, 105: 0}
    v = {}
    for bn, b, m in (('I', 'init', I), ('IA', 'init', IA)):
        v[bn] = (b, m, 0)
        for f in ('o3m1', 'o3m2', 'eq', 'dl1', 'ch', 'mx_vel', 'mx_vel2', 'mx_vel3', 'sh1_32', 'noise', 'ring', 'sat1', 'rt1', 'ph', 'rv2', 'f1m4'):
            v[bn + '+' + f] = (b, {**m, **ON[f]}, 0)
    for bn, b, m in (('IAO', 'init', IAO), ('K5', 'A:18', K5)):
        v[bn] = (b, m, 0)
        for f, fm in ON.items(): v[bn + '+' + f] = (b, {**m, **fm}, 0)
    two = lambda *f: {k: x for g in f for k, x in ON[g].items()}
    for an, am in {'': {}, 'o3m1': ON['o3m1'], 'o3m2': ON['o3m2'], 'eq': ON['eq'], 'dl1': ON['dl1'], 'ch': ON['ch'],
                   'ch20': ON['ch20'], 'o3eq': two('o3m1', 'eq'), 'o3dl': two('o3m1', 'dl1'), 'o3ch': two('o3m1', 'ch'),
                   'eqdl': two('eq', 'dl1'), 'eqch': two('eq', 'ch'), 'dlch': two('dl1', 'ch'), 'ph': ON['ph'],
                   'dist3': ON['dist3'], 'rv2': ON['rv2'], 'noise': ON['noise'], 'sat8': ON['sat8'], 'f1m5': ON['f1m5'],
                   'sh1_64': ON['sh1_64'], 'sh1_0': ON['sh1_0'], 'o2off': {33: 0}, 'd22to24': {PB + 65: 24},
                   'd22to9': {PB + 65: 9}, 'd22to20': {PB + 65: 20}, 's1off': {PB + 64: 0}, 's6off': {PB + 109: 0},
                   'l3off': {PB + 12: 0}, 'sh1_64o3': two('sh1_64', 'o3m1')}.items():
        v['Kc0+' + an] = ('A:18', {**c0, **am}, 0)
    for u in (1, 2, 3):
        for bn, b, m in (('K', 'A:18', {}), ('K5', 'A:18', K5), ('Kc0', 'A:18', c0), ('IAO', 'init', IAO), ('I', 'init', I)):
            v['%s/u%d' % (bn, u)] = (b, m, u)
    for P in FAC:
        p = load2(bank, P); v[P] = (P, {}, 0)
        for nm, mods in offs(p).items(): v[P + '-' + nm] = (P, mods, 0)
        if p[97]: v[P + '/uni'] = (P, {}, p[97])
    for b in 'AB':                       # (every factory patch as stored: unison off, poly, no arpeggiator)
        for i in range(128): v.setdefault('%s:%d' % (b, i), ('%s:%d' % (b, i), {}, 0))
    return v


def onset(m):
    best = (None, 0.)
    for k in range(1, len(m)):
        s = m[k] - m[k - 1]; g = np.sign(s)
        pers = min(g * (m[j] - m[k - 1]) for j in range(k, len(m)))
        if abs(s) >= 0.12 and pers >= 0.12 and abs(s) > abs(best[1]): best = (k, s)
    return best


def onsets(bank, eng, reps=4, kmax=5):
    from concurrent.futures import ThreadPoolExecutor
    V = design(bank); jobs = []
    for nm, (b, mods, uni) in V.items():
        p = prep(bank, b, mods, uni); n = uni + 1 if uni else 1
        for k in range(kmax + 1):
            if (k + 1) * n <= max(8, n):
                ev, sl = events(k, reps=reps); jobs.append((nm, k, n, p, ev, sl))
    def one(j): return thirds(mlab.render(eng, j[3], j[4]), j[5])   # (the bands only: renders are not kept)
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(one, jobs))
    C = R[0][0]; hb = (C >= 6000) & (C < 13000); md = (C >= 900) & (C < 2600); T = {}
    for (nm, k, n, *_), (_, t) in zip(jobs, R): T.setdefault(nm, {})[k] = (n, t)
    out = {}
    for nm, (b, mods, uni) in V.items():
        ks = sorted(T[nm]); n = T[nm][ks[0]][0]; D = {k: T[nm][k][1] - T[nm][0][1] for k in ks}
        h = [D[k][hb].mean() for k in ks]; t = [D[k][hb].mean() - D[k][md].mean() for k in ks]
        (kh, sh), (kt, st) = onset(h), onset(t)
        k, s = (kt, st) if abs(st) >= abs(sh) else (kh, sh)
        other = max([abs(m[j] - m[j - 1]) for m in (h, t) for j in range(1, len(m)) if j != k] + [0])
        thr = (ks[k] + 1) * n if k is not None else None
        out[nm] = {'base': b, 'mods': {str(a): x for a, x in mods.items()}, 'uni': uni, 'vpk': n, 'thr': thr,
                   'clear': bool(thr is None and other < 0.12 or abs(s) >= 2 * other), 'hb': [float(x) for x in h],
                   'tilt': [float(x) for x in t]}
        print('%-20s %-4s %s' % (nm, thr, 'ok' if out[nm]['clear'] else 'unclear'), flush=True)
    return out


def feats2(p):
    vs = [(s, d) for s, d in SLOTS if p[PB + s] >= 19]
    return {'b': 1, 'an': p[51] in (4, 5, 7), 'o2': p[33] > 0, 'o3': p[PB + 41] > 0, 'sh1w': p[17] < 64, 'noise': p[37] > 0,
            'sat': p[49] > 0, 'r1': p[53] == 1, 'ring': p[38] > 0, 'mx22': any(p[PB + x] == 22 for s, d in vs for x in d),
            'mx3': len(vs) >= 3, 'rv': 2 <= p[112] <= 4 and p[113] > 0, 'dl': p[112] == 1 and p[113] > 0, 'ch': p[105] > 0,
            'ph': p[PB + 85] > 0, 'eqn': (p[PB + 92] != 64) + (p[PB + 95] != 64) + (p[PB + 96] != 64) + (p[PB + 97] > 0),
            'never': p[51] == 6 or p[53] == 3}
PV2 = ['b', 'an', 'o2', 'o3', 'sh1w', 'noise', 'sat', 'r1', 'ring', 'mx22', 'mx3']; PF2 = ['rv', 'dl', 'ch', 'ph', 'eqn']


def fit2(bank, files):
    from scipy.optimize import linprog
    names = PV2 + PF2
    row = lambda f, n: np.array([n * float(f[k]) for k in PV2] + [float(f[k]) for k in PF2])
    D = []
    for fn in files:
        for nm, r in json.load(open(fn)).items():
            if not r['clear'] or (r['thr'] is None and r['vpk'] == 1): continue
            f = feats2(prep(bank, r['base'], {int(k): v for k, v in r['mods'].items()}, r['uni']))
            D.append((nm, f, r['thr'] if r['thr'] is not None else r['vpk'], r['vpk']))
    A = []
    for nm, f, t, n in D:
        if f['never']: continue
        if t - n >= 1: A.append((row(f, t - n), 1))
        if t < 6: A.append((-row(f, t), -1))
    M = np.array([a for a, _ in A]); bb = np.array([b for _, b in A]) - 0.02; m = len(A)
    r = linprog(np.r_[np.zeros(len(names)), np.ones(m)], A_ub=np.c_[M, -np.eye(m)], b_ub=bb, bounds=[(0, None)] * (len(names) + m))
    w = r.x[:len(names)]; u = w[0] / 3
    print('total violation %.3f; units (a voice 3): ' % r.fun + ', '.join('%s %.2f' % (k, x / u) for k, x in zip(names, w)) +
          '; threshold %.2f' % (1 / u))
    def pred(f, n, old=False):
        if f['never']: return None
        for v in range(n, 64, n):
            if v >= 6: return v
            if old:
                c = 3 + 7 * f['an57'] + 2 * f['o2r'] + 2 * f['r1'] + 2 * f['sat'] + 2 * f['noise'] + 2 * f['ring'] + 2 * f['o3'] + 2 * f['mtxo']
                if v * c + 13 * f['rvo'] + 8 * (f['eqn'] > 0) + 10 * f['ph'] >= 54.5: return v
            elif row(f, v) @ w >= 1: return v
    st = {'new': [0, 0, 0], 'old': [0, 0, 0]}
    for nm, f, t, n in D:
        r0 = [json.load(open(fn)) for fn in files]; r0 = [x[nm] for x in r0 if nm in x][0]
        p = prep(bank, r0['base'], {int(k): v for k, v in r0['mods'].items()}, r0['uni'])
        g = dict(f, an57=p[51] in (5, 7), o2r=p[33] > 0 or p[38] > 0, mtxo=any(p[PB + s] >= 19 for s, _ in SLOTS), rvo=2 <= p[112] <= 4)
        t = None if f['never'] else t
        a, o = pred(f, n), pred(g, n, True)
        for key, x in (('new', a), ('old', o)):
            st[key][0 if x == t else 1 if x is not None and t is not None and abs(x - t) <= n else 2] += 1
        print('%-22s read %-4s new %-4s earlier %-4s' % (nm, t, a, o))
    print('exact / one step off / more:', st)


def modes(initf, eng, reps=3):
    from concurrent.futures import ThreadPoolExecutor
    jobs = []
    for m in (0, 4, 5, 6, 7):
        p = bytearray(open(initf, 'rb').read()); p[PB + 60] = 127; p[97] = 0; p[94] = 0; p[PB + 1] = 0
        p[113] = 0; p[105] = 0; p[51] = m
        for k in range(8):
            ev, sl = events(k, reps=reps); jobs.append((m, k, p, ev, sl))
    with ThreadPoolExecutor(4) as ex: R = list(ex.map(lambda j: thirds(mlab.render(eng, j[2], j[3]), j[4]), jobs))
    C = R[0][0]; hb = (C >= 6000) & (C < 13000); md = (C >= 900) & (C < 2600); T = {}
    for (m, k, *_), (_, t) in zip(jobs, R): T.setdefault(m, {})[k] = t
    for m, D in T.items():
        h = [(D[k] - D[0])[hb].mean() for k in sorted(D)]; t = [(D[k] - D[0])[hb].mean() - (D[k] - D[0])[md].mean() for k in sorted(D)]
        (kh, sh), (kt, st) = onset(h), onset(t)
        k = kt if abs(st) >= abs(sh) else kh
        print('mode %d: onset at %s voices   bands %s   tilt %s' % (m, None if k is None else k + 1,
              ' '.join('%+.2f' % x for x in h), ' '.join('%+.2f' % x for x in t)))


if __name__ == '__main__':
    if sys.argv[1] == 'modes':
        modes(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else REFENG); sys.exit(0)
    if sys.argv[1] == 'onsets':
        json.dump(onsets(sys.argv[2], sys.argv[4] if len(sys.argv) > 4 else REFENG), open(sys.argv[3], 'w'), indent=1)
    elif sys.argv[1] == 'fit2':
        fit2(sys.argv[2], sys.argv[3:])
    elif sys.argv[1] == 'thr':
        o = thr(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else REFENG); o['_base'] = sys.argv[2]
        json.dump(o, open(os.path.join(HERE, 'v6load_%s.json' % os.path.basename(sys.argv[2]).split('.')[0]), 'w'), indent=1)
    elif sys.argv[1] == 'fit':
        fit(sys.argv[2:])
    elif sys.argv[1] == 'taps':
        taps(sys.argv[2] if len(sys.argv) > 2 else mlab.CLN)

import numpy as np, sys
from dev import *
from scipy.signal import freqz
r3 = np.sqrt(3)
def inv_peaks(name):
    a = []; c = []
    for s in [7] + list(range(3000, 3011)):
        _, pn, pc = SKETCH[name](np.random.default_rng(s), parts=True); a.append(1 / pn); c.append(1 / pc)
    return np.mean(a), np.mean(c)
def gain_at(st, fs, f):
    h = 1.
    for q in st:
        b, a = zdf_ba(q[0], q[1], q[2], fs); h *= abs(freqz(b, a, [f], fs=fs)[1][0])
    return h
def snare(name, f0, f1, bdec, ndec, lo, hi, nl, click, drive, full, kk=None, ckpath='same', top=None):
    fs = FS if full else FS / 2
    ip, ic = inv_peaks(name)
    (fa, qa), (fb, qb) = bp4_pairs(lo, hi)
    st = [(fa, qa, 'hp'), (min(fb, top or 1e9), qb, 'lp')]
    fc = np.sqrt(lo * hi)
    bb = butter(2, [lo, hi], 'bandpass', fs=FS, output='sos')
    from scipy.signal import sosfreqz
    gb = abs(sosfreqz(bb, [fc], fs=FS)[1][0])
    gn = gb / gain_at(st, fs, fc)
    gh = abs(sosfreqz(butter(2, 3000, 'highpass', fs=FS, output='sos'), [6000], fs=FS)[1][0]) / gain_at(st, fs, 6000)
    P = dict(full=full, A0=1.0, f1=f1, sw=f0 / f1 - 1, tsw=6.9078 * .010, tb=6.9078 * bdec,
             B0=nl * r3 * ip * gn, tn=6.9078 * ndec, C0=click * r3 * ic * gh, tc=6.9078 * .0015,
             st=st, k=kk or {2.4: 2.105, 4.5: 3.835}[drive], gn=1.)
    return P
def clap(name, centre, width, gaps, burst, tail, tl, hpf, drive, full, kk=None, hpm='hp'):
    fs = FS if full else FS / 2
    lo, hi = centre / width, centre * width
    (fa, qa), (fb, qb) = bp4_pairs(lo, hi)
    st = [(fa, qa, 'hp'), (fb, qb, 'lp')] + ([(hpf, 0.7071, hpm)] if hpm else [])
    from scipy.signal import sosfreqz
    gb = abs(sosfreqz(butter(2, [lo, hi], 'bandpass', fs=FS, output='sos'), [centre], fs=FS)[1][0]) * abs(sosfreqz(butter(2, hpf, 'highpass', fs=FS, output='sos'), [centre], fs=FS)[1][0])
    gn = gb / gain_at(st, fs, centre)
    P = dict(full=full, B0=tl * r3 * gn, bt=gaps[-1], tn=6.9078 * tail, tc=6.9078 * burst,
             bursts=[(g, (1.0 if g == gaps[-1] else 0.8) * r3 * gn) for g in gaps], st=st,
             k=kk or {1.5: 1.52, 2.2: 1.96}[drive])
    return P
def kick(full=False, kk=2.185, st=None):
    return dict(full=full, A0=1.0, f1=48., sw=220 / 48 - 1, tsw=6.9078 * .028, tb=6.9078 * .16,
                C0=0.3 * r3, tc=6.9078 * .002, st=st or [(2000, 0.7071, 'hp')], k=kk, fade=(0.29, 0.06))
def report(name, P, tag):
    T = sketch_set(name); D = dev_set(P)
    a = stats(T); b = stats(D)
    sm, sw, ee, d = dist(b, a)
    a12 = stats(T, int(.012 * FS)); b12 = stats(D, int(.012 * FS)); s12 = dist(b12, a12)
    tn = SKETCH[name](np.random.default_rng(7), nonoise=True) if name[:2] != 'cp' else None
    line = '%-7s %-28s bands mean %.2f worst %.1f dB | env %.2f dB | 12ms bands mean %.2f worst %.1f | len40 %.3f / %.3f s' % (
        name, tag, sm, sw, ee, s12[0], s12[1], np.mean([length40(x) for x in T[:4]]), np.mean([length40(x) for x in D[:4]]))
    if tn is not None:
        dn = dev(P, np.random.default_rng(1), nonoise=True)
        ts = (.003, .020, .050, .100) if name[:2] == 'bd' else (.003, .050)
        line += ' | pitch ' + ' '.join('%.0f/%.0f' % (pitch(tn, t), pitch(dn, t)) for t in ts)
    print(line); return d, a, b
if __name__ == '__main__':
    which = sys.argv[1:] or ['all']
    res = {}
    if 'all' in which or 'sd' in which:
        for full in (False, True):
            res['brt', full] = report('sd-brt', snare('sd-brt', 360, 210, .055, .110, 3000, 12000, 1.3, 0.7, 2.4, full), 'full' if full else 'half')
        for full in (False, True):
            res['hrd', full] = report('sd-hrd', snare('sd-hrd', 280, 170, .045, .085, 700, 6000, 1.5, 0.6, 4.5, full), 'full' if full else 'half')
    if 'all' in which or 'cp' in which:
        for full in (False, True):
          for hpm in (None, 'hp1', 'hp'):
            tg = ('full ' if full else 'half ') + str(hpm)
            res['cl1', full, hpm] = report('cp-cl1', clap('cp-cl1', 1400, 1.6, [0, .010, .021, .031], .004, .090, .55, 600, 1.5, full, hpm=hpm), tg)
            res['cl3', full, hpm] = report('cp-cl3', clap('cp-cl3', 2300, 1.5, [0, .008, .017], .003, .060, .45, 1100, 2.2, full, hpm=hpm), tg)
    if 'all' in which or 'bd' in which:
        for full in (False, True):
            res['kik', full] = report('bd-kik', kick(full), 'full' if full else 'half')
    np.save('step1_res.npy', {k: (v[0], v[1][0], v[2][0], v[1][1], v[2][1]) for k, v in res.items()}, allow_pickle=True)
    for k, v in res.items(): print(k, ' '.join('%5.1f' % x for x in v[0]))
    print('cent', ' '.join('%5.0f' % c for c in CENT))

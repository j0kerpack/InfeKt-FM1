# SPDX-License-Identifier: GPL-3.0-only
"""nc_fm.py TAG=ENGINE ...: the noise FM of osc 2 (FM mode 3) against the noise colour. Osc 2 alone, a sine, a small
FM amount: the sidebands' density at the offset d from the carrier is the modulating noise's density / d^2 times the
carrier's power, so the sidebands times d^2 re the carrier read the modulator's spectrum (both sides averaged; bands of
1/3 octave in d). Key 96 (2093 Hz) and key 108 (4186 Hz), amount AMT (4), SEC (20) s. Writes OUT/fm.json."""
from common import *
AMT, SEC = int(os.environ.get('AMT', '4')), float(os.environ.get('SEC', '20'))
COLS = [int(c) for c in os.environ.get('COLS', '0,8,16,24,32,40,48,56,60,63,64,65,68,72,80,88,96,104,112,120,127').split(',')]
KEYS = [int(c) for c in os.environ.get('KEYS', '96,108').split(',')]
OFFS = 62.5 * 2 ** (np.arange(0, 25) / 3)


def fmpatch(col, amt=AMT, shape=0):
    return patch(vol=0, col=col, extra={mm.OSC_VOL: 64, mm.OSC_BAL: 127, 22: shape, 24: 0, 25: 64, 26: 0, 27: amt, PB + 34: 3})


def side(x, f0):
    """per offset band: 10 log10 (density x d^2 / carrier power), both sidebands' mean where both exist; the carrier's dB"""
    f, P = signal.welch(x, FS, 'hann', 32768, 16384)
    df = f[1] - f[0]
    car = P[np.abs(f - f0) < 12 * df].sum() * df
    d = f - f0; out = []
    for o in OFFS:
        v = []
        for s in (1, -1):
            m = (s * d >= o * 2 ** (-1 / 6)) & (s * d < o * 2 ** (1 / 6)) & (f > 20) & (f < 21000) & (np.abs(d) > 12 * df)
            full = o * (2 ** (1 / 6) - 2 ** (-1 / 6)) / df
            if m.sum() > 0.9 * full - 1 and m.any(): v.append(np.mean(P[m] * d[m] ** 2) / car)
        out.append(float(db(np.mean(v))) if v else None)
    return out, float(db(car))


if __name__ == '__main__':
    E = [a.split('=', 1) for a in sys.argv[1:]]
    jobs = [(t, e, k, c) for k in KEYS for c in COLS for t, e in E]

    def one(j):
        t, e, k, c = j
        x = held(e, fmpatch(c), SEC, key=k)[:, 0]
        X = np.abs(np.fft.rfft(x[:1 << 18] * np.hanning(1 << 18)))
        f0 = np.argmax(X[100:]) + 100
        return side(x, f0 * FS / (1 << 18)) + (f0 * FS / (1 << 18),)
    R = pmap(one, jobs)
    o = dict(offsets=OFFS.tolist(), amount=AMT, colours=COLS, keys=KEYS, res={})
    for (t, e, k, c), (b, car, f0) in zip(jobs, R): o['res'].setdefault(t, {}).setdefault(str(k), {})[str(c)] = dict(bands=b, carrier=car, f0=f0)
    n = os.environ.get('NAME', 'fm')
    if os.path.exists(os.path.join(OUT, n + '.json')) and load(n)['colours'] == COLS and load(n)['keys'] == KEYS:   # (the engines kept)
        q = load(n); q['res'].update(o['res']); o = q
    save(n, o)
    k = str(KEYS[0]); i = [j for j, f in enumerate(OFFS) if f < 4100]       # (the summary: 62 Hz-4 kHz from the carrier)
    if 'ref' in o['res']:
        for t in o['res']:
            if t == 'ref': continue
            v = [(abs(a - b), c, OFFS[j]) for c in o['res'][t][k] for j in i
                 for a, b in ((o['res'][t][k][c]['bands'][j], o['res']['ref'][k][c]['bands'][j]),) if None not in (a, b)]
            print('amount %d key %s %s: largest %.1f dB (colour %s, %.0f Hz); from colour 24 up %.1f'
                  % ((AMT, k, t) + max(v) + (max(q[0] for q in v if int(q[1]) >= 24),)))

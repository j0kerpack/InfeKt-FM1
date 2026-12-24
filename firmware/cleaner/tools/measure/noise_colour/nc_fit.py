# SPDX-License-Identifier: GPL-3.0-only
"""nc_fit.py [TAG]: each colour's spectrum over colour 64's (OUT/psd_TAG.npz), fitted with one pole and one zero in z,
H = g (1 - q/z) / (1 - p/z), free p, q in (-1, 1): 1/6-octave bands 25 Hz - 21 kHz, weighted by their scatter
(1 / sqrt(bandwidth x time) and a 0.1 dB model floor). Writes OUT/fit_TAG.json: g_dc and g_hf in dB, p, q, the residual."""
from common import *
from scipy.optimize import least_squares
BANDS = 25.0 * 2 ** (np.arange(0, 60) / 6.0); BANDS = BANDS[BANDS < 21000]
f = np.fft.rfftfreq(NFFT, 1 / FS)
_W = None


def model(p, q, gdb, F=f):
    z = np.exp(-2j * np.pi * F / FS)
    return 10 ** (gdb / 10) * np.abs((1 - q * z) / (1 - p * z)) ** 2


def bandratio(P, P64, B=BANDS, frac=1 / 6): return db(band_power(f, P, B, frac) / band_power(f, P64, B, frac))


def fit(y, P64, sig):
    M64 = band_power(f, P64, BANDS, 1 / 6)

    def res(v):
        p, q = np.tanh(v[0]), np.tanh(v[1])
        m = model(p, q, 0.0)
        return (db(band_power(f, P64 * m, BANDS, 1 / 6) / M64) + v[2] - y) / sig
    best = None
    for p0, q0 in ((.95, -.5), (.6, -.5), (.1, -.5), (.98, .99), (.9, .95), (.5, .9), (-.3, .3), (.95, .5)):
        r = least_squares(res, [np.arctanh(p0), np.arctanh(q0), y[0]], loss='soft_l1')
        if best is None or r.cost < best.cost: best = r
    v = best.x; p, q = float(np.tanh(v[0])), float(np.tanh(v[1])); e = res(v) * sig
    dc = v[2] + 20 * np.log10(abs((1 - q) / (1 - p))); hf = v[2] + 20 * np.log10(abs((1 + q) / (1 + p)))
    return dict(p=p, q=q, g=float(v[2]), dc=float(dc), hf=float(hf), rms=float(np.sqrt(np.mean(e ** 2))),
                wrms=float(np.sqrt(np.mean((e / sig) ** 2))), max=float(np.abs(e).max()), at=float(BANDS[np.argmax(np.abs(e))]))


if __name__ == '__main__':
    tag = sys.argv[1] if len(sys.argv) > 1 else 'ref'
    d = np.load(os.path.join(OUT, 'psd_%s.npz' % tag)); cols = d['cols'].tolist(); P = d['P'].astype(float)
    P64 = P[cols.index(64)]
    sec = float(os.environ.get('SEC', '60'))
    sig = np.sqrt((4.34 / np.sqrt(BANDS * (2 ** (1 / 12) - 2 ** (-1 / 12)) * sec)) ** 2 * 1.33 + 0.1 ** 2)
    out = {}
    for c, S in zip(cols, P):
        if c == 64: continue
        out[c] = r = fit(bandratio(S, P64), P64, sig)
        fp = lambda x: (1 - x) / (1 + x) * FS / np.pi
        print('%3d p %+.4f q %+.4f (corner %7.0f zero %7.0f Hz) dc %+6.2f hf %+6.2f | rms %.2f (%.2f sigma) max %.2f @ %.0f'
              % (c, r['p'], r['q'], fp(r['p']), fp(r['q']), r['dc'], r['hf'], r['rms'], r['wrms'], r['max'], r['at']))
    save('fit_' + tag, out)

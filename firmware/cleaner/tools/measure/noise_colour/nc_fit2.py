# SPDX-License-Identifier: GPL-3.0-only
"""nc_fit2.py [TAG]: the colour as a one-pole filter that starts every block of 128 frames from rest (nc_block.py: what
the renders show). White noise in, so the blocks are independent and the mean spectrum is known in closed form: the mean
over the inputs m of |h truncated at the block's end|^2. Fitted: the pole p, the zero q, the gain; per colour, the spectrum
over colour 64's, 1/6-octave bands 25 Hz - 21 kHz as nc_fit.py. OUT/fit2_TAG.json"""
from nc_fit import *
from nc_fit import _W
N = 128
FC = np.concatenate([np.linspace(0, 1500, 60), np.geomspace(1550, FS / 2, 80)])


def spec(p, q, F=FC, n=N):
    """mean |H|^2 of (1 - q/z) / (1 - p/z), the state and the last input zero at each block's start"""
    z = np.exp(-2j * np.pi * F / FS)[:, None]
    L = np.arange(1, n + 1)[None]                       # samples left in the block, for the input at n - L
    r = p * z
    # sum_{j<L} h_j z^j, h_0 = 1, h_j = (p - q) p^(j-1)
    H = 1 + (p - q) * z * (1 - r ** (L - 1)) / (1 - r)
    return np.mean(np.abs(H) ** 2, axis=1)


def full(p, q): return np.interp(f, FC, spec(p, q))


def fit2(y, P64, sig, qfix=None):
    M64 = band_power(f, P64, BANDS, 1 / 6)

    def mod(v): return db(band_power(f, P64 * full(np.tanh(v[0]), qfix if qfix is not None else np.tanh(v[2])), BANDS, 1 / 6) / M64) + v[1]
    best = None
    for p0, q0 in ((.95, -.9), (.6, -.9), (.1, -.9), (-.5, -.9), (.995, .99), (.97, .99), (.8, .99)):
        if qfix is not None and (qfix < 0) != (q0 < 0): continue
        x0 = [np.arctanh(p0), 0.] + ([np.arctanh(q0)] if qfix is None else [])
        r = least_squares(lambda v: (mod(v) - y) / sig, x0, loss='soft_l1', max_nfev=60)
        if best is None or r.cost < best.cost: best = r
    v = best.x; e = mod(v) - y
    return dict(p=float(np.tanh(v[0])), g=float(v[1]), q=float(qfix if qfix is not None else np.tanh(v[2])),
                rms=float(np.sqrt(np.mean(e ** 2))), wrms=float(np.sqrt(np.mean((e / sig) ** 2))), max=float(np.abs(e).max()),
                at=float(BANDS[np.argmax(np.abs(e))]))


if __name__ == '__main__':
    tag = sys.argv[1] if len(sys.argv) > 1 else 'ref'
    d = np.load(os.path.join(OUT, 'psd_%s.npz' % tag)); cols = d['cols'].tolist(); P = d['P'].astype(float)
    P64 = P[cols.index(64)]
    sig = np.sqrt((4.34 / np.sqrt(BANDS * (2 ** (1 / 12) - 2 ** (-1 / 12)) * 60)) ** 2 * 1.33 + 0.05 ** 2)
    from concurrent.futures import ProcessPoolExecutor
    sel = [int(a) for a in sys.argv[2:]] or [c for c in cols if c != 64]
    out = {}
    with ProcessPoolExecutor(JOBS) as ex:
        fr = list(ex.map(fit2, [bandratio(P[c], P64) for c in sel], [P64] * len(sel), [sig] * len(sel)))
        fx = list(ex.map(fit2, [bandratio(P[c], P64) for c in sel], [P64] * len(sel), [sig] * len(sel), [-1. if c < 64 else 1. for c in sel]))
    for c, a, b in zip(sel, fr, fx):
        out[c] = dict(free=a, fixed=b); k = (1 - b['p']) / (1 + b['p'])
        print('%3d free p %+.4f q %+.4f g %+.2f rms %.2f (%.2f) | q=+-1: p %+.5f k %.5f g %+.3f rms %.2f (%.2f) max %.2f @ %.0f'
              % (c, a['p'], a['q'], a['g'], a['rms'], a['wrms'], b['p'], k, b['g'], b['rms'], b['wrms'], b['max'], b['at']))
    if len(sys.argv) <= 2: save('fit2_' + tag, out)

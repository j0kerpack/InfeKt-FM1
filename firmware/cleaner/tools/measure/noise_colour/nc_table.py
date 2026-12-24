# SPDX-License-Identifier: GPL-3.0-only
"""nc_table.py: the engine's colour table (synth.c NC_LO / NC_HI) from the measured spectra of all 128 colours
(nc_sweep.py, tag ref). The model, one pole and one zero (fs = 46,875 Hz):
    H = (dc (1 - p) (1 + 1/z) + hf (1 + p) (1 - 1/z)) / 2 / (1 - p / z)      dc, hf: the gains at 0 Hz and at Nyquist
Straight lines between nodes: below 64 p, dc, hf every 4 colours (17 nodes, 0-64), above 64 p, dc every 8 (9 nodes,
64-128, node 64 the limit from above, hf = 1). All nodes of a side fitted at once to every colour's third-octave spectrum over
colour 64's, as the engine interpolates; the residual's cube added (a flat largest error rather than the least mean).
STEP_LO, STEP_HI: other grids to compare (4, 8). OUT/table.json, the C text on stdout."""
from common import *
from scipy.optimize import least_squares
from scipy.sparse import lil_matrix
B = 25.0 * 2 ** (np.arange(0, 60) / 6.0); B = B[B < 21000]
f = np.fft.rfftfreq(NFFT, 1 / FS)
Z1 = np.exp(-2j * np.pi * B / FS)
STEPS = {'lo': int(os.environ.get('STEP_LO', '4')), 'hi': int(os.environ.get('STEP_HI', '8'))}
Q = 15000                               # the table's unit: 1 / Q, 16 bits
SIG = np.sqrt((4.34 / np.sqrt(B * (2 ** (1 / 12) - 2 ** (-1 / 12)) * 60)) ** 2 * 1.33 + 0.1 ** 2)
SIG = np.where(B > 18500, np.maximum(SIG, 0.6), SIG)


def H2(p, dc, hf):
    p, dc, hf = (np.asarray(a)[:, None] for a in (p, dc, hf))
    return np.abs((dc * (1 - p) * (1 + Z1) + hf * (1 + p) * (1 - Z1)) / 2 / (1 - p * Z1)) ** 2


def interp(nodes, c, c0): return np.interp(c, c0 + 64 // (len(nodes) - 1) * np.arange(len(nodes)), nodes)


def coef(side, v, c):
    NN = 64 // STEPS[side] + 1
    if side == 'lo': return interp(v[:NN], c, 0), interp(v[NN:2 * NN], c, 0), interp(v[2 * NN:], c, 0)
    return interp(v[:NN], c, 64), interp(v[NN:2 * NN], c, 64), np.ones(len(c))


def solve(side, Y, c, x0, lo, hi):
    STEP = STEPS[side]; NN = 64 // STEP + 1

    def res(v):
        e = db(H2(*coef(side, v, c))) - Y
        w = np.where((B > 55) & (B < 18000), 1.0, 0.0)
        return np.concatenate([(e / SIG).ravel(), (w * (np.sqrt(e ** 2 + .01) / 0.42) ** 4).ravel()])
    m = len(c) * len(B); S = lil_matrix((2 * m, len(x0)), dtype=int)
    for i, cc in enumerate(c):
        for k in range(len(x0)):
            if abs(cc - (0 if side == 'lo' else 64) - STEP * (k % NN)) < STEP:
                S[i * len(B):(i + 1) * len(B), k] = 1; S[m + i * len(B):m + (i + 1) * len(B), k] = 1
    r = least_squares(res, x0, bounds=(lo, hi), jac_sparsity=S, x_scale=np.maximum(np.abs(x0), .02), max_nfev=400)
    return r.x


def main():
    d = np.load(os.path.join(OUT, 'psd_ref.npz')); P = d['P'].astype(float); P64 = band_power(f, P[64], B, 1 / 6)
    Y = np.array([db(band_power(f, a, B, 1 / 6) / P64) for a in P]); ft = load('fit_ref')
    out = {'fs': FS, 'q': Q, 'bands_hz': B.round(2).tolist(), 'ref_over_64_db': Y.round(3).tolist(), 'free_fit': ft}   # (the source data)
    for side, cs in (('lo', np.arange(0, 64)), ('hi', np.arange(65, 128))):
        STEP = STEPS[side]; NN = 64 // STEP + 1
        g = lambda k, c: ft[str(min(max(c, 0), 127))][k]
        n0 = 0 if side == 'lo' else 64
        nc = [min(max(n0 + STEP * i, 0), 127) for i in range(NN)]
        nc = [(63 if side == 'lo' else 65) if c == 64 else c for c in nc]
        p = np.array([g('p', c) for c in nc]); dc = 10 ** (np.array([g('dc', c) for c in nc]) / 20)
        if side == 'lo':
            p[-1] = -.95; dc[-1] = 1
            hf = np.clip(10 ** (np.array([g('hf', c) for c in nc]) / 20), .002, .1)
            x0 = np.concatenate([p, dc, hf]); lo = [-.97] * NN + [.3] * NN + [0] * NN; hi = [.9995] * NN + [8] * NN + [.2] * NN
            lo[2 * NN - 1] = .999; hi[2 * NN - 1] = 1.001
        else:
            x0 = np.concatenate([p, dc]); lo = [0] * NN + [0] * NN; hi = [.9995] * NN + [1] * NN
        v = solve(side, Y[cs], cs, np.clip(x0, np.array(lo) + 1e-4, np.array(hi) - 1e-4), lo, hi)
        v[:NN] = 1 - v[:NN]; q = np.round(v * Q) / Q; q[:NN] = 1 - q[:NN]     # (stored: 1 - p)
        out[side] = dict(step=STEP, p=q[:NN].round(6).tolist(), dc=q[NN:2 * NN].round(6).tolist(), **({'hf': q[2 * NN:].round(6).tolist()} if side == 'lo' else {}))
        e = db(H2(*coef(side, q, cs))) - Y[cs]; m = (B > 55) & (B < 18000)
        print(side, 'rms %.3f, 55 Hz-18 kHz rms %.3f max %.2f; colours over 0.5: %s' % (np.sqrt(np.mean(e ** 2)),
              np.sqrt(np.mean(e[:, m] ** 2)), np.abs(e[:, m]).max(), [(int(c), round(float(a), 2)) for c, a in zip(cs, np.abs(e[:, m]).max(1)) if a > .5]))
        for n, a in (('u16 1-p', 1 - q[:NN]), ('u16 dc', q[NN:2 * NN]), ('u16 hf', q[2 * NN:])):
            if len(a): print('   %s {%s}' % (n, ', '.join('%d' % round(b * Q) for b in a)))
    if STEPS == {'lo': 4, 'hi': 8}: save('table', out)


if __name__ == '__main__':
    main()

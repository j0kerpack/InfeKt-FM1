# SPDX-License-Identifier: GPL-3.0-only
"""nc_fmlevel.py REF_ENGINE TAG=ENGINE ...: the noise FM's level at colour 64 over the key (48-84) and the FM amount
(4-64): the third-octave bands at 0.25-4 times osc 2's frequency (a sine), each engine minus the reference.
OUT/fmlevel.json"""
from nc_fm import *
R = (.25, .4, .63, 1, 1.6, 2.5, 4)
if __name__ == '__main__':
    E = [('ref', sys.argv[1])] + [a.split('=', 1) for a in sys.argv[2:]]; o = []
    for key in (48, 60, 72, 84):
        for amt in (4, 16, 32, 64):
            f0 = 440 * 2 ** ((key - 69) / 12) * 1.0006; r = {}
            for t, e in E:
                f, P = psd(held(e, fmpatch(64, amt), 16, key=key)[:, 0])
                r[t] = db(np.array([P[(f >= f0 * a * 2 ** (-1 / 6)) & (f < f0 * a * 2 ** (1 / 6))].sum() for a in R]))
            q = dict(key=key, amount=amt, **{t: (r[t] - r['ref']).round(2).tolist() for t, _ in E[1:]}); o.append(q); print(q, flush=True)
    save('fmlevel', o)

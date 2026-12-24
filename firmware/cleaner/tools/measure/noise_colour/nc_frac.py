# SPDX-License-Identifier: GPL-3.0-only
"""nc_frac.py TAG=ENGINE ...: colours between the integers, reached by the matrix (slot 5, velocity -> noise colour, amount
65: 2 steps at velocity 127): the low band (30-60 Hz) and the top (16-20 kHz) re the static colour 64. OUT/frac.json"""
from common import *
F = np.array([42.4]); T = np.array([18000.])


def lv(e, base, vel, amt, sec=40):
    x = held(e, patch(col=base, extra={PB + 106: 24, PB + 107: 91, PB + 108: amt}), sec, vel=vel)[:, 0]
    f, P = psd(x); return float(db(band_power(f, P, F, 1.))[0]), float(db(band_power(f, P, T, .32))[0])


if __name__ == '__main__':
    E = [a.split('=', 1) for a in sys.argv[1:]]; o = {}
    cs = [(b, v, 65) for b in (62, 63, 64) for v in (8, 16, 32, 48, 63, 64, 80, 96, 127)]
    for t, e in E:
        z = lv(e, 64, 100, 64, 120)
        r = pmap(lambda c: lv(e, *c), cs)
        o[t] = [dict(base=c[0], vel=c[1], eff=c[0] + 2 * c[1] / 127, low=a[0] - z[0], top=a[1] - z[1]) for c, a in zip(cs, r)]
        for q in o[t]: print(t, '%d vel %3d -> %.2f  low %+.2f top %+.2f' % (q['base'], q['vel'], q['eff'], q['low'], q['top']))
    merge('frac', o)

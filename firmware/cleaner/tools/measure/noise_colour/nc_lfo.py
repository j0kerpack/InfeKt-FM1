# SPDX-License-Identifier: GPL-3.0-only
"""nc_lfo.py TAG=ENGINE ...: the noise colour swept by LFO 1 (triangle, rate 20) through matrix slot 5 (destination 91):
the levels of 20 ms windows in a low (100-400 Hz) and a high (> 10 kHz) band over 60 s, as quantiles re the static colour
64; base colour 64, amounts 80 and 127, and base 32. OUT/lfo.json"""
from common import *
from scipy.signal import butter, sosfilt
LO = butter(4, [100, 400], 'band', fs=FS, output='sos'); HI = butter(6, 10000, 'high', fs=FS, output='sos')
Q = (2, 10, 25, 50, 75, 90, 98)


def lv(e, base, amt):
    x = held(e, patch(col=base, extra={67: 20, 68: 1, PB + 106: 21, PB + 107: 91, PB + 108: amt}), 60)[:, 0]
    return [db((sosfilt(s, x)[:len(x) // 938 * 938].reshape(-1, 938) ** 2).mean(1)) for s in (LO, HI)]


if __name__ == '__main__':
    o = {}
    for t, e in (a.split('=', 1) for a in sys.argv[1:]):
        z = [db(np.mean(10 ** (a / 10))) for a in lv(e, 64, 64)]
        for base, amt in ((64, 80), (64, 127), (32, 80)):
            r = lv(e, base, amt); o['%s %d %d' % (t, base, amt)] = v = [[round(float(np.percentile(a, q) - b), 2) for q in Q] for a, b in zip(r, z)]
            print(t, 'base', base, 'amount', amt, 'low', v[0], 'high', v[1], flush=True)
    merge('lfo', o)

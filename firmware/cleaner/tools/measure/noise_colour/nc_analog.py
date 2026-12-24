# SPDX-License-Identifier: GPL-3.0-only
"""nc_analog.py REF_ENGINE TAG=ENGINE ...: the noise alone through filter 1's analog modes (4-7), whose loop takes the
coloured noise past its input stage, and through mode 0 (digital) for comparison: colours 0 / 32 / 64 / 96 / 127, cutoff
64 and 100, resonance 0 and 90, noise volume 127 and 64. Each engine minus the reference: broadband, and the largest / rms
third-octave difference over the bands within 40 dB of the loudest, 63 Hz-16 kHz. OUT/analog.json"""
from common import *
if __name__ == '__main__':
    ref = sys.argv[1]; E = [a.split('=', 1) for a in sys.argv[2:]]
    cs = [(m, cut, r, v, c) for m in (0, 4, 5, 6, 7) for cut, r, v in ((64, 0, 127), (100, 0, 127), (100, 90, 127), (100, 0, 64)) for c in (0, 32, 64, 96, 127)]

    def one(j):
        e, (m, cut, r, v, c) = j
        x = held(e, patch(vol=v, col=c, extra={mm.F1_MODE: m, mm.CUTOFF: cut, mm.RESO: r, PB + 32: 0, mm.CUTOFF2: 127, mm.RESO2: 0}), 20)[:, 0]
        f, P = psd(x); return db(band_power(f, P, THIRD, 1 / 3)), float(db(np.mean(x ** 2)))
    R = {t: pmap(one, [(e, c) for c in cs]) for t, e in [('ref', ref)] + E}
    o = []
    for i, c in enumerate(cs):
        a, la = R['ref'][i]; q = dict(mode=c[0], cutoff=c[1], reso=c[2], vol=c[3], colour=c[4], ref_rms=la)
        s = 'mode %d cut %3d res %2d vol %3d col %3d ref %6.1f' % (c + (la,))
        for t, _ in E:
            b, lb = R[t][i]; m = (a > a.max() - 40) & (THIRD > 60) & (THIRD < 17000); d = b - a
            k = np.where(m)[0][np.argmax(np.abs(d[m]))]
            q[t] = dict(rms=lb - la, max=float(d[k]), at=NAMES[k], band_rms=float(np.sqrt(np.mean(d[m] ** 2)))); q[t + '_bands'] = d.round(2).tolist()
            s += ' | %s %+.2f max %+.1f @%s rms %.2f' % (t, lb - la, d[k], NAMES[k], q[t]['band_rms'])
        o.append(q); print(s, flush=True)
    save('analog', o)

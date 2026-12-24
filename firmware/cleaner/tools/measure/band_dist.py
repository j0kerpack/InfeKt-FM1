# SPDX-License-Identifier: GPL-3.0-only
"""band_dist.py REF ENG_OLD ENG_NEW PATCH.raw ...: the quick band distance of changed patches (1.27.22), each engine a
black box: a held note 60 (velocity 100) for 3 s and 1 s after; per 0.25 s slice the third-octave bands (25 Hz-16 kHz,
within 50 dB of the slice's loudest band of the reference; every band read at -120 dBFS at least, so that digital
silence against a 24-bit rest does not dominate), the mean |difference| to REF over the slices, dB, for ENG_OLD and
ENG_NEW. The patches are named by their file names only."""
import os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mlab

EV = [('on', 60, 100), ('run', mlab.units(3.0)), ('off', 60), ('run', mlab.units(1.0))]
FC = 10 ** (np.arange(14, 43) / 10)


def bands(x):
    m = x.mean(1); n = int(0.25 * mlab.FS); out = []
    f = np.fft.rfftfreq(n, 1 / mlab.FS)
    for i in range(len(m) // n):
        S = np.abs(np.fft.rfft(m[i * n:(i + 1) * n] * np.hanning(n))) ** 2
        out.append([max(-120., 10 * np.log10(S[(f >= c / 2 ** (1 / 6)) & (f < c * 2 ** (1 / 6))].sum() / (n / 4) ** 2 + 1e-20))
                    for c in FC])
    return np.array(out)


def dist(r, e):
    br, be = bands(r), bands(e)
    k = min(len(br), len(be)); br, be = br[:k], be[:k]
    m = br > br.max(1, keepdims=True) - 50
    return np.abs(br - be)[m].mean()


def main():
    ref, eo, en = sys.argv[1:4]
    for p in sys.argv[4:]:
        pat = bytearray(open(p, 'rb').read())
        r, a, b = (mlab.render(x, pat, EV) for x in (ref, eo, en))
        print('%-12s old %.2f new %.2f' % (os.path.basename(p)[:-4], dist(r, a), dist(r, b)))


if __name__ == '__main__':
    main()

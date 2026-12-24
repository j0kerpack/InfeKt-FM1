# SPDX-License-Identifier: GPL-3.0-only
"""nc_move.py TAG=ENGINE ...: the noise colour moved while a note sounds. (1) steps: controller 39 (the patch byte) toggled
A -> B -> A every 40 blocks, N times; the ensemble's power per 16 frames around the change in a low (< 400 Hz) and a high
(> 10 kHz) band, dB re the settled level after it. (2) LFO 1 (triangle, slow) through matrix slot 5 to the colour
(destination 91): band levels against the LFO's phase folded over the render. OUT/move.json."""
from common import *
from scipy.signal import butter, sosfiltfilt, sosfilt
N = int(os.environ.get('N', '250')); H = 40
LO = butter(4, 400, 'low', fs=FS, output='sos'); HI = butter(6, 10000, 'high', fs=FS, output='sos')


def steps(e, a, b):
    ev = [('on', 60, 100), ('run', 200)]
    for i in range(N): ev += [('midi', 176, 39, b), ('run', H), ('midi', 176, 39, a), ('run', H)]
    x = mlab.render(e, patch(col=a), ev)[200 * BLOCK:, 0]
    out = {}
    for nm, s in (('lo', LO), ('hi', HI), ('all', None)):
        y = x if s is None else sosfiltfilt(s, x)
        y = y[:2 * H * BLOCK * N].reshape(N, 2 * H * BLOCK)
        q = (y[2:-2] ** 2).reshape(N - 4, -1, 16).mean((0, 2))
        out[nm] = db(q).round(2).tolist()
    out['peak'] = float(np.abs(x).max()); return out


def lfo(e, rate=20, amt=127, sec=60, base=64, shape=1):
    p = patch(col=base, extra={67: rate, 68: shape, 69: 0, 70: 0, 73: 1, PB + 106: 21, PB + 107: 91, PB + 108: amt})
    return held(e, p, sec, 0.0)[:, 0]


if __name__ == '__main__':
    E = [a.split('=', 1) for a in sys.argv[1:]]
    cases = [(0, 127), (32, 64), (62, 66), (63, 64), (64, 65), (64, 127)]
    jobs = [(t, e, c) for c in cases for t, e in E]
    r = pmap(lambda j: steps(j[1], *j[2]), jobs)
    o = {}
    for (t, e, c), v in zip(jobs, r): o.setdefault(t, {})['%d-%d' % c] = v
    merge('move', o)

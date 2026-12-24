# SPDX-License-Identifier: GPL-3.0-only
"""nc_null.py OLD NEW [N] [SEED]: N (400) random patches on the paths the noise and osc 2's FM take, two engines byte for byte (for
changes that must not change the sound, 1.31.9): the noise's volume and colour (static, or moved through 64 by the velocity or LFO 1),
every FM mode and depth, sync, the ring, the sub, osc 3, filter 1's digital and analog modes, the routings, unison, keys 36-108. The
null test's 207 cases hold one noise FM case; this fills the gap. The environment goes to both engines (SY_CPU2=1 SY_OPT=9)."""
import collections, random, subprocess, tempfile
from common import *
O3 = PB + 41
if __name__ == '__main__':
    a, b = sys.argv[1:3]; n = int(sys.argv[3]) if len(sys.argv) > 3 else 400
    R = random.Random(int(sys.argv[4]) if len(sys.argv) > 4 else 1); C = R.choice

    def case(i):
        e = {mm.OSC_VOL: C((64, 64, 100)), mm.OSC_BAL: C((0, 64, 64, 127)), 17: C((0, 64, 100)), 22: C((0, 0, 32, 64, 127)), 18: 30, 23: 50,
             24: C((0, 0, 5)), 27: C((0, 1, 20, 45, 127, 127)), 28: C((0, 0, 127)), PB + 34: C((0, 1, 2, 3, 3, 3, 4)),
             34: C((0, 0, 90)), 35: C((0, 64)), 38: C((0, 0, 0, 80)), O3: C((0, 0, 0, 1, 2, 5)), PB + 36: C((0, 40)),
             mm.F1_MODE: C((0, 0, 1, 2, 4, 5, 6, 7)), 53: C((0, 0, 1, 2, 3)), mm.CUTOFF: C((60, 100, 127)), 97: C((0, 0, 1, 3)), 98: 40}
        m = C((0, 0, 24, 21))           # (matrix slot 5 on the noise colour: velocity, LFO 1)
        if m: e.update({PB + 106: m, PB + 107: 91, PB + 108: C((30, 80, 127)), 67: 60, 68: 1})
        p = patch(vol=C((0, 0, 40, 127)), col=C((0, 20, 63, 64, 64, 64, 65, 96, 127)), extra=e)
        return p, C((36, 55, 72, 96, 108)), C((20, 100, 127)), e

    def one(j):
        i, (p, key, vel, e) = j; h = []
        with tempfile.TemporaryDirectory() as d:
            open(d + '/p.raw', 'wb').write(p)
            for x in (a, b):
                subprocess.run([os.path.abspath(x), d + '/o.wav', 'preset', d + '/p.raw', 'run', '20', 'on', str(key), str(vel), 'run', '150', 'on',
                                str(key - 5), '90', 'run', '100', 'off', str(key), 'off', str(key - 5), 'run', '100'], check=True, capture_output=True)
                h.append(open(d + '/o.wav', 'rb').read())
        return h[0] == h[1], len(set(h[0][5000:90000:7])) > 3
    cs = [case(i) for i in range(n)]
    r = pmap(one, list(enumerate(cs)))
    bad = [i for i, q in enumerate(r) if not q[0]]
    k = collections.Counter('%s%s%s' % ('noise FM ' if c[3][27] and c[3][PB + 34] == 3 else 'noise ' if c[0][37] else 'other ',
                                        'sync ' if c[3][28] else '', 'analog' if c[3][mm.F1_MODE] > 3 else '') for c in cs)
    print('%d of %d byte-identical (%d sounding); %s' % (n - len(bad), n, sum(q[1] for q in r), dict(k)))
    for i in bad[:10]: print('  differs:', i, cs[i][1:])
    sys.exit(bool(bad))

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""drum_null.py OLD_SIM NEW_SIM OUT_DIR: the drums of two host simulators byte for byte (1.31.9; the render sets the release notes
from 1.27.34 to 1.31.8 compared, 376 + 65, lay under build/ and are gone; this set is generated, so it cannot be lost). Every
instrument (0-10) and its models, one hit: accents 0-2 x lengths 1 and 3 x four bus settings; every knob at both ends; a groove of all
eleven with retriggers at four bus settings, with and without the knobs moved. drseed before each: the noise as at power-on. The
renders stay in OUT_DIR/old, OUT_DIR/new until the next run; exit status 1 on a difference."""
import os, shutil, subprocess, sys
MODELS = {0: (0, 1, 2), 1: (0, 1, 2, 3), 6: (0, 1, 2)}                 # BD, SD, CP; the hats' two below
KNOBS = (('tune', (-12, 12)), ('dec', (-12, 12)), ('tone', (-12, 12)), ('att', (25,)), ('lev', (127, 40)), ('pan', (-50, 50)), ('snd', (127,)), ('cs', (0,)))
BUS = (('dry', 0, '60,0'), ('drive', 60, '60,1'), ('comp', 0, '60,32'), ('hard', 100, '90,2'))


def cases():
    out = []
    for ins in range(11):
        for m in MODELS.get(ins, (0, 1)):
            base = ['kitset %d %s %d' % (ins, 'xm' if ins in MODELS else 'model', m)]
            for a in (0, 1, 2):
                for ln in (0, 2):
                    for b, amt, lv in BUS: out.append(('i%02dm%d_a%dl%d_%s' % (ins, m, a, ln, b), base + ['kitset 0 amt %d' % amt], [(0, ins, a | ln << 2)], 400, lv, ins))
            for k, vs in KNOBS:
                for v in vs: out.append(('i%02dm%d_%s%d' % (ins, m, k, v), base + ['kitset %d %s %d' % (ins, k, v)], [(0, ins, 16)], 600, '60,32', ins))
    ev = sorted((t * 14 + (i % 3), i, (t + i) % 3 | ((t * i) % 4) << 2) for t in range(60) for i in range(11) if (t * (i + 3)) % (i + 2) == 0)
    for kn in (0, 1):
        for b, amt, lv in BUS:
            st = ['kitset 0 amt %d' % amt] + (['kitset %d %s %d' % (i, k, v[i % len(v)] // 2) for i in range(11) for k, v in KNOBS] if kn else [])
            out.append(('groove%d_%s' % (kn, b), st, ev, 900, lv, None))
    return out


def reset(ins):
    r = []
    for i in range(11) if ins is None else (ins,):
        r += ['kitset %d %s 0' % (i, k) for k in ('tune', 'dec', 'tone', 'att', 'pan', 'snd', 'model')] + ['kitset %d lev 100' % i, 'kitset %d cs 127' % i]
        if i in MODELS: r.append('kitset %d xm 0' % i)
    return r + ['kitset 0 amt 0']


def main():
    if len(sys.argv) != 4: sys.exit(__doc__)
    C, O = cases(), os.path.abspath(sys.argv[3])
    for v, sim in (('old', sys.argv[1]), ('new', sys.argv[2])):
        d = O + '/' + v; shutil.rmtree(d, ignore_errors=True); os.makedirs(d); L = ['wait 1500']
        for i, (tag, st, ev, nb, lv, ins) in enumerate(C):
            open('%s/%03d.ev' % (d, i), 'w').write(''.join('%d %d %d\n' % e for e in ev))
            L += st + ['drseed', 'drwav %s.wav %03d.ev %d %s' % (tag, i, nb, lv)] + reset(ins)
        open(d + '/t.in', 'w').write('\n'.join(L) + '\n')
        r = subprocess.run([os.path.abspath(sim), 't.in', '.'], cwd=d, capture_output=True, text=True)
        if r.returncode or 'FAIL' in r.stdout: sys.exit('%s: rc %d\n%s' % (sim, r.returncode, r.stdout[-2000:]))
    rd = lambda v, t: open('%s/%s/%s.wav' % (O, v, t), 'rb').read()
    A = {c[0]: rd('old', c[0]) for c in C}
    bad = [t for t in A if A[t] != rd('new', t)]
    print('drums: %d of %d byte-identical; %d different renders in the set, %d silent' % (len(C) - len(bad), len(C), len(set(A.values())),
          sum(not any(x[60:]) for x in A.values())))
    for t in bad[:20]: print('  differs:', t)
    sys.exit(bool(bad))


main()

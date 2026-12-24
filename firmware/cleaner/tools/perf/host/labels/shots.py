#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# (1.31.6: the STACK pictures and the BLOCK VIEW line need a simulator built with HOST_CFLAGS=--cflag=-DHYB_BVSTACK=1)
# (1.19.35) shots.py HOST_BINARY OUTDIR: the blocks' short labels (FONT_M) and the menus' EDIT lists after the last
# block, rendered by the host simulator: OUTDIR/raw/<view>_<situation>.png for BLOCK VIEW TABS ("t") and STACK ("s"),
# the walks into the EDIT lists and back as OUTDIR/raw/<view>_walk_<menu>_<n>.png, PLAY mode's page with its labels
# as built and as the proposal (host "pylbm 1" FONT_B, "pylbm 2" FONT_M) as OUTDIR/raw/play_<n>.png. sheets.py makes
# the native, 3x and contact sheets
import sys, os, subprocess
H, O = sys.argv[1], os.path.abspath(sys.argv[2])
STACK = 'tap GLO\nwait 200\nglopos BLOCK_VIEW\ntap REC\nwait 200\ntap HOME\nwait 300\n'
FXDLY = 'tap FX\nwait 300\nspin SELECT -9\nwait 200\nspin K1 1\nwait 200\nspin K1 1\nwait 3000\ntap FX\nwait 300\nspin SELECT -9'
S = [('home_p1', 'spin SELECT 1'),
     ('amp_env', 'spin SELECT 2'),
     ('filter1', 'tap SEL\nwait 300\nspin SELECT -9'),
     ('turned', 'spin K3 2'),
     ('osc1', 'tap HOME\nwait 300\ntap SEL\nwait 300\ntap SEL\nwait 300\nspin SELECT -9'),
     ('lfo1', 'tap LFO\nwait 300\nspin SELECT -9'),
     ('fx_off', 'tap FX\nwait 300\nspin SELECT -9'),
     ('dly_rev', FXDLY),
     ('phaser', 'spin SELECT 3'),
     ('list_open', 'tap HOME\nwait 300\ntap SEL\nwait 300\nspin SELECT -9\nwait 300\nspin SELECT 2\nwait 300\nspin K1 1'),
     ('user3', 'wait 3300\ntap HOME\nwait 300\nspin SELECT 8\nwait 200\ntap REC\nwait 200\nspin SELECT 40\nwait 100\n'
               'spin SELECT -1\nwait 200\ntap REC\nwait 3300\ntap HOME\nwait 300\nspin SELECT 2'),
     ('partb', 'tap HOME\nwait 300\nmxgv mode 1\nwait 300\npartedit 1\nwait 3300\ntap SEL\nwait 300\nspin SELECT -9'),
     ('partb_a', 'tap FX\nwait 300\nspin SELECT -9')]
# the walks: (name, how to get to the first block, the steps of SELECT after it)
W = [('home', 'tap HOME\nwait 300\nspin SELECT -9\nwait 200\nspin SELECT 1', [1, 1, 1, 1, 1, 1, 1, -1, -1, -1]),
     ('sel', 'tap SEL\nwait 300\nspin SELECT -9', [1, 1, 1, 1, -1, -1]),
     ('fx', FXDLY, [3, 3, 1, 1, 1, -1, -1])]
os.makedirs(O + '/raw', exist_ok=True)
for vw, pre in (('t', ''), ('s', STACK)):
    sc = ['wait 1500', pre]
    for n, cmd in S:
        sc += [cmd, 'wait 400', 'shot ../raw/%s_%s.png' % (vw, n)]
    sc += ['tap HOME', 'wait 300', 'partedit 0', 'wait 3300', 'mxgv mode 0', 'wait 3300']
    for n, go, steps in W:
        sc += [go, 'wait 400', 'shot ../raw/%s_walk_%s_0.png' % (vw, n)]
        for i, e in enumerate(steps):
            sc += ['spin SELECT %d' % e, 'wait 400', 'shot ../raw/%s_walk_%s_%d.png' % (vw, n, i + 1)]
    d = '%s/run_%s' % (O, vw)
    os.makedirs(d, exist_ok=True)
    open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
    r = subprocess.run([H, d + '/s.txt', d], capture_output=True, text=True)
    bad = [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'unknown' in l]
    print(vw, 'rc', r.returncode, bad[:4])
# PLAY mode's page: as built, then the proposal in FONT_B and FONT_M
sc = ['wait 1500', 'press PLAY', 'wait 600', 'release PLAY', 'wait 800', 'pyset 2 61', 'pyset 3 63', 'wait 300']
for m in (0, 1, 2):
    sc += ['pylbm %d' % m, 'wait 300', 'shot ../raw/play_%d.png' % m]
sc += ['spin K1 10', 'wait 300']
for m in (0, 1, 2):
    sc += ['pylbm %d' % m, 'wait 300', 'shot ../raw/play_%d_turn.png' % m]
d = O + '/run_play'
os.makedirs(d, exist_ok=True)
open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
r = subprocess.run([H, d + '/s.txt', d], capture_output=True, text=True)
print('play rc', r.returncode, [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'unknown' in l][:4])

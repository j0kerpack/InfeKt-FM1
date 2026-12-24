#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# (1.31.6: the STACK pictures and the BLOCK VIEW line need a simulator built with HOST_CFLAGS=--cflag=-DHYB_BVSTACK=1)
# (1.19.32) shots.py HOST_BINARY OUTDIR PREFIX [stack]: GLO > BLOCK VIEW's situations rendered by the host simulator
# (its "shot" PNG and "fbdump" raw RGB565 of the LCD), as OUTDIR/PREFIX_<situation>.png / .fb. With "stack" the view
# is set to STACK in GLO first (a 1.19.31 simulator has no such line: give "none" to leave GLO alone)
import sys, os, subprocess
H, O, P = sys.argv[1], os.path.abspath(sys.argv[2]), sys.argv[3]
MODE = sys.argv[4] if len(sys.argv) > 4 else 'tabs'
os.makedirs(O, exist_ok=True)
PRE = {'tabs': '', 'none': '',
       'stack': 'tap GLO\nwait 200\nglopos BLOCK_VIEW\ntap REC\nwait 200\ntap HOME\nwait 300\n'}[MODE]
S = [('home_p1', 'spin SELECT 1'), ('home_mid', 'spin SELECT 2'), ('home_last', 'spin SELECT 2'),
     ('home_edit', 'spin SELECT 1'),
     ('sel_filter1', 'tap SEL'), ('sel_mid', 'spin SELECT 1'), ('sel_edit', 'spin SELECT 2'),
     ('sel_back', 'spin SELECT 1'),
     ('list_open', 'spin SELECT -2\nwait 300\nspin K1 1'),
     ('sel_osc1', 'tap HOME\nwait 400\ntap SEL\nwait 400\ntap SEL'),
     ('fx_first', 'tap FX\nwait 400\nspin K1 1\nwait 200\nspin K1 1\nwait 3000\ntap FX\nwait 400\nspin SELECT -9'),
     ('fx_2', 'spin SELECT 1'),
     ('fx_mid', 'spin SELECT 2'), ('fx_last', 'spin SELECT 3'), ('fx_edit', 'spin SELECT 1'),
     ('env', 'tap ENV'), ('env_end', 'spin SELECT 1'),
     ('partb_sel', 'mxgv mode 1\nwait 300\npartedit 1\nwait 3300\ntap SEL\nwait 400\nspin SELECT -9'),
     ('lfo', 'tap HOME\nwait 400\nmxgv mode 0\nwait 3300\ntap LFO')]
sc = ['wait 1500', PRE]
for n, cmd in S:
    sc += [cmd, 'wait 400', 'shot ../%s_%s.png' % (P, n), 'fbdump ../%s_%s.fb' % (P, n)]
if MODE != 'none':
    sc += ['tap HOME', 'wait 400', 'tap GLO', 'wait 300', 'glopos BLOCK_VIEW', 'wait 300',
           'shot ../%s_glo.png' % P, 'fbdump ../%s_glo.fb' % P]
os.makedirs(O + '/run_' + P, exist_ok=True)
f = O + '/run_' + P + '/s.txt'
open(f, 'w').write('\n'.join(sc) + '\n')
r = subprocess.run([H, f, O + '/run_' + P], capture_output=True, text=True)
bad = [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'fail' in l]
print(P, 'rc', r.returncode, bad[:4])

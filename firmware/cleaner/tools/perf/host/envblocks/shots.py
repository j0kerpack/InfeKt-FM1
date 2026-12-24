#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# (1.31.6: the STACK pictures and the BLOCK VIEW line need a simulator built with HOST_CFLAGS=--cflag=-DHYB_BVSTACK=1)
# (1.19.36) shots.py HOST_BINARY OUTDIR: the ENV menu walked from its first block to its last and back (AMP ENV, FILT
# ENV, SLOPES; SELECT stops at SLOPES: no EDIT list) in BLOCK VIEW TABS ("t") and STACK ("s"), rendered by the host
# simulator: OUTDIR/<view>_env_<n>.png (240 x 240), OUTDIR/3x/ (nearest-neighbour), the film strips
# film_env_tabs.png, film_env_stack.png and the contact sheet sheet_env.png (both rows)
import sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont
H, O = sys.argv[1], os.path.abspath(sys.argv[2])
STACK = 'tap GLO\nwait 200\nglopos BLOCK_VIEW\ntap REC\nwait 200\ntap HOME\nwait 300\n'
STEPS = [1, 1, 1, -1, -1]                 # (the third +1: past the last block, nothing)
CAP = ['AMP ENV', 'FILT ENV', 'SLOPES', 'SELECT +1: stays', 'FILT ENV', 'AMP ENV']
os.makedirs(O + '/raw', exist_ok=True)
os.makedirs(O + '/3x', exist_ok=True)
for vw, pre in (('t', ''), ('s', STACK)):
    sc = ['wait 1500', pre, 'tap ENV', 'wait 300', 'spin SELECT -9', 'wait 400', 'shot ../raw/%s_env_0.png' % vw]
    for i, e in enumerate(STEPS):
        sc += ['spin SELECT %d' % e, 'wait 400', 'shot ../raw/%s_env_%d.png' % (vw, i + 1)]
    d = '%s/run_%s' % (O, vw)
    os.makedirs(d, exist_ok=True)
    open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
    r = subprocess.run([H, d + '/s.txt', d], capture_output=True, text=True)
    print(vw, 'rc', r.returncode, [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'unknown' in l][:4])
    for i in range(len(STEPS) + 1):
        n = '%s_env_%d.png' % (vw, i)
        im = Image.open(O + '/raw/' + n).convert('RGB')
        im.save(O + '/' + n)
        im.resize((720, 720), Image.NEAREST).save(O + '/3x/' + n)
try:
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 22)
    FB = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 32)
except Exception:
    F = FB = ImageFont.load_default()
G, CH = 24, 36
def sheet(name, title, rows):
    cols = max(len(r) for r in rows)
    W = Image.new('RGB', (cols * (720 + G) + G, 70 + len(rows) * (720 + CH + G)), (30, 30, 32))
    d = ImageDraw.Draw(W)
    d.text((G, 16), title, font=FB, fill=(235, 235, 235))
    for j, row in enumerate(rows):
        for i, (n, cap) in enumerate(row):
            x, y = G + i * (720 + G), 70 + j * (720 + CH + G)
            d.text((x, y + 4), cap, font=F, fill=(200, 200, 205))
            W.paste(Image.open('%s/3x/%s.png' % (O, n)), (x, y + CH))
    W.save('%s/%s.png' % (O, name))
    print(O + '/' + name + '.png', W.size)
R = {vw: [('%s_env_%d' % (vw, i), 'step %d: %s' % (i, CAP[i])) for i in range(len(STEPS) + 1)] for vw in 'ts'}
sheet('film_env_tabs', '1.19.36 ENV: SELECT from the first block to the last and back (BLOCK VIEW TABS)', [R['t']])
sheet('film_env_stack', '1.19.36 ENV: SELECT from the first block to the last and back (BLOCK VIEW STACK)', [R['s']])
sheet('sheet_env', '1.19.36 ENV: AMP ENV, FILT ENV, SLOPES (no EDIT list); TABS above, STACK below (3x, host renders)',
      [R['t'], R['s']])

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# (1.31.6: the STACK pictures and the BLOCK VIEW line need a simulator built with HOST_CFLAGS=--cflag=-DHYB_BVSTACK=1)
# (1.19.40) shots.py HOST_BINARY OUTDIR [ENV_SIM SYMM_SIM]: the LFO menu walked from its first block to its last and
# into EDIT (LFO 1, LFO 1 SET, LFO 1 MOD, LFO 2, LFO 2 SET, LFO 2 MOD, LFO 3, LFO 3 SET, the EDIT list, REC: EDIT > LFO 1)
# in BLOCK VIEW TABS ("t") and STACK ("s"), rendered by the host simulator: OUTDIR/<view>_lfo_<n>.png (240 x 240),
# OUTDIR/3x/ (nearest-neighbour), the film strips film_lfo_tabs.png, film_lfo_stack.png and the contact sheet
# sheet_lfo.png (both rows). With ENV_SIM and SYMM_SIM (simulators built with LFO 1 / 2 SET's K4 on ENV, on SYMM instead
# of TRIG): sheet_k4.png, LFO 1 SET and LFO 2 SET with each candidate for K4 (TRIG: HOST_BINARY)
import sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont
H, O = sys.argv[1], os.path.abspath(sys.argv[2])
STACK = 'tap GLO\nwait 200\nglopos BLOCK_VIEW\ntap REC\nwait 200\ntap HOME\nwait 300\n'
PRE = ('pset 76 80\npset 77 50\npset 78 70\npset 74 90\npset 146 4\npset 147 11\npset 72 20\npset 84 40\npset 138 60\n'
       'pset 86 70\npset 87 40\npset 88 90\npset 89 30\npset 149 5\npset 141 50\npset 73 1\npset 71 80\npset 69 1\nwait 200\n')
STEPS = ['spin SELECT 1'] * 8 + ['tap REC']
CAP = ['LFO 1', 'LFO 1 SET', 'LFO 1 MOD', 'LFO 2', 'LFO 2 SET', 'LFO 2 MOD', 'LFO 3', 'LFO 3 SET', 'EDIT list',
       'REC: EDIT > LFO 1']
os.makedirs(O + '/raw', exist_ok=True)
os.makedirs(O + '/3x', exist_ok=True)
for vw, pre in (('t', ''), ('s', STACK)):
    sc = ['wait 1500', pre, PRE, 'tap LFO', 'wait 300', 'spin SELECT -20', 'wait 400', 'shot ../raw/%s_lfo_0.png' % vw]
    for i, e in enumerate(STEPS):
        sc += [e, 'wait 400', 'shot ../raw/%s_lfo_%d.png' % (vw, i + 1)]
    d = '%s/run_%s' % (O, vw)
    os.makedirs(d, exist_ok=True)
    open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
    r = subprocess.run([H, d + '/s.txt', d], capture_output=True, text=True)
    print(vw, 'rc', r.returncode, [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'unknown' in l][:4])
    for i in range(len(STEPS) + 1):
        n = '%s_lfo_%d.png' % (vw, i)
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
R = {vw: [('%s_lfo_%d' % (vw, i), 'step %d: %s' % (i, CAP[i])) for i in range(len(STEPS) + 1)] for vw in 'ts'}
sheet('film_lfo_tabs', '1.19.40 LFO: SELECT from the first block to the last and into EDIT (BLOCK VIEW TABS)', [R['t']])
sheet('film_lfo_stack', '1.19.40 LFO: SELECT from the first block to the last and into EDIT (BLOCK VIEW STACK)', [R['s']])
sheet('sheet_lfo', '1.19.40 LFO: each LFO, its SET block, LFO 1 / 2 their MOD, then EDIT; TABS above, STACK below (3x, host renders)',
      [R['t'], R['s']])
if len(sys.argv) > 4:                    # (the candidates for LFO 1 / 2 SET's K4: TRIG, ENV, SYMM)
    K = []
    for tag, h in (('trig', H), ('env', sys.argv[3]), ('symm', sys.argv[4])):
        sc = ['wait 1500', PRE, 'tap LFO', 'wait 300', 'spin SELECT -20', 'wait 300', 'spin SELECT 1', 'wait 400',
              'shot ../raw/k4_%s_1.png' % tag, 'spin SELECT 3', 'wait 400', 'shot ../raw/k4_%s_2.png' % tag]
        d = '%s/run_k4%s' % (O, tag)
        os.makedirs(d, exist_ok=True)
        open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
        r = subprocess.run([h, d + '/s.txt', d], capture_output=True, text=True)
        print('k4', tag, 'rc', r.returncode)
        for n in ('k4_%s_1.png' % tag, 'k4_%s_2.png' % tag):
            im = Image.open(O + '/raw/' + n).convert('RGB')
            im.save(O + '/' + n)
            im.resize((720, 720), Image.NEAREST).save(O + '/3x/' + n)
        K.append(tag)
    sheet('sheet_k4', '1.19.40 LFO 1 SET (above) and LFO 2 SET (below): K4 TRIG (built), ENV, SYMM (3x, host renders)',
          [[('k4_%s_%d' % (t, j), 'LFO %d SET, K4 %s%s' % (j, t.upper(), ' (built)' if t == 'trig' else ''))
            for t in K] for j in (1, 2)])

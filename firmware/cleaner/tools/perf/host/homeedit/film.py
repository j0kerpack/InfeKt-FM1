#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# (1.19.34) film.py HOST_BINARY OUTDIR: HOME's SELECT stepped from HOME through the pages into the slots' list (no
# EDIT place) and back (app.c qa_select, ql_enter), one shot a detent, as OUTDIR/edit_film.png (2x, in rows) and the
# native frames in OUTDIR/raw/edit_NN.png; the row under the lit block: BLOCK VIEW TABS, the default
import sys, os, subprocess
from PIL import Image, ImageDraw, ImageFont
H, O = sys.argv[1], os.path.abspath(sys.argv[2])
os.makedirs(O + '/raw', exist_ok=True)
steps = [0] + [1] * 8 + [-1] * 4      # HOME, 5 pages, 3 list lines; back up to the last pages
sc = ['wait 1500', 'listen', 'wait 3000']
caps = []
pos = 0
for i, e in enumerate(steps):
    if e: sc += ['spin SELECT %d' % e, 'wait 2500']
    pos += e
    sc += ['shot ../raw/edit_%02d.png' % i]
    caps.append('%s%s' % ('SELECT %+d: ' % e if e else '', 'HOME' if pos == 0 else 'page %d' % pos if pos <= 5 else 'list line %d' % (pos - 6)))
d = O + '/run_edit'
os.makedirs(d, exist_ok=True)
open(d + '/s.txt', 'w').write('\n'.join(sc) + '\n')
r = subprocess.run([H, d + '/s.txt', d], capture_output=True, text=True)
open(d + '/log.txt', 'w').write(r.stdout + r.stderr)
print('rc', r.returncode, [l for l in r.stdout.splitlines() if l.startswith('FAIL') or 'unknown' in l][:4])
try:
    F = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', 16)
    FB = ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf', 26)
except Exception:
    F = FB = ImageFont.load_default()
G, CH, cols = 16, 26, 7
rows = (len(steps) + cols - 1) // cols
W = Image.new('RGB', (cols * (480 + G) + G, 56 + rows * (480 + CH + G)), (30, 30, 32))
dr = ImageDraw.Draw(W)
dr.text((G, 12), "1.19.34: HOME's SELECT past the last page into the slots' list and back (2x, host simulator; BLOCK VIEW TABS)",
        font=FB, fill=(235, 235, 235))
for i, c in enumerate(caps):
    x, y = G + (i % cols) * (480 + G), 56 + (i // cols) * (480 + CH + G)
    dr.text((x, y + 4), '%d. %s' % (i + 1, c), font=F, fill=(200, 200, 205))
    W.paste(Image.open('%s/raw/edit_%02d.png' % (O, i)).convert('RGB').resize((480, 480), Image.NEAREST), (x, y + CH))
W.save(O + '/edit_film.png')
print(O + '/edit_film.png', W.size)

"""The added models over the kit's knobs, accents, lengths, retrigger, the bus (host simulator)."""
import numpy as np, subprocess, sys, os
from fwcmp import rd, HOST, OUT, BLK, FS
MOD = [('sd-brt', 1, 2), ('sd-hrd', 1, 3), ('cp-cls', 6, 1), ('cp-snp', 6, 2), ('bd-skt', 0, 2), ('sd-808', 1, 0), ('cp-std', 6, 0), ('bd-909', 0, 1)]
CASES = []   # (tag, setup lines, events, LEVEL/drive)
def add(tag, setup, ev, lv='60,0', nb=500): CASES.append((tag, setup, ev, lv, nb))
for name, ins, xm in MOD:
    base = ['kitset %d xm %d' % (ins, xm)]
    add(name + '_ship', base, [(0, ins, 16)])
    for k, vals in (('tune', (-12, 12)), ('dec', (-12, 12)), ('tone', (-12, 12)), ('att', (25,)), ('lev', (127, 0)), ('pan', (-50, 50))):
        for v in vals:
            add('%s_%s%+d' % (name, k, v), base + ['kitset %d %s %d' % (ins, k, v)], [(0, ins, 16)], nb=1600 if k == 'dec' else 500)
    for acc in (0, 1, 2):
        for ln in range(8):
            add('%s_a%d_l%d' % (name, acc, ln), base, [(0, ins, acc | ln << 2)], nb=1200)
    add(name + '_retrig20', base, [(0, ins, 16), (7, ins, 16), (14, ins, 18)], nb=700)
    add(name + '_retrig100', base, [(0, ins, 16), (34, ins, 16), (68, ins, 17)], nb=700)
    add(name + '_drive', base + ['kitset 0 amt 108'], [(0, ins, 18)], lv='127,5')
    add(name + '_comp', base + ['kitset 0 amt 0', 'kitset %d cs 127' % ins], [(0, ins, 18)], lv='60,32')
    add(name + '_send', base + ['kitset %d snd 127' % ins, 'kitset %d cs 0' % ins], [(0, ins, 16)])
RESET = lambda ins: ['kitset %d %s 0' % (ins, k) for k in ('tune', 'dec', 'tone', 'att', 'pan', 'snd')] + ['kitset %d lev 100' % ins, 'kitset %d cs 127' % ins, 'kitset 0 amt 0']
def run():
    L = ['wait 1500']
    for i, (tag, setup, ev, lv, nb) in enumerate(CASES):
        f = '%s/t%03d.ev' % (OUT, i); open(f, 'w').write(''.join('%d %d %d\n' % e for e in ev))
        ins = ev[0][1]
        L += setup + ['drseed', 'drwav %s/t_%s.wav %s %d %s' % (OUT, tag, f, nb, lv)] + RESET(ins)
    open(OUT + '/t.in', 'w').write('\n'.join(L) + '\n')
    r = subprocess.run([HOST, OUT + '/t.in', OUT], capture_output=True, text=True, cwd=OUT)
    if 'FAIL' in r.stdout or r.returncode: print(r.stdout[-3000:]); sys.exit(1)
def db(x): return 20 * np.log10(max(x, 1e-12))
if __name__ == '__main__':
    run()
    bad = 0; rows = {}
    for tag, setup, ev, lv, nb in CASES:
        x = rd('%s/t_%s.wav' % (OUT, tag)); m = np.abs(x).max(1)
        fin = np.all(np.isfinite(x)); pk = m.max()
        nzi = np.nonzero(m > 0)[0]; last = nzi.max() if len(nzi) else 0
        # the end: the level of the last 2 ms before silence, re the peak; the largest step there
        tail = m[max(last - int(.002 * FS), 0):last + 1].max() if len(nzi) else 0
        end_db = db(tail / pk) if pk else -999
        w = int(.010 * FS); e = np.array([np.sqrt((x[i:i + w] ** 2).mean()) for i in range(0, len(x) - w, w)])
        l40 = (np.nonzero(20 * np.log10(e / e.max() + 1e-15) > -40)[0].max() + 1) * w / FS if pk else 0
        rms100 = db(np.sqrt((x[:int(.1 * FS)] ** 2).mean()))
        # steps at retriggers: the largest jump between consecutive samples re the peak
        jmp = db(np.abs(np.diff(x, axis=0)).max() / pk) if pk else -999
        silent_end = last < len(m) - 10
        ok = fin and (pk < 0.999 or 'lev+127' in tag or 'drive' in tag) and (silent_end or 'dec+12' in tag or 'l7' in tag or 'l6' in tag)
        rows[tag] = (pk, l40, end_db, rms100, jmp, last / FS)
        if not ok: bad += 1
        print('%-4s %-24s peak %6.1f dB  rms100 %6.1f  len40 %.3f s  end at %.3f s, last 2 ms %6.1f dB re peak, max step %6.1f dB%s' % (
            'ok' if ok else 'BAD', tag, db(pk), rms100, l40, last / FS, end_db, jmp, '' if silent_end else '  (still sounding at the end of the render)'))
    print('cases %d, bad %d' % (len(CASES), bad))
    np.save(OUT + '/fwtest.npy', rows, allow_pickle=True)

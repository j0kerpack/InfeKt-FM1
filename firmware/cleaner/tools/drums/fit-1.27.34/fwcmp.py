"""Firmware models (host simulator, the real drum code) against the sketches: step 1's measures."""
import numpy as np, wave, subprocess, os, sys
from dev import *
HERE = os.path.dirname(os.path.abspath(__file__))
HOST = os.environ.get('HOSTSIM', '')            # the host simulator (rebuild/host_mk.sh mble OUT: OUT/h/fm1t/build/host/cleaner-mble_host)
OUT = os.environ.get('FWOUT', os.getcwd() + '/fw')   # its renders (cwd/fw)
os.makedirs(OUT, exist_ok=True)
BLK = 128; SP = 400
def rd(f):
    w = wave.open(f); d = np.frombuffer(w.readframes(w.getnframes()), np.uint8).reshape(-1, 3).astype(np.int32)
    v = d[:, 0] | d[:, 1] << 8 | d[:, 2] << 16; v = np.where(v >= 1 << 23, v - (1 << 24), v)
    return v.reshape(-1, 2).astype(float) / (1 << 23)
# (name, instrument, xm, sketch)
CASES = [('sd-808', 1, 0, None), ('sd-909', 1, 1, None), ('sd-brt', 1, 2, 'sd-brt'), ('sd-hrd', 1, 3, 'sd-hrd'),
         ('cp-std', 6, 0, None), ('cp-cls', 6, 1, 'cp-cl1'), ('cp-snp', 6, 2, 'cp-cl3'),
         ('bd-808', 0, 0, None), ('bd-909', 0, 1, None), ('bd-skt', 0, 2, 'bd-kik')]
def render(cases=CASES, nh=48, sb=16, extra=(), tag=''):
    L = ['wait 1500']
    for e in extra: L.append(e)
    for name, ins, xm, _ in cases:
        ev = '%s/h_%d_%d.ev' % (OUT, ins, sb)
        open(ev, 'w').write(''.join('%d %d %d\n' % (k * SP, ins, sb) for k in range(nh)))
        L += ['kitset %d xm %d' % (ins, xm), 'drseed', 'drwav %s/%s%s.wav %s %d 60,0' % (OUT, name, tag, ev, nh * SP)]
        L.append('kitset %d xm %d' % (ins, 1 if ins == 0 else 0))
    open(OUT + '/r.in', 'w').write('\n'.join(L) + '\n')
    r = subprocess.run([HOST, OUT + '/r.in', OUT], capture_output=True, text=True, cwd=OUT)
    if 'FAIL' in r.stdout or r.returncode: print(r.stdout[-2000:], r.stderr[-2000:]); sys.exit(1)
def hits(name, nh=48, tag='', n=N):
    x = rd('%s/%s%s.wav' % (OUT, name, tag)); m = x.mean(1)
    return np.array([m[k * SP * BLK:k * SP * BLK + n] for k in range(nh)]), x
if __name__ == '__main__':
    render()
    lev = {}
    for name, ins, xm, sk in CASES:
        H, x = hits(name)
        assert np.all(np.isfinite(x))
        lev[name] = (20 * np.log10(np.sqrt((H[:, :int(.1 * FS)] ** 2).mean())), 20 * np.log10(np.abs(H).max()))
        line = '%-7s rms100 %6.1f dB  peak %6.1f dB  len40 %.3f s' % (name, *lev[name], np.mean([length40(h) for h in H[:4]]))
        if sk:
            T = sketch_set(sk, [7] + list(range(3000, 3047))); a = stats(T); b = stats(H); sm, sw, ee, d = dist(b, a)
            a12 = stats(T, int(.012 * FS)); b12 = stats(H, int(.012 * FS)); s12 = dist(b12, a12)
            line += ' | bands mean %.2f worst %.1f | env %.2f | 12ms mean %.2f worst %.1f | sketch len40 %.3f' % (sm, sw, ee, s12[0], s12[1], np.mean([length40(t) for t in T[:4]]))
            print(line); print('        bands diff ' + ' '.join('%5.1f' % v for v in d))
        else: print(line)
    print('cent ' + ' '.join('%5.0f' % c for c in CENT))

"""Listening files (1.27.34): the firmware's drums (host simulator, one drum pattern per file: real level relation of
the kit, drums LEVEL 60, nothing normalised) and the sketches for comparison (a sketch scaled to the firmware model's
peak, the firmware's kick or snare beside it). 16-bit mono 44.1 kHz into out/."""
import numpy as np, wave, subprocess, os
from fwcmp import rd, HOST, OUT, BLK, FS
from dev import SKETCH
D = os.environ.get('LISTEN_OUT', os.getcwd() + '/out')
BEAT = 60 / 138 * FS
def blk(t): return int(round(t / BLK))
SOLO = 1.2 * FS                     # the hits alone, 1.2 s apart
def events(ins_solo, pat):          # pat: list of (instrument, beats) over two bars
    ev = [(blk(i * SOLO), ins_solo, 16) for i in range(3)]
    t0 = 3 * SOLO + 0.5 * FS
    for ins, beats in pat:
        ev += [(blk(t0 + b * BEAT), ins, 16) for b in beats]
    return sorted(ev), t0
def wr(name, x):
    w = wave.open('%s/%s.wav' % (D, name), 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(int(FS))
    w.writeframes((np.clip(x, -1, 1) * 32767).astype('<i2').tobytes()); w.close()
ALL = range(8); TWO_FOUR = [1, 3, 5, 7]
JOBS = {   # name: (models (ins, xm), solo instrument, pattern)
    'sd-808-firmware': ({1: 0}, 1, [(0, ALL), (1, TWO_FOUR)]),
    'sd-909-firmware': ({1: 1}, 1, [(0, ALL), (1, TWO_FOUR)]),
    'sd-brt-firmware': ({1: 2}, 1, [(0, ALL), (1, TWO_FOUR)]),
    'sd-hrd-firmware': ({1: 3}, 1, [(0, ALL), (1, TWO_FOUR)]),
    'cp-std-firmware': ({6: 0}, 6, [(0, ALL), (6, TWO_FOUR)]),
    'cp-cls-firmware': ({6: 1}, 6, [(0, ALL), (6, TWO_FOUR)]),
    'cp-snp-firmware': ({6: 2}, 6, [(0, ALL), (6, TWO_FOUR)]),
    'bd-808-firmware': ({0: 0, 1: 2}, 0, [(0, ALL), (1, TWO_FOUR)]),
    'bd-909-firmware': ({0: 1, 1: 2}, 0, [(0, ALL), (1, TWO_FOUR)]),
    'bd-skt-firmware': ({0: 2, 1: 2}, 0, [(0, ALL), (1, TWO_FOUR)]),
    'bd-skt-firmware-with-hrd': ({0: 2, 1: 3}, 0, [(0, ALL), (1, TWO_FOUR)]),
    'bd-skt-firmware-with-cls': ({0: 2, 6: 1}, 0, [(0, ALL), (6, TWO_FOUR)]),
    'bd-skt-firmware-with-snp': ({0: 2, 6: 2}, 0, [(0, ALL), (6, TWO_FOUR)]),
}
def render():
    L = ['wait 1500']
    for name, (mods, solo, pat) in JOBS.items():
        ev, t0 = events(solo, pat)
        f = '%s/l_%s.ev' % (OUT, name); open(f, 'w').write(''.join('%d %d %d\n' % e for e in ev))
        nb = blk(t0 + 8 * BEAT + 1.0 * FS)
        L += ['kitset %d xm %d' % (i, m) for i, m in mods.items()]
        L += ['drseed', 'drwav l_%s.wav l_%s.ev %d 60,0' % (name, name, nb)]
        L += ['kitset 0 xm 1', 'kitset 1 xm 0', 'kitset 6 xm 0']
    open(OUT + '/l.in', 'w').write('\n'.join(L) + '\n')
    r = subprocess.run([HOST, OUT + '/l.in', OUT], capture_output=True, text=True, cwd=OUT)
    assert 'FAIL' not in r.stdout and not r.returncode, r.stdout[-2000:]
if __name__ == '__main__':
    os.makedirs(D, exist_ok=True)
    render()
    fw = {}
    for name, (mods, solo, pat) in JOBS.items():
        x = rd('%s/l_%s.wav' % (OUT, name)).mean(1); fw[name] = x; wr(name, x)
    # the firmware's single sounds (to scale the sketches, and the partner in the sketch patterns)
    def one(name, ins):  # the first solo hit of a firmware file
        return fw[name][:int(SOLO)]
    kick909 = one('bd-909-firmware', 0)
    for sk, fwname, ins in (('sd-brt', 'sd-brt-firmware', 1), ('sd-hrd', 'sd-hrd-firmware', 1), ('cp-cl1', 'cp-cls-firmware', 6),
                            ('cp-cl3', 'cp-snp-firmware', 6), ('bd-kik', 'bd-skt-firmware', 0)):
        s = SKETCH[sk](np.random.default_rng(7)); s = s * np.abs(one(fwname, ins)).max() / np.abs(s).max()
        ev, t0 = events(ins, [])
        n = len(fw[fwname]); y = np.zeros(n)
        for i in range(3): j = int(blk(i * SOLO) * BLK); y[j:j + len(s)] += s[:n - j]
        partner = one('sd-brt-firmware', 1) if ins == 0 else kick909
        for b in range(8):
            j = int(blk(t0 + b * BEAT) * BLK)
            if ins == 0:
                y[j:j + len(s)] += s[:max(0, min(len(s), n - j))]
                if b % 2: y[j:j + len(partner)] += partner[:max(0, min(len(partner), n - j))]
            else:
                k = kick909[:int(BEAT)]
                y[j:j + len(k)] += k[:max(0, min(len(k), n - j))]
                if b % 2: y[j:j + len(s)] += s[:max(0, min(len(s), n - j))]
        out = fwname.replace('-firmware', '-sketch'); wr(out, y)
    print('\n'.join(sorted(os.listdir(D))))

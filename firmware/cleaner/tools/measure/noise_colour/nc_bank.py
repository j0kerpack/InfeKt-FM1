# SPDX-License-Identifier: GPL-3.0-only
"""nc_bank.py null BEFORE AFTER DIR ... | bands REF BEFORE AFTER DIR ...: the bank folders' patches (256-byte raw).
null: every patch on BEFORE and AFTER (a note, a chord, the tail; 3 s): bit-identical or not, against whether the patch has
      noise (byte 37 > 0, or a matrix slot on the noise volume, destination 23) or the noise FM (B 34 = 3).
bands: the patches with noise or noise FM as bank_bands.py (its bands, 0.3-3 s of C4 velocity 100, within 40 dB of the
      reference's loudest), the mean power over STARTS (6) start blocks; mean |difference|, rms and worst band, before and
      after. OUT/bank_null.json, OUT/bank_bands.json"""
from common import *
import bank_bands as bb
import hashlib


def pats(dirs):
    for d in dirs:
        for fn in sorted(os.listdir(d)):
            if fn.endswith('.raw'): yield os.path.basename(d.rstrip('/')).split('_')[-2][-1:] + fn[:-4], open(os.path.join(d, fn), 'rb').read()


def uses(p):
    s = [(64, 65, 66), (67, 68, 69), (67, 70, 71), (72, 73, 74), (72, 75, 76), (72, 77, 78), (103, 104, 105), (106, 107, 108), (109, 110, 111)]
    mod = any(p[PB + a] and p[PB + b] == 23 for a, b, c in s) or p[PB + 79] == 23 or p[PB + 81] == 23
    return dict(noise=p[37] > 0, modvol=mod, nfm=p[PB + 34] == 3)


def null(a, b, dirs):
    ev = [('on', 60, 100), ('run', 300), ('on', 48, 90), ('on', 67, 90), ('on', 72, 90), ('run', 400), ('off', 60), ('off', 48), ('off', 67), ('off', 72), ('run', 400)]
    P = list(pats(dirs)); r = pmap(lambda q: np.array_equal(mlab.render(a, q[1], ev), mlab.render(b, q[1], ev)), P)
    o = [dict(patch=n, same=bool(s), **uses(p)) for (n, p), s in zip(P, r)]
    clean = [q for q in o if not (q['noise'] or q['modvol'] or q['nfm'])]
    print('patches without noise and noise FM: %d, bit-identical: %d' % (len(clean), sum(q['same'] for q in clean)))
    rest = [q for q in o if q not in clean]
    print('with: %d, changed: %d; unchanged: %s' % (len(rest), sum(not q['same'] for q in rest), [q['patch'] for q in rest if q['same']]))
    save('bank_null', o)


def bands(engs, dirs):
    ST = [30, 47, 71, 83, 113, 151][:int(os.environ.get('STARTS', '6'))]; o = []
    for n, p in pats(dirs):
        u = uses(p)
        if not (u['noise'] or u['modvol'] or u['nfm'] and p[27]): continue
        r = pmap(lambda j: bb.bands(mlab.render(j[0], p, bb.EV, None, j[1])), [(e, s) for e in engs for s in ST])
        X = np.array(r).reshape(3, len(ST), -1); B = 10 * np.log10(X.mean(1)); m = B[0] > B[0].max() - 40
        h = 10 * np.log10(X[0, ::2].mean(0)) - 10 * np.log10(X[0, 1::2].mean(0))
        q = dict(patch=n, vol=p[37], colour=p[39], nfm=bool(u['nfm'] and p[27]), floor=float(np.sqrt(np.mean(h[m] ** 2)) / 2))
        for i, t in ((1, 'before'), (2, 'after')):
            d = B[i][m] - B[0][m]; k = np.argmax(np.abs(d))
            q[t] = dict(mean=float(np.mean(np.abs(d))), rms=float(np.sqrt(np.mean(d ** 2))), worst=float(d[k]), at=float(bb.CB[m][k]))
        o.append(q); print('%s vol %3d col %3d%s | floor %.2f | before mean %.2f rms %.2f worst %+.1f @%5.0f | after mean %.2f rms %.2f worst %+.1f @%5.0f' % (
            (n, q['vol'], q['colour'], ' NFM' if q['nfm'] else '    ', q['floor']) + sum([(q[t]['mean'], q[t]['rms'], q[t]['worst'], q[t]['at']) for t in ('before', 'after')], ())), flush=True)
    for s, f in (('all', lambda q: True), ('colour 64', lambda q: q['colour'] == 64), ('colour > 64', lambda q: q['colour'] > 64), ('noise FM', lambda q: q['nfm'])):
        Q = [q for q in o if f(q)]
        print('%s (%d): ' % (s, len(Q)) + ', '.join('%s mean %.3f rms %.3f mean |worst| %.2f' % (t, np.mean([q[t]['mean'] for q in Q]), np.mean([q[t]['rms'] for q in Q]), np.mean([abs(q[t]['worst']) for q in Q])) for t in ('before', 'after')))
    save('bank_bands', o)


if __name__ == '__main__':
    if sys.argv[1] == 'null': null(sys.argv[2], sys.argv[3], sys.argv[4:])
    else: bands(sys.argv[2:5], sys.argv[5:])

# SPDX-License-Identifier: GPL-3.0-only
"""verify_ref.py: check the digital render of the analog output test, section by section.

    verify_ref.py RENDER.wav SECTIONS.json [--plot FILE.png] [--json FILE.json]

RENDER.wav: the stream rendered with mid2ref.py (46,875 Hz); SECTIONS.json: make_midi.py's section table. Prints, per
section, what the stream does in the digital domain: fundamentals, levels, harmonics, steps, peaks, the noise's
flatness, what is in the silence. Levels: 'dBFS' of a tone = its rms + 3.01 dB (a sine's peak against full scale);
peak = the largest sample. THD = H2..H10 (below 23 kHz) against H1; 'other' = all power except DC, H1 and the
harmonics, against H1 (images, leakage, noise)."""
import argparse, json, wave
import numpy as np
from scipy import signal

FS = 46875.0


def read_wav(path):
    w = wave.open(path)
    assert w.getframerate() == int(FS) and w.getsampwidth() == 3
    b = np.frombuffer(w.readframes(w.getnframes()), dtype=np.uint8).reshape(-1, 3)
    v = b[:, 0].astype(np.int32) | b[:, 1].astype(np.int32) << 8 | b[:, 2].astype(np.int32) << 16
    return (((v << 8) >> 8).astype(np.float64) / (1 << 23)).reshape(-1, w.getnchannels())


def seg(x, t0, t1):
    return x[int(round(t0 * FS)):int(round(t1 * FS))]


def db(v):
    return 20 * np.log10(max(v, 1e-12))


def sine_level(s):
    return db(np.sqrt(2 * np.mean(s ** 2)))


def tone(s, f_exp):
    """f1 measured, harmonics (dB re H1), THD dB, other dB, the largest non-harmonic line (dB re H1, Hz)"""
    s = s - s.mean(); n = len(s)
    X = np.fft.rfft(s * signal.windows.blackmanharris(n)); P = np.abs(X) ** 2   # side lobes -92 dB
    df = FS / n; hw = max(4, min(int(np.ceil(3.0 / df)), int(0.45 * f_exp / df)))  # main lobe +-4 bins
    k0 = int(round(f_exp / df)); lo, hi = max(k0 - 3 * hw, 1), k0 + 3 * hw
    k = lo + int(np.argmax(P[lo:hi]))
    a, b, c = np.log(P[k - 1:k + 2] + 1e-300); q = 0.5 * (a - c) / (a - 2 * b + c); f1 = (k + q) * df
    used = np.zeros(len(P), bool); used[:hw + 1] = True

    def band(f):
        j = int(round(f / df)); m = slice(max(j - hw, 0), j + hw + 1); used[m] = True; return P[m].sum()
    p1 = band(f1)
    hs = [band(h * f1) / p1 for h in range(2, 11) if h * f1 < FS / 2 - 2 * hw * df]
    other = P[~used].sum() / p1
    Q = np.where(used, 0, P); j = int(np.argmax(Q))
    big = Q[max(j - hw, 0):j + hw + 1].sum() / p1
    return f1, [10 * np.log10(h + 1e-30) for h in hs], 10 * np.log10(sum(hs)) if hs else np.nan, 10 * np.log10(other + 1e-30), \
        (10 * np.log10(big + 1e-30), j * df)


def thirds(s, lo=25, hi=23400):
    f, P = signal.welch(s, FS, nperseg=8192)
    cs = 1000 * 2 ** (np.arange(-16, 14) / 3)
    out = []
    for fc in cs:
        m = (f >= fc * 2 ** (-1 / 6)) & (f < fc * 2 ** (1 / 6))
        if fc >= lo and fc * 2 ** (1 / 6) <= hi and m.any():
            out.append((fc, 10 * np.log10(P[m].mean())))
    return f, P, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('wav'); ap.add_argument('sections'); ap.add_argument('--plot'); ap.add_argument('--json')
    a = ap.parse_args()
    x = read_wav(a.wav); S = json.load(open(a.sections))
    sec = {s['name']: s for s in S['sections']}
    R = {}
    print('render: %d frames (%.2f s), stream %.2f s; L == R everywhere: %s; peak %.4f (%.2f dBFS) at %.2f s'
          % (len(x), len(x) / FS, S['length'], bool(np.array_equal(x[:, 0], x[:, 1])), np.max(np.abs(x)),
             db(np.max(np.abs(x))), np.argmax(np.max(np.abs(x), 1)) / FS))
    m = x[:, 0]
    # markers
    for nm in ('start', 'end'):
        e = [v for v in sec[nm]['events'] if v.get('tag') == 'marker'][0]
        s = seg(m, e['t'] - 0.05, e['t'] + 0.2)
        on = np.argmax(np.abs(s) > 1e-3) / FS + e['t'] - 0.05
        dec = np.nonzero(np.abs(s) > 1e-4)[0][-1] / FS + e['t'] - 0.05
        print('%s marker: note-on %.4f s, first sample above -60 dBFS %.4f s, peak %.2f dBFS, last above -80 dBFS %.4f s'
              % (nm, e['t'], on, db(np.max(np.abs(s))), dec))
        R[nm] = dict(t=e['t'], onset=on, peak=db(np.max(np.abs(s))))
    # silence
    s = seg(x, sec['silence']['events'][0]['t'], sec['silence']['end'])
    nz = np.count_nonzero(s)
    vals, cnt = np.unique(np.round(s[:, 0] * (1 << 23)).astype(int), return_counts=True)
    print('silence %.2f-%.2f s: max |x| %.3g (%.1f dBFS), rms %.1f dBFS, nonzero samples %d of %d, values (LSB:count) %s'
          % (sec['silence']['events'][0]['t'], sec['silence']['end'], np.max(np.abs(s)), db(np.max(np.abs(s))),
             db(np.sqrt(np.mean(s ** 2))), nz, s.size, dict(zip(vals[:6].tolist(), cnt[:6].tolist()))))
    R['silence'] = dict(max=float(np.max(np.abs(s))), nonzero=int(nz))
    # tones (sweep, steps, saw keys)
    rows = []
    print('sweep: key  f_exp Hz  f_meas Hz  level dBFS  H2 H3 H4 H5 dB  THD dB  other dB  largest other line')
    for e in [v for v in sec['sweep']['events'] if 'keys' in v]:
        s = seg(m, e['t'] + min(0.3, e['dur'] * 0.25), e['t'] + e['dur'] - 0.05)
        f1, hs, thd, oth, big = tone(s, e['hz'][0]); lv = sine_level(s)
        rows.append(dict(key=e['keys'][0], f_exp=e['hz'][0], f=f1, lvl=lv, h=hs, thd=thd, other=oth, big=big))
        print('  %3d %9.2f %10.3f %8.2f   %s %7.1f %8.1f   %.1f dB at %.0f Hz'
              % (e['keys'][0], e['hz'][0], f1, lv, ' '.join('%5.1f' % h for h in hs[:4]).ljust(23), thd, oth, *big))
    R['sweep'] = rows
    # gaps between sweep tones: the level 0.1 s after a note-off
    ev = [v for v in sec['sweep']['events'] if 'keys' in v]
    g = [db(np.max(np.abs(seg(m, v['t'] + v['dur'] + 0.1, v['t'] + v['dur'] + 0.15)))) for v in ev]
    print('sweep gaps: peak 0.10-0.15 s after each note-off: at most %.1f dBFS' % max(g))
    # steps
    print('steps: step  key  f Hz  level dBFS  step dB  H2 H3 H4 H5  THD dB  other dB')
    st = [v for v in sec['steps']['events'] if 'keys' in v]
    srows = []
    for e in st:
        s = seg(m, e['t'] + 0.3, e['t'] + e['dur'] - 0.05)
        f1, hs, thd, oth, big = tone(s, e['hz'][0])
        srows.append(dict(step=e['tag'], key=e['keys'][0], f=f1, lvl=sine_level(s), h=hs, thd=thd, other=oth,
                          peak=float(np.max(np.abs(s)))))
    for r in srows:
        prev = [q for q in srows if q['key'] == r['key'] and int(q['step'][4:]) == int(r['step'][4:]) - 1]
        r['step_db'] = r['lvl'] - prev[0]['lvl'] if prev else 0.0
        print('  %s %3d %8.2f %8.2f %7.2f   %s %6.1f %7.1f'
              % (r['step'], r['key'], r['f'], r['lvl'], r['step_db'], ' '.join('%5.1f' % h for h in r['h'][:4]).ljust(23),
                 r['thd'], r['other']))
    R['steps'] = srows
    # imd
    print('imd: products in dB re the stronger tone')
    for e in [v for v in sec['imd']['events'] if 'keys' in v]:
        s = seg(m, e['t'] + 0.3, e['t'] + e['dur'] - 0.05); s = s - s.mean(); n = len(s)
        P = np.abs(np.fft.rfft(s * signal.windows.blackmanharris(n))) ** 2; df = FS / n

        def pw(f): j = int(round(f / df)); return P[max(j - 6, 0):j + 7].sum()

        def peak(f):   # the measured line near the nominal one (the render is about 2 cents sharp)
            j = int(round(f / df)); w = int(0.01 * f / df) + 8; return (j - w + int(np.argmax(P[j - w:j + w]))) * df
        f1, f2 = peak(e['hz'][0]), peak(e['hz'][1]); p1, p2 = pw(f1), pw(f2); ref = max(p1, p2)
        prods = {'f2-f1': f2 - f1, '2f1-f2': 2 * f1 - f2, '2f2-f1': 2 * f2 - f1, 'f1+f2': f1 + f2,
                 'f2-2f1': f2 - 2 * f1, 'f2+2f1': f2 + 2 * f1}
        pr = {k: 10 * np.log10(pw(abs(v)) / ref + 1e-30) for k, v in prods.items() if 20 < abs(v) < FS / 2 - 50
              and min(abs(abs(v) - f1), abs(abs(v) - f2)) > 10 * df}
        print('  %-11s %.1f + %.1f Hz: tone levels differ %.2f dB, rms %.2f dBFS, peak %.2f dBFS; %s'
              % (e['tag'], f1, f2, 10 * np.log10(p2 / p1), db(np.sqrt(np.mean(s ** 2))), db(np.max(np.abs(s))),
              ' '.join('%s %.1f' % kv for kv in pr.items())))
        R.setdefault('imd', []).append(dict(tag=e['tag'], f=[f1, f2], peak=db(np.max(np.abs(s))), prods=pr,
                                            rms=db(np.sqrt(np.mean(s ** 2)))))
    # saw
    print('saw: key  f Hz  rms dBFS  peak dBFS  harmonics 2..5 dB re 1')
    for e in [v for v in sec['saw']['events'] if 'keys' in v]:
        s = seg(m, e['t'] + 0.2, e['t'] + e['dur'] - 0.05)
        if e.get('tag') == 'chord':
            clip = int(np.sum(np.abs(seg(x, e['t'], e['t'] + e['dur'])) >= 1 - 2 ** -22))
            print('  chord %s: rms %.2f dBFS, peak %.2f dBFS, samples at full scale %d'
                  % (e['keys'], db(np.sqrt(np.mean(s ** 2))), db(np.max(np.abs(s))), clip))
            R['chord'] = dict(peak=db(np.max(np.abs(s))), rms=db(np.sqrt(np.mean(s ** 2))), clipped=clip)
            continue
        f1, hs, thd, oth, big = tone(s, e['hz'][0])
        print('  %3d %8.2f %7.2f %7.2f   %s' % (e['keys'][0], f1, db(np.sqrt(np.mean(s ** 2))), db(np.max(np.abs(s))),
                                             ' '.join('%5.1f' % h for h in hs[:4])))
        R.setdefault('saw', []).append(dict(key=e['keys'][0], f=f1, rms=db(np.sqrt(np.mean(s ** 2))),
                                            peak=db(np.max(np.abs(s))), h=hs))
    # noise
    e = [v for v in sec['noise']['events'] if 'keys' in v][0]
    s = seg(m, e['t'] + 0.3, e['t'] + e['dur'] - 0.05)
    f, P, th = thirds(s)
    lv = np.array([v for _, v in th]); fc = [c for c, _ in th]
    print('noise: rms %.2f dBFS, peak %.2f dBFS, third-octave bands %.0f Hz - %.0f Hz: spread %.2f dB (min %.2f at %.0f, '
          'max %.2f at %.0f), std %.2f dB; density at 21-23 kHz vs 1-2 kHz: %+.2f dB'
          % (db(np.sqrt(np.mean(s ** 2))), db(np.max(np.abs(s))), fc[0], fc[-1], lv.max() - lv.min(), lv.min(),
             fc[int(np.argmin(lv))], lv.max(), fc[int(np.argmax(lv))], lv.std(),
             10 * np.log10(P[(f > 21000) & (f < 23000)].mean() / P[(f > 1000) & (f < 2000)].mean())))
    R['noise'] = dict(rms=db(np.sqrt(np.mean(s ** 2))), peak=db(np.max(np.abs(s))), bands=th, spread=float(lv.max() - lv.min()))
    if a.json:
        json.dump(R, open(a.json, 'w'), indent=1, default=float)
    if a.plot:
        import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
        fig, ax = plt.subplots(4, 1, figsize=(11, 14))
        hop = 2048; env = [db(np.max(np.abs(m[i:i + hop]))) for i in range(0, len(m), hop)]
        ax[0].plot(np.arange(len(env)) * hop / FS, env, lw=.7); ax[0].set_ylim(-150, 3)
        for s_ in S['sections']:
            ax[0].axvline(s_['start'], color='k', lw=.5); ax[0].text(s_['start'], -10, s_['name'], fontsize=8)
        ax[0].set_title('render: peak per 44 ms (dBFS)'); ax[0].set_xlabel('s')
        ax[1].semilogx([r['f'] for r in rows], [r['lvl'] for r in rows], 'o-', ms=3, label='level dBFS')
        ax[1].semilogx([r['f'] for r in rows], [r['thd'] for r in rows], 's-', ms=3, label='THD dB')
        ax[1].semilogx([r['f'] for r in rows], [r['other'] for r in rows], '^-', ms=3, label='other dB')
        ax[1].legend(); ax[1].grid(True, which='both', alpha=.3); ax[1].set_title('sweep tones'); ax[1].set_xlabel('Hz')
        for k in (19, 60, 87):
            q = [r for r in srows if r['key'] == k]
            ax[2].plot([r['lvl'] for r in q], [r['thd'] for r in q], 'o-', label='key %d (%.0f Hz)' % (k, q[0]['f']))
        ax[2].legend(); ax[2].grid(alpha=.3); ax[2].set_xlabel('level dBFS'); ax[2].set_ylabel('THD dB')
        ax[2].set_title('level steps: stimulus THD')
        ax[3].semilogx(f[1:], 10 * np.log10(P[1:]), lw=.5); ax[3].semilogx(fc, lv, 'o-')
        ax[3].set_title('noise: Welch PSD and third-octave means'); ax[3].set_xlabel('Hz'); ax[3].grid(True, which='both', alpha=.3)
        fig.tight_layout(); fig.savefig(a.plot, dpi=90)


if __name__ == '__main__':
    main()

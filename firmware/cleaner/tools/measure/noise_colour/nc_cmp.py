# SPDX-License-Identifier: GPL-3.0-only
"""nc_cmp.py TAG ...: each engine's spectra (nc_sweep.py) minus the reference's, third-octave bands, every colour: the
largest differences, the scatter, a heat map each (OUT/../TAG.png, one colour scale), OUT/cmp.json."""
from common import *
BANK = [63, 64, 68, 70, 72, 79, 92, 96, 97, 98, 105, 106, 114, 119, 127]     # the factory patches' colours


def third(tag, k='P'):
    d = np.load(os.path.join(OUT, 'psd_%s.npz' % tag)); f = np.fft.rfftfreq(NFFT, 1 / FS)
    return np.array([db(band_power(f, a.astype(float), THIRD, 1 / 3)) for a in d[k]]), 10 * np.log10(d['ms'])


def stats(D):
    n = lambda i, j: '%+.2f @%s' % (D[i, j], NAMES[j])
    rows = []
    for c in range(len(D)):
        m = 3 + int(np.argmax(np.abs(D[c, 3:28]))); rows.append((float(D[c, m]), NAMES[m], float(D[c, 0]), float(D[c, 28])))
    return rows


def plot(D, title, fn):
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.colors import LinearSegmentedColormap, SymLogNorm
    div = LinearSegmentedColormap.from_list('d', ['#0d366b', '#2a78d6', '#f0efec', '#e34948', '#7d1f1f'])
    fig, ax = plt.subplots(figsize=(16, 11), facecolor='#fcfcfb')
    im = ax.imshow(D, aspect='auto', cmap=div, norm=SymLogNorm(linthresh=1, linscale=1, vmin=-17, vmax=17, base=10), origin='lower',
                   interpolation='nearest')
    ax.set_xticks(range(29), NAMES, rotation=90); ax.set_yticks(list(range(0, 128, 8)) + [127])
    ax.axhline(63.5, color='#52514e', lw=.8); ax.axhline(64.5, color='#52514e', lw=.8)
    ax.set_xlabel('third-octave band (Hz)'); ax.set_ylabel('noise colour'); ax.set_title(title, loc='left')
    cb = fig.colorbar(im, ax=ax, pad=.01, ticks=[-16, -8, -4, -2, -1, -.5, 0, .5, 1, 2, 4, 8, 16]); cb.ax.set_yticklabels(['-16', '-8', '-4', '-2', '-1', '-0.5', '0', '0.5', '1', '2', '4', '8', '16'])
    cb.set_label('dB (linear to 1 dB, logarithmic beyond)')
    fig.savefig(fn, dpi=132, bbox_inches='tight'); plt.close(fig)


if __name__ == '__main__':
    R, r0 = third('ref'); h = np.abs(third('ref', 'H1')[0] - third('ref', 'H2')[0]) / 2
    o = {'bands': NAMES, 'ref': R.round(3).tolist(), 'scatter_ref': np.sqrt((h ** 2).mean(0)).round(3).tolist()}
    print('scatter (1 sigma, one 60 s render):', dict(zip(NAMES[:8], np.round(o['scatter_ref'][:8], 2))))
    for t in sys.argv[1:]:
        X, x0 = third(t); D = X - R; o[t] = D.round(3).tolist(); o[t + '_rms'] = (x0 - r0).round(3).tolist()
        st = stats(D); C = np.abs(D[:, 3:28])
        print('\n%s: 63 Hz-16 kHz: rms %.2f, largest %.2f; bands over 0.5: %d of %d; 31.5 Hz over 1: %d, 20 kHz over 1: %d colours; broadband %.2f..%.2f'
              % (t, np.sqrt((C ** 2).mean()), C.max(), (C > .5).sum(), C.size, (np.abs(D[:, 0]) > 1).sum(), (np.abs(D[:, 28]) > 1).sum(), (x0 - r0).min(), (x0 - r0).max()))
        b = np.argwhere(C > .5); print('  over 0.5:', ' '.join('%d@%s:%+.2f' % (c, NAMES[j + 3], D[c, j + 3]) for c, j in sorted(b.tolist(), key=lambda q: -C[q[0], q[1]])[:40]))
        print('| colour | rms | largest 63 Hz-16 kHz | 31.5 Hz | 20 kHz |')
        for c in sorted(set(list(range(0, 128, 8)) + BANK + [60, 65])):
            print('| %d | %+.2f | %+.2f @ %s | %+.2f | %+.2f |' % ((c, (x0 - r0)[c]) + st[c]))
        plot(D, '%s: own engine minus reference, noise alone, third-octave bands (60 s a colour)' % t, os.path.join(os.path.dirname(OUT), t + '.png'))
    save('cmp', o)

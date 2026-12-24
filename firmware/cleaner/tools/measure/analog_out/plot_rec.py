# SPDX-License-Identifier: GPL-3.0-only
"""plot_rec.py: the pictures for analyse_rec.py's results.

    plot_rec.py REC.wav TWIN.wav SECTIONS.json OUTDIR      (after analyse_rec.py with the same arguments)

Writes overview.png (level over time, sections, bad blocks), clicks.png (typical bad blocks: recording, aligned twin,
difference), response.png (frequency response), distortion.png (harmonics against level, level linearity),
silence.png (noise floor) and timing.png into OUTDIR (under build/, never into git)."""
import json, os, sys
import numpy as np
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analyse_rec import Analysis, db

plt.rcParams.update({'font.size': 11, 'axes.grid': True, 'grid.alpha': .3, 'axes.spines.top': False, 'axes.spines.right': False})
BLUE, RED, GREY = '#2a6fbb', '#c8402f', '#777777'


def main():
    rec, twin, sec, out = sys.argv[1:5]; R = json.load(open(os.path.join(out, 'results.json')))
    a = Analysis(rec, twin, sec); a.poles = R['highpass']['1']['fc']; fr = a.fr
    for s, n in R['bad_runs']: a.bad[s:s + n] = True
    save = lambda f, n: (f.tight_layout(), f.savefig(os.path.join(out, n), dpi=100), plt.close(f))
    tones = {(q['sec'], q['t']): q for q in R['tones']}

    # overview
    f, ax = plt.subplots(3, 1, figsize=(16, 10), sharex=True, gridspec_kw=dict(height_ratios=[4, 1, 1.5])); h = 480
    p = np.abs(a.r[:len(a.r) // h * h]).reshape(-1, h).max(1); t = np.arange(len(p)) * h / fr
    ax[0].plot(t, db(p), lw=.7, color=BLUE); ax[0].set_ylim(-100, 6); ax[0].set_ylabel('peak per 10 ms (dBFS)')
    ax[0].set_title('Recording: level, sections and the %d blocks that are bit-exact copies of their neighbour (block %.4f samples)' % (R['copies']['n'], R['copies']['block']))
    for i, s in enumerate(R['sections']):
        for x in ax: x.axvspan(s['t0'], s['t1'], color='k', alpha=.05 * (i % 2), lw=0)
        if s['t1'] - s['t0'] > 5: ax[0].text((s['t0'] + s['t1']) / 2, 2, '%s\n%d' % (s['name'], s['copies']), ha='center', va='center', fontsize=10)
    st = np.array(R['copies']['starts']) / fr
    ax[1].vlines(st, 0, 1, lw=.6, color=RED); ax[1].set_yticks([]); ax[1].set_ylabel('copies')
    ax[2].hist(st, np.arange(0, R['seconds'] + 1, 1), color=RED); ax[2].set_ylabel('copies per second'); ax[2].set_xlabel('recording time (s)'); ax[2].set_xlim(0, R['seconds'])
    save(f, 'overview.png')

    # clicks: runs inside well aligned notes
    pick = []
    for key, n in ((28, 1), (42, 1), (48, 2), (56, 1), (66, 2), (19, 1)):
        q = [q for q in R['tones'] if q['key'] == key and q['sec'] in ('sweep', 'steps') and q['null'] < -50 and any(v[6] < -20 and v[4] > -30 for v in [[0] + c for c in q.get('content', [])])]
        if q:
            c = [c for c in q[0]['content'] if c[5] < -20 and c[3] > -30]; c.sort(key=lambda c: abs(c[1] - n * 192)); pick.append((q[0], c[0]))
    f, ax = plt.subplots(len(pick), 2, figsize=(16, 2.9 * len(pick)), squeeze=False)
    for (q, c), (x, y) in zip(pick, ax):
        e = [e for e in a.ev if e['t'] == q['t']][0]; a.align(e, q['f'] / a.rho); L = a.last; o = c[0] - L['i']; w = slice(max(o - 500, 0), o + c[1] + 500)
        ms = (np.arange(w.start, w.start + len(L['x'][w])) - o) / fr * 1e3
        x.plot(ms, L['q'][w], color=GREY, lw=3, alpha=.5, label='aligned twin'); x.plot(ms, L['x'][w], '.-', color=BLUE, ms=2, lw=.8, label='recording')
        y.plot(ms, L['x'][w] - L['q'][w], color=RED, lw=.8, label='difference')
        for v in (x, y):
            for b in np.arange(0, c[1] + 97, 192): v.axvline(b / fr * 1e3, color='k', lw=.5, ls=':')
        x.set_title('%.1f Hz at %.1f dBFS, file time %.4f s: %d samples bad' % (q['f'], q['rec'], c[0] / fr, c[1])); y.set_title('difference; content of the bad stretch = what belongs 192 samples later')
        x.legend(loc='upper right', fontsize=9)
    ax[-1][0].set_xlabel('ms from the start of the bad stretch'); ax[-1][1].set_xlabel('ms'); save(f, 'clicks.png')

    # response
    f, ax = plt.subplots(2, 1, figsize=(16, 11)); m = R['gain_mid']; q = [q for q in R['tones'] if q['sec'] == 'sweep']; F = np.array([v['f'] for v in q]); D = np.array([v['diff'] for v in q]) - m
    g = np.geomspace(1.5, 23000, 800); hp = R['highpass']['1']['fc'][0]; nb = np.array(R['noise'])
    for x in ax:
        x.semilogx(F, D, 'o-', color=BLUE, ms=5, label='sweep tones (recording - twin)'); x.semilogx(g, -10 * np.log10(1 + (hp / g) ** 2), '--', color=GREY, label='first-order high-pass %.2f Hz' % hp)
        x.set_ylabel('dB re mid band'); x.set_xlabel('Hz')
    ax[1].errorbar(nb[:, 0], nb[:, 1], nb[:, 2] * 1.4, fmt='s', ms=4, color=RED, alpha=.6, label='noise, third octaves (+- 1 sigma)')
    ax[1].plot(*np.array(R['noise_hf']).T, '-', color=RED, lw=1, label='noise, 500 Hz bands')
    for k, col in ((60, '#5a9e4b'), (72, '#8a5fb0')):
        s = [v for v in R['tones'] if v['sec'] == 'saw' and v['key'] == k][0]; n = len(s['hr'])
        ax[1].plot([(i + 2) * s['f'] for i in range(n)], np.array(s['hr']) - np.array(s['ht']) + s['diff'] - m, '.', ms=5, color=col, label='saw key %d, harmonics' % k)
    ax[1].set_ylim(-1.2, .8); ax[0].set_title('Frequency response: unit output stage and interface together'); ax[0].legend(); ax[1].legend(loc='lower center', ncol=3); save(f, 'response.png')

    # distortion and linearity
    f, ax = plt.subplots(1, 4, figsize=(16, 5.5))
    for x, (k, nm) in zip(ax, ((19, '98 Hz'), (60, '1048 Hz'), (87, '4983 Hz'))):
        s = [v for v in R['tones'] if v['sec'] == 'steps' and v['key'] == k]
        for h, col in ((0, BLUE), (1, RED)):
            for kind, ls, l in (('hr', 'o-', 'recording'), ('ht', '--', 'twin'), ('hd', ':', 'difference (vector)')):
                x.plot([v['rec'] for v in s], [v[kind][h] for v in s], ls, color=col, ms=4, label='H%d %s' % (h + 2, l))
        x.set_title(nm); x.set_xlabel('tone level (dBFS)'); x.set_ylim(-125, -70)
        ax[3].plot([v['rec'] for v in s], [v['diff'] - m for v in s], 'o-', ms=4, label=nm)
    ax[0].legend(fontsize=8); ax[0].set_ylabel('dB re the tone'); ax[3].set_title('gain against level (dB)'); ax[3].set_ylim(-.1, .1); ax[3].legend(); ax[3].set_xlabel('tone level (dBFS)'); save(f, 'distortion.png')

    # silence
    f, x = plt.subplots(figsize=(16, 6)); s = R['silence_psd']; x.semilogx(s['f'][1:], s['db'][1:], lw=.5, color=BLUE)
    for h in (50, 60, 100, 120, 150): x.axvline(h, color=RED, lw=.5, ls=':')
    x.set_ylim(-160, -120); x.set_ylabel('dBFS (rms) per Hz'); x.set_xlabel('Hz'); x.set_title('Silence section: no visible hum (dotted: mains lines)'); save(f, 'silence.png')

    # timing
    f, x = plt.subplots(figsize=(16, 5)); x.plot(*np.array(R['timing']['dev']).T, 'o', color=BLUE, ms=4); x.set_xlabel('test time (s)')
    x.set_ylabel('note-on against a straight line (ms)'); x.set_title('Event timing: %.0f ppm fast overall; the unit rounds to 2.73 ms blocks' % -R['timing']['scale_ppm']); save(f, 'timing.png')


if __name__ == '__main__':
    main()

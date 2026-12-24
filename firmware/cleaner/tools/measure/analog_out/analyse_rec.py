# SPDX-License-Identifier: GPL-3.0-only
"""analyse_rec.py: a volunteer's recording of the analog output test against its digital twin.

    analyse_rec.py REC.wav TWIN.wav SECTIONS.json OUTDIR

REC.wav: the recording (any rate, 16/24/32 bit PCM; the left channel is used, L == R is checked); TWIN.wav: the
digital render (mid2ref.py, 46,875 Hz); SECTIONS.json: make_midi.py's table. Writes OUTDIR/results.json (every number)
and prints the tables; plot_rec.py draws them. Audio-derived: OUTDIR belongs under build/, never into git.

Method
1. copies: every run of >= 20 samples that is bit for bit a copy of what lies 16..4096 samples earlier. An analog
   signal with converter noise never repeats, so a copy is proof of a fault in the recording chain.
2. alignment: the two markers give the coarse time map, the clean tones the clock ratio; every note is then
   aligned on its own (sub-sample) by a null against the twin resampled to the recording's rate.
3. bad blocks: the copies' grid (block length, phase, drift) is laid over each tone, and every block whose residual
   against the tone's own harmonic model stands out is masked. This also finds bad blocks that left no copy.
4. all levels, harmonics and responses come from windowed least-squares fits on the unmasked samples only, for the
   recording and the twin alike. Levels: dBFS of a sine's peak."""
import argparse, json, os
import numpy as np
from scipy.io import wavfile
from scipy.optimize import least_squares

FT = 46875.0
db = lambda v: 20 * np.log10(np.maximum(np.abs(v), 1e-12))


def load(path):
    fs, d = wavfile.read(path)
    full = {'int16': 2.0 ** 15, 'int32': 2.0 ** 31, 'float32': 1.0}[str(d.dtype)]
    d = d.reshape(len(d), -1)
    return float(fs), d[:, 0] / full, bool(np.array_equal(d[:, 0], d[:, -1]))


# ---------------------------------------------------------------- 1 copies
def find_copies(x, minlen=20, lo=16, hi=4096, w=8):
    """[(start of the second copy, length, lag)]"""
    q = np.round(x * 2 ** 31).astype(np.int64)
    k = np.random.default_rng(1).integers(1, 2 ** 62, w, dtype=np.int64) | 1
    n = len(q) - w + 1; h = np.zeros(n, np.int64)
    for i in range(w): h += q[i:n + i] * k[i]                 # wraps: a rolling hash
    var = np.zeros(n, bool)                                   # ignore digital silence / constant stretches
    for i in range(1, w): var |= q[i:n + i] != q[:n]
    o = np.argsort(h, kind='stable'); s = np.flatnonzero(h[o][1:] == h[o][:-1])
    a, b = o[s], o[s + 1]; m = var[a] & (b - a >= lo) & (b - a <= hi); a, b = a[m], b[m]
    r = np.argsort(b); a, b = a[r], b[r]; out = []
    for i, j in zip(a, b):
        if out and j == out[-1][1] + 1 and j - i == out[-1][2]: out[-1][1] = j
        else: out.append([j, j, j - i])
    return [(int(p), int(q_ - p + w), int(l)) for p, q_, l in out if q_ - p + w >= minlen]


class Grid:
    """block borders: border(n) = p + n * B, fitted through the copies' starts"""
    def __init__(self, copies):
        self.ok = len(copies) >= 5
        if not self.ok: self.B, self.p = 192.0, 0.0; return
        s = np.array([c[0] for c in copies], float); B0 = float(np.median([c[2] for c in copies]))
        ph = np.unwrap(s % B0 * 2 * np.pi / B0) * B0 / (2 * np.pi); self.nominal = B0
        n = np.round((s - ph) / B0); self.B, self.p = np.polyfit(n, s, 1)
        self.err = float(np.abs(s - self.p - n * self.B).max())

    def blocks(self, i0, i1):
        n0 = int(np.ceil((i0 - self.p) / self.B)); n1 = int(np.floor((i1 - self.p) / self.B))
        return np.round(self.p + np.arange(n0, n1 + 1) * self.B).astype(int)


# ---------------------------------------------------------------- 2 resampling, alignment
def interp(x, p, n=40):
    i = np.floor(p).astype(int); f = p - i; k = np.arange(-n + 1, n + 1)
    idx = i[:, None] + k; d = f[:, None] - k; u = np.pi * d / n
    return (np.where((idx >= 0) & (idx < len(x)), x[np.clip(idx, 0, len(x) - 1)], 0)
            * np.sinc(d) * (0.42 + 0.5 * np.cos(u) + 0.08 * np.cos(2 * u))).sum(1)


# ---------------------------------------------------------------- 4 fits
def lsfit(s, fs, freqs, use=None):
    """windowed LS of DC + the lines `freqs`; complex peak amplitudes (phase at sample 0), residual"""
    n = len(s); t = np.arange(n) / fs
    w = 0.42 - 0.5 * np.cos(2 * np.pi * (np.arange(n) + .5) / n) + 0.08 * np.cos(4 * np.pi * (np.arange(n) + .5) / n)
    if use is not None: w = w * use
    A = np.ones((n, 1 + 2 * len(freqs)))
    for i, f in enumerate(freqs):
        A[:, 1 + 2 * i] = np.cos(2 * np.pi * f * t); A[:, 2 + 2 * i] = -np.sin(2 * np.pi * f * t)
    Aw = A * w[:, None]
    p = np.linalg.solve(Aw.T @ Aw + 1e-12 * np.eye(A.shape[1]) * n, Aw.T @ (s * w))
    return p[1::2] + 1j * p[2::2], s - A @ p


def freq(s, fs, f0):
    """refine f0 by the phase advance between the two halves (three passes)"""
    n = len(s) // 2; f = f0
    for _ in range(3):
        a, b = lsfit(s[:n], fs, [f])[0][0], lsfit(s[n:2 * n], fs, [f])[0][0]
        f += np.angle(b * np.exp(-2j * np.pi * f * n / fs) / a) * fs / (2 * np.pi * n)
    return f


def peak(s, fs, f0, rel=.004):
    X = np.abs(np.fft.rfft(s * np.hanning(len(s)), 4 * len(s))); fx = np.fft.rfftfreq(4 * len(s), 1 / fs)
    m = np.abs(fx / f0 - 1) < rel + 1 / (len(s) / fs * f0); return fx[m][np.argmax(X[m])]


class Analysis:
    def __init__(self, rec, twin, sections):
        self.fr, self.r, self.lr = load(rec); _, self.t, _ = load(twin)
        S = json.load(open(sections)); self.sec = S['sections']
        self.ev = [dict(e, sec=s['name']) for s in S['sections'] for e in s['events'] if 'keys' in e]
        self.copies = find_copies(self.r); self.grid = Grid(self.copies)
        self.bad = np.zeros(len(self.r), bool)                 # masked samples
        for s, n, l in self.copies: self.bad[s - l:s - l + n] = True      # the first copy is the wrong one (checked)
        self.coarse_map(); self.clock()

    def onset(self, x, fs, t0, t1, thr):
        a = max(int(t0 * fs), 0); s = np.abs(x[a:int(t1 * fs)]) > thr
        return (a + int(np.argmax(s))) / fs if s.any() else None

    def coarse_map(self):
        m = [e['t'] for e in self.ev if e.get('tag') == 'marker']
        n = len(self.r) / self.fr
        a = self.onset(self.r, self.fr, 0, 6, .03); b = self.onset(self.r, self.fr, a + (m[1] - m[0]) * .995 - .3, n, .03)
        self.k = (b - a) / (m[1] - m[0]); self.c = a - .0067 - self.k * m[0]

    def rt(self, t): return self.k * t + self.c               # test time -> recording time (coarse, +- some ms)

    def twin_f(self, e, i=0):
        a = int((e['t'] + .1) * FT); s = self.t[a:a + int((e['dur'] - .15) * FT)]
        return freq(s, FT, peak(s, FT, e['hz'][i]))

    def clock(self):
        q = []
        for e in self.ev:
            if e['sec'] not in ('sweep', 'steps') or not 900 < e['hz'][0] < 5000: continue
            a = int((self.rt(e['t']) + .1) * self.fr); n = int((e['dur'] - .2) * self.fr)
            if self.bad[a:a + n].any(): continue
            f = self.twin_f(e); q.append(freq(self.r[a:a + n], self.fr, peak(self.r[a:a + n], self.fr, f)) / f)
        self.rho = float(np.median(q)); self.rho_sd = float(np.std(q)); self.rho_n = len(q)

    def model_freqs(self, e, f):
        """the lines of a note for the block test: harmonics below 20 kHz (saw), up to H5 (sine)"""
        if e['sec'] in ('saw', 'start', 'end'): return [h * f for h in range(1, int(21000 / f) + 1)]
        return [h * f for h in range(1, 6) if h * f < 21000]

    def mask(self, a, n, freqs):
        """add bad blocks to self.bad inside [a, a+n): the residual per grid block against the harmonic model"""
        b = self.grid.blocks(a - 200, a + n + 200); s = self.r[a:a + n]; new = 0
        for _ in range(25):
            use = ~self.bad[a:a + n]; A, z = lsfit(s, self.fr, freqs, use); st = []
            for i, j in zip(b[:-1], b[1:]):
                i, j = max(i, a), min(j, a + n)
                if j - i >= 8 and not self.bad[i:j].all(): st.append((np.sqrt(np.mean(z[i - a:j - a] ** 2)), i, j))
            v = np.array([q[0] for q in st]); lim = max(5 * np.median(v), 1.5e-4, .003 * np.abs(A[0]))
            hit = [q for q in st if q[0] > lim and q[0] > .25 * v.max()]
            if not hit: break
            for _, i, j in hit: self.bad[i:j] = True; new += 1
        return new

    def hp(self, x, fs):
        """the fitted high-pass (cascade of first-order sections) applied to the twin"""
        from scipy.signal import bilinear, lfilter
        for fc in getattr(self, 'poles', []):
            w = 2 * fs * np.tan(np.pi * fc / fs); b, a = bilinear([1, 0], [1, w], fs); x = lfilter(b, a, x)
        return x

    def align(self, e, f):
        """the note's own time: twin resampled and shifted until the null is deepest. Returns (t0, null dB over the
        clean samples, dB of the masked samples, gain dB): t0 = recording time of the twin's e['t']"""
        fr, L = self.fr, min(e['dur'], 1.4); a = int((self.rt(e['t']) - .025) * fr); m = int(.16 * fr)
        tw = lambda t0, i, n: interp(self.seg, ((np.arange(i, i + n) / fr - t0) * self.rho + .05) * FT)
        self.seg = self.hp(self.t[int(round((e['t'] - .05) * FT)):int((e['t'] + L + .3) * FT)], FT)
        nom = self.rt(e['t']); r = np.where(self.bad[a:a + m], 0, self.r[a:a + m]); b = tw(nom, a, m)
        N = 4 * m; cc = np.fft.irfft(np.fft.rfft(r, N) * np.conj(np.fft.rfft(b, N)), N)
        lag = np.r_[0:700, N - 700:N]; d = lag[np.argmax(cc[lag])]; d = d - N if d > N / 2 else d
        g = ~self.bad[a:a + m]

        def cost(t0):
            q = tw(t0, a, m); x = self.r[a:a + m][g]; q = q[g]; c = (x @ q) / (q @ q + 1e-20)
            return ((x - c * q) ** 2).sum() / (x @ x), c
        # phase of the fundamental fixes t0 up to whole periods; the onset and the image lines pick the period
        i, n = int((nom + d / fr + .06) * fr), int(min(.6, L * .5) * fr)
        if n * f / fr < 3: n = int((L - .1) * fr)
        cand = []
        for t0 in [nom + (d + j) / fr for j in (0,)]:
            ph = 1
            for _ in range(3):
                u = ~self.bad[i:i + n]
                A = lsfit(self.r[i:i + n], fr, [f * self.rho], u)[0][0]; B = lsfit(tw(t0, i, n), fr, [f * self.rho], u)[0][0]
                ph = np.angle(A / B); t0 -= ph / (2 * np.pi * f * self.rho)
            P = 1 / (f * self.rho); M = min(int(.003 / P) + 1, 40)
            cand += [t0 + j * P for j in range(-M, M + 1)]
        t0 = min(cand, key=lambda t: cost(t)[0])
        i, n = int((t0 + .03) * fr), int((L - .04) * fr); q = tw(t0, i, n); x = self.r[i:i + n]; u = ~self.bad[i:i + n]
        c = (x[u] @ q[u]) / (q[u] @ q[u]); z = x - c * q; lv = np.sqrt(np.mean(x[u] ** 2))
        self.last = dict(t0=t0, i=i, x=x, q=c * q, bad=~u)
        return t0, float(db(np.sqrt(np.mean(z[u] ** 2)) / lv)), \
            float(db(np.sqrt(np.mean(z[~u] ** 2)) / lv)) if (~u).any() else None, float(db(c))

    def content(self, e, t0, gain):
        """for each bad run of this note: the time shift of the content (samples) that fits best, by the null"""
        out = []; i0, i1 = int((t0 + .03) * self.fr), int((t0 + min(e['dur'], 1.4) - .01) * self.fr)
        ed = np.flatnonzero(np.diff(np.r_[0, self.bad[i0:i1].astype(int), 0])).reshape(-1, 2) + i0; sh = np.arange(-1000, 1001)
        g = 10 ** (gain / 20)
        for a, b in ed:
            if b - a < 40: continue
            w = g * interp(self.seg, ((np.arange(a - 1000, b + 1001) / self.fr - t0) * self.rho + .05) * FT, 16)
            er = np.array([np.mean((self.r[a:b] - w[1000 + s:1000 + s + b - a]) ** 2) for s in sh])
            lv = np.mean(self.last['q'] ** 2); bk = int(round(self.grid.B))
            out.append((int(a), int(b - a), int(sh[np.argmin(er)]), *[float(10 * np.log10(er[1000 + v] / lv)) for v in (0, -bk, bk)]))
        return out


def run(a):
    R = dict(fs=a.fr, seconds=len(a.r) / a.fr, lr_identical=a.lr, peak=float(db(np.abs(a.r).max())))
    c = np.array(a.copies).reshape(-1, 3)
    R['copies'] = dict(n=len(c), lengths={str(v): int((c[:, 1] == v).sum()) for v in np.unique(c[:, 1])},
                       lags={str(v): int((c[:, 2] == v).sum()) for v in np.unique(c[:, 2])}, block=a.grid.B,
                       grid_ppm=(a.grid.B / a.grid.nominal - 1) * 1e6 if a.grid.ok else None,
                       grid_err=a.grid.err if a.grid.ok else None, starts=[int(v) for v in c[:, 0]])
    R['clock'] = dict(ratio_ppm=(a.rho - 1) * 1e6, sd_ppm=a.rho_sd * 1e6, cents=1200 * np.log2(a.rho), tones=a.rho_n)
    print('recording %.2f s at %.0f Hz, L == R: %s, peak %.2f dBFS' % (R['seconds'], a.fr, a.lr, R['peak']))
    print('copies: %s' % {k: v for k, v in R['copies'].items() if k != 'starts'}); print('clock: %s' % R['clock'])
    # masks and fundamentals first, then the high-pass, then the nulls
    rows = []
    for e in a.ev:
        if len(e['keys']) > 1 or e['sec'] not in ('sweep', 'steps', 'saw'): continue
        f = a.twin_f(e); i = int((a.rt(e['t']) + .07) * a.fr); n = int((e['dur'] - .1) * a.fr)
        fr_ = a.model_freqs(e, f * a.rho); before = a.bad[i:i + n].sum()
        if len(fr_) < 200: a.mask(i, n, fr_)
        H = [h for h in range(1, 10) if h * f < 21500]
        L = int((e['dur'] - .1) * FT); j = int((e['t'] + .07) * FT)
        if len(fr_) >= 200: H = H[:5]
        elif e['sec'] == 'saw': H = list(range(1, len(fr_) + 1))
        ca, z = lsfit(a.r[i:i + n], a.fr, [h * f * a.rho for h in H], ~a.bad[i:i + n]); cb, _ = lsfit(a.t[j:j + L], FT, [h * f for h in H])
        na, nb = ca / np.abs(ca[0]) * np.exp(-1j * np.array(H) * np.angle(ca[0])), cb / np.abs(cb[0]) * np.exp(-1j * np.array(H) * np.angle(cb[0]))
        rows.append(dict(sec=e['sec'], tag=e.get('tag'), t=e['t'], dur=e['dur'], key=e['keys'][0], f=f * a.rho, rec=float(db(ca[0])), twin=float(db(cb[0])),
                         diff=float(db(ca[0]) - db(cb[0])), hr=[float(v) for v in db(na[1:])], ht=[float(v) for v in db(nb[1:])],
                         hd=[float(v) for v in db(na[1:] - nb[1:])], masked=float(a.bad[i:i + n].mean()), copies=float(before / n)))
        rows[-1]['e'] = e
    lo = [q for q in rows if q['sec'] == 'sweep' and q['f'] < 200]
    mid = np.median([q['diff'] for q in rows if q['sec'] == 'sweep' and 400 < q['f'] < 2000]); R['gain_mid'] = float(mid)
    F = np.array([q['f'] for q in lo]); D = np.array([q['diff'] - mid for q in lo]); R['highpass'] = {}
    mod = lambda p: sum(-10 * np.log10(1 + (c_ / F) ** 2) for c_ in p)
    for k in (1, 2, 3):
        s = least_squares(lambda p: mod(p) - D, [3 / k + .7 * j for j in range(k)], bounds=(0, 60))
        R['highpass'][str(k)] = dict(fc=[float(v) for v in sorted(s.x)], rms_db=float(np.sqrt(np.mean(s.fun ** 2))),
                                     max_db=float(np.abs(s.fun).max()))
    print('high-pass fits (first-order sections):', R['highpass'])
    a.poles = R['highpass']['1']['fc']
    s = least_squares(lambda p: -10 * np.log10((1 + p[1] * p[0] / F) ** 2 + (p[0] / F) ** 2) + p[2] - D, [3.8, .05, 0])
    R['highpass']['lossy'] = dict(fc=float(s.x[0]), loss=float(s.x[1]), offset=float(s.x[2]), rms_db=float(np.sqrt(np.mean(s.fun ** 2))), max_db=float(np.abs(s.fun).max()))
    print('  with a lossy capacitor |H|^2 = 1 / ((1 + d x)^2 + x^2), x = fc / f:', R['highpass']['lossy'])
    sh = lambda p: -10 * np.log10(1 + (p[0] / F) ** 2) + 10 * np.log10((F ** 2 + p[1] ** 2) / (F ** 2 + p[2] ** 2)) - D
    s = least_squares(sh, [3.5, 10, 11], bounds=(.01, 200)); R['highpass']['pole_shelf'] = dict(fc=float(s.x[0]), zero=float(s.x[1]), pole=float(s.x[2]), rms_db=float(np.sqrt(np.mean(s.fun ** 2))), max_db=float(np.abs(s.fun).max()))
    print('  first-order high-pass plus a small shelf:', R['highpass']['pole_shelf'])
    R['lowend'] = [(float(x), float(y)) for x, y in zip(F, D)]
    R['content'] = []
    for q in rows:
        e = q.pop('e'); q['t0'], q['null'], q['null_bad'], q['g'] = a.align(e, q['f'] / a.rho)
        if q['sec'] != 'saw' or q['key'] >= 36:
            q['content'] = a.content(e, q['t0'], q['g'])
            R['content'] += [(q['key'], q['sec']) + v for v in q['content']]
        # note-off: the last sample above -40 dB of the tone, recording and twin
        th = lambda x, fs, t, g: np.flatnonzero(np.abs(x[int(t * fs):int((t + .12) * fs)]) > g)
        u, v = th(a.r, a.fr, q['t0'] + e['dur'] - .04, .01 * 10 ** (q['rec'] / 20)), th(a.t, FT, e['t'] + e['dur'] - .04, .01 * 10 ** (q['twin'] / 20))
        q['off_dev'] = float(u[-1] / a.fr - v[-1] / FT) if len(u) and len(v) else None
        print('%-5s %7.2f %3d %9.2f Hz rec %7.2f twin %7.2f diff %+.3f | H2-5 rec %s twin %s delta %s | masked %4.1f%% (copies %4.1f%%) null %.1f bad %s off %s'
              % (q['sec'], q['t'], q['key'], q['f'], q['rec'], q['twin'], q['diff'], *[' '.join('%.0f' % v for v in q[k][:4]) for k in ('hr', 'ht', 'hd')],
                 100 * q['masked'], 100 * q['copies'], q['null'], q['null_bad'] and '%.1f' % q['null_bad'], q['off_dev'] and '%.1f ms' % (1e3 * q['off_dev'])))
    R['tones'] = rows
    c = np.array([v[5:] for v in R['content']]); m = c[:, 0] > -40      # runs that differ audibly from the right content
    if m.any(): R['content_summary'] = dict(runs=int(m.sum()), at_0=float(np.median(c[m, 0])), one_block_earlier=float(np.median(c[m, 1])), one_block_later=float(np.median(c[m, 2])),
                                            later_wins=int((c[m, 2] < np.minimum(c[m, 0], c[m, 1])).sum()))
    print('bad runs, median error dB re tone if the content is taken from the right place / one block earlier / later:', R.get('content_summary'))
    # event timing: the unit starts notes on its own 128-frame blocks, the twin rounds to blocks as well. With both
    # undone, every note must sit on one lattice of the unit's clock: a lost or inserted sample anywhere between two
    # notes would shift it (by 1 / 131 block at 48 kHz). Notes off the lattice were aligned a period too far.
    bl = 128 / FT; q = [q for q in rows if q['f'] > 100]; t = np.array([v['t'] for v in q])
    u = (np.array([v['t0'] for v in q]) + np.round(np.round(t / bl, 6)) * bl - t) * a.rho / bl; fr_ = u % 1
    c0 = np.median([x for x, v in zip(fr_, q) if v['null'] < -65]); d = (fr_ - c0 + .5) % 1 - .5; m = np.abs(d) < .02
    tb = u[m] * bl / a.rho; p = np.polyfit(t[m], tb, 1); v = tb - np.polyval(p, t[m]); half = t[m] < 101
    R['timing'] = dict(notes=int(m.sum()), of=len(m), lattice_spread_samples=float(np.std(d[m]) * bl * a.fr / a.rho), lattice_max_samples=float(np.abs(d[m]).max() * bl * a.fr / a.rho),
                       first=float(t[m][0]), last=float(t[m][-1]), scale_ppm=(p[0] - 1) * 1e6, scale_first_half_ppm=(np.polyfit(t[m][half], tb[half], 1)[0] - 1) * 1e6,
                       scale_second_half_ppm=(np.polyfit(t[m][~half], tb[~half], 1)[0] - 1) * 1e6, markers_ppm=(a.k - 1) * 1e6, rms_ms=float(v.std() * 1e3), max_ms=float(np.abs(v).max() * 1e3),
                       dev=[(float(x), float(y * 1e3)) for x, y in zip(t[m], v)])
    print('timing:', {k: v for k, v in R['timing'].items() if k != 'dev'})
    # two tones
    R['imd'] = []
    for e in [e for e in a.ev if e['sec'] == 'imd']:
        f1, f2 = a.twin_f(e, 0), a.twin_f(e, 1)
        ln = {'f1': f1, 'f2': f2, 'f2-f1': f2 - f1, '2f1-f2': abs(2 * f1 - f2), '2f2-f1': 2 * f2 - f1, 'f1+f2': f1 + f2, '2f1+f2': 2 * f1 + f2,
              '2f2+f1': 2 * f2 + f1, '3f1-2f2': abs(3 * f1 - 2 * f2), '2f1': 2 * f1, '2f2': 2 * f2, '3f1': 3 * f1, '3f2': 3 * f2}
        i, n = int((a.rt(e['t']) + .1) * a.fr), int((e['dur'] - .2) * a.fr); j, m = int((e['t'] + .1) * FT), int((e['dur'] - .2) * FT)
        new = a.mask(i, n, [v * a.rho for v in ln.values()])
        A = lsfit(a.r[i:i + n], a.fr, [v * a.rho for v in ln.values()], ~a.bad[i:i + n])[0]; B = lsfit(a.t[j:j + m], FT, list(ln.values()))[0]
        q = dict(tag=e['tag'], masked=float(a.bad[i:i + n].mean()), rec=dict(zip(ln, map(float, db(A)))), twin=dict(zip(ln, map(float, db(B)))))
        R['imd'].append(q); ref = max(q['rec']['f1'], q['rec']['f2']); tr = max(q['twin']['f1'], q['twin']['f2'])
        print('imd', e['tag'], 'masked %.1f%%' % (100 * q['masked']), ' '.join('%s %.1f(%.0f)' % (k, q['rec'][k] - ref, q['twin'][k] - tr) for k in ln))
    # noise and silence spectra from stretches without copies
    from scipy.signal import welch

    def psd(x, fs, i, n, L, bad=None):
        W = np.hanning(L); P = 0; c_ = 0
        for s in range(i, i + n - L, L // 2):
            if bad is not None and bad[s:s + L].any(): continue
            P = P + np.abs(np.fft.rfft((x[s:s + L] - x[s:s + L].mean()) * W)) ** 2; c_ += 1
        return np.fft.rfftfreq(L, 1 / fs), 2 * P / c_ / fs / (W ** 2).sum(), c_
    e = [e for e in a.ev if e['sec'] == 'noise'][0]; i = int((a.rt(e['t']) + .1) * a.fr); n = int((e['dur'] - .2) * a.fr); j = int((e['t'] + .1) * FT); m = int((e['dur'] - .2) * FT)
    R['noise'] = []
    f1, P1, c1 = psd(a.r, a.fr, i, n, 3072, a.bad); f2, P2, c2 = psd(a.t, FT, j, m, 3000); f3, P3, _ = psd(a.r, a.fr, i, n, 12288); f4, P4, _ = psd(a.t, FT, j, m, 12000)
    for q in range(-17, 14):
        fc = 1000 * 2 ** (q / 3); lo_, hi_ = fc * 2 ** (-1 / 6), min(fc * 2 ** (1 / 6), 23000)
        (fa, Pa), (fb, Pb) = ((f3, P3), (f4, P4)) if fc < 250 else ((f1, P1), (f2, P2))
        x, y = Pa[(fa >= lo_) & (fa < hi_)], Pb[(fb >= lo_) & (fb < hi_)]
        if len(x) > 1: R['noise'].append((fc, float(10 * np.log10(x.mean() / y.mean()) - mid), float(4.34 * np.sqrt(2 / max(1, (hi_ - lo_) * (e['dur'] - .2))))))
    print('noise, third octaves, dB re gain at 1 kHz (+- 1 sigma): segments', c1, c2); print('  ' + ' '.join('%.0f:%+.2f(%.2f)' % v for v in R['noise']))
    R['noise_hf'] = [(lo_ + 250, float(10 * np.log10(P1[(f1 >= lo_) & (f1 < lo_ + 500)].mean() / P2[(f2 >= lo_) & (f2 < lo_ + 500)].mean()) - mid)) for lo_ in range(16000, 23500, 500)]
    print('noise, 500 Hz bands:', ' '.join('%.2f:%+.2f' % (x / 1e3, y) for x, y in R['noise_hf']))
    # the floor under the loudest and the softest 1 kHz tone (median density: blind to lines), recording and twin
    R['floor_in_tone'] = []
    for q in rows:
        if q['sec'] == 'steps' and q['key'] == 60:
            md = []
            for x, fs, st, bd in ((a.r, a.fr, q['t0'] + .1, a.bad), (a.t, FT, q['t'] + .1, None)):
                fx, Px, _ = psd(x, fs, int(st * fs), int(1.3 * fs), int(fs * .16), bd); md.append(float(10 * np.log10(np.median(Px[(fx > 3000) & (fx < 10000)]))))
            R['floor_in_tone'].append((q['rec'], *md))
    print('median density 3-10 kHz during the 1 kHz steps (level, recording, twin):', R['floor_in_tone'])
    s = [s for s in a.sec if s['name'] == 'silence'][0]; i = int((a.rt(s['events'][0]['t']) + .1) * a.fr); n = int((a.rt(s['end']) - .1) * a.fr) - i
    x = a.r[i:i + n]; f, P, _ = psd(a.r, a.fr, i, n, 48000); Q = np.sqrt(P * 1.5 * a.fr / 48000 * 2)   # sine peak level of a line (Hann)
    B = lambda l, h: 10 * np.log10(2 * P[(f >= l) & (f < h)].sum() * (f[1] - f[0]))
    R['silence'] = dict(rms=float(db(np.std(x)) + 3.01), dc=float(x.mean()), peak=float(db(np.abs(x - x.mean()).max())), band_20_20k=float(B(20, 20000)), below_400=float(B(20, 400)), above_400=float(B(400, 20000)),
                        density={str(c_): float(10 * np.log10(np.median(P[(f > c_ * .9) & (f < c_ * 1.1)]))) for c_ in (30, 100, 300, 1000, 3000, 10000, 15000, 20000)},
                        hum={str(h): (float(db(Q[np.abs(f - h) <= 1.5].max())), float(db(np.median(Q[np.abs(f - h) < 20])))) for h in (50, 60, 100, 120, 150, 180, 200, 250, 300, 350, 450, 1000, 2000, 8000)})
    k = np.argsort(-Q / np.maximum(np.convolve(Q, np.ones(41) / 41, 'same'), 1e-9))[:25]
    R['silence']['lines'] = sorted([(float(f[v]), float(db(Q[v]))) for v in k if f[v] > 5]); R['silence_psd'] = dict(f=f[::1].tolist(), db=[float(v) for v in 10 * np.log10(P + 1e-30)])
    print('silence (sine-peak convention, dBFS):', R['silence'])
    # clipping: the density of samples close to the largest value in the loudest tone
    q = [q for q in rows if q['tag'] == 'step0']; R['crest'] = []
    for v in q:
        i = int((v['t0'] + .05) * a.fr); x = a.r[i:i + int(1.35 * a.fr)][~a.bad[i:i + int(1.35 * a.fr)]]
        R['crest'].append((v['key'], float(x.max()), float(x.min()), float(np.mean(x > .999 * x.max())), float(np.mean(x < .999 * x.min()))))
    print('loudest tones: key, max, min, share of samples within 0.1 % of the top / bottom (pure sine: 0.0142):', R['crest'])
    # bad samples per section
    R['sections'] = []
    for s in a.sec:
        i, j = max(int(a.rt(s['start']) * a.fr), 0), min(int(a.rt(s['end']) * a.fr), len(a.r)); st = np.array(R['copies']['starts'])
        R['sections'].append(dict(name=s['name'], t0=i / a.fr, t1=j / a.fr, copies=int(((st >= i) & (st < j)).sum()), bad=float(a.bad[i:j].mean())))
        print('  %-8s %6.1f-%6.1f s: %4d copies, %.2f /s, %.2f %% masked' % (s['name'], i / a.fr, j / a.fr, R['sections'][-1]['copies'], R['sections'][-1]['copies'] / ((j - i) / a.fr), 100 * R['sections'][-1]['bad']))
    ed = np.flatnonzero(np.diff(np.r_[0, a.bad.astype(int), 0])).reshape(-1, 2); R['bad_runs'] = [(int(i), int(j - i)) for i, j in ed]
    return R


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for n in ('rec', 'twin', 'sections', 'outdir'): ap.add_argument(n)
    o = ap.parse_args(); os.makedirs(o.outdir, exist_ok=True)
    R = run(Analysis(o.rec, o.twin, o.sections))
    json.dump(R, open(os.path.join(o.outdir, 'results.json'), 'w'), indent=1, default=float)


if __name__ == '__main__':
    main()

"""Step 1 (1.27.34): the new drum models in the device's structure, against the owner's sketches.
Sketch recipes copied (re-seedable) from cleaner/tools/drums/proposals/clap_snare*.py, kick_tail.py.
Device model: the generic voice planned for the firmware (dr_xr): a swept parabola sine (body), a noise source
(uniform, the voices' rate) times an envelope (noise / tail B, click / bursts C), two ZDF state-variable stages
(each LP, BP or HP), the sum through the cubic soft clip (x clamped at 1.5, x - x^3 / 6.75), at half or full rate,
the half rate brought up by the linear upsampler (DR_UP 1)."""
import numpy as np
from scipy.signal import butter, sosfilt, lfilter
FS = 44100.
N = int(0.6 * FS)
NS = 12

# ---------------- sketches ----------------
def sk_snare(rng, f0, f1, bdec, ndec, nlo, nhi, nl, click=0.5, drive=2.0, n=N, parts=False, nonoise=False):
    t = np.arange(n) / FS
    env = lambda dec, att=0.0005: (1 - np.exp(-t / att)) * np.exp(-t / dec)
    f = f1 + (f0 - f1) * np.exp(-t / .010); y = np.sin(2 * np.pi * np.cumsum(f) / FS) * env(bdec)
    nz = sosfilt(butter(2, [nlo, nhi], 'bandpass', fs=FS, output='sos'), rng.standard_normal(n)) * env(ndec)
    pn = np.abs(nz).max(); nz /= pn
    ck = sosfilt(butter(2, 3000, 'highpass', fs=FS, output='sos'), rng.standard_normal(n) * np.exp(-t / .0015))
    pc = np.abs(ck).max(); ck /= pc
    if nonoise: nl = click = 0.
    s = y / np.abs(y).max() + nl * nz + click * ck
    out = np.tanh(s * drive) / np.tanh(drive); out = out / np.abs(out).max() * .89
    return (out, pn, pc) if parts else out
def sk_clap(rng, centre, width, gaps, burst, tail, taillvl, hpf, drive, n=N):
    t = np.arange(n) / FS
    y = np.zeros(n)
    for g in gaps:
        i = int(g * FS); m = n - i; y[i:] += rng.standard_normal(m) * np.exp(-t[:m] / burst) * (1.0 if g == gaps[-1] else 0.8)
    i = int(gaps[-1] * FS); m = n - i; y[i:] += rng.standard_normal(m) * np.exp(-t[:m] / tail) * taillvl
    y = sosfilt(butter(2, [centre / width, centre * width], 'bandpass', fs=FS, output='sos'), y)
    y = sosfilt(butter(2, hpf, 'highpass', fs=FS, output='sos'), y)
    out = np.tanh(y * drive) / np.tanh(drive); return out / np.abs(out).max() * .89
def sk_kick(rng, n=int(.35 * FS), nonoise=False):
    x = np.arange(n) / FS
    f = 48 + (220 - 48) * np.exp(-x / .028)
    b = np.sin(2 * np.pi * np.cumsum(f) / FS) * (1 - np.exp(-x / .0005)) * np.exp(-x / .16)
    z = rng.standard_normal(n) * np.exp(-x / .002)
    c = 0. if nonoise else 0.3
    y = np.tanh(2.5 * (b + c * sosfilt(butter(2, 2000, 'highpass', fs=FS, output='sos'), z))) / np.tanh(2.5)
    y = y / np.abs(y).max() * 0.95
    m = int(.060 * FS); y[-m:] *= 0.5 * (1 + np.cos(np.pi * np.arange(m) / m))
    return np.pad(y, (0, N - n))

SKETCH = {
    'sd-brt': lambda r, **k: sk_snare(r, 360, 210, .055, .110, 3000, 12000, 1.3, 0.7, 2.4, **k),
    'sd-hrd': lambda r, **k: sk_snare(r, 280, 170, .045, .085, 700, 6000, 1.5, 0.6, 4.5, **k),
    'cp-cl1': lambda r, **k: sk_clap(r, 1400, 1.6, [0, .010, .021, .031], .004, .090, .55, 600, 1.5),
    'cp-cl3': lambda r, **k: sk_clap(r, 2300, 1.5, [0, .008, .017], .003, .060, .45, 1100, 2.2),
    'bd-kik': lambda r, **k: sk_kick(r, **k),
}

# ---------------- the device structure ----------------
def dr_decay(t, fs):                     # the firmware's factor a frame for -60 dB in t s
    x = 6.9078 / fs / max(t, 1e-4); return 1 / (1 + x + 0.5 * x * x)
def tanpade(x): return x * (15 - x * x) / (15 - 6 * x * x)
def zdf_ba(fc, Q, typ, fs):
    """the ZDF SVF stage as a biquad (it is the bilinear transform of the analog SVF, prewarped at fc)"""
    g = tanpade(np.pi * min(fc, 0.36 * fs) / fs); k = 1 / Q
    a = np.array([1 + g * k + g * g, 2 * g * g - 2, 1 - g * k + g * g])
    if typ == 'lp': b = g * g * np.array([1, 2, 1.])
    elif typ == 'bp': b = g * k * np.array([1, 0, -1.])          # (unity peak: k x BP)
    elif typ == 'hp': b = np.array([1, -2, 1.])
    elif typ == 'hp1':                    # the firmware's one-pole high-pass: h += c (w - h), w - h
        x = 2 * np.pi * fc / fs; c = 1 - 1 / (1 + x + 0.5 * x * x)
        return np.array([1 - c, -(1 - c)]), np.array([1, -(1 - c)])
    else: return np.array([1., 0, 0]), np.array([1., 0, 0])
    return b / a[0], a / a[0]
def bp4_pairs(lo, hi):
    """the 4th-order Butterworth band-pass (analog, edges lo, hi Hz) as two pole pairs: (f, Q) each, lower first"""
    from scipy.signal import buttap, lp2bp_zpk
    z, p, k = buttap(2)
    z, p, k = lp2bp_zpk(z, p, k, wo=2 * np.pi * np.sqrt(lo * hi), bw=2 * np.pi * (hi - lo))
    p = p[np.imag(p) > 0]; p = p[np.argsort(np.abs(p))]
    return [(abs(q) / (2 * np.pi), abs(q) / (-2 * np.real(q))) for q in p]
def clip(x, k):
    x = np.clip(k * x, -1.5, 1.5); return x - x * x * x / 6.75
def lin2(x):                             # the linear upsampler by two (DR_UP 1: a frame and the mean to the next)
    y = np.empty(2 * len(x)); y[0::2] = x; y[1::2] = 0.5 * (x + np.append(x[1:], x[-1])); return y
def dev(P, rng, n=N, nonoise=False):
    fs = FS if P['full'] else FS / 2; m = int(n * fs / FS)
    k = np.arange(m)
    out = np.zeros(m)
    if P.get('A0', 0):
        s = P['sw'] * dr_decay(P['tsw'], fs) ** k            # (the sweep, 1 at the first frame)
        ph = np.cumsum(P['f1'] / fs * (1 + s)) % 1.0
        x = 2 * ph - 1; sine = 4 * x * (1 - np.abs(x))
        out += P['A0'] * dr_decay(P['tb'], fs) ** k * sine
    E = np.zeros(m)
    if P.get('B0', 0):                   # the noise / the tail from its start
        i0 = int(round(P.get('bt', 0) * fs)); E[i0:] += P['B0'] * dr_decay(P['tn'], fs) ** (k[i0:] - i0)
    for (t, l) in P.get('bursts', [(0, P.get('C0', 0))]):
        i0 = int(round(t * fs)); E[i0:] += l * dr_decay(P['tc'], fs) ** (k[i0:] - i0)
    if not nonoise:
        u = E * rng.uniform(-1, 1, m)
        for st in P['st']:
            b, a = zdf_ba(st[0], st[1], st[2], fs); u = lfilter(b, a, u)
        out += P.get('gn', 1.) * u
    y = clip(out, P['k'])
    if P.get('fade'):
        hold, fl = P['fade']; t = k / fs; uu = np.clip((t - hold) / fl, 0, 1)
        y *= 1 - uu * uu * (3 - 2 * uu)
    if not P['full']: y = lin2(y)
    y = y[:n]
    return y / np.abs(y).max() * .89

# ---------------- measures ----------------
CENT = 1000 * 2 ** (np.arange(-7, 13) / 3.0); CENT = CENT[(CENT >= 195) & (CENT <= 16500)]
NFFT = 32768
F = np.fft.rfftfreq(NFFT, 1 / FS)
BM = np.array([((F >= c / 2 ** (1 / 6)) & (F < c * 2 ** (1 / 6))).astype(float) for c in CENT])
def wins(Y):
    w2 = int(.002 * FS); w10 = int(.010 * FS); o = [Y[:, i * w2:(i + 1) * w2] for i in range(30)]
    s0 = 30 * w2; o += [Y[:, s0 + i * w10:s0 + (i + 1) * w10] for i in range(44)]
    return np.stack([(q ** 2).mean(1) for q in o], 1)
WT = np.array([i * 2 + 1 for i in range(30)] + [60 + 10 * i + 5 for i in range(44)])   # window centres, ms
def stats(Y, m=None):
    Y = np.atleast_2d(Y); n = int(.150 * FS)
    Y = Y / np.sqrt((Y[:, :n] ** 2).mean(1, keepdims=True))
    Z = Y if m is None else Y[:, :m]
    P = np.abs(np.fft.rfft(Z, NFFT, axis=1)) ** 2
    return 10 * np.log10((P @ BM.T).mean(0) + 1e-30), 10 * np.log10(wins(Y).mean(0) + 1e-30)
def dist(a, b):
    d = a[0] - b[0]; pk = b[1].max(); msk = b[1] > pk - 40
    return np.abs(d).mean(), np.abs(d).max(), np.abs(a[1] - b[1])[msk].mean(), d
def pitch(x, t):
    """the body's frequency at t s: the analytic signal's phase slope over +-1 ms (the noise-free render, band 25-700 Hz)"""
    from scipy.signal import sosfiltfilt, hilbert
    y = sosfiltfilt(butter(4, [25, 700], 'bandpass', fs=FS, output='sos'), np.pad(x, (2000, 0)))[2000:]
    ph = np.unwrap(np.angle(hilbert(y))); i = int(t * FS); w = int(.001 * FS)
    return (ph[i + w] - ph[i - w]) / (2 * w) * FS / (2 * np.pi)
def length40(x):
    w = int(.010 * FS); e = np.array([np.sqrt((x[i:i + w] ** 2).mean()) for i in range(0, len(x) - w, w)])
    db = 20 * np.log10(e / e.max() + 1e-12); return (np.nonzero(db > -40)[0].max() + 1) * w / FS
def sketch_set(name, seeds=None):
    seeds = seeds or [7] + list(range(3000, 3000 + NS - 1))
    return np.array([SKETCH[name](np.random.default_rng(s)) for s in seeds])
def dev_set(P, seeds=None):
    seeds = seeds or list(range(5000, 5000 + NS))
    return np.array([dev(P, np.random.default_rng(s)) for s in seeds])

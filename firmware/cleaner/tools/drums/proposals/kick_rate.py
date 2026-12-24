"""The sketch kick at the device's drum rates (a listening sketch, not firmware code).

A: the sketch as it is, everything at 44.1 kHz.
B: the device's structure: the body (the falling sine and its envelope) at a quarter of the rate (11.025 kHz),
   linear between to the half rate; the click (noise above 2 kHz) and the tanh saturation at the half rate
   (22.05 kHz); the result to 44.1 kHz by the linear upsampler (the firmware's DR_UP 1).
Each file: the kick three times alone, then two bars of four on the floor at 138 BPM. Prints what differs.
    python3 kick_rate.py [OUTDIR]
"""
import sys, wave, numpy as np
from scipy.signal import butter, sosfilt
FS = 44100
def sat(x, d): return np.tanh(x * d) / np.tanh(d)
def body(fs, n):                          # the falling sine, 220 -> 48 Hz, tau 28 ms; decay 0.16 s, attack 0.5 ms
    x = np.arange(n) / fs
    f = 48 + (220 - 48) * np.exp(-x / .028)
    return np.sin(2 * np.pi * np.cumsum(f) / fs) * (1 - np.exp(-x / .0005)) * np.exp(-x / .16)
def click(fs, n, seed=7):
    x = np.arange(n) / fs
    z = np.random.default_rng(seed).standard_normal(n) * np.exp(-x / .002)
    return 0.3 * sosfilt(butter(2, 2000, 'highpass', fs=fs, output='sos'), z)
def lin2(x):                              # linear upsampler by two
    y = np.empty(2 * len(x)); y[0::2] = x; y[1::2] = 0.5 * (x + np.append(x[1:], x[-1])); return y
def norm(x, pk=0.95): return x / np.abs(x).max() * pk
n = int(.35 * FS) // 4 * 4
A = norm(sat(body(FS, n) + click(FS, n), 2.5))
half = sat(lin2(body(FS / 4, n // 4)) + click(FS / 2, n // 2), 2.5)
B = norm(lin2(half))
def demo(k):
    solo = np.concatenate([np.pad(k, (0, int(.6 * FS) - len(k))) for _ in range(3)])
    beat = 60 / 138; bar = np.zeros(int(beat * 8 * FS) + FS)
    for i in range(8):
        j = int(i * beat * FS); bar[j:j + len(k)] += k * 0.9
    return np.concatenate([solo, bar])
def band(x, lo, hi):                      # the first 12 ms (the click), faded out over the last 4 ms
    m = int(.012 * FS); w = np.ones(m); w[-176:] = np.hanning(352)[176:]
    X = np.abs(np.fft.rfft(x[:m] * w, 4096)) ** 2; f = np.fft.rfftfreq(4096, 1 / FS)
    return 10 * np.log10(X[(f >= lo) & (f < hi)].sum() + 1e-30)
out = sys.argv[1] if len(sys.argv) > 1 else '.'
for name, k in (('kick-A-full-rate', A), ('kick-B-device-rates', B)):
    w = wave.open(f'{out}/{name}.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS)
    w.writeframes((np.clip(demo(k), -1, 1) * 32767).astype('<i2').tobytes()); w.close()
    print(name, 'first 12 ms, dB re 20-200 Hz:', *(f'{lo}-{hi}: {band(k, lo, hi) - band(k, 20, 200):6.1f}'
          for lo, hi in ((200, 2000), (2000, 5000), (5000, 10000), (10000, 16000), (16000, 22050))))

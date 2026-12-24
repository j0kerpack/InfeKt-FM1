"""The sketch kick's end (a listening sketch, not firmware code).

The first sketches cut the kick hard after 0.35 s, where it is still at -11 dB after the saturation: a click.
1: as it was (the hard cut).  2: the same length, the last 60 ms faded out (raised cosine).
3: not cut at all (1 s: the tail rings out; in the pattern each kick ends at the next one, faded over 5 ms).
Each file: the kick three times alone, then two bars of four on the floor at 138 BPM.
    python3 kick_tail.py [OUTDIR]
"""
import sys, wave, numpy as np
from scipy.signal import butter, sosfilt
FS = 44100
def kick(n):
    x = np.arange(n) / FS
    f = 48 + (220 - 48) * np.exp(-x / .028)
    b = np.sin(2 * np.pi * np.cumsum(f) / FS) * (1 - np.exp(-x / .0005)) * np.exp(-x / .16)
    z = np.random.default_rng(7).standard_normal(n) * np.exp(-x / .002)
    y = np.tanh(2.5 * (b + 0.3 * sosfilt(butter(2, 2000, 'highpass', fs=FS, output='sos'), z))) / np.tanh(2.5)
    return y / np.abs(y).max() * 0.95
def fade(k, m):
    k = k.copy(); k[-m:] *= 0.5 * (1 + np.cos(np.pi * np.arange(m) / m)); return k
n = int(.35 * FS); beat = 60 / 138
K = {'kick-1-hard-cut': kick(n), 'kick-2-faded-60ms': fade(kick(n), int(.060 * FS)),
     'kick-3-ring-out': fade(kick(FS), int(.1 * FS))}
out = sys.argv[1] if len(sys.argv) > 1 else '.'
for name, k in K.items():
    solo = np.concatenate([np.pad(k, (0, int(1.1 * FS) - len(k))) for _ in range(3)])
    bar = np.zeros(int(beat * 8 * FS) + FS)
    for i in range(8):
        j = int(i * beat * FS); m = min(len(k), int(beat * FS)) if i < 7 else len(k)
        bar[j:j + m] += fade(k[:m], int(.005 * FS)) * 0.9 if m < len(k) else k * 0.9
    w = wave.open(f'{out}/{name}.wav', 'wb'); w.setnchannels(1); w.setsampwidth(2); w.setframerate(FS)
    w.writeframes((np.clip(np.concatenate([solo, bar]), -1, 1) * 32767).astype('<i2').tobytes()); w.close()
    print(name, 'last sample before the end: %.1f dB' % (20 * np.log10(abs(k[-2]) + 1e-9)),
          ' level at 0.35 s: %.1f dB' % (20 * np.log10(np.abs(k[n - 400:n]).max() + 1e-9)))

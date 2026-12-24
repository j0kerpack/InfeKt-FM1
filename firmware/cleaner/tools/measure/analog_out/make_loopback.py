# SPDX-License-Identifier: GPL-3.0-only
"""make_loopback.py: the loop-back test for the volunteer's audio interface (its output cabled into its own input),
so the interface's own response can be taken out of the synth recording. Pure test signals, nothing of the reference.

    make_loopback.py [OUT.wav] [--json TIMES.json]

48 kHz, 24 bit, stereo (L = R), about 55 s. TPDF dither of 1 LSB (24 bit). Times (s):
   0.10        click: a 5-sample Hann pulse, -3 dBFS peak (alignment)
   0.10- 2.10  silence
   2.10-22.10  logarithmic sine sweep 10 Hz - 22 kHz, -12 dBFS, 20 s (Farina; 20 ms fades)
  22.60-...    1 kHz tones at -3, -12, -24, -48 dBFS, 4 s each, 0.5 s apart
  then         two-tone 19 kHz + 20 kHz, -12 dBFS each, 4 s; 0.5 s; two-tone 60 Hz -8.2 dBFS + 7 kHz -20.2 dBFS
               (4:1), 4 s
  then         5 s silence, the end click, 0.5 s
Levels: dBFS of a sine's peak. The exact times are written to --json (default build/analog-out/ref/loopback_times.json)."""
import argparse, json, os, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
FS = 48000


def amp(dbfs):
    return 10 ** (dbfs / 20)


def fade(x, s=0.02):
    n = int(s * FS); w = 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)
    x[:n] *= w; x[-n:] *= w[::-1]; return x


def tone(f, dbfs, dur):
    t = np.arange(int(dur * FS)) / FS
    return fade(amp(dbfs) * np.sin(2 * np.pi * f * t))


def build():
    parts, times, t = [], [], 0.0

    def put(name, x):
        nonlocal t
        parts.append(x); times.append(dict(name=name, start=round(t, 6), dur=round(len(x) / FS, 6))); t += len(x) / FS

    def gap(s):
        put('silence', np.zeros(int(round(s * FS))))
    click = amp(-3) * np.hanning(7)[1:-1]
    gap(0.1); put('click', click); gap(2.0 - len(click) / FS)
    T, f1, f2 = 20.0, 10.0, 22000.0
    tt = np.arange(int(T * FS)) / FS; L = T / np.log(f2 / f1)
    put('sweep 10 Hz - 22 kHz -12 dBFS', fade(amp(-12) * np.sin(2 * np.pi * f1 * L * (np.exp(tt / L) - 1))))
    for lv in (-3, -12, -24, -48):
        gap(0.5); put('1 kHz %d dBFS' % lv, tone(1000, lv, 4.0))
    gap(0.5); put('19 kHz + 20 kHz, -12 dBFS each', tone(19000, -12, 4.0) + tone(20000, -12, 4.0))
    gap(0.5); put('60 Hz -8.2 dBFS + 7 kHz -20.2 dBFS', tone(60, -8.2, 4.0) + tone(7000, -20.2, 4.0))
    gap(5.0); put('click', click); gap(0.5)
    return np.concatenate(parts), times


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', nargs='?', default=os.path.join(ROOT, 'build', 'analog-out', 'package', 'loopback_test.wav'))
    ap.add_argument('--json')
    a = ap.parse_args()
    x, times = build()
    rng = np.random.default_rng(1)
    q = np.round(x * 8388607 + rng.random(len(x)) - rng.random(len(x)))
    q = np.clip(q, -8388608, 8388607).astype('<i4')
    st = np.repeat(q, 2)                                   # L = R
    b = st.view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with wave.open(a.out, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(3); w.setframerate(FS); w.writeframes(b)
    j = a.json or os.path.join(ROOT, 'build', 'analog-out', 'ref', 'loopback_times.json')
    json.dump(times, open(j, 'w'), indent=1)
    print('%s: %.2f s, peak %.2f dBFS; times -> %s' % (a.out, len(x) / FS, 20 * np.log10(np.max(np.abs(x))), j))
    for s in times:
        if s['name'] != 'silence': print('  %7.3f s  %6.3f s  %s' % (s['start'], s['dur'], s['name']))


if __name__ == '__main__':
    sys.exit(main())

# SPDX-License-Identifier: GPL-3.0-only
"""Shared helpers of the noise colour measurement. Every engine is an executable behind the lab's command line
(mlab.py: patch, notes, MIDI in; WAV out), a black box. The renders are deleted once their numbers are taken.
    MLAB_REFENG  the reference (default ROOT/work/ref_engine.sh)
    NC_INIT      the init patch, 256 bytes (default ROOT/work/bank/init.raw)
    NC_OUT       where the numbers go (default ROOT/build/noise_colour/parts, ignored by git; the pictures beside it)
    CLN          the own engine (default ROOT/cleaner/build/engine)
    NC_ROOT      the repository (default: found upwards from here); NC_MEAS: the folder with mlab.py and analog_out/"""
import json, os, sys
import numpy as np
from concurrent.futures import ThreadPoolExecutor
from scipy import signal
HERE = os.path.dirname(os.path.abspath(__file__))


def _up(d):
    while d != '/' and not os.path.isdir(os.path.join(d, 'cleaner', 'tools', 'measure')): d = os.path.dirname(d)
    return d


ROOT = os.environ.get('NC_ROOT', _up(HERE))
MEAS = os.environ.get('NC_MEAS', os.path.join(ROOT, 'cleaner', 'tools', 'measure'))
sys.path[:0] = [MEAS, os.path.join(MEAS, 'analog_out')]
import make_midi as mm
import mlab
REF = os.environ.get('MLAB_REFENG', os.path.join(ROOT, 'work', 'ref_engine.sh'))
OWN = os.environ.get('CLN', os.path.join(ROOT, 'cleaner', 'build', 'engine'))
OUT = os.environ.get('NC_OUT', os.path.join(ROOT, 'build', 'noise_colour', 'parts'))
JOBS = int(os.environ.get('JOBS', '3'))
FS, BLOCK, PB = mlab.FS, mlab.BLOCK, 128
COL, VOL = 39, mm.NOISE_VOL
os.makedirs(OUT, exist_ok=True)
INIT = open(os.environ.get('NC_INIT', os.path.join(ROOT, 'work', 'bank', 'init.raw')), 'rb').read()
THIRD = 1000.0 * 2.0 ** (np.arange(-15, 14) / 3.0)          # 31.25 Hz .. 20.2 kHz
NAMES = ['31.5', '40', '50', '63', '80', '100', '125', '160', '200', '250', '315', '400', '500', '630', '800', '1k', '1.25k',
         '1.6k', '2k', '2.5k', '3.15k', '4k', '5k', '6.3k', '8k', '10k', '12.5k', '16k', '20k']
NFFT = 16384


def patch(vol=127, col=64, extra=None):
    """noise alone: the oscillators at volume 0, the filters open, everything else neutral"""
    d = dict(mm.NEUTRAL); d[mm.OSC_VOL] = 0; d[VOL] = vol; d[COL] = col; d.update(extra or {})
    p = bytearray(INIT)
    for b, v in d.items(): p[b] = v
    return bytes(p)


def held(eng, p, sec, skip=0.5, key=60, vel=100, env=None):
    """a held note's steady part, from `skip` s after its start: (frames, 2)"""
    x = mlab.render(eng, p, [('on', key, vel), ('run', mlab.units(sec + skip)), ('off', key), ('run', 2)], env=env)
    a = int(skip * FS)
    return x[a:a + int(sec * FS)]


def db(x): return 10 * np.log10(np.maximum(x, 1e-30))


def psd(x, n=NFFT):
    f, P = signal.welch(x, FS, 'hann', n, n // 2, detrend=False, scaling='density')
    return f, P


_BW = {}


def band_power(f, P, centres, frac):
    """the power in centre x 2^(+-frac/2), the edge bins split"""
    df = f[1] - f[0]; k = (len(f), df, tuple(np.round(centres, 6)), frac)
    if k not in _BW:
        c = np.asarray(centres)[:, None]
        _BW[k] = np.clip(np.minimum(f + df / 2, c * 2 ** (frac / 2)) - np.maximum(f - df / 2, c * 2 ** (-frac / 2)), 0, None)
    return _BW[k] @ P


def pmap(fn, jobs):
    with ThreadPoolExecutor(JOBS) as ex: return list(ex.map(fn, jobs))


def save(name, o): json.dump(o, open(os.path.join(OUT, name + '.json'), 'w'), indent=0)


def merge(name, o):
    """save, with the engines already in the file kept"""
    if os.path.exists(os.path.join(OUT, name + '.json')): o = {**load(name), **o}
    save(name, o)


def load(name): return json.load(open(os.path.join(OUT, name + '.json')))

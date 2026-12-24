# SPDX-License-Identifier: GPL-3.0-only
"""mid2ref.py: a standard MIDI file to the lab's renderer command line, and the render.

    mid2ref.py FILE.mid OUT.wav [--engine EXE] [--patches DIR] [--tail SEC] [--print]

The engine is a black box with the lab's interface
    ENGINE OUT.wav preset FILE run N on NOTE VEL off NOTE midi STATUS D1 D2 ...
(default engine: work/ref_engine.sh, the private measuring instrument, 46,875 Hz, blocks of 128 frames).

- Time: the file's ticks with its tempo map to seconds, then to blocks: block = round(t * 46875 / 128); frame 0 of
  the render is the file's time 0. Events land on block starts: at most 64 frames (1.37 ms) from their exact time
  (the largest offset is printed).
- Channel messages go as `midi STATUS D1 D2` (decimal; a 2-byte message gets D2 = 0).
- SysEx: the renderer takes no SysEx. A single dump (F0 00 20 33 01 dd 10 bb pp <256> cs F7) is decoded, its checksum
  checked (cs = (dd + 10 + bb + pp + data) & 7F), and its 256 bytes go in as `preset FILE` (the renderer writes them
  to the edit buffer) at the dump's time. The unit's own SysEx reception (device id, timing, what it resets) is
  therefore not part of the render. Any other SysEx frame is an error.
- --patches DIR keeps the decoded patches (dumpNN.raw) there; --tail adds silence after the last event (default 1 s).
- --print only prints the command line."""
import argparse, os, struct, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))
FS, BLOCK = 46875.0, 128


def read_varlen(d, i):
    n = 0
    while True:
        c = d[i]; i += 1; n = n << 7 | (c & 0x7F)
        if not c & 0x80: return n, i


def parse(path):
    """[(seconds, bytes)] of every channel message and SysEx frame (all tracks merged)"""
    d = open(path, 'rb').read()
    assert d[:4] == b'MThd'
    _, fmt, ntrk, div = struct.unpack('>IHHH', d[4:14])
    assert not div & 0x8000, 'SMPTE time division not handled'
    raw, i = [], 14
    while i + 8 <= len(d):
        n = struct.unpack('>I', d[i + 4:i + 8])[0]
        if d[i:i + 4] == b'MTrk':
            t, j, tick, run, sx = d[i + 8:i + 8 + n], 0, 0, None, None
            while j < len(t):
                dt, j = read_varlen(t, j); tick += dt
                st = t[j]
                if st == 0xFF:
                    typ = t[j + 1]; ln, j = read_varlen(t, j + 2)
                    if typ == 0x51: raw.append((tick, 'tempo', int.from_bytes(t[j:j + 3], 'big')))
                    j += ln
                elif st in (0xF0, 0xF7):
                    ln, j = read_varlen(t, j + 1)
                    sx = (b'\xF0' + t[j:j + ln]) if st == 0xF0 else (sx or b'') + t[j:j + ln]
                    j += ln
                    if sx.endswith(b'\xF7'): raw.append((tick, 'msg', sx)); sx = None
                else:
                    if st & 0x80: run = st; j += 1
                    k = 1 if (run >> 4) in (0xC, 0xD) else 2
                    raw.append((tick, 'msg', bytes([run]) + t[j:j + k])); j += k
        i += 8 + n
    raw.sort(key=lambda e: e[0])                     # stable
    out, tempo, last_tick, sec = [], 500000, 0, 0.0
    for tick, kind, v in raw:
        sec += (tick - last_tick) * tempo / 1e6 / div; last_tick = tick
        if kind == 'tempo': tempo = v
        else: out.append((sec, v))
    return out


def decode_single(m):
    assert len(m) == 267 and m[:5] == b'\xF0\x00\x20\x33\x01' and m[6] == 0x10 and m[-1] == 0xF7, 'not a single dump'
    assert (sum(m[5:265]) & 0x7F) == m[265], 'single dump checksum'
    return dict(dev=m[5], bank=m[7], prog=m[8], data=bytes(m[9:265]))


def commands(path, pdir, tail=1.0):
    ev = parse(path)
    args, blk, worst, k, dumps = [], 0, 0.0, 0, []
    for t, m in ev:
        b = int(round(t * FS / BLOCK)); worst = max(worst, abs(b * BLOCK - t * FS))
        if b > blk: args += ['run', str(b - blk)]; blk = b
        if m[0] == 0xF0:
            s = decode_single(m)
            f = os.path.join(pdir, 'dump%02d.raw' % k); k += 1
            open(f, 'wb').write(s['data'])
            args += ['preset', f]; dumps.append(dict(t=t, file=f, **{x: s[x] for x in ('dev', 'bank', 'prog')}))
        else:
            args += ['midi'] + [str(x) for x in (list(m) + [0, 0])[:3]]
    args += ['run', str(int(round(tail * FS / BLOCK)))]
    return args, worst, dumps


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('mid'); ap.add_argument('out')
    ap.add_argument('--engine', default=os.path.join(ROOT, 'work', 'ref_engine.sh'))
    ap.add_argument('--patches'); ap.add_argument('--tail', type=float, default=1.0)
    ap.add_argument('--print', action='store_true')
    a = ap.parse_args()
    with tempfile.TemporaryDirectory() as td:
        pdir = a.patches or td
        os.makedirs(pdir, exist_ok=True)
        args, worst, dumps = commands(a.mid, pdir, a.tail)
        cmd = [a.engine, a.out] + args
        print('%d dumps (device ids %s, bank/program %s), %d arguments, largest timing offset %.1f frames (%.2f ms)'
              % (len(dumps), sorted(set('%02X' % d['dev'] for d in dumps)),
                 sorted(set('%02X/%02X' % (d['bank'], d['prog']) for d in dumps)), len(args), worst, worst / FS * 1e3))
        if a.print:
            print(' '.join(cmd)); return
        r = subprocess.run(cmd, capture_output=True)
        if r.returncode:
            sys.exit(r.stderr.decode())
        print('rendered', a.out)


if __name__ == '__main__':
    main()

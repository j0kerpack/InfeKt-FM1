#!/usr/bin/env python3
"""Raw 256-byte patches (page A bytes 0..127, page B 128..255) to single dumps: a .syx bank, optionally a .mid with the
same messages (a type-0 MIDI file, one F0 event each, 50 ms apart). The layout is the one the firmware takes
(cleaner/fm1/app.c app_sysex, docs/gui-spec.md 11; an assumption, see there):

    F0 00 20 33 01 dd 10 bb pp <256 bytes> cs F7      cs = (dd + 10 + bb + pp + data) & 7F

    make_syx.py OUT.syx [--mid OUT.mid] [--bank 1] [--device 0] PATCH.raw ...   (program numbers 0, 1, .. in order)
    make_syx.py --check FILE.syx|FILE.mid                                        (list the singles in a file; 512-byte
                                                                                   singles of the bigger successor model too)
"""
import argparse, struct, sys

HEAD = bytes([0x00, 0x20, 0x33, 0x01])


def single(data, prog, bank=1, dev=0x00):
    assert len(data) == 256 and max(data) < 128, 'a patch is 256 bytes of 0..127'
    body = bytes([dev, 0x10, bank, prog]) + bytes(data)
    return b'\xF0' + HEAD + body + bytes([sum(body) & 0x7F]) + b'\xF7'


def varlen(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.insert(0, 0x80 | (n & 0x7F))
        n >>= 7
    return bytes(out)


def midi_file(msgs, gap_ticks=48):
    """type 0, 480 ticks a quarter at 120 BPM: gap_ticks 48 = 50 ms between the messages"""
    trk = b''
    for i, m in enumerate(msgs):
        trk += varlen(0 if i == 0 else gap_ticks) + b'\xF0' + varlen(len(m) - 1) + m[1:]
    trk += b'\x00\xFF\x2F\x00'
    return b'MThd' + struct.pack('>IHHH', 6, 0, 1, 480) + b'MTrk' + struct.pack('>I', len(trk)) + trk


def frames(b):
    """the SysEx frames of a .syx, or of a .mid's F0 events"""
    if b[:4] == b'MThd':
        out, i = [], 14
        while i + 8 <= len(b):
            n = struct.unpack('>I', b[i + 4:i + 8])[0]
            t, j, run, cur = b[i + 8:i + 8 + n], 0, 0, None
            while j < len(t):
                while t[j] & 0x80: j += 1
                j += 1
                st = t[j]
                if st in (0xF0, 0xF7):
                    j += 1; ln = 0
                    while True:
                        c = t[j]; j += 1; ln = ln << 7 | (c & 0x7F)
                        if not c & 0x80: break
                    d = t[j:j + ln]; j += ln
                    cur = (b'\xF0' + d) if st == 0xF0 else (cur or b'') + d
                    if cur and cur.endswith(b'\xF7'): out.append(cur); cur = None
                elif st == 0xFF:
                    j += 2; ln = 0
                    while True:
                        c = t[j]; j += 1; ln = ln << 7 | (c & 0x7F)
                        if not c & 0x80: break
                    j += ln
                else:
                    if st & 0x80: run = st; j += 1
                    j += 1 if (run >> 4) in (0xC, 0xD) else 2
            i += 8 + n
        return out
    out, s = [], None
    for k, c in enumerate(b):
        if c == 0xF0: s = k
        elif c == 0xF7 and s is not None: out.append(b[s:k + 1]); s = None
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('out', nargs='?')
    ap.add_argument('raw', nargs='*')
    ap.add_argument('--mid')
    ap.add_argument('--bank', type=int, default=1)
    ap.add_argument('--device', type=int, default=0)
    ap.add_argument('--check')
    a = ap.parse_args()
    if a.check:
        for f in frames(open(a.check, 'rb').read()):
            if len(f) == 524 and f[1:5] == HEAD and f[6] == 0x10:   # the bigger successor model's: the page converts it
                ck = (sum(f[5:265]) & 0x7F) == f[265]
                print('big    prog %3d  %-10s  %s (512 bytes: the bank upload page converts it)'
                      % (f[8], f[249:259].decode('latin-1'), 'ok' if ck else 'BAD'))
                continue
            ok = len(f) == 267 and f[1:5] == HEAD and f[6] == 0x10
            ck = ok and (sum(f[5:265]) & 0x7F) == f[265]
            print('%s prog %3d  %-10s  %s' % ('single' if ok else 'other ', f[8] if ok else -1,
                  f[249:259].decode('latin-1') if ok else '', 'ok' if ck else 'BAD' if ok else len(f)))
        return
    if not a.out or not a.raw:
        ap.error('OUT.syx and the patches')
    msgs = [single(open(p, 'rb').read(), i, a.bank, a.device) for i, p in enumerate(a.raw)]
    open(a.out, 'wb').write(b''.join(msgs))
    if a.mid:
        open(a.mid, 'wb').write(midi_file(msgs))
    print('%d singles -> %s%s' % (len(msgs), a.out, ' and ' + a.mid if a.mid else ''))


if __name__ == '__main__':
    sys.exit(main())

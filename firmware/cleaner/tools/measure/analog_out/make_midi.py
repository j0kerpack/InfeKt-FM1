# SPDX-License-Identifier: GPL-3.0-only
"""make_midi.py: the analog output test, one standard MIDI file for a volunteer who owns the reference.

The file carries everything: the sound states as single dumps into the edit buffer (nothing on the unit is stored),
the notes and the few controllers. The volunteer plays it into the unit and records outputs 1/2; the same stream
rendered on the digital measuring instrument (mid2ref.py) is the twin, the difference is the analog stage.

    make_midi.py [--base PATCH.raw] [--out FILE.mid] [--states DIR]

--base   the 256-byte patch every state is built from (default: work/bank/init.raw, the reference's init patch;
         private, never committed). Only the bytes listed in STATES below are changed.
--out    the MIDI file (default build/analog-out/package/analog_out_test.mid)
--states each state as NAME.raw (the renderer's `preset FILE`) and sections.json (the section table, every note with
         its time), default build/analog-out/ref/states

Format: type 0, one track, channel 1, 480 ticks a quarter at 120 BPM (1 tick = 1/960 s), explicit status bytes (no
running status). Every state is sent twice, with device id 10h (omni) and then 00h (device id 1), bank 00h program
40h (the single edit buffer); 0.4 s pause after each dump, 0.1 s after a controller burst. Each section starts with
a reset burst (CC 7 = 127, CC 11 = 127, CC 1 = 0, CC 64 = 0, pitch bend centre) and its own dump, so it does not
depend on what came before. Byte numbers: page A 0..127, page B 128..255 (cleaner/tools/web/make_params.py)."""
import argparse, json, os, struct, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..', '..', '..'))

TPQ, TEMPO = 480, 500000            # 120 BPM: 960 ticks a second
TPS = TPQ * 1e6 / TEMPO
DUMP_PAUSE, CC_PAUSE = 0.40, 0.10   # >= 0.3 s after SysEx, >= 0.05 s after controllers (31,250 baud line)
DEVICES = (0x10, 0x00)              # omni, then device id 1 (see README: which one a unit takes is untested)
EDIT_BANK, EDIT_PROG = 0x00, 0x40   # the single edit buffer

# patch bytes (page B = 128 + n)
OSC1_SHAPE, OSC1_WAVE, OSC1_SEMI, OSC_BAL, SUB_VOL, OSC_VOL, NOISE_VOL, RING = 17, 19, 20, 33, 34, 36, 37, 38
FM_AMT, SYNC = 27, 28
CUTOFF, CUTOFF2, RESO, RESO2, FENV1, FENV2, FKF1, FKF2, SAT, F1_MODE, F2_MODE, ROUTE = \
    40, 41, 42, 43, 44, 45, 46, 47, 49, 51, 52, 53
A_ATT, A_DEC, A_SUS, A_SLOPE, A_REL = 59, 60, 61, 62, 63
PAN, PORTA, PVOL, TRANSP, KEYMODE = 10, 5, 91, 93, 94
UNISON, UNI_DET, UNI_SPREAD, UNI_LFOPH = 97, 98, 99, 100
INPUT_MODE, CHO_MIX, FX_MODE, FX_SEND = 101, 105, 112, 113
ARP_MODE, LFO3_AMT, OSC_PHASE, PUNCH, OSC3_ON = 128 + 1, 128 + 12, 128 + 35, 128 + 36, 128 + 41
EQ_MID, EQ_LOW, EQ_HIGH, BOOST, DIST_TYPE, DIST_INT, DRY = 128 + 92, 128 + 95, 128 + 96, 128 + 97, 128 + 100, \
    128 + 101, 128 + 58
PH_MIX, VEL_AMP, FM_MODE = 128 + 85, 128 + 60, 128 + 34
LFO_AMTS = [74, 75, 76, 77, 78, 86, 87, 88, 89, 90]          # bipolar, 64 = none
MX_AMTS = [128 + n for n in (66, 69, 71, 74, 76, 78, 80, 82)]  # bipolar slots, 64 = none
MX_AMTS0 = [128 + n for n in (105, 108, 111)]                # slots 4-6, 0 = none (as in the init patch)
VEL_BI = [128 + n for n in (47, 48, 49, 50, 54, 55, 56, 57, 60, 61)]

# the measurement patch: one oscillator (osc 1 = wave 0, the sine), everything else off or neutral
NEUTRAL = {
    OSC1_SHAPE: 0, OSC1_WAVE: 0, OSC1_SEMI: 64, OSC_BAL: 0, SUB_VOL: 0, OSC_VOL: 64, NOISE_VOL: 0, RING: 0,
    FM_AMT: 0, SYNC: 0, OSC3_ON: 0, FM_MODE: 0,
    CUTOFF: 127, CUTOFF2: 64, RESO: 0, RESO2: 0, FENV1: 0, FENV2: 0, FKF1: 64, FKF2: 64, SAT: 0,
    F1_MODE: 0, F2_MODE: 0, ROUTE: 0, 128 + 32: 1,                       # cutoff link on: filter 2 = filter 1
    A_ATT: 0, A_DEC: 127, A_SUS: 127, A_SLOPE: 64, A_REL: 4,
    PAN: 64, PORTA: 0, TRANSP: 64, KEYMODE: 0, UNISON: 0,
    INPUT_MODE: 0, CHO_MIX: 0, FX_MODE: 0, FX_SEND: 0, ARP_MODE: 0, LFO3_AMT: 0, OSC_PHASE: 64, PUNCH: 0,
    EQ_MID: 64, EQ_LOW: 64, EQ_HIGH: 64, BOOST: 0, DIST_TYPE: 0, DIST_INT: 0, DRY: 0, PH_MIX: 0,
    PVOL: 127,
}
for b in LFO_AMTS + MX_AMTS + VEL_BI: NEUTRAL[b] = 64
for b in MX_AMTS0: NEUTRAL[b] = 0
for i, c in enumerate(b'AnalogTest'): NEUTRAL[240 + i] = c          # the patch name (bytes 240..249)
# coherent unison: 4 voices on one key, detune 0, spread 0, the same start phase -> one sine, 0.34 dB below full scale
UNI = {UNISON: 3, UNI_DET: 0, UNI_SPREAD: 0, UNI_LFOPH: 64}
# patch volume per 6 dB step (the renderer's law, verify_ref.py: 127 -0.34 dBFS for the coherent sine, 0.25 dB a step
# above 48, steeper below)
STEP_PVOL = [127, 103, 79, 55, 41, 31, 21, 15]
SWEEP_PVOL = 103                    # sweep sines about -6.4 dBFS
IMD_PVOL = (97, 49)                 # per tone about -7.9 and -20 dBFS (two tones: peaks about -1.9 / -14 dBFS)


def state(*extra, **kw):
    d = dict(NEUTRAL)
    for e in extra: d.update(e)
    for k, v in kw.items(): d[globals()[k]] = v
    return d


STATES = {
    'saw': state(OSC1_SHAPE=64),                                            # markers and the saw section
    'sine_lo': state(UNI, OSC1_SEMI=64 - 48, PVOL=SWEEP_PVOL),
    'sine_mid': state(UNI, PVOL=SWEEP_PVOL),
    'sine_hi': state(UNI, OSC1_SEMI=64 + 48, PVOL=SWEEP_PVOL),
    'noise': state(OSC_VOL=0, NOISE_VOL=127),
}
for i, v in enumerate(STEP_PVOL): STATES['step%d' % i] = state(UNI, OSC1_SEMI=64 + 24, PVOL=v)
for i, v in enumerate(IMD_PVOL): STATES['imd%d' % i] = state(UNI, OSC1_SEMI=64 + 24, PVOL=v)


def hz(note, semi=0):
    return 440.0 * 2 ** ((note + semi - 69) / 12)


def single(patch, dev):
    body = bytes([dev, 0x10, EDIT_BANK, EDIT_PROG]) + bytes(patch)
    return b'\xF0\x00\x20\x33\x01' + body + bytes([sum(body) & 0x7F]) + b'\xF7'


class Stream:
    def __init__(self, base):
        self.base, self.t, self.ev, self.sections, self.cur = base, 0.0, [], [], None

    def patch(self, name):
        p = bytearray(self.base)
        for b, v in STATES[name].items(): p[b] = v
        return bytes(p)

    def add(self, msg, dt=0.0):
        self.ev.append((self.t, msg)); self.t += dt

    def section(self, name, purpose):
        self.cur = dict(name=name, purpose=purpose, start=round(self.t, 4), events=[])
        self.sections.append(self.cur)

    def reset(self):
        for cc, v in ((7, 127), (11, 127), (1, 0), (64, 0)):
            self.add(bytes([0xB0, cc, v]))
        self.add(bytes([0xE0, 0x00, 0x40]), CC_PAUSE)

    def dump(self, name):
        p = self.patch(name)
        for dev in DEVICES:
            self.add(single(p, dev), DUMP_PAUSE)
        self.cur['events'].append(dict(t=round(self.t, 4), dump=name))

    def notes(self, keys, dur, gap, semi=0, tag=None):
        t0 = self.t
        for k in keys: self.add(bytes([0x90, k, 100]))
        self.t = t0 + dur
        for k in keys: self.add(bytes([0x80, k, 0]))
        self.cur['events'].append(dict(t=round(t0, 4), dur=dur, keys=list(keys),
                                       hz=[round(hz(k, semi), 3) for k in keys], **({'tag': tag} if tag else {})))
        self.t += gap

    def wait(self, s):
        self.t += s

    def end_section(self):
        self.cur['end'] = round(self.t, 4)


def build(base):
    s = Stream(base)
    # 1 start marker: a 12 ms saw burst at C6 (deterministic start phase), then 1 s
    s.section('start', 'start marker: a 12 ms saw burst (C6, 1047 Hz), for alignment')
    s.reset(); s.dump('saw'); s.wait(0.2)
    s.notes([84], 0.012, 1.0, tag='marker'); s.end_section()
    # 2 silence: a patch in, no notes
    s.section('silence', 'noise floor and hum: patch loaded, no notes')
    s.reset(); s.dump('sine_mid'); s.wait(10.0); s.end_section()
    # 3 sine sweep: lowest notes an octave apart from 2 Hz (semi -48), then every 2 semitones from 16 Hz to 2.1 kHz,
    #   then every 2 semitones from 2.3 kHz (semi +48) to the highest clean sine, 14.1 kHz
    s.section('sweep', 'sine tones over the whole range (frequency response)')
    s.reset(); s.dump('sine_lo'); s.wait(0.2)
    for k, d in ((24, 6.0), (36, 4.0), (48, 2.0)): s.notes([k], d, 0.3, semi=-48)
    s.reset(); s.dump('sine_mid'); s.wait(0.2)
    for k in range(12, 97, 2): s.notes([k], 1.0, 0.2)
    s.reset(); s.dump('sine_hi'); s.wait(0.2)
    for k in list(range(50, 81, 2)) + [81]: s.notes([k], 1.0, 0.2, semi=48)
    s.end_section()
    # 4 level steps: 8 dumps (patch volume), each with 98 Hz, 1047 Hz, 4.98 kHz (semi +24: keys 19, 60, 87)
    s.section('steps', 'sine at 98 Hz, 1047 Hz, 4.98 kHz in 8 level steps of about 6 dB (distortion vs level)')
    for i in range(len(STEP_PVOL)):
        s.reset(); s.dump('step%d' % i); s.wait(0.1)
        for k in (19, 60, 87): s.notes([k], 1.5, 0.2, semi=24, tag='step%d' % i)
    s.end_section()
    # 5 intermodulation: 1047 + 1175 Hz (keys 60 + 62), 61.7 + 4186 Hz (keys 11 + 84), two levels
    s.section('imd', 'two sines at once, two levels (intermodulation)')
    for i in range(len(IMD_PVOL)):
        s.reset(); s.dump('imd%d' % i); s.wait(0.1)
        s.notes([60, 62], 2.5, 0.3, semi=24, tag='imd%d_ccif' % i)
        s.notes([11, 84], 2.5, 0.3, semi=24, tag='imd%d_smpte' % i)
    s.end_section()
    # 6 sawtooth: seven keys over the range, then a 4-voice chord (the highest digital level without clipping)
    s.section('saw', 'sawtooth over the range, then a loud 4-voice chord (peak about -1.9 dBFS)')
    s.reset(); s.dump('saw'); s.wait(0.1)
    for k in (24, 36, 48, 60, 72, 84, 96): s.notes([k], 1.0, 0.2)
    s.notes([36, 43, 48, 52], 4.0, 0.5, tag='chord')
    s.end_section()
    # 7 white noise (osc volume 0, noise 127)
    s.section('noise', 'white noise, filter open, 10 s (broadband response)')
    s.reset(); s.dump('noise'); s.wait(0.1)
    s.notes([60], 10.0, 0.5, tag='noise')
    s.end_section()
    # 8 end marker, all notes off
    s.section('end', 'end marker (as the start), then all notes off')
    s.reset(); s.dump('saw'); s.wait(0.2)
    s.notes([84], 0.012, 1.0, tag='marker')
    s.add(bytes([0xB0, 123, 0]), 0.5); s.end_section()
    return s


def varlen(n):
    out = [n & 0x7F]; n >>= 7
    while n:
        out.insert(0, 0x80 | (n & 0x7F)); n >>= 7
    return bytes(out)


def midi_file(ev):
    trk = b'\x00\xFF\x51\x03' + TEMPO.to_bytes(3, 'big')
    trk += b'\x00\xFF\x03' + varlen(16) + b'analog out test '
    last = 0
    for t, m in sorted(ev, key=lambda e: e[0]):          # stable: same-time messages keep their order
        tick = int(round(t * TPS)); dt = tick - last; last = tick
        if m[0] == 0xF0:
            trk += varlen(dt) + b'\xF0' + varlen(len(m) - 1) + m[1:]
        else:
            trk += varlen(dt) + m
    trk += b'\x00\xFF\x2F\x00'
    return b'MThd' + struct.pack('>IHHH', 6, 0, 1, TPQ) + b'MTrk' + struct.pack('>I', len(trk)) + trk


def line_check(ev):
    """bytes per 100 ms window on the 31,250 baud line (3,125 bytes/s), and the pauses after dumps/controllers"""
    ev = sorted(ev, key=lambda e: e[0])
    worst = 0
    for i, (t, _) in enumerate(ev):
        n = sum(len(m) for u, m in ev[i:] if u < t + 0.1)
        worst = max(worst, n)
    gaps = []
    for i, (t, m) in enumerate(ev[:-1]):
        if m[0] == 0xF0:
            gaps.append(ev[i + 1][0] - t - len(m) / 3125.0)
    on = [t for t, m in ev if m[0] & 0xF0 == 0x90]
    cc_to_note = [min(u for u in on if u >= t) - t for t, m in ev
                  if (m[0] & 0xF0) in (0xB0, 0xE0) and m[1] != 123 and any(u >= t for u in on)]
    return worst, min(gaps), min(cc_to_note)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--base', default=os.path.join(ROOT, 'work', 'bank', 'init.raw'))
    ap.add_argument('--out', default=os.path.join(ROOT, 'build', 'analog-out', 'package', 'analog_out_test.mid'))
    ap.add_argument('--states', default=os.path.join(ROOT, 'build', 'analog-out', 'ref', 'states'))
    a = ap.parse_args()
    base = open(a.base, 'rb').read()
    assert len(base) == 256 and max(base) < 128, 'the base must be a 256-byte patch'
    s = build(base)
    os.makedirs(os.path.dirname(a.out), exist_ok=True); os.makedirs(a.states, exist_ok=True)
    open(a.out, 'wb').write(midi_file(s.ev))
    for n in STATES:
        open(os.path.join(a.states, n + '.raw'), 'wb').write(s.patch(n))
    worst, dgap, ccgap = line_check(s.ev)
    json.dump(dict(length=round(s.t, 4), tps=TPS, sections=s.sections), open(os.path.join(a.states, 'sections.json'), 'w'),
              indent=1)
    print('%s: %.1f s (%d:%04.1f), %d events, %d dumps; line: at most %d bytes in 100 ms (capacity 312), '
          'free time after a dump >= %.3f s, controllers to the next note >= %.3f s'
          % (a.out, s.t, int(s.t // 60), s.t % 60, len(s.ev), sum(1 for _, m in s.ev if m[0] == 0xF0), worst, dgap, ccgap))
    for sec in s.sections:
        print('  %-8s %6.2f - %6.2f s  %s' % (sec['name'], sec['start'], sec['end'], sec['purpose']))


if __name__ == '__main__':
    sys.exit(main())

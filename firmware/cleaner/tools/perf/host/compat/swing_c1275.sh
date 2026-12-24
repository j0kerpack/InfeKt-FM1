#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# swing_c1275.sh NEW_HOST [OLD_HOST] [OUT]: 1.27.5's SWING for both sequencers (EDIT > SWING SRC, SWING), checked on
# the host simulator (rebuild/host_mk.sh mble). The sequencers first, then the arpeggiator alone (a sequencer running
# holds its part's arpeggiator off). NEW_HOST: this tree's; OLD_HOST: 1.27.4's (for "neutral =
# identical": the same play, its output's hash; left out: that part skipped).
#  a. neutral (SRC PATCH, the patch's swing 0 and 5, both below a 48th): the output's hash as 1.27.4's
#  b. the arp sequencer's and the drums' odd steps late by rint(b x 6 / 128) 48ths of a beat at 1x (120 BPM: 10.4 ms
#     at b 22, 31.25 ms at b 64), the even ones on the grid, a late note's end on the grid; the arpeggiator (pattern 1,
#     clock 4) late by the same
#  c. SRC SEQ: the setting's value moves the sequencers and the arpeggiator, the patch's byte untouched; stored
#     (GLO, by itself) over a reboot
#  d. SRC PATCH: the EDIT list's SWING edits part A's patch byte (edit buffer, not stored without SAVE)
# Prints "ok" / "FAIL" lines and a summary; exit 1 on a FAIL.
NEW=$1; OLD=$2; O=${3:-$(mktemp -d)}
mkdir -p "$O"
play() {   # play NAME SETUP...: both sequencers + the arpeggiator with a key, 2 bars at 120 BPM, logged
    n=$1; shift
    { printf 'wait 1500\nlisten\nbpm 120\ndrpat 1 2 0\nsqset 0 2 1\nsqset 0 4 1\nsqset 0 3 1\n'
      printf 'pset 129 1\npset 130 1\npset 145 4\npset 134 0\n'
      for l in "$@"; do printf '%s\n' "$l"; done
      printf 'wait 200\nohreset\nsqlog 1\nswlog 1\npress PLAY\nrelease PLAY\nwait 4100\npress PLAY\nrelease PLAY\n'
      printf 'sqlog 0\nswlog 0\nwait 300\narplog 1\nkey w0 down\nwait 1100\nkey w0 up\narplog 0\nwait 300\nohiso - - -\n'; } > "$O/$n.txt"
}
play neutral0
play neutral5 'pset 134 5'
play p22 'pset 134 22'
play p64 'pset 134 64'
play s64 'swset 192'
play s22 'swset 150'
for n in neutral0 neutral5 p22 p64 s64 s22; do "$NEW" "$O/$n.txt" "$O" > "$O/$n.new" 2>&1; done
if [ -n "$OLD" ]; then for n in neutral0 neutral5; do sed '/^swlog\|^arplog\|^swset/d' "$O/$n.txt" > "$O/$n.old.txt"; "$OLD" "$O/$n.old.txt" "$O" > "$O/$n.old" 2>&1; done; fi
cat > "$O/ui.txt" <<'EOF'
wait 1500
listen
swis 0
echo == d. SRC PATCH: SWING on the arp sequencer's EDIT list is part A's patch's B 6
tap SEQ
wait 300
tap EDIT
wait 200
turn SELECT 8
wait 100
selcdis SEQ_EDIT SWING_SRC_PATCH
turn SELECT 1
wait 100
selcdis SEQ_EDIT SWING_0
spin K4 5
wait 200
selcdis SEQ_EDIT SWING_5
byteis 134 5
ebyteis 134 5
stbyteis 134 0
swis 0
echo == c. SRC SEQ: REC on SWING SRC flips it; SWING the setting's own, the patch's byte kept
turn SELECT -1
wait 100
tap REC
wait 200
selcdis SEQ_EDIT SWING_SRC_SEQ
swis 128
turn SELECT 1
wait 100
selcdis SEQ_EDIT SWING_0
spin K4 40
wait 200
selcdis SEQ_EDIT SWING_40
swis 168
byteis 134 5
ebyteis 134 5
turn SELECT 1
wait 100
selcdis SEQ_EDIT BACK
tap EDIT
wait 200
echo == the drums' list: the same two lines, the same setting
tap SEQ
wait 300
tap EDIT
wait 200
turn SELECT 4
wait 100
selcdis DRUM_EDIT SWING_SRC_SEQ
turn SELECT 1
wait 100
selcdis DRUM_EDIT SWING_40
spin K4 -2
wait 200
swis 166
turn SELECT 1
wait 100
selcdis DRUM_EDIT BACK
tap EDIT
wait 200
tap HOME
wait 300
echo == stored by itself, kept over a reboot
wait 3000
edzero
reboot
wait 1500
swis 166
EOF
"$NEW" "$O/ui.txt" "$O" > "$O/ui.new" 2>&1
python3 - "$O" "$OLD" <<'EOF'
import re, sys
O, old = sys.argv[1], sys.argv[2]
bad = 0
def chk(ok, what):
    global bad
    print(("  ok " if ok else "FAIL ") + what)
    bad += not ok
def log(n, ext='new'):
    t = open(f'{O}/{n}.{ext}').read()
    sq = [(m.group(1), int(m.group(2)), int(m.group(3))) for m in re.finditer(r'sqemit (on |off) \d+ vel \d+ tick \d+ step (\d+) ms (\d+)', t)]
    dr = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'drhit (\d+) (?:late )?ms (\d+)', t)]
    ar = [(int(m.group(1)), int(m.group(2))) for m in re.finditer(r'arpk (\d+) note \d+ ms (\d+)', t)]
    oh = re.search(r'ohis - \((\w+)', t)
    return t, sq, dr, ar, oh.group(1) if oh else None
STEP = 125.0                                  # a sixteenth at 120 BPM, ms
def late(times, t0):                          # each onset's place against the grid from t0, ms (signed, -STEP/2 .. STEP/2)
    r = []
    for t in times:
        x = (t - t0) / STEP; k = round(x - 0.3)   # (the late ones: their own step)
        r.append((k, t - t0 - k * STEP))
    return r
def judge(n, d):                              # d: the expected delay of the odd steps, ms
    t, sq, dr, ar, oh = log(n)
    ons = [ms for (s, st, ms) in sq if s == 'on ']
    sts = [st for (s, st, ms) in sq if s == 'on ']
    t0 = ons[0]
    ev = [(k, e) for (k, e) in late(ons, t0)]
    odd = [e for (k, e), st in zip(ev, sts) if st & 1]
    even = [e for (k, e), st in zip(ev, sts) if not st & 1]
    chk(len(odd) >= 4 and all(abs(e - d) <= 3.5 for e in odd), f'{n}: SEQ A odd steps late {d:.1f} ms: {sorted(set(round(e) for e in odd))}')
    chk(all(abs(e) <= 3.5 for e in even), f'{n}: SEQ A even steps on the grid: {sorted(set(round(e) for e in even))}')
    offs = [ms for (s, st, ms) in sq if s == 'off']
    oe = [e for (k, e) in late(offs, t0 + STEP)]
    chk(all(abs(e) <= 3.5 for e in oe), f'{n}: SEQ A notes end on the grid (the late ones too): {sorted(set(round(e) for e in oe))}')
    bd = [ms for (i, ms) in dr if i == 0]
    d0 = bd[0]
    ev = late(bd, d0)
    o = [e for (k, e) in ev if k & 1]; e_ = [e for (k, e) in ev if not k & 1]
    chk(len(o) >= 8 and all(abs(x - d) <= 3.5 for x in o) and all(abs(x) <= 3.5 for x in e_),
        f'{n}: drums (BD) odd steps late {d:.1f}: {sorted(set(round(x) for x in o))}, even {sorted(set(round(x) for x in e_))}')
    k0, a0 = next((k, ms) for (k, ms) in ar if k & 1)   # (arpk n: the pattern's event n - 1 fired; pattern 1 a
                                                       # sixteenth each, the odd ones at even n)
    ev = [(k, ms - a0 - (k - k0) * STEP) for (k, ms) in ar if k >= k0]
    o = [e for (k, e) in ev if not k & 1]; e_ = [e for (k, e) in ev if k & 1]
    chk(len(o) >= 3 and all(abs(x - d) <= 3.5 for x in o) and all(abs(x) <= 3.5 for x in e_),
        f'{n}: arpeggiator odd sixteenths late {d:.1f}: {sorted(set(round(x) for x in o))}, even {sorted(set(round(x) for x in e_))}')
    return oh
h0 = judge('neutral0', 0.0)
h5 = judge('neutral5', 0.0)
chk(h0 == h5, f'neutral: swing 0 and 5 the same output ({h0}, {h5})')
if old:
    for n, h in (('neutral0', h0), ('neutral5', h5)):
        ho = log(n, 'old')[4]
        chk(h == ho, f'{n}: output as 1.27.4\'s ({h} / {ho})')
else:
    print('  -- neutral against 1.27.4: skipped (no OLD_HOST)')
judge('p22', 125.0 / 12)
hp = judge('p64', 125.0 / 4)
hs = judge('s64', 125.0 / 4)
judge('s22', 125.0 / 12)
chk(hp == hs and hp != h0, f'SRC SEQ 64 over a patch at 0 plays as SRC PATCH at 64 ({hs} / {hp}; neutral {h0})')
t = open(f'{O}/ui.new').read()
f = [l for l in t.splitlines() if l.startswith('FAIL')]
n = len([l for l in t.splitlines() if l.startswith('  ok')])
chk(not f and n >= 20, f'UI script: {n} ok, {len(f)} FAIL' + ('' if not f else ': ' + '; '.join(f[:4])))
print(f'swing_c1275: {"0 FAIL" if not bad else f"{bad} FAIL"}')
sys.exit(1 if bad else 0)
EOF

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""hold_null.py OLD_HOST NEW_HOST OUT_DIR [N]: (1.32.1) two host simulators played by N generated scripts: random keys and MIDI
notes (chords, overlaps, short ones, CC 64, CC 123) over the arp sequencers with every setting of PATCH ARP, KEY LATCH, REC QUANT
and PLAY OVER, FING / NOTE / F POLY steps, the patch's arpeggiator and its HOLD, all four MULTI modes, starts and stops.
Compared byte for byte: every MIDI message out with its frame time (cklog) and the sound (its hash, ohkeep). Two in three
scripts with HOLD off; every third with HOLD switched on and off, keys alone, no ARP HOLD: 1.32.0's HOLD. All in HOLD MODE
SUSTAIN (hmode: left out on a host before 1.32.1, which stops at it), where the pedal is a pedal. Exit 1 on a difference.
PEDAL=1: (1.32.2) HOLD off throughout and HOLD MODE as shipped, LATCH: the pedal is one there too (against 1.32.0).
hold_null.py fuzz NEW_HOST OUT_DIR [N]: the new build alone, HOLD, both HOLD MODEs, the pedal, REC held, patches changed,
MODE changed, the part edited changed, ARP HOLD: at the end HOLD off, all keys up, the sequencers stopped: nothing may
sound on, no note out without its off ("gated -1", "bal"). Left out, 1.32.0 leaves notes behind there too: MODE or the
arpeggiator switched while keys are down or a sequencer runs, one pitch struck twice at once in a mono key mode."""
import os
import random
import subprocess
import sys
from pathlib import Path

fuzz = sys.argv[1] == "fuzz"
pedal = os.environ.get("PEDAL") == "1"
old, new, out = sys.argv[1], sys.argv[2], Path(sys.argv[3])
n = int(sys.argv[4]) if len(sys.argv) > 4 else 60
out.mkdir(parents=True, exist_ok=True)


def fuzzed(seed):
    r = random.Random(seed)
    s = ["wait 1500", f"arpset {r.choice([0, 0, 1])}", f"pset 132 {r.randint(0, 1)}", f"pset 94 {r.choice([0, 0, 0, 1, 3])}",
         "bpm 180", "chb 2", f"mxgv mode {r.randint(0, 3)}", "wait 200", "seta 1", f"setb {2 if r.random() < .5 else 0}"]
    kd, md, run = set(), set(), 0
    for _ in range(r.randint(60, 120)):
        x = r.random()
        if x < .05:
            s.append("tap PLAY")
        elif x < .12:
            s.append("tap REC")
        elif x < .15:
            s += ["midi B0 40 7F", "midi B0 40 00"]
        elif x < .17:
            s.append(f"hmode {r.choice(['LATCH', 'LATCH', 'SUSTAIN'])}")
        elif x < .19:
            s += [f"partedit {r.randint(0, 1)}"]
        elif x < .20:
            if not kd and not md:
                s += ["stopall", "wait 60", f"mxgv mode {r.randint(0, 3)}"]
        elif x < .22:
            if not kd and not md:
                s += ["stopall", "wait 60", f"pset {r.choice([129, 132])} {r.randint(0, 1)}"]
        elif x < .23:
            s += [r.choice(["turn PRESET 1", "midi C0 00 00"]), "wait 300"]
        elif x < .24:
            s += ["press REC", "wait 1100", "release REC"]
        elif x < .25:
            s.append("midi B0 7B 00")
        elif x < .60:
            k = r.randint(0, 14)
            s.append(f"key w{k} {'up' if k in kd else 'down 100'}")
            kd ^= {k}
        else:
            k = r.randint(36, 52)
            c = k & 1
            if md and r.random() < .6:
                k, c = r.choice(sorted(md))
            s.append(f"midi {'8' if (k, c) in md else '9'}{c:X} {k:02X} {'00' if (k, c) in md else '64'}")
            md ^= {(k, c)}
        if r.random() < .7:
            s.append(f"wait {r.choice([1, 3, 10, 40, 100, 250])}")
    s += [f"key w{k} up" for k in sorted(kd)] + [f"midi 8{c:X} {k:02X} 00" for k, c in sorted(md)]
    return s + ["wait 200", "hoff", "wait 100", "pset 132 0", "arpa 0", "arpb 0", "stopall", "wait 1500", "khis 0 -", "khis 1 -",
                "gated -1", "bal end"]


knows = {}
for w, h in (("old", new if fuzz else old), ("new", new)):
    f = out / "knows.txt"
    f.write_text("wait 10\nhmode SUSTAIN\n")
    knows[w] = "ok hmode" in subprocess.run([h, str(f), str(out)], capture_output=True, text=True).stdout
if fuzz:                                 # (a build with HYB_KEYHOLD 0: without the lines it does not know)
    bad = 0
    for i in range(n):
        f = out / f"f{i}.txt"
        f.write_text("\n".join(x for x in fuzzed(i) if knows["new"] or not x.startswith(("hmode", "khis"))) + "\n")
        t = subprocess.run([new, str(f), str(out)], capture_output=True, text=True).stdout.splitlines()
        e = [x for x in t if x.startswith("FAIL") or "unknown" in x or "fail" in x]
        if e or not any("ok bal end" in x for x in t):
            bad += 1
            print(f"f{i}:", e[:4])
    print(f"hold_null fuzz: {n - bad} / {n} end quiet")
    sys.exit(bad != 0)


def script(seed):
    r = random.Random(seed)
    hold = seed % 3 == 2 and not pedal
    s = ["wait 1500", "wait 1" if pedal else "hmode SUSTAIN", f"arpset {r.choice([0, 0, 1, 2, 5])}", f"pset 132 {0 if hold else r.randint(0, 1)}",
          f"pset 94 {r.choice([0, 0, 0, 1, 3])}", f"bpm {r.choice([90, 120, 180, 240])}"]
    mode = r.randint(0, 3)
    s += [f"mxgv mode {mode}", "wait 200"]
    if mode == 3:
        s += ["chb 2"]
    s += ["seta 1", f"setb {2 if r.random() < .5 else 0}"]
    for p in (0, 1):
        for st in range(1, 17):
            s.append(f"sqset {p} {st} " + (f"{r.choice([0, 0, 1, 2, 3, 4])} {r.choice([0, 0, 0, 7, -5])}" if r.random() < .5 else "-"))
    s += ["tap SEQ", "wait 200", "tap EDIT", "wait 200", "turn SELECT 4", "wait 60"]
    for k in range(4):
        if r.random() < .5:
            s += ["tap REC", "wait 60"]
        s += ["turn SELECT 1", "wait 60"]
    s += ["tap EDIT", "wait 200", "tap HOME", "wait 200", f"cklog {{}}", "ohreset"]
    kd, md = set(), set()
    for _ in range(r.randint(40, 90)):
        x = r.random()
        if x < .08:
            s.append("tap PLAY")
        elif hold and x < .16:
            s.append("tap REC")
        elif not hold and x < .10:
            s.append("midi B0 7B 00")
            md.clear()
        elif not hold and x < .16:
            s.append(f"midi B0 40 {r.choice(['00', '7F'])}")
        elif hold or x < .55:
            k = r.randint(0, 14)
            s.append(f"key w{k} {'up' if k in kd else 'down 100'}")
            kd ^= {k}
        else:
            k, c = r.randint(36, 84), r.choice([0, 0, 1])
            if md and r.random() < .5:
                k, c = r.choice(sorted(md))
            s.append(f"midi {'8' if (k, c) in md else '9'}{c:X} {k:02X} {'00' if (k, c) in md else '64'}")
            md ^= {(k, c)}
        if r.random() < .8:
            s.append(f"wait {r.choice([3, 10, 40, 100, 250, 600])}")
    s += [f"key w{k} up" for k in sorted(kd)] + [f"midi 8{c:X} {k:02X} 00" for k, c in sorted(md)]
    return s + ["wait 1000", "midi B0 40 00", "wait 500", "ohkeep 0"]


bad = msgs = 0
for i in range(n):
    res = []
    for w, h in (("old", old), ("new", new)):
        f, lg = out / f"{i}-{w}.txt", out / f"{i}-{w}.log"
        lg.unlink(missing_ok=True)
        f.write_text("\n".join(x for x in script(i) if x != "hmode SUSTAIN" or knows[w]).replace("{}", str(lg)) + "\n")
        t = subprocess.run([h, str(f), str(out)], capture_output=True, text=True).stdout
        res.append((lg.read_text() if lg.exists() else None, [x for x in t.splitlines() if "ohkeep" in x or "unknown" in x]))
    msgs += len((res[0][0] or "").splitlines())
    if res[0] != res[1] or not res[0][0] or not res[0][1]:
        bad += 1
        print(f"{i}: DIFFERS", res[0][1], res[1][1])
print(f"hold_null: {n - bad} / {n} the same ({msgs} MIDI messages out)")
sys.exit(bad != 0)

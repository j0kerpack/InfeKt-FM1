#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# (1.26.3) hold_prec.py HOST [TRIALS [BPM]]: the held tempo's precision on a host simulator (TRANSPORT OFF, PLAY by hand,
# the ticks stopped at TRIALS different moments, with and without a STOP, then 30 s held): the held tempo against the
# master's and the steps' drift against its beats going on (xmdrop, xmstat), for an even clock, USB-like jitter and
# Bluetooth-like bursts. A BPM given: that tempo alone, each trial printed. Writes t.txt in the current folder.
import subprocess, sys, re, statistics, os
H = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 10
VERB = len(sys.argv) > 3
ONLY = sys.argv[3] if VERB else None
HEAD = """wait 1500
listen
gvx uauto 0
tap GLO
wait 300
glopos MIDI
tap REC
wait 300
glopos CLOCK
tap REC
wait 300
glopos TRANSPORT
tap REC
wait 300
tap HOME
wait 300
tap HOME
wait 300
"""
def trial(bpm, jit, stop, k):
    run = 6000 + 137 * k                      # the run before the ticks stop (ms after PLAY)
    s = HEAD + f"xm {bpm} {jit} {k + 1}\nwait 2000\nwait {37 * k}\npress PLAY\nrelease PLAY\nxmmark\nwait {run}\n"
    s += ("midi FC 00 00\n" if stop else "") + "xmdrop 1000000\nwait 2000\nxclkis -\nwait 30000\nxclkis -\n"
    t0 = 2.0 + 0.037 * k + run / 1000.        # the ticks' stop, s after xm
    s += f"xmstat a {t0 + 0.6:.3f} {t0 + 2.6:.3f}\nxmstat b {t0 + 30.0:.3f} {t0 + 32.0:.3f}\nxmstat all {t0 + 0.6:.3f} {t0 + 32:.3f}\n"
    open("t.txt", "w").write(s)
    o = subprocess.run([H, "t.txt", "."], capture_output=True, text=True).stdout
    b = [float(x) for x in re.findall(r"xclkis.*?bpm_now ([0-9.]+) seq ([0-9.]+)", o)[-1]]
    on = re.findall(r"xclkis -\s+\(on (\d)", o)
    m = {l: float(v) for l, v in re.findall(r"xmstat (\w+): \d+ notes.*?error mean (-?[0-9.]+)", o)}
    jm = re.findall(r"xmstat all: .*?lost (\d+), double (\d+).*?step jitter rms ([0-9.]+) max ([0-9.]+)", o)
    return (b[1] / bpm - 1) * 100, m.get("b", 0) - m.get("a", 0), on, jm
for bpm in ((float(ONLY),) if ONLY else (120.0, 97.3)):
    for jit, name in (("0 0", "even"), ("1 0", "USB +-1 ms"), ("0 7.5", "BLE 7.5 ms events")):
        for stop in (0, 1):
            es, ds, js = [], [], []
            for k in range(N):
                e, d, on, jm = trial(bpm, jit, stop, k)
                es.append(e); ds.append(d); js.append(jm)
                if VERB: print("   ", k, round(e, 3), round(d, 1))
                if on != ["2", "2"]: print("  NOT HELD", bpm, name, stop, k, on)
            print(f"{bpm:6.1f} {name:18s} {'STOP' if stop else 'none':4s}: held tempo error % mean {statistics.mean(es):+.3f} "
                  f"max |{max(abs(x) for x in es):.3f}| rms {(sum(x*x for x in es)/len(es))**0.5:.3f}; drift over 29.4 s ms mean {statistics.mean(ds):+.1f} max |{max(abs(x) for x in ds):.1f}| rms {(sum(x*x for x in ds)/len(ds))**0.5:.1f}; "
                  f"lost/double {sum(int(j[0][0]) + int(j[0][1]) for j in js)}; step jitter max {max(float(j[0][3]) for j in js):.2f} ms")

#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""gen_reader_walk.py HOST OUT.txt [OUT2.txt]: the screen reader's walk through the interface (1.26.4, stage 1), a host
script; OUT2 (1.26.5, stage 2, tests/reader_walk_c1265.txt): every stage-2 page (main2, below).

HOST: a host simulator (mk.sh mble) of the firmware the walk is for: its "rdtree" gives the menus, their blocks and
groups, HOME's pages, GLO's pages and lines, which knobs open a list of values. The script it writes (tests/
reader_walk_c1264.txt) listens as a reader and goes everywhere stage 1 speaks, checking each SAY against the screen as
drawn (hostcmd.c rd*): every block page and tab of every menu (FX in its three classes: off, a delay, a reverb), every
EDIT list and group row, HOME's pages and its slots' list, every knob turned one detent each way (a knob with a list of
values: the list it opens, a value moved and back), "say everything" on each page and list, every GLO page and line, K4
and the value lists on GLO's value lines (moved and back), the MIDI CC list with learn and RESET ALL, the patch list and
its banks, the favorites editor, SAVE's slot list and name editor, the stage-2 pages' names. At its end rdsum prints the
checks made and passed; the comments before it give what exists (the coverage's denominators).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

BTN = {"FX": "FX", "FILTERS": "SEL", "OSCS": "SEL", "ENV": "ENV", "LFO": "LFO", "MATRIX": "EDIT", "ARP": "ARP"}
SKIP_K4 = {"USB HOST", "BLUETOOTH", "SEARCH", "FORGET", "AUTO CONNECT", "PANIC", "DRUM KIT", "BACK", "MIDI CC",
           "CC LIST", "RECEIVE BANK"}   # (RECEIVE BANK: REC asks to arm the upload)
LIST_MS = 300      # RD_LIST_MS 120 + room
KNOB_MS = 450      # RD_KNOB_MS 250 + room
VL_MS = 3300       # PLIST_MS 3000: a list of values closes
EDIT_MS = 10100    # LCD_EDIT_MS: the strip shows one control again (two turned within it: both, short)


def tree(host):
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.txt").write_text("wait 1500\nrdtree\n")
        out = subprocess.run([host, str(Path(d, "t.txt")), d], capture_output=True, text=True).stdout
    menus, blocks, rows, home, glo = [], {}, {}, [], {}
    for ln in out.splitlines():
        w = ln.split()
        if len(w) < 2 or w[0] != "rdtree":
            continue
        if w[1] == "menu":
            m = int(w[2]); name = ln.split(f"menu {m} ")[1].split(" nb ")[0]
            menus.append((m, name, int(ln.split(" ng ")[1].split(":")[0]),
                          [g.strip("[]").split("|") for g in ln.split(":", 1)[1].split()] if ":" in ln else []))
        elif w[1] in ("block", "row", "hblock"):
            kmask, lists = int(w[-1]), int(w[-3])
            if w[1] == "block":
                blocks.setdefault(int(w[2]), []).append((" ".join(w[4:-6]), kmask, lists))
            elif w[1] == "row":
                rows.setdefault((int(w[2]), int(w[3])), []).append((" ".join(w[5:-6]), kmask, lists))
            else:
                home.append((" ".join(w[3:-6]), kmask, lists))
        elif w[1] == "glo":
            pg, i = int(w[2]), int(w[3])
            nm = ln.split(f"glo {pg} {i} ")[1].split(" g ")[0]
            glo.setdefault(pg, []).append((nm, int(ln.split(" opens ")[1].split()[0]), int(ln.split(" value ")[1])))
    # rejoin the groups' names (a name may hold spaces: "[ENV POLARITY|1]")
    fixed = []
    for m, name, ng, _ in menus:
        line = next(l for l in out.splitlines() if l.strip().startswith(f"rdtree menu {m} "))
        gs = [g.split("|") for g in line.split(":", 1)[1].strip()[1:-1].split("] [")] if ng else []
        fixed.append((m, name, ng, gs))
    return fixed, blocks, rows, home, glo


class W:
    def __init__(self):
        self.l, self.n = [], {}

    def __call__(self, *a):
        self.l.extend(a)

    def count(self, k, v=1):
        self.n[k] = self.n.get(k, 0) + v


def knobs(w, kmask, lists, rd="rdkn"):
    """each knob a turn reaches: a detent up, then down; a list's knob: its list, a value up and back, the list away"""
    for k in range(4):
        if not kmask >> k & 1:
            continue
        w.count("knobs")
        if lists >> k & 1:
            w(f"spin K{k + 1} 1", f"wait {KNOB_MS}", rd, "where", "wait 100", "rdwh",
              f"spin K{k + 1} 1", f"wait {KNOB_MS}", rd, f"spin K{k + 1} -1", f"wait {KNOB_MS}", rd, f"wait {VL_MS}")
        else:
            w(f"spin K{k + 1} 1", f"wait {KNOB_MS}", rd, f"spin K{k + 1} -1", f"wait {KNOB_MS}", rd)
        w(f"wait {EDIT_MS}")    # (the strip back to one control: LCD_EDIT_MS)


def page(w, name, kmask, lists, first=False):
    w("rdpg " + name.replace(" ", "_"), "where", "wait 100", "rdwh")
    w.count("tabs")
    knobs(w, kmask, lists)


def main(host, outp):
    menus, blocks, rows, home, glo = tree(host)
    w = W()
    w("# requires: nofactory",
      "# SPDX-License-Identifier: GPL-3.0-only",
      "# Copyright (C) 2026 J0KERPACK",
      "# 1.26.4: the screen reader, stage 1 (generated by gen_reader_walk.py: see there). Every SAY checked against the",
      "# screen as drawn: rdkn (a knob: the strip), rdln / rdval (a list's line, its value), rdpg (a page: its name, the",
      "# tab or the line), rdwh (everything: the lines shown or the lit row's knobs, in order)",
      "wait 1500", "listen", "said HOME", "rdclr")
    # ---- the menus' blocks, their EDIT lists and groups
    for m, name, ng, groups in menus:
        nb = len(blocks.get(m, []))
        classes = [0, 1, 2] if name == "FX" else [0]
        for c in classes:
            w(f"echo == {name}" + (f" (FX class {c})" if name == "FX" else ""))
            if name == "FX" and c:
                w("tap FX", "wait 300", "spin SELECT -30", "wait 300", "rdclr",
                  "spin K1 1", f"wait {KNOB_MS}", "spin K1 1", f"wait {KNOB_MS}", f"wait {VL_MS}",
                  "rdtree" if False else "echo (MODE " + ("DELAY" if c == 1 else "REVERB") + ")")
                if c == 2:
                    w("spin K1 1", f"wait {KNOB_MS}", f"wait {VL_MS}")
                w("tap HOME", "wait 300")
            w(f"tap {BTN[name]}", "wait 400")
            if name == "OSCS":
                w("tap SEL", "wait 400")
            if nb:
                bl = blocks[m] if not (name == "FX" and c) else None
                if bl is None:      # (the class's blocks: asked again of the host at that state, below)
                    bl = FXB[c]
                for i, (tag, km, ls) in enumerate(bl):
                    if i:
                        w("spin SELECT 1", f"wait {LIST_MS}")
                    w(f"echo -- {tag}")
                    page(w, name, km, ls)
                    w.count("blocks:" + tag)
            if ng and c == 0:
                w("spin SELECT 1" if nb else "", f"wait {LIST_MS}", f"rdpg {name.replace(' ', '_')}_EDIT", "where",
                  "wait 100", "rdwh")
                w.count("tabs")
                for gi, (gname, nr) in enumerate(groups):
                    if gi:
                        w("spin SELECT 1", f"wait {LIST_MS}", "rdln")
                        w.count("edit lines")
                    else:
                        w.count("edit lines")
                    w(f"echo -- {gname}", "tap REC", "wait 400")
                    for j, (tag, km, ls) in enumerate(rows[(m, gi)]):
                        if j:
                            w("spin SELECT 1", f"wait {LIST_MS}")
                        page(w, name + " EDIT", km, ls)
                        w.count("rows:" + f"{gname}/{j}")
                    w("tap HOME", "wait 400", f"rdpg {name.replace(' ', '_')}_EDIT")
            w("tap HOME", "wait 300", "tap HOME", "wait 300")
        if name == "FX":      # (the mode back off)
            w("tap FX", "wait 300", "spin SELECT -30", "wait 300", "spin K1 1", f"wait {KNOB_MS}", "spin K1 -2",
              f"wait {KNOB_MS}", f"wait {VL_MS}", "tap HOME", "wait 300", "tap HOME", f"wait {EDIT_MS}")
    # ---- HOME's pages and its slots' list
    w("echo == HOME's pages", "tap HOME", "wait 300", "tap HOME", "wait 300", "spin SELECT -30", "wait 300")
    for i, (tag, km, ls) in enumerate(home):
        w("spin SELECT 1", f"wait {LIST_MS}", f"echo -- {tag}")
        page(w, "HOME", km, ls)
        w.count("home pages")
    w("echo == HOME SLOTS", "spin SELECT 1", f"wait {LIST_MS}", "rdpg HOME_SLOTS", "where", "wait 100", "rdwh")
    for i in range(len(home) + 3):
        w("spin SELECT 1", f"wait {LIST_MS}", "rdln")
        w.count("slot lines")
    w("spin SELECT -30", "wait 300", "spin SELECT 10", f"wait {LIST_MS}", "tap REC", "wait 400", "rdpg @a", "where",
      "wait 100", "rdwh", "spin SELECT 1", f"wait {LIST_MS}", "rdln", "spin SELECT 1", f"wait {LIST_MS}", "rdln",
      "tap HOME", "wait 400", "tap HOME", "wait 300", "tap HOME", "wait 300")
    # ---- GLO: every page from the top, every line; K4 and the value lists on the value lines
    w("echo == GLO")
    paths = {0: []}
    order = [0]
    for pg in order:
        for i, (nm, opens, val) in enumerate(glo[pg]):
            if opens and opens not in paths:
                paths[opens] = paths[pg] + [i]
                order.append(opens)
    for pg in order:
        lines = glo[pg]
        w(f"echo -- GLO page {pg}", "tap HOME", "wait 300", "tap GLO", "wait 300")
        for i in paths[pg]:
            w("spin SELECT -30", "wait 300", f"spin SELECT {i}", "wait 300", "tap REC", "wait 400") if i else \
                w("spin SELECT -30", "wait 300", "tap REC", "wait 400")
        if not paths[pg]:
            w("spin SELECT -30", f"wait {LIST_MS}")
        w("rdpg CALIBRATE" if pg == 13 and VCAL else "rdpg @a", "where", "wait 100", "rdwh")
        w.count("glo pages")
        for i, (nm, opens, val) in enumerate(lines):
            if i:
                w("spin SELECT 1", f"wait {LIST_MS}", "rdln")
            w.count("glo lines")
            if val and nm not in SKIP_K4 and not (pg == 13 and VCAL):
                w("rdclr", "spin K4 1", f"wait {LIST_MS}", "rdval", "spin K4 -1", f"wait {LIST_MS}", "rdval",
                  "wait 1400", "tap REC", "wait 400", "rdpg @a", "where", "wait 100", "rdwh",
                  "spin SELECT 1", f"wait {LIST_MS}", "rdln", "spin SELECT -1", f"wait {LIST_MS}", "rdln",
                  "wait 1400", "tap REC", "wait 400", "rdpg @a")
                w.count("glo values")
            if nm in ("MIDI CC", "CC LIST") and not opens:   # (the list's line; 1.27.32: CC LIST on MIDI > MIDI CC
                                                             # in the two-part builds, MIDI CC there opens that page)
                w(f"echo -- {nm}", "tap REC", "wait 400", "rdpg " + nm.replace(" ", "_"), "where", "wait 100", "rdwh",
                  "lsdump")
                for k in range(150):
                    w("spin SELECT 1", f"wait {LIST_MS}", "rdln")
                w.count("cc lines", 150)
                w("echo -- learn (the first line; a controller learned at once, said)", "spin SELECT -200",
                  f"wait {LIST_MS}", "tap REC", "wait 400", "rdpg LEARN:_SEND_CC",
                  "spin SELECT 1", f"wait {LIST_MS}", "rdln", "midi B0 4A 40", "wait 400", "said CC74", "wait 1400",
                  "rdclr", "spin SELECT 1", f"wait {LIST_MS}", "rdln", "spin SELECT -1", f"wait {LIST_MS}", "rdln",
                  "echo -- RESET ALL asked, then done (the learned controller back)", "spin SELECT 200", "wait 300",
                  "spin SELECT -1", f"wait {LIST_MS}", "rdln", "tap REC", "wait 400", "rdpg RESET_ALL?", "tap REC",
                  "wait 400", "said ALL DEFAULT", "wait 1400",
                  "spin SELECT 200", "wait 300", "tap REC", "wait 400", "rdpg @a", "spin SELECT -30", "wait 300",
                  f"spin SELECT {i}", f"wait {LIST_MS}")
    for k in range(len(paths[order[-1]]) + 1):   # (out of GLO: a HOME a level, 1.27.32: the last page may be deeper)
        w("tap HOME", "wait 300")
    # ---- the patch list, its banks, the favorites editor
    w("echo == the patch list", "turn PRESET 1", "wait 400", "rdpg PRESETS", "spin PRESET -200", f"wait {LIST_MS}",
      "rdln", "where", "wait 100", "rdwh")
    for k in range(132):
        w("spin PRESET 1", f"wait {LIST_MS}", "rdln")
    w.count("patch lines", 133)
    w("tap OCT+", f"wait {LIST_MS}", "rdln", "where", "wait 100", "rdwh", "tap OCT-", f"wait {LIST_MS}", "rdln",
      "echo -- EDIT FAVORITES", "spin PRESET -200", f"wait {LIST_MS}", "tap REC", "wait 400", "rdpg EDIT_FAVORITES",
      "wait 3500")
    # ---- SAVE: the slot list, a bank, the name editor
    w("echo == SAVE", "tap HOME", "wait 300", "tap SAVE", "wait 400", "rdpg SAVE", "where", "wait 100", "rdwh")
    for k in range(5):
        w("spin SELECT 1", f"wait {LIST_MS}", "rdln")
    w.count("save lines", 6)
    w("spin K1 1", f"wait {LIST_MS}", "rdln", "spin K1 -1", f"wait {LIST_MS}", "rdln", "spin SELECT -30",
      f"wait {LIST_MS}", "tap REC", "wait 400", "rdnm pg", "where", "wait 100", "rdnm wh")
    for k in range(3):
        w("spin SELECT 1", f"wait {LIST_MS}", "rdnm v", "spin K1 1", f"wait {LIST_MS}", "rdnm")
    w("spin K2 1", f"wait {LIST_MS}", "rdnm v", "tap HOME", "wait 400", "tap HOME", "wait 400")
    # ---- stage 2's pages: their names
    w("echo == stage 2's pages: the name", "tap SEQ", "wait 400", "rdpg SEQ_A", "where", "wait 100", "rdpg SEQ_A",
      "tap SEQ", "wait 400", "rdpg DRUMS", "tap HOME", "wait 400", "rdpg HOME")
    # ---- the coverage
    w("echo == coverage: what exists (gen_reader_walk.py, from rdtree) and the checks made (rdsum)")
    for k, v in sorted(w.n.items()):
        if ":" not in k:
            w(f"echo   walked {k}: {v}")
    nbl = len({k for k in w.n if k.startswith('blocks:')})
    w(f"echo   distinct blocks walked: {nbl} (FX in three classes)",
      f"echo   group rows walked: {len([k for k in w.n if k.startswith('rows:')])} of {sum(len(v) for v in rows.values())}",
      f"echo   GLO pages: {len(order)} of {len(glo)}; GLO lines: {sum(len(glo[p]) for p in order)} of "
      f"{sum(len(v) for v in glo.values())}",
      "rdsum")
    Path(outp).write_text("\n".join(x for x in w.l if x != "") + "\n")
    print(f"{outp}: {len(w.l)} lines; walked {dict(sorted(w.n.items()))}" if False else f"{outp}: {len(w.l)} lines")


def main2(outp):
    """(1.26.5) the stage-2 walk: HOME, PLAY mode, SEQ A and B (every step of LENGTH 64 held and tapped on and off,
    every knob of a step and of the pattern, CHORD ENTRY, RECORD, CLEAR? and UNDO?), the drums (every instrument, every
    step of each, their knobs), the drum kit (every instrument, block and knob each way), the launcher (every row and
    its knobs, the part keys' MUTE) and its sets (every set, every action, SAVE, LOAD, DELETE). Each SAY checked against
    the screen as drawn and the pattern's data (hostcmd.c rdf, rdw2, rdpy; rdkn for the strip); what exists counted
    beside what was walked (the echo lines before rdsum)"""
    w = W()
    K = KNOB_MS
    L = LIST_MS

    def step_walk(page, nb, keys, ins=None):
        """every step of nb blocks: held (its line), tapped on / off and back (the field), each block's whole screen"""
        w("key w15 down", f"wait {K}", "key w15 up", "wait 300")   # (the cursor off step 1: its line said at w0)
        for b in range(nb):
            if b:
                w("tap OCT+", f"wait {L}", "rdf")
            for k in range(16):
                w(f"key w{k} down", f"wait {K}", "rdf", f"key w{k} up", "wait 300",
                  f"tapkey w{k}", f"wait {L}", "rdf v", f"tapkey w{k}", f"wait {L}", "rdf v")
                w.count(f"{page}: step places{'' if ins is None else ' (' + ins + ')'}")
            w("where", "wait 100", "rdw2")
        for b in range(nb - 1):
            w("tap OCT-", f"wait {L}")

    def turn(knob, n, rd):
        for _ in range(abs(n)):
            w(f"spin {knob} {1 if n > 0 else -1}", f"wait {K}", rd)

    w("# requires: nofactory multi" + (" kitvs" if KITVS else ""),   # (1.31.0: the sorted kit's walk on its builds alone)
      "# SPDX-License-Identifier: GPL-3.0-only",
      "# Copyright (C) 2026 J0KERPACK",
      "# 1.26.5: the screen reader, stage 2 (generated by gen_reader_walk.py main2: see there). Every SAY checked against",
      "# the screen as drawn and the pattern's data: rdf (a page's focus line, a field that changed: rdf v; after the",
      "# page's name: rdf pg), rdw2 (everything on a stage-2 page, in order; the steps against the pattern), rdkn (a turn:",
      "# the strip), rdpy (PLAY mode's MASTER cell)",
      "wait 1500", "lncyc 1", "mxmode 1", "listen", "said HOME", "rdclr")
    # ---- HOME's first page
    w("echo == HOME", "where", "wait 100", "rdw2")
    w.count("HOME: whole screens")
    w("echo -- a note held: VOICES, LEVEL, CPU move, nothing said", "rdclr", "key w7 down", "wait 2500", "rdnone",
      "key w7 up", "wait 1500", "rdnone",
      "echo -- OCT+ and back, REC (HOLD) on and off: their messages, then the tiles",
      "tap OCT+", "wait 300", "said Octave", "wait 2000", "where", "wait 100", "rdw2", "tap OCT-", "wait 300",
      "said Octave", "tap REC", "wait 300", "said Hold", "wait 2000", "where", "wait 100", "rdw2", "tap REC", "wait 300",
      "said Hold", "wait 2000")
    w.count("HOME: tile actions", 4)
    # ---- PLAY mode
    w("echo == PLAY mode", "press PLAY", "wait 700", "release PLAY", "wait 400", "said PLAY MODE", "wait 2000", "where",
      "wait 100", "rdw2")
    for k in ("K1", "K2", "K3", "K4", "SELECT", "ALGO"):
        w(f"echo -- {k}")
        turn(k, 1, "rdkn")
        turn(k, -1, "rdkn")
        w(f"wait {EDIT_MS}")
        w.count("PLAY: controls turned")
    w("echo -- PRESET: the patch list", "spin PRESET 1", f"wait {L}", "rdpg PRESETS", "spin PRESET -1", f"wait {L}",
      "rdln", f"wait {VL_MS}",
      "echo -- MASTER (VOLUME): its cell", "master 3000", "wait 600", "rdpy", "master 1200", "wait 600", "rdpy",
      "where", "wait 100", "rdw2")
    w.count("PLAY: controls turned", 2)
    for code, chk in (("vol", "said VOL A"), ("modw", "said MOD WHEEL"), ("pov", "said PLAY OVER"), ("arp", "said ARP"),
                      ("tempo", "said Tempo"), ("preset", "rdpg PRESETS")):
        w(f"echo -- K1 assigned {code}", f"pyset 0 {code}", "wait 300", "spin K1 1", f"wait {K}", chk,
          "spin K1 -1", f"wait {K}", "rdln" if code == "preset" else chk, f"wait {VL_MS}", f"wait {VL_MS}", "where",
          "wait 100", "rdw2")
        w.count("PLAY: assignments turned")
    w("pyset 0 def", "wait 300", "press PLAY", "wait 700", "release PLAY", "wait 400", "tap HOME", "wait 300")
    # ---- SEQ A, SEQ B
    for name, taps in (("SEQ A", 1), ("SEQ B", 2)):
        pg = name.replace(" ", "_")
        w(f"echo == {name}", "tap HOME", "wait 300", "tap SEQ", "wait 400")
        if taps == 2:
            w("tap SEQ", "wait 400")
        w("viewis 10", f"rdf pg {pg}", "where", "wait 100", "rdw2")
        if taps == 2:
            w("echo -- SEQ B: a pattern (its first free one, 2)", "spin K3 1", f"wait {K}", "rdkn", "wait 1700")
        w("echo -- the pattern's knobs (no step held): LENGTH to 64, DIV, PATTERN, BASE, TEMPO")
        turn("K1", 2, "rdkn")
        turn("K2", 1, "rdkn"); turn("K2", -1, "rdkn")
        turn("K3", 1, "rdkn"); turn("K3", -1, "rdkn")
        turn("SELECT", 1, "rdkn"); turn("SELECT", -1, "rdkn")
        turn("ALGO", 1, "rdkn"); turn("ALGO", -1, "rdkn")
        w("echo -- CLEAR turned: its question (a message), UNDO's", "spin K4 1", f"wait {K}", "said CLEAR? REC",
          "where", "wait 100", "rdw2", "wait 3100", "spin K4 -1", f"wait {K}", "said UNDO? REC", "wait 3100")
        w.count(f"{name}: pattern knobs", 6)
        w("where", "wait 100", "rdw2")
        w(f"echo -- every step of LENGTH 64: held, tapped on / off and back")
        step_walk(name, 4, None)
        w("echo -- a step's knobs, held (step 5): EVENT through its list and back, LENGTH, ALIGN, VEL, OFFSET",
          "key w4 down", f"wait {K}", "rdf")
        turn("K1", 8, "rdkn"); turn("K1", -8, "rdkn")   # (1.27.35: the list without FING 1, ten places)
        turn("K2", 3, "rdkn"); turn("K2", -3, "rdkn")
        turn("K3", 3, "rdkn"); turn("K3", -3, "rdkn")
        turn("K4", 2, "rdkn"); turn("K4", -2, "rdkn")
        turn("SELECT", -3, "rdkn"); turn("SELECT", 3, "rdkn")
        w("key w4 up", "wait 1700")
        w.count(f"{name}: step knobs", 5)
        w("echo -- CHORD ENTRY: step 9's EVENT to CHORD, three notes, REC", "key w8 down", f"wait {K}", "rdf",
          "spin K1 -1", f"wait {K}", "rdf", "key w8 up", "wait 300",
          "tapkey w0", f"wait {L}", "rdf v", "tapkey w2", f"wait {L}", "rdf v", "tapkey w4", f"wait {L}", "rdf v",
          "where", "wait 100", "rdw2", "tap REC", "wait 600", "rdf", "wait 1700", "where", "wait 100", "rdw2")
        w.count(f"{name}: CHORD ENTRY")
        w("echo -- RECORD on and off", "tap REC", "wait 300", "said Record", "wait 2000", "where", "wait 100", "rdw2",
          "tap REC", "wait 300", "said Record", "wait 2000")
        w.count(f"{name}: RECORD")
        w("echo -- PATTERN NONE: no steps", "spin K3 -1", f"wait {K}", "rdkn", "where", "wait 100", "rdw2",
          "spin K3 1", f"wait {K}", "rdkn", "wait 1700")
    # ---- the drums
    w("echo == DRUMS (SEQ B, the launcher, the drums)", "tap SEQ", "wait 400", "tap SEQ", "wait 400", "viewis 11",
      "rdf pg DRUMS", "where", "wait 100", "rdw2")
    turn("K1", 2, "rdkn")
    turn("K2", 1, "rdkn"); turn("K2", -1, "rdkn")
    turn("K3", 1, "rdkn"); turn("K3", -1, "rdkn")
    turn("SELECT", 1, "rdkn"); turn("SELECT", -1, "rdkn")
    turn("ALGO", 1, "rdkn"); turn("ALGO", -1, "rdkn")
    w("spin K4 1", f"wait {K}", "said CLEAR? REC", "wait 3100", "spin K4 -1", f"wait {K}", "said UNDO? REC", "wait 3100")
    w.count("DRUMS: pattern knobs", 6)
    for i, nm in enumerate(DRN):
        w(f"echo -- {nm}", "rdclr", f"tapkey b{(i + 1) % 11}", f"wait {L}", "rdf", "where", "wait 100", "rdw2")
        w.count("DRUMS: instruments")
    w("echo -- BD's steps (LENGTH 64) and every other instrument's first block")
    step_walk("DRUMS", 4, None, "BD")
    for i, nm in enumerate(DRN[1:], 1):
        w(f"tapkey b{i}", f"wait {L}", "rdf")
        step_walk("DRUMS", 1, None, nm)
    w("tapkey b0", f"wait {L}", "rdf",
      "echo -- a step's knobs, held (step 3): ACCENT, LENGTH, ALIGN, STEP", "key w2 down", f"wait {K}", "rdf")
    turn("K1", 2, "rdkn"); turn("K1", -2, "rdkn")
    turn("K2", 2, "rdkn"); turn("K2", -2, "rdkn")
    turn("K3", 2, "rdkn"); turn("K3", -2, "rdkn")
    turn("K4", 1, "rdkn"); turn("K4", -1, "rdkn")
    w("key w2 up", "wait 1700")
    w.count("DRUMS: step knobs", 4)
    w("echo -- RECORD on and off", "tap REC", "wait 300", "said Record", "where", "wait 100", "rdw2",
      "tap REC", "wait 300", "said Record")
    # ---- the drum kit
    w("echo == DRUM KIT", "tap HOME", "wait 300", "seqlast 2", "tap SEQ", "wait 300", "tap SEL",
      "wait 400", "viewis 12", "rdf pg DRUM_KIT", "where", "wait 100", "rdw2")
    kbs = ["SOUND", "VOICE"] + ([] if KITVS else ["SENDS"]) + ["BUS"] + (["BUS COMP"] if DRCOMP else [])   # (1.30.6:
                                         # without the kit's own compressor, HYB_DRCOMP 0: no BUS COMP, SENDS holds SEND
                                         # alone; 1.31.0, KITVS: no SENDS, the SEND on VOICE's K4, no RESET)
    nkb = len(kbs)
    for i, nm in enumerate(DRN):         # (1.27.2: the drums' page's SEL: SOUND, VOICE; FX: SENDS, BUS, BUS COMP)
        w(f"echo -- {nm}", "rdclr", f"tapkey b{i}", f"wait {L}")
        if i:
            w("tap SEL", f"wait {L}", "rdf")
        for blk, bn in enumerate(kbs):
            if blk == 2:
                w("tap FX", f"wait {L}", "rdf")
            elif blk:
                w("spin SELECT 1", f"wait {L}", "rdf")
            w("where", "wait 100", "rdw2")
            for k in range(4):
                if ((bn == "VOICE" and k == 3 and not (KITFX or KITVS)) or (bn == "SENDS" and k > (1 if DRCOMP else 0))
                        or (i == 0 and bn == "VOICE" and k == 0) or (bn == "BUS" and k == 3 and KITVS)):   # (VOICE's K4,
                    continue                                   # SENDS' K3, K4: empty; 1.27.4 the BD's VOICE K1; 1.31.0 BUS's K4)
                if (bn == "SENDS" and k == 1) or (i == 0 and bn == "VOICE" and k == 1):   # (C SEND: 127 as shipped, its top;
                    # 1.27.4 the BD's MODEL 909 as shipped, its top: down first)
                    w("spin K2 -1", f"wait {K}", "rdf v", "spin K2 1", f"wait {K}", "rdf v")
                    w.count("KIT: knob places")
                    continue
                if not KITVS and bn == ("VOICE" if KITFX else "BUS") and k == 3:   # (RESET: its question, a message;
                    # REC then resets; 1.30.8, KITFX: on VOICE's K4, BUS's K4 the SEND)
                    w("spin K4 1", f"wait {K}", "said RESET", "where", "wait 100", "rdw2", "wait 3100")
                elif bn in ("BUS", "BUS COMP") and not (KITFX and bn == "BUS" and k == 3):
                    w(f"spin K{k + 1} 1", f"wait {K}", "rdkn", f"spin K{k + 1} -1", f"wait {K}", "rdkn", "wait 1700")
                else:
                    w(f"spin K{k + 1} 1", f"wait {K}", "rdf v", f"spin K{k + 1} -1", f"wait {K}", "rdf v")
                w.count("KIT: knob places")
            w.count("KIT: blocks")
        w.count("KIT: instruments")
    if KITVS:
        w("tap HOME", "wait 300")
    else:
        w("echo -- RESET asked and done", *(("tap SEL", f"wait {L}", "spin SELECT 1", f"wait {L}") if KITFX else
                                            ("spin SELECT -1", f"wait {L}") if DRCOMP else ()), "spin K4 1", f"wait {K}", "said RESET", "tap REC", "wait 300", "said RESET",
          "tap HOME", "wait 300")
    # ---- the launcher and its sets
    w("echo == LAUNCHER (from HOME: the drums, SEQ A, SEQ B, the launcher)", "tap HOME", "wait 300", "tap SEQ",
      "wait 400", "tap SEQ", "wait 400", "tap SEQ", "wait 400", "tap SEQ", "wait 400", "viewis 13", "rdf pg LAUNCHER",
      "where", "wait 100", "rdw2")
    for r in range(16):
        if r:
            w("spin SELECT 1", f"wait {L}", "rdf")
        w(f"echo -- row {r + 1}")
        for k in range(4):
            w(f"spin K{k + 1} 1", f"wait {K}", "rdf v", f"spin K{k + 1} -1", f"wait {K}", "rdf v")
        w("where", "wait 100", "rdw2")
        w.count("LAUNCHER: rows")
    w("echo -- rows 1 and 2 set, the part keys' MUTE (a tap each, again: back)", "spin SELECT -30", f"wait {L}",
      "spin K1 2", f"wait {K}", "rdf v", "spin K3 1", f"wait {K}", "rdf v",
      "spin SELECT 1", f"wait {L}", "rdf", "spin K2 3", f"wait {K}", "rdf v",
      "spin SELECT -1", f"wait {L}", "rdf")
    for q in range(3):
        w(f"tapkey w{q}", f"wait {L}", "rdf v", f"tapkey w{q}", f"wait {L}", "rdf v")
        w.count("LAUNCHER: part keys")
    w("where", "wait 100", "rdw2", "echo -- SHIFT + SEQ: every sequencer stopped (a set is written at once then)",
      "press OCT-", "wait 600", "tap SEQ", "release OCT-", "wait 300", "said STOP", "wait 1500")
    w("echo == LAUNCHER SETS: every set (K1), every action (K4), SAVE, LOAD, DELETE", "wait 400", "spin SELECT -1",
      f"wait {L}", "rdf pg LAUNCHER_SETS", "where", "wait 100", "rdw2")
    for k in range(15):
        w("spin K1 -1", f"wait {L}", "rdf")
        w.count("SETS: sets")
    w.count("SETS: sets")
    w("where", "wait 100", "rdw2", "spin K1 30", f"wait {L}", "rdf")
    for a in range(3):
        w("spin K4 1", f"wait {L}", "rdf v")
    for a in range(3):
        w("spin K4 -1", f"wait {L}", "rdf v")
    w.count("SETS: actions", 4)
    w("echo -- SAVE into SET 1, then SET 2 (K1), LOAD SET 1, DELETE SET 2 (asked, done)",
      "spin K4 1", f"wait {L}", "rdf v", "tap REC", "wait 400", "said SAVED", "wait 300", "where", "wait 100", "rdw2",
      "spin K1 -1", f"wait {L}", "rdf", "tap REC", "wait 400", "said SAVED", "wait 300",
      "spin K1 1", f"wait {L}", "rdf", "spin K4 -1", f"wait {L}", "rdf v", "tap REC", "wait 400", "said SET 1",
      "wait 600", "spin K1 -1", f"wait {L}", "rdf", "spin K4 3", f"wait {L}", "rdf v", "tap REC", "wait 400",
      "said DELETE?", "where", "wait 100", "rdw2", "tap REC", "wait 400", "said DELETED", "wait 300",
      "where", "wait 100", "rdw2", "tap HOME", "wait 300", "tap HOME", "wait 300")
    # ---- the coverage
    w("echo == coverage: what exists and what was walked (gen_reader_walk.py main2), the checks made (rdsum)",
      "echo   exists: HOME 1 page (8 tiles, 3 lines); PLAY mode 8 controls + 5 assignments (PRESET, VOLUME, MOD WHEEL,"
      " PLAY OVER, ARP; TEMPO); SEQ A / SEQ B each 64 step places, 5 step knobs, 6 pattern knobs (LENGTH, DIV, PATTERN,"
      " CLEAR, BASE, TEMPO), CHORD ENTRY, RECORD; DRUMS 11 instruments x 64 step places, 4 step knobs, 6 pattern knobs;"
      f" KIT 11 instruments x {nkb} blocks (SEL: SOUND, VOICE; FX: {', '.join(kbs[2:])}); LAUNCHER 16 rows x 4 knobs, 3 part keys; SETS 16 sets x 4 actions")
    for k, v in sorted(w.n.items()):
        w(f"echo   walked {k}: {v}")
    w("rdsum")
    Path(outp).write_text("\n".join(x for x in w.l if x != "") + "\n")
    print(f"{outp}: {len(w.l)} lines")


DRN = ["BD", "SD", "LT", "MT", "HT", "RS", "CP", "CH", "OH", "CY", "CB"]


FXB = {}
DRCOMP = True
KITFX = True                             # (1.30.8: the kit's RESET on VOICE's K4, BUS's K4 the SEND; HYB_KITFX 0: as before)
KITVS = False                            # (1.31.0, HYB_KITFX 2: the SEND on VOICE's K4, no SENDS block, no RESET)
VCAL = True                              # (1.30.7: GLO > VELOCITY > CALIBRATE built in, page 13; HYB_VCAL 0: none)
if __name__ == "__main__":
    if len(sys.argv) not in (3, 4):
        raise SystemExit(__doc__)
    with tempfile.TemporaryDirectory() as d:   # (1.30.6: the kit's own compressor built in? hostcmd.c shimhas)
        Path(d, "t.txt").write_text("shimhas\n")
        o = subprocess.run([sys.argv[1], str(Path(d, "t.txt")), d], capture_output=True, text=True).stdout
        DRCOMP = "DRCOMP yes" in o
        VCAL = "VCAL yes" in o
        KITFX = "KITFX yes" in o
        KITVS = "KITVS yes" in o
    if len(sys.argv) == 4:
        main2(sys.argv[3])
    H = sys.argv[1]
    # FX's blocks in classes 1 and 2: the tree again with the mode set (the host's own byte: pbyte)
    for c, mode in ((1, 1), (2, 2)):
        with tempfile.TemporaryDirectory() as d:
            Path(d, "t.txt").write_text(f"wait 1500\ntap FX\nwait 300\nspin K1 1\nwait 300\nspin K1 {mode}\nwait 3300\nrdtree\n")
            out = subprocess.run([H, str(Path(d, "t.txt")), d], capture_output=True, text=True).stdout
        FXB[c] = []
        for ln in out.splitlines():
            w = ln.split()
            if len(w) > 3 and w[0] == "rdtree" and w[1] == "block" and w[2] == "0":
                FXB[c].append((" ".join(w[4:-6]), int(w[-1]), int(w[-3])))
    main(H, sys.argv[2])

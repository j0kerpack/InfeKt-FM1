#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# hold_mode_c1321.sh NEW_HOST OLD_HOST OUT_DIR: 1.32.1's GLO > LOOK & FEEL > HOLD MODE (settings_t mig 0x08) across updates, as
# round trips of the simulated store: OLD's own settings on NEW: LATCH. NEW's SUSTAIN on OLD: its other settings taken, a GLO
# change written there, the byte kept; on NEW again SUSTAIN, both changes there
f() { echo "$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"; }
[ -n "$3" ] || { echo "usage: hold_mode_c1321.sh NEW_HOST OLD_HOST OUT_DIR"; exit 2; }
N=$(f "$1"); P=$(f "$2"); O=$3; mkdir -p "$O"; cd "$O" || exit 2
load() { printf 'wait 1500\nlisten\nstload %s\nreboot\nwait 3000\n' "$1"; }
tr5() { printf 'tap GLO\nwait 200\nglopos TRANSPOSE\nglolcdis GLOBAL %s\n' "$1"; }
turn() { tr5 "$1"; printf 'spin K4 %s\nwait 600\ntap HOME\nwait 200\ntap HOME\nwait 3000\n' "$2"; }
{ printf 'wait 1500\nlisten\n'; turn 0 5; echo 'stdump A.st'; } > a.txt
{ load A.st; echo 'hmis LATCH LATCH'; turn +5 -2; printf 'hmode SUSTAIN\nwait 3000\nhmis SUSTAIN SUSTAIN\nstdump B.st\n'; } > b.txt
{ load B.st; turn +3 4; echo 'stdump C.st'; } > c.txt
{ load C.st; echo 'hmis SUSTAIN SUSTAIN'; tr5 +7; } > d.txt
rc=0
for s in "a $P" "b $N" "c $P" "d $N"; do
    n=${s%% *}; "${s#* }" $n.txt . > $n.log 2>&1 || rc=1
    grep -E "FAIL|unknown" $n.log && rc=1
    echo "$n: $(grep -c '^  ok' $n.log) ok"
done
[ $rc = 0 ] && echo "hold_mode_c1321: ok" || echo "hold_mode_c1321: FAIL"
exit $rc

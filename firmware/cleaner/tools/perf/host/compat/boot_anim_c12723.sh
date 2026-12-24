#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# boot_anim_c12723.sh NEW_HOST OLD_HOST OUT_DIR: 1.27.23's GLO > BOOT ANIM (settings_t mig's bit 5, BA_OFF) across an
# update and a downgrade, as a round trip of the simulated store: part A on OLD_HOST (1.27.22: CLK LOCK OFF written as
# a marker), part B on NEW_HOST (the update: BOOT ANIM ON, the marker kept; OFF set and written), part C on OLD_HOST
# (the downgrade: loads it, writes its settings), part D on NEW_HOST (OFF still there; ON again, written). Prints each
# part's ok / FAIL lines and a summary; exit 1 on a FAIL.
N=$1; P=$2; O=$3
[ -n "$O" ] || { echo "usage: boot_anim_c12723.sh NEW_HOST OLD_HOST OUT_DIR"; exit 2; }
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$O"; cd "$O" || exit 2
ok=0; bad=0
for s in a:$P b:$N c:$P d:$N; do
    p=${s%%:*}; h=${s#*:}
    out=$("$h" "$D/boot_anim_${p}_c12723.txt" . 2>&1); rc=$?
    echo "$out" | grep -v "^said" > "part-$p.log"
    o=$(echo "$out" | grep -c "^  ok"); f=$(echo "$out" | grep -cE "^FAIL|fail"); [ $rc = 0 ] || f=$((f + 1))
    echo "part $p: $o ok, $f FAIL ($h)"
    ok=$((ok + o)); bad=$((bad + f))
done
echo "boot_anim_c12723: $ok ok, $bad FAIL"
[ $bad = 0 ]

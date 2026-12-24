#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# drum_c1273.sh NEW_HOST OLD_HOST OUT_DIR [b|b2]: 1.27.3's downgrade check as a round trip of the simulated store: part
# A on NEW_HOST (CP BRT, COMP PUNCH, sends, AMOUNT, DECAY; written), part B on OLD_HOST (b: 1.27.0 and older, the kit by
# GLO; b2: 1.27.2, by SEL; loads, plays, an edit of the kit and SAVE), part C on NEW_HOST (all kept, the old edit
# taken). Exit 1 on a FAIL.
N=$1; P=$2; O=$3; B=${4:-b}
[ -n "$O" ] || { echo "usage: drum_c1273.sh NEW_HOST OLD_HOST OUT_DIR [b|b2]"; exit 2; }
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$O"; cd "$O" || exit 2
ok=0; bad=0
for s in a:$N $B:$P c:$N; do
    p=${s%%:*}; h=${s#*:}
    out=$("$h" "$D/drum_c1273_${p}.txt" . 2>&1); rc=$?
    echo "$out" | grep -v "^said" > "part-$p.log"
    o=$(echo "$out" | grep -c "^  ok"); f=$(echo "$out" | grep -cE "^FAIL|fail"); [ $rc = 0 ] || f=$((f + 1))
    echo "part $p: $o ok, $f FAIL ($h)"
    ok=$((ok + o)); bad=$((bad + f))
done
echo "drum_c1273: $ok ok, $bad FAIL"
[ $bad = 0 ]

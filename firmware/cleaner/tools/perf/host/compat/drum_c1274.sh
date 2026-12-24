#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# drum_c1274.sh NEW_HOST OLD_HOST OUT_DIR: 1.27.4's kit round trip with 1.27.3 through the simulated store. a (new):
# DRIVE HARD, CP's C SEND, written; b (old, 1.27.3): loads, BD and CP sound, SD's LEVEL edited on the kit's page, SAVE;
# c (new): all kept, the edit taken. d (old): BD TEK (RS's bit), DRIVE LIGHT (2), written; e (new): BD 909 (the TEK),
# DRIVE HARD (5), a BD hit sounds. Exit 1 on a FAIL.
N=$1; P=$2; O=$3
[ -n "$O" ] || { echo "usage: drum_c1274.sh NEW_HOST OLD_HOST OUT_DIR"; exit 2; }
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$O"; cd "$O" || exit 2
ok=0; bad=0
for s in a:$N b:$P c:$N d:$P e:$N; do
    p=${s%%:*}; h=${s#*:}
    out=$("$h" "$D/drum_c1274_${p}.txt" . 2>&1); rc=$?
    echo "$out" | grep -v "^said" > "part-$p.log"
    o=$(echo "$out" | grep -c "^  ok"); f=$(echo "$out" | grep -cE "^FAIL|fail"); [ $rc = 0 ] || f=$((f + 1))
    echo "part $p: $o ok, $f FAIL ($h)"
    ok=$((ok + o)); bad=$((bad + f))
done
echo "drum_c1274: $ok ok, $bad FAIL"
[ $bad = 0 ]

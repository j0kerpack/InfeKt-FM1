#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# transport_down_c1262.sh NEW_HOST OLD_HOST OUT_DIR: 1.26.2's downgrade check (GLO > MIDI > CLOCK > TRANSPORT OFF in
# settings_t mig) as a round trip of the simulated store: part A on NEW_HOST (1.26.2: OFF set and written), part B on
# OLD_HOST (1.26.1, 1.26.0 or 1.19.70: loads it harmlessly, its transport as always, writes the settings), part C on
# NEW_HOST (OFF still there). Prints each part's ok / FAIL lines and a summary; exit 1 on a FAIL.
N=$1; P=$2; O=$3
[ -n "$O" ] || { echo "usage: transport_down_c1262.sh NEW_HOST OLD_HOST OUT_DIR"; exit 2; }
D=$(cd "$(dirname "$0")" && pwd); mkdir -p "$O"; cd "$O" || exit 2
ok=0; bad=0
for s in a:$N b:$P c:$N; do
    p=${s%%:*}; h=${s#*:}
    out=$("$h" "$D/transport_down_${p}_c1262.txt" . 2>&1); rc=$?
    echo "$out" | grep -v "^said" > "part-$p.log"
    o=$(echo "$out" | grep -c "^  ok"); f=$(echo "$out" | grep -cE "^FAIL|fail"); [ $rc = 0 ] || f=$((f + 1))
    echo "part $p: $o ok, $f FAIL ($h)"
    ok=$((ok + o)); bad=$((bad + f))
done
echo "transport_down_c1262: $ok ok, $bad FAIL"
[ $bad = 0 ]

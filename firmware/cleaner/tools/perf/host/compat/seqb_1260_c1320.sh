#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# seqb_1260_c1320.sh NEW_HOST PUBLIC_HOST OUT_DIR: tests/seqb_single_c1320.txt on 1.32.0's and on 1.26.0's host simulator (mble):
# every check passes on both, and what both print (pages, colours, notes out by channel, messages said) is the same line for
# line; left out: the screen reader's words (newer than 1.26.0, or longer) and the last line's counts
T=$(cd "$(dirname "$0")/../tests" && pwd)/seqb_single_c1320.txt; O=$3
[ -n "$O" ] || { echo "usage: seqb_1260_c1320.sh NEW_HOST PUBLIC_HOST OUT_DIR"; exit 2; }
mkdir -p "$O"; rc=0
for s in "new $1" "public $2"; do
    n=${s%% *}; "${s#* }" "$T" "$O" > "$O/$n.log" 2>&1 || rc=1
    grep -E "FAIL|unknown" "$O/$n.log" && rc=1
    grep -E "^==|^  " "$O/$n.log" > "$O/$n.cmp"
done
cmp "$O/new.cmp" "$O/public.cmp" || rc=1
echo "$(grep -c '^  ok' "$O/new.cmp") checks, $(wc -l < "$O/new.cmp") lines the same"
[ $rc = 0 ] && echo "seqb_1260_c1320: ok" || echo "seqb_1260_c1320: FAIL"
exit $rc

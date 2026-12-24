#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# run.sh [BEFORE_ENGINE]: the noise colour's measurement, fit and proof (PROVENANCE.md "Noise colour"). Every engine a
# black box behind the lab's command line; no audio is kept. About 40 minutes on 4 cores (the reference's 128 colours
# take most of it). Settings (paths, JOBS): common.py's head. The table's C text comes out of nc_table.py.
set -e
cd "$(dirname "$0")"
A=$(python3 -c "import common as c; print(c.REF, c.OWN, c.ROOT, c.OUT)"); set -- "$1" $A
B=$1; REF=$2; OWN=$3; BANK=$4/work/bank; OUT=$5
[ -f "$OUT/psd_ref.npz" ] || python3 nc_sweep.py "$REF" ref 60
python3 nc_fit.py ref                       # a pole and a zero per colour
python3 nc_table.py                         # the engine's table
python3 nc_sweep.py "$OWN" after 60
[ -z "$B" ] || python3 nc_sweep.py "$B" before 60
python3 nc_cmp.py ${B:+before} after        # differences, heat maps
python3 nc_frac.py ref="$REF" ${B:+own="$B"} new="$OWN"
python3 nc_move.py ref="$REF" ${B:+own="$B"} new="$OWN"
python3 nc_lfo.py ref="$REF" ${B:+own="$B"} new="$OWN"
for a in 1 4 16; do AMT=$a NAME=fm$a python3 nc_fm.py ref="$REF" ${B:+own="$B"} new="$OWN"; done
python3 nc_fmlevel.py "$REF" ${B:+own="$B"} new="$OWN"
python3 nc_analog.py "$REF" ${B:+before="$B"} after="$OWN"
[ -z "$B" ] || for w in "null" "bands $REF"; do python3 nc_bank.py $w "$B" "$OWN" "$BANK"/*_A_001-128 "$BANK"/*_B_001-128; done

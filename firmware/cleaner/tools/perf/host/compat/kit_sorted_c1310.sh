#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# kit_sorted_c1310.sh HOST_NEW HOST_OLD OUT_DIR: (1.31.0) the instruments' SENDs across the kit's two layouts. The old
# build (1.30.9's host simulator, HYB_KITFX 1: SENDS K1 and BUS K4) sets SD's SEND 7 (SENDS) and CY's 11 (BUS K4) and
# saves; the new one (HYB_KITFX 2: VOICE K4) loads that store: SD 7, CY 11; turns SD's down to 5 and MT's up to 20 on
# VOICE K4 and saves; the old one loads that: SD 5, CY 11, MT 20, the others 0. The stored kit is the same bytes in
# both layouts (no format changed); this checks it through each build's own page.
A=$1; B=$2; O=$3
[ -n "$O" ] || { echo "usage: kit_sorted_c1310.sh HOST_NEW HOST_OLD OUT_DIR"; exit 2; }
mkdir -p "$O"; cd "$O" || exit 2
cat > a.txt <<'EOT'
wait 1500
autosave 0
seqlast 2
tap SEQ
wait 300
viewis 11
tapkey b2 100
wait 300
insis 1
tap FX
wait 400
spin K1 7
wait 300
kitis 1 7 0
tapkey b9 100
wait 300
insis 9
spin SELECT 1
wait 300
spin K4 11
wait 300
kitis 9 11 0
tap SAVE
wait 600
stdump A.st
EOT
cat > b.txt <<'EOT'
wait 1500
stload A.st
reboot
wait 1500
autosave 0
kitis 1 7 0
kitis 9 11 0
kitis 3 0 0
seqlast 2
tap SEQ
wait 300
viewis 11
tapkey b2 100
wait 300
insis 1
tap SEL
wait 400
spin SELECT 1
wait 300
spin K4 -2
wait 300
kitis 1 5 0
tapkey b6 100
wait 300
insis 3
spin K4 20
wait 300
kitis 3 20 0
tap SAVE
wait 600
stdump B.st
EOT
cat > c.txt <<'EOT'
wait 1500
stload B.st
reboot
wait 1500
kitis 0 0 1
kitis 1 5 0
kitis 2 0 0
kitis 3 20 0
kitis 4 0 0
kitis 9 11 0
kitis 10 0 0
EOT
{ "$B" a.txt . ; "$A" b.txt . ; "$B" c.txt . ; } 2>&1 | grep -E "^  ok|^FAIL"

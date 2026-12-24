#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# run.sh HOST_BINARY [OUTDIR]: the host regression scripts here against a host simulator built by ../mk.sh
# (multi: the USB build's); a script fails on the host's own failures (said, expect) or a "FAIL" line (hostcmd.c).
# A script whose first line is "# requires: shimmer" (0.89) is skipped in a build without it (the Bluetooth
# two-part build: hostcmd.c shimhas; "# requires: shimmer multi": the USB build alone); "# requires: hat" (0.98) a
# build with the sampled hat's table (hat/hat_tab.h or hat_tab4.h generated), "# requires: nohat" one without;
# "# requires: rand" (after 0.98) a build with PRESET's RANDOMIZE (the USB build); "# requires: shimbt" (1.04) the
# Bluetooth two-part build booted with Bluetooth on (its shimmer locked: hostcmd.c "SHIMBT yes"; booted with it off,
# mk.sh mble-lent, the shimmer's scripts run there too). The cleaner: "# requires: nofactory" a build without factory
# banks (mk.sh with CLEANER_HOST_NOFACT=1: hostcmd.c "NOFACT yes"), where it is the only kind of script run;
# "# requires: ... partc" (1.27.22) a build with Part C (HOST_CFLAGS=--cflag=-DHYB_PARTC: hostcmd.c "PARTC yes"),
# "nopartc" one without (the reader's walk: reader_walk_c1264.txt / reader_walk_c1264_partc.txt)
# (1.30.6) "# requires: ... drcomp" a build with the kit's own compressor (HOST_CFLAGS=--cflag=-DHYB_DRCOMP=1:
# hostcmd.c "DRCOMP yes"), "nodrcomp" one without (as shipped)
# (1.30.7) "vcal" / "novcal" (HYB_VCAL, GLO > VELOCITY > CALIBRATE: "VCAL yes"), "clklock" / "noclklock"
# (HYB_CLKLOCK_OPT, CLOCK's LOCK line: "CLKLOCK yes"), "bvstack" / "nobvstack" (HYB_BVSTACK: "BVSTACK yes")
# (1.30.8) "kitfx" / "nokitfx" (HYB_KITFX, the kit's BUS K4 SEND and VOICE K4 RESET: "KITFX yes"), "v1308" (every
# 1.30.8 switch on: HYB_SRKEYS, HYB_DRHOLD, HYB_DRSELK, HYB_DRSELST, HYB_SPBLINK: "V1308 yes")
# (1.31.0) "kitvs" / "nokitvs" (HYB_KITFX 2 without HYB_DRCOMP, HYB_KITVS: the SEND on VOICE K4, no SENDS block, no
# RESET: "KITVS yes"; such a build prints no "KITFX yes", the 1.30.8 layout's scripts skip)
# (1.31.1) "drcur" (HYB_DRCUR 2, the drums' SELECT STEP cursor a column in the overview: "DRCUR yes")
# (1.31.1) "seqtitle" / "noseqtitle" (HYB_SEQTITLE, the sequencers' short titles: "SEQTITLE yes")
# (1.31.2) "v1312" / "nov1312" (every 1.31.2 switch on: HYB_DRHOLD 2, HYB_DRSTEPL, HYB_SRFONT, HYB_ARPLED, HYB_DRGAINS:
# "V1312 yes")
# (1.31.6) "mtune" (HYB_MTUNE, GLO > MASTER TUNE: "MTUNE yes"); "nobvstack" as shipped since 1.31.6 (HYB_BVSTACK 0): the
# "bvstack" scripts run with HOST_CFLAGS=--cflag=-DHYB_BVSTACK=1
# (1.31.7) "syncout" / "nosyncout" (HYB_SYNCOUT, GLO > AUDIO > SYNC OUT: "SYNCOUT yes"); "nosyncout" as shipped since
# 1.31.8 (HYB_SYNCOUT 0): the "syncout" scripts run with HOST_CFLAGS=--cflag=-DHYB_SYNCOUT=1
# (1.32.0) "masterfx" / "nomasterfx" (HYB_MASTERFX: "MASTERFX yes"), "mcomp" (MASTER COMP with its target and view), "arpout" /
# "noarpout" (HYB_ARPOUT, GLO > MIDI > ARP OUT), "midipart" / "nomidipart" (HYB_MIDIPART, GLO > MULTI > SINGLE+MIDI), "nomtune":
# as shipped since 1.32.0 all without; with them: HOST_CFLAGS="--cflag=-DHYB_ARPOUT=1 --cflag=-DHYB_MIDIPART=1
# --cflag=-DHYB_MTUNE=1 --cflag=-DHYB_MASTERFX=1 --cflag=-DHYB_MASTERCOMP=1 --cflag=-DHYB_MCOMP_TGT=1 --cflag=-DHYB_MCOMP_VIEW=1"
# (1.32.1) "keyhold" / "nokeyhold" (HYB_KEYHOLD, GLO > LOOK & FEEL > HOLD MODE: "KEYHOLD yes")
# (1.32.2) "pedhold" / "nopedhold" (HYB_KEYHOLD_PED, the pedal toggles HOLD in LATCH: "PEDHOLD yes"): "nopedhold" as shipped;
# "rndbase" (HYB_RNDBASE, RANDOMIZE's base the patch the browse began on: "RNDBASE yes")
H=$1; O=${2:-$(mktemp -d)}; D=$(dirname "$0"); r=0
mkdir -p "$O"
printf 'shimhas\n' > "$O/shimhas.in"
SHX=$("$H" "$O/shimhas.in" "$O" 2>&1); SH=$(echo "$SHX" | grep -c "SHIMMER yes"); MU=$(echo "$SHX" | grep -c "MULTI yes")
HT=$(echo "$SHX" | grep -c "HAT yes"); RZ=$(echo "$SHX" | grep -c "RAND yes"); SB=$(echo "$SHX" | grep -c "SHIMBT yes")
NF=$(echo "$SHX" | grep -c "NOFACT yes"); PC=$(echo "$SHX" | grep -c "PARTC yes"); DC=$(echo "$SHX" | grep -c "DRCOMP yes")
VC=$(echo "$SHX" | grep -c "VCAL yes"); CL=$(echo "$SHX" | grep -c "CLKLOCK yes"); BS=$(echo "$SHX" | grep -c "BVSTACK yes")
KF=$(echo "$SHX" | grep -c "KITFX yes"); V8=$(echo "$SHX" | grep -c "V1308 yes"); KV=$(echo "$SHX" | grep -c "KITVS yes")
DQ=$(echo "$SHX" | grep -c "DRCUR yes"); ST=$(echo "$SHX" | grep -c "SEQTITLE yes"); V12=$(echo "$SHX" | grep -c "V1312 yes")
MT=$(echo "$SHX" | grep -c "MTUNE yes"); SY=$(echo "$SHX" | grep -c "SYNCOUT yes")
MX=$(echo "$SHX" | grep -c "MASTERFX yes"); MC=$(echo "$SHX" | grep -c "MCOMP yes"); AO=$(echo "$SHX" | grep -c "ARPOUT yes")
MP=$(echo "$SHX" | grep -c "MIDIPART yes"); KH=$(echo "$SHX" | grep -c "KEYHOLD yes")
PH=$(echo "$SHX" | grep -c "PEDHOLD yes"); RB=$(echo "$SHX" | grep -c "RNDBASE yes")
for t in "$D"/*.txt; do
    if [ "$NF" = 0 ] && head -1 "$t" | grep -q "^# requires: nofactory"; then echo "skip $(basename "$t") (factory banks)"; continue; fi
    if [ "$NF" = 1 ] && ! head -1 "$t" | grep -q "^# requires: nofactory"; then continue; fi
    if [ "$SH" = 0 ] && head -1 "$t" | grep -q "^# requires: shimmer"; then echo "skip $(basename "$t") (no shimmer)"; continue; fi
    if [ "$MU" = 0 ] && head -1 "$t" | grep -q "^# requires: .*multi"; then echo "skip $(basename "$t") (one part)"; continue; fi
    if [ "$HT" = 0 ] && head -1 "$t" | grep -q "^# requires: hat"; then echo "skip $(basename "$t") (no hat table)"; continue; fi
    if [ "$HT" = 1 ] && head -1 "$t" | grep -q "^# requires: nohat"; then echo "skip $(basename "$t") (a hat table)"; continue; fi
    if [ "$RZ" = 0 ] && head -1 "$t" | grep -q "^# requires: rand"; then echo "skip $(basename "$t") (no RANDOMIZE)"; continue; fi
    if [ "$PC" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* partc( |$)"; then echo "skip $(basename "$t") (no Part C)"; continue; fi
    if [ "$PC" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nopartc( |$)"; then echo "skip $(basename "$t") (Part C)"; continue; fi
    if [ "$DC" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* drcomp( |$)"; then echo "skip $(basename "$t") (no DRUM COMP)"; continue; fi
    if [ "$DC" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nodrcomp( |$)"; then echo "skip $(basename "$t") (DRUM COMP)"; continue; fi
    if [ "$VC" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* vcal( |$)"; then echo "skip $(basename "$t") (no CALIBRATE)"; continue; fi
    if [ "$VC" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* novcal( |$)"; then echo "skip $(basename "$t") (CALIBRATE)"; continue; fi
    if [ "$CL" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* clklock( |$)"; then echo "skip $(basename "$t") (no CLK LOCK line)"; continue; fi
    if [ "$CL" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* noclklock( |$)"; then echo "skip $(basename "$t") (CLK LOCK line)"; continue; fi
    if [ "$BS" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* bvstack( |$)"; then echo "skip $(basename "$t") (no BLOCK VIEW STACK)"; continue; fi
    if [ "$BS" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nobvstack( |$)"; then echo "skip $(basename "$t") (BLOCK VIEW STACK)"; continue; fi
    if [ "$MT" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* mtune( |$)"; then echo "skip $(basename "$t") (no MASTER TUNE)"; continue; fi
    if [ "$MX" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* masterfx( |$)"; then echo "skip $(basename "$t") (no MASTER FX)"; continue; fi
    if [ "$MX" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nomasterfx( |$)"; then echo "skip $(basename "$t") (MASTER FX)"; continue; fi
    if [ "$MC" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* mcomp( |$)"; then echo "skip $(basename "$t") (no MASTER COMP)"; continue; fi
    if [ "$AO" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* arpout( |$)"; then echo "skip $(basename "$t") (no ARP OUT)"; continue; fi
    if [ "$AO" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* noarpout( |$)"; then echo "skip $(basename "$t") (ARP OUT)"; continue; fi
    if [ "$MP" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* midipart( |$)"; then echo "skip $(basename "$t") (no SINGLE+MIDI)"; continue; fi
    if [ "$MP" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nomidipart( |$)"; then echo "skip $(basename "$t") (SINGLE+MIDI)"; continue; fi
    if [ "$KH" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* keyhold( |$)"; then echo "skip $(basename "$t") (no HOLD MODE)"; continue; fi
    if [ "$KH" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nokeyhold( |$)"; then echo "skip $(basename "$t") (HOLD MODE)"; continue; fi
    if [ "$PH" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* pedhold( |$)"; then echo "skip $(basename "$t") (an ordinary pedal)"; continue; fi
    if [ "$PH" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nopedhold( |$)"; then echo "skip $(basename "$t") (the pedal toggles HOLD)"; continue; fi
    if [ "$RB" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* rndbase( |$)"; then echo "skip $(basename "$t") (RANDOMIZE's base as before 1.32.2)"; continue; fi
    if [ "$MT" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nomtune( |$)"; then echo "skip $(basename "$t") (MASTER TUNE)"; continue; fi
    if [ "$SY" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* syncout( |$)"; then echo "skip $(basename "$t") (no SYNC OUT)"; continue; fi
    if [ "$SY" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nosyncout( |$)"; then echo "skip $(basename "$t") (SYNC OUT)"; continue; fi
    if [ "$KF" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* kitfx( |$)"; then echo "skip $(basename "$t") (no KITFX)"; continue; fi
    if [ "$KF" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nokitfx( |$)"; then echo "skip $(basename "$t") (KITFX)"; continue; fi
    if [ "$KV" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* kitvs( |$)"; then echo "skip $(basename "$t") (no KITVS)"; continue; fi
    if [ "$KV" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nokitvs( |$)"; then echo "skip $(basename "$t") (KITVS)"; continue; fi
    if [ "$ST" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* seqtitle( |$)"; then echo "skip $(basename "$t") (no SEQTITLE)"; continue; fi
    if [ "$ST" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* noseqtitle( |$)"; then echo "skip $(basename "$t") (SEQTITLE)"; continue; fi
    if [ "$DQ" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* drcur( |$)"; then echo "skip $(basename "$t") (no DRCUR)"; continue; fi
    if [ "$V12" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* v1312( |$)"; then echo "skip $(basename "$t") (not all 1.31.2 switches)"; continue; fi
    if [ "$V12" = 1 ] && head -1 "$t" | grep -qE "^# requires:.* nov1312( |$)"; then echo "skip $(basename "$t") (the 1.31.2 switches)"; continue; fi
    if [ "$V8" = 0 ] && head -1 "$t" | grep -qE "^# requires:.* v1308( |$)"; then echo "skip $(basename "$t") (not all 1.30.8 switches)"; continue; fi
    if [ "$SB" = 0 ] && head -1 "$t" | grep -q "^# requires: .*shimbt"; then echo "skip $(basename "$t") (not the Bluetooth two-part build with Bluetooth on)"; continue; fi
    out=$("$H" "$t" "$O" 2>&1); rc=$?
    if [ $rc -ne 0 ] || echo "$out" | grep -q "^FAIL"; then echo "FAIL $(basename "$t")"; echo "$out" | grep -E "FAIL|fail"; r=1
    else echo "  ok $(basename "$t")"; fi
done
exit $r

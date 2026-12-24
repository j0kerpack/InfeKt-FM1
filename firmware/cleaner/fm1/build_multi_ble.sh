#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# build_multi_ble.sh [--release X.Y[.Z][-suffix]]: two parts AND Bluetooth:
# the engine from the sources (make_engine.py), then fm1-base's tools/build.py through build_variant.py: the Bluetooth
# build with -DHYB_MULTI (the two parts; their reverb ring 16-bit, make_engine's default under HYB_MULTI; RAM code
# 92 KB, fm1.toml's 96 is the single build's),
# -DHYB_BANK_PACK (a smaller journal, app.c JR_N) and part B's block buffers in the pool (SY_MX_ATTR), its files cleaner-mble.* (the other builds'
# outputs left as they are); -DHYB_RV_LEND and --lend: Bluetooth off at power-on lends its memory to REVERB FULL's
# float ring (lend_check.py checks the map), -DHYB_RV_PACK the reverb's tables packed,
# -DHYB_ARP_PACK the arpeggiator's patterns without their empty tails, -DHYB_LFOW_PACK (0.86) the LFO waves in 11 bits a
# point (flash: make_engine.py 4b, 4c, 4d). 1.13: -DHYB_RT_SPARE and --rt-spare: RANDOMIZE's and the
# sampled hat's state (app.c HYB_SPARE, 432 B) in the RAM code region's unused end, its pool at the 8 KB spare
# (docs/drum-hat-sample.md "1.13"). 1.19.28: -DSY_OSC_CLEAN=0, the engine's CLEAN oscillators compiled out (the
# sources keep them; GLO > AUDIO > OSC gone). 1.19.58: -DHYB_HAT_EXT, the sampled hat's tables not in the image but in
# the object at PLAT_XDATA0 that the update writes with it (fm1.toml gen, xdata0; app.c hx_*).
# LEND_CFLAGS: more --cflag=... for a test build (-DHYB_TEST_BT_OFF, -DRVQ_HALF_DEF=0; 1.27.14: -DHYB_DUMP=0, on by
# default, docs/dump-switch.md; the HYB_TEST_* switches are test builds only).
# The switches' costs (1.27.14; "measured": this build against it with the switch flipped, fw_build.sh):
#   HYB_MULTI      cannot be flipped alone: the two parts' tables, ring and memory map (the one-part Bluetooth build
#                  script was removed after 1.31.5: it no longer compiled); not measured
#   HYB_BANK_PACK  measured: flash +12 B, pool -256 B (the journal smaller)
#   HYB_RV_LEND    not measured (the lent map, --lend, and the shimmer, sy_cln_rv.h, follow it)
#   HYB_RT_SPARE   not measured (432 B of state in the RAM code region's end instead of the pool, which has no room)
#   HYB_HAT_EXT    from docs/flash-layout-study.md (1.19.57): flash -7,356 B (the sampled hat's tables in the XDATA0
#                  object the update writes, not in the image)
#   SY_DL_FINE     (1.27.28, engine/sy_int.h, default 1; set here explicitly) the delay loop's finer rounding (the band
#                  by the feedback, the colour's low pass on the read side, the end gate; docs/v1.27.28.md). Its cost
#                  on: flash +2,916 B (measured 1.27.28, fw_build.sh: 578,804 on, 575,888 off; RAM code +428 B in
#                  it), .bss +16 B, pool 0; load (stable figure): -832 a block at a high-pass colour, +646 on A018
#                  as shipped (a dark colour), +703 in a dark pattern mode (docs/v1.27.28.md). SY_DL_FINE=0 through
#                  LEND_CFLAGS=--cflag=-DSY_DL_FINE=0: 1.27.27's delay to the bit
#   LAD_S1, LAD_S2 (1.27.32, engine/sy_int.h, default 1; set here explicitly) filter 1's analog modes 4-7: the loop
#                  with one limit after stage 1 and its feedback law over the resonance (docs/v1.27.32.md). LAD_S1=0
#                  through LEND_CFLAGS=--cflag=-DLAD_S1=0: 1.27.31's loop to the bit. Cost: docs/v1.27.32.md
# 1.19.38: fm1-base's screen mirror over USB-MIDI (device/mirror.c; the viewer FM-1 Big Screen) is built in by
# default: FM1B_MIRROR=0 builds without it (app.h places its memory: FM1B_MIRROR_HI; docs/v1.19.38.md).
# The package is copied to build/infekt-fm1-cleaner-multi-ble.fwsc (a release:
# build/infekt-fm1-cleaner-multi-ble-X.Y.fwsc too).
#   FM1_BASE         fm1-base's checkout (default: fm1-base beside cleaner/, i.e. firmware/fm1-base)
#   JIELI_TOOLCHAIN  the toolchain (default ~/.jieli/toolchain); AC79_SDK the SDK (default /root/fw-AC79_AIoT_SDK)
set -e
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(cd "$HERE/../.." && pwd)
FM1_BASE=${FM1_BASE:-$(cd "$HERE/../.." && pwd)/fm1-base}
JIELI_TOOLCHAIN=${JIELI_TOOLCHAIN:-$HOME/.jieli/toolchain}
AC79_SDK=${AC79_SDK:-/root/fw-AC79_AIoT_SDK}
FM1B_MIRROR=${FM1B_MIRROR:-1}            # (tools/build.py: 1 the mirror built in, 0 not)
FM1B_BLE_LOG=${FM1B_BLE_LOG:-0}          # (1.27.27, the owner's decision) the Bluetooth shim's own log lines and dumps
                                         # (fm1-base ble/shim/shim.h): OFF in these builds; FM1B_BLE_LOG=1 puts them
                                         # back for a diagnosis (it needs FM1B_LOG=1, below). Its cost
                                         # on: flash +5,008 B (measured 1.27.27, fw_build.sh:
                                         # 579,376 on, 574,368 off); RAM 0
FM1B_LOG=${FM1B_LOG:-0}                  # (1.27.32, the owner's decision) the device log (fm1-base include/plat.h): the
                                         # app's and the radio's lines, their buffer, the USB readout's lines but the
                                         # crash record's (fm1_remote.py log then prints "log not built"). OFF in these
                                         # builds; FM1B_LOG=1 is the diagnosis build (with
                                         # FM1B_BLE_LOG=1 too it does not fit the slot in 1.27.32: 584,496 B). Its cost on: flash
                                         # +3,576 B, .noinit +1,300 B, .data+.bss +16 B (measured 1.27.32,
                                         # fw_build.sh: 581,312 on, 577,736 off); RAM code, pool, audio work 0
if [ "$FM1B_BLE_LOG" = 1 ] && [ "$FM1B_LOG" != 1 ]; then
    echo "build_multi_ble.sh: FM1B_BLE_LOG=1 needs FM1B_LOG=1 (the shim's lines go to the device log)" >&2; exit 1
fi
export FM1_BASE JIELI_TOOLCHAIN AC79_SDK FM1B_MIRROR FM1B_BLE_LOG FM1B_LOG
REL=
if [ "$1" = "--release" ]; then REL=$2; fi
python3 "$HERE/make_engine.py" >/dev/null
cd "$FM1_BASE"
python3 "$HERE/build_variant.py" --name CLEANER-MBLE --set ram_text_kb=92 --cflag=-DHYB_MULTI --cflag=-DHYB_BANK_PACK \
    '--cflag=-DSY_MX_ATTR=__attribute__((section(".pool")))' --cflag=-DHYB_RV_LEND --cflag=-DHYB_RV_PACK --cflag=-DHYB_ARP_PACK --cflag=-DHYB_LFOW_PACK --cflag=-DHYB_RT_SPARE --cflag=-DSY_OSC_CLEAN=0 --cflag=-DHYB_HAT_EXT --cflag=-DSY_DL_FINE=1 --cflag=-DLAD_S1=1 --cflag=-DLAD_S2=1 $LEND_CFLAGS --lend --rt-spare --ns-group -- "$HERE" "$@"
python3 "$HERE/lend_check.py" "$HERE/build/cleaner-mble.elf"
python3 "$HERE/rv_slot_check.py" "$HERE/build/cleaner-mble.elf"   # (the reverb's swap slot: CPU plan section 15)
python3 "$HERE/stack_check.py" "$HERE/build/cleaner-mble.dis"   # (the second core's stack: 1.18C4)
if [ -n "$REL" ]; then
    cp "$HERE/build/cleaner-mble-$REL.fwsc" "$HERE/build/infekt-fm1-cleaner-multi-ble-$REL.fwsc"
    cp "$HERE/build/cleaner-mble-$REL.fwsc" "$HERE/build/infekt-fm1-cleaner-multi-ble.fwsc"
else
    cp "$HERE/build/cleaner-mble.fwsc" "$HERE/build/infekt-fm1-cleaner-multi-ble.fwsc"
fi
echo "copied   $HERE/build/infekt-fm1-cleaner-multi-ble.fwsc"

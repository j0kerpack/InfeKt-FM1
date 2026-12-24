#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# update_paths.sh NEW.fwsc OUT_DIR OLD.fwsc...: the update paths of a package with the XDATA0 object (1.19.58 on) on
# the host, felucca-bsp's own code over a flash model (ldr_slot_test.c: user data patterned everywhere above 0x93000,
# an update record, the head; ota_test.c: step 1 of a running firmware):
#   step 1, the running firmware's ota.c (unchanged since the platform of 1.19.8: no patch touches bsp/chip/ota.c)
#     stages NEW's loader (ota_test NEW);
#   step 2, NEW's own loader (FM1_UPDATE_END 0x97000) over each OLD (e.g. 1.19.57, the public 1.19.8 and 1.19.16) and
#     over NEW itself, with and without leftovers shaped as an update record in XDATA0 (STALE);
#   the way back: each OLD's loader over NEW: for 1.19.58 .. 1.19.61 (by the package's name) the platform of 1.19.61
#     (FM1_UPDATE_END 0x97000, the object rewritten), else the platform without the 1.19.58 patch (FM1_UPDATE_END
#     0x93000: OLD written to 0x93000, the object and everything above left as they are).
#   (1.19.63) back to 1.19.62 with 1.19.62's own loader: the platform with the patches up to 1.19.62's (FM1_UPDATE_END
#     0x97000, the records cleared in place); until 1.19.63 the script took the 1.19.57 loader for it (by the name).
#   (1.19.64) back to 1.19.63 with the same loader (1.19.63 has 1.19.62's platform: no platform patch).
#   (1.19.65) back to 1.19.64 and to 1.19.65 itself with the same loader (1.19.62's platform, no patch since).
#   (1.19.66) back to 1.19.65 and to 1.19.66 itself with the same loader (1.19.62's platform, no patch since).
#   (1.19.67) back to 1.19.66 and to 1.19.67 itself with the same loader (1.19.62's platform, no patch since). The
#     settings object (OBJ_SETTINGS, user data) is kept byte for byte on every path; what 1.19.67 makes of an object
#     1.19.58 .. 1.19.66 stored (UNISON AUTO ON once, the migration bit) is the host script uauto_migrate_c11967.
#   (1.19.68) back to 1.19.67 and to 1.19.68 itself with the same loader (1.19.62's platform, no patch since). The
#     settings object kept byte for byte; 1.19.68's second migration bit (BLOCK VIEW TABS once) and the USER pots' /
#     ALGO KNOB's MOD WHEEL code are the host scripts bv_migrate_c11968 and modwheel_user_c11968.
#   (1.19.69) back to 1.19.68 and to 1.19.69 itself with the same loader (1.19.62's platform, no patch since). The
#     settings object kept byte for byte; MULTI > MOD WHEEL's bit (mig bit 7) and USB HOST set OFF where both were
#     stored ON are the host scripts mw_parts_c11969 and usb_host_bt_boot_c11958.
#   (1.19.70) back to 1.19.69 and to 1.19.70 itself with the same loader (1.19.62's platform, no patch since). The
#     settings object kept byte for byte; the codes PLAY OVER (0xFE) and ARP ON/OFF (0xFD) in the USER pots, ALGO KNOB
#     and PLAY mode's controls are the host scripts switch_targets_c11970 and compat/switch_down_c11970 (1.19.69's).
#   (1.26.0) the new numbering (1.19.70 = 1.26.0, one digit at the right, every ten the middle number up): a package
#     named 1.26.x .. 1.29.x is taken as 1.19.62's platform (no platform patch since 1.19.62).
#   (1.19.62) every path also with the stock firmware's update record at 0xE8F00 (STOCK): NEW's loader (felucca-bsp
#     249f81d) must clear it in place and keep the rest of its sector; the older loaders erase the sector (noted).
# Needs platform/fm1-base (unpack.sh) and cc. Prints one line per path; exit 1 when any fails.
set -u
NEW=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); O=$2; shift 2
R=$(cd "$(dirname "$0")/../../.." && pwd); P=$R/platform
mkdir -p "$O"; O=$(cd "$O" && pwd)
CC=${CC:-cc}
rc=0
# the platform as of 1.19.57 (the old loader's source): the archive and the patches before 1.19.58
OP=$O/plat-old; rm -rf "$OP"; mkdir -p "$OP"
tar -xzf "$(ls "$P"/*-fm1-base-src.tar.gz | sort | tail -1)" -C "$OP" --strip-components=1
for f in $(ls "$P"/patches/*.diff | sort -V); do
    case $(basename "$f") in 1.19.5[8-9]*|1.19.[6-9]*|1.[2-9]*) continue;; esac
    (cd "$OP" && patch -s -p1 < "$f")
done
# the platform as of 1.19.61 (1.19.58 .. 1.19.61's loader: the XDATA0 object, records erased with their sector)
MP=$O/plat-mid; rm -rf "$MP"; mkdir -p "$MP"
tar -xzf "$(ls "$P"/*-fm1-base-src.tar.gz | sort | tail -1)" -C "$MP" --strip-components=1
for f in $(ls "$P"/patches/*.diff | sort -V); do
    case $(basename "$f") in 1.19.6[2-9]*|1.19.[7-9]*|1.[2-9]*) continue;; esac
    (cd "$MP" && patch -s -p1 < "$f")
done
# the platform as of 1.19.62 (1.19.62's loader: the records cleared in place, felucca-bsp 249f81d)
TP=$O/plat-62; rm -rf "$TP"; mkdir -p "$TP"
tar -xzf "$(ls "$P"/*-fm1-base-src.tar.gz | sort | tail -1)" -C "$TP" --strip-components=1
for f in $(ls "$P"/patches/*.diff | sort -V); do
    case $(basename "$f") in 1.19.6[3-9]*|1.19.[7-9]*|1.[2-9]*) continue;; esac
    (cd "$TP" && patch -s -p1 < "$f")
done
$CC -w -I "$TP/tests" -DFM1_UPDATE_END=0x97000u -DLDR_KILL=1 -o "$O/ldr_62" "$R/cleaner/tools/slot/ldr_slot_test.c" || exit 1
$CC -w -I "$P/fm1-base/tests" -DFM1_UPDATE_END=0x97000u -DLDR_KILL=1 -o "$O/ldr_new" "$R/cleaner/tools/slot/ldr_slot_test.c" || exit 1
$CC -w -I "$MP/tests" -DFM1_UPDATE_END=0x97000u -o "$O/ldr_mid" "$R/cleaner/tools/slot/ldr_slot_test.c" || exit 1
$CC -w -I "$OP/tests" -DFM1_UPDATE_END=0x93000u -o "$O/ldr_old" "$R/cleaner/tools/slot/ldr_slot_test.c" || exit 1
$CC -w -o "$O/ota_test" "$P/fm1-base/tests/ota_test.c" || exit 1
line() {   # line NAME LOG RC
    echo "$1: $(grep -c ' ok$' "$2") ok, $(grep -c 'FAIL' "$2") FAIL$( [ "$3" = 0 ] || echo ", rc $3")  ($2)"
    [ "$3" = 0 ] || rc=1
}
"$O/ota_test" "$NEW" "$P/fm1-base/web/m-bootloader/fm1-uboot-1.2.fwsc" > "$O/step1.log" 2>&1; line "step 1 (ota.c) stages NEW" "$O/step1.log" $?
for old in "$@" "$NEW"; do
    n=$(basename "$old" .fwsc)
    "$O/ldr_new" "$old" "$NEW" > "$O/new-over-$n.log" 2>&1; line "NEW's loader over $n" "$O/new-over-$n.log" $?
    STALE=1 "$O/ldr_new" "$old" "$NEW" > "$O/new-over-$n-stale.log" 2>&1; line "NEW's loader over $n, a stale record in XDATA0" "$O/new-over-$n-stale.log" $?
    STOCK=1 "$O/ldr_new" "$old" "$NEW" > "$O/new-over-$n-stock.log" 2>&1; line "NEW's loader over $n, the stock record at 0xE8F00" "$O/new-over-$n-stock.log" $?
done
for old in "$@"; do
    n=$(basename "$old" .fwsc)
    m=$(echo "$n" | grep -o '1\.19\.[0-9]*' | head -1); m=${m##*.}   # (the version's last number, by the name)
    if [ -z "$m" ] && echo "$n" | grep -qE '1\.(2[6-9]|[3-9][0-9])\.[0-9]'; then m=70; fi   # (1.26.0, the new numbering: 1.19.70
                                         # renamed, 1.19.62's platform, no patch since; later 1.2x.y the same until a
                                         # platform patch comes: then add its loader here; 1.30.6: 1.30 .. 1.99 too,
                                         # docs/version-numbers.md)
    if [ -z "$m" ]; then echo "back to $n: no version in its name, no loader to model it: FAIL"; rc=1; continue
    elif [ "$m" -le 57 ]; then L=ldr_old; w="its loader"
    elif [ "$m" -le 61 ]; then L=ldr_mid; w="its loader, 1.19.58-61"
    elif [ "$m" -le 70 ]; then L=ldr_62; w="its loader, 1.19.62's"   # (1.19.63 .. 1.19.70: the same platform, no patch)
    else echo "back to $n: no model of its loader in this script (add its platform): FAIL"; rc=1; continue; fi
    "$O/$L" "$NEW" "$old" > "$O/$n-back.log" 2>&1; line "back to $n ($w) over NEW" "$O/$n-back.log" $?
    STOCK=1 "$O/$L" "$NEW" "$old" > "$O/$n-back-stock.log" 2>&1; line "back to $n ($w) over NEW, the stock record" "$O/$n-back-stock.log" $?
done
exit $rc

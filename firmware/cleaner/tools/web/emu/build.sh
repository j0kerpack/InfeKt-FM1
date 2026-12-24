#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# build.sh [OUT_DIR]: the web emulator's module (emulator.html, docs/web-emulator.md): the firmware's app and engine on
# fm1-base's host platform (plat_host.c with PLAT_WEB) and the glue emu.c, as a freestanding WebAssembly module
# (clang --target=wasm32 and wasm-ld; no Emscripten, no libc but libc/ here, no imports). OUT_DIR/emu.wasm.
# The variant is the released Bluetooth two-part build's as the host simulator builds it (cleaner/tools/perf/host/mk.sh
# mble: the same --cflag list, fm1.toml's o2_cflags, fm1-base's build.py flags for --host) with Bluetooth off at
# power-on as if saved so (-DHYB_TEST_BT_OFF: the browser has no radio; its memory lent to the reverb as on a device
# with Bluetooth off). No factory banks (no CLEANER_FACTORY, as every firmware build). The flags come from fm1-base's own
# build.py (emu_flags.py), so a later fm1.toml or build.py is followed.
#   HYB_ROOT   the checkout whose cleaner/ is built (default: the one holding this script). Build the page from the
#              released commit's checkout (a git worktree), so the page runs what was published
#   FM1_BASE   fm1-base (default: HYB_ROOT/platform/fm1-base; platform/unpack.sh makes it)
#   EMU_CFLAGS more --cflag=... for the variant (e.g. --cflag=-DHYB_TEST_LAT_HIGH)
#   CLANG, WASM_LD   the tools (default clang, wasm-ld); EMU_OPT the optimisation (default -O2)
set -e
H=$(cd "$(dirname "$0")" && pwd)
R=${HYB_ROOT:-$(cd "$H/../../../.." && pwd)}
FM1_BASE=${FM1_BASE:-$R/platform/fm1-base}
OUT=${1:-$R/build/emu}
CC=${CLANG:-clang}
LD=${WASM_LD:-wasm-ld}
OPT=${EMU_OPT:--O2}
export FM1_BASE
[ -f "$FM1_BASE/host/plat_host.c" ] || { echo "build.sh: no fm1-base at $FM1_BASE (platform/unpack.sh)"; exit 1; }
mkdir -p "$OUT"
OUT=$(cd "$OUT" && pwd)
# the engine as the firmware build makes it (make_engine.py -> HYB_ROOT/build/cleaner_ble/engine)
python3 "$R/cleaner/fm1/make_engine.py" >/dev/null
# the app: a copy (the host simulator's file list, mk.sh), its build/ (fm1-base's generated headers) in OUT; fm1.toml's
# include "../../build/cleaner_ble/engine" through OUT/build -> HYB_ROOT/build
A=$OUT/app/h/fm1t
rm -rf "$A"; mkdir -p "$A"
[ -e "$OUT/app/build" ] || ln -s "$R/build" "$OUT/app/build"
F=$R/cleaner/fm1
cp "$F/app.c" "$F/app.h" "$F/bankstore.c" "$F/ui.c" "$F/waves.c" "$F/splash.c" "$F/splash_logo.h" "$F/remote.c" \
   "$F/patchx.c" "$F/bench.c" "$F/bench.h" "$F/bench_big.inc" "$F/bench_tab.inc" "$F/bench_tab_s.inc" "$F/init_patch.h" \
   "$F/fm1.toml" "$F/words.tsv" "$A/"
ln -s "$F/hat" "$A/hat"
# the variant (mk.sh mble's list) and the compile plan from fm1-base's build.py
MB="--cflag=-DHYB_MULTI --cflag=-DHYB_BANK_PACK --cflag=-DHYB_RV_PACK --cflag=-DHYB_ARP_PACK --cflag=-DHYB_RV_LEND
    --cflag=-DHYB_LFOW_PACK --cflag=-DHYB_RT_SPARE --cflag=-DSY_OSC_CLEAN=0 --cflag=-DHYB_HAT_EXT --cflag=-DHYB_TEST_BT_OFF"
(cd "$FM1_BASE" && python3 "$H/emu_flags.py" --name CLEANER-MBLE $MB $EMU_CFLAGS "$A" "$OUT/plan.json") >/dev/null
O=$OUT/obj
rm -rf "$O"; mkdir -p "$O"
# clang for wasm32: freestanding, this folder's libc headers before the compiler's own (stdint, stddef, stdarg);
# -ffp-contract=off as the host and the device (no fused multiply-add); hcc's no-op ring publish (the second core is
# simulated in order, plat_host.c)
WF="--target=wasm32 -nostdlib -nostdlibinc -ffreestanding -mbulk-memory -mnontrapping-fptoint $OPT -ffp-contract=off
    -fno-exceptions -isystem $H/libc/include"
python3 - "$OUT/plan.json" "$O" "$H" "$CC" "$WF" <<'EOF'
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
plan, out, here, cc, wf = json.load(open(sys.argv[1])), sys.argv[2], sys.argv[3], sys.argv[4], sys.argv[5].split()
ring = ["-DRING_PUBLISH()=do{}while(0)"]
jobs = [[cc, *wf, "-std=c99", "-w", *ring, *plan["o2_flags"], "-I" + f.rsplit("/", 1)[0], "-c", f, "-o",
         f"{out}/o2_{i}_{f.rsplit('/', 1)[1][:-2]}.o"] for i, f in enumerate(plan["o2_files"])]
jobs.append([cc, *wf, "-std=gnu99", "-w", *ring, *plan["main_flags"], "-I" + plan["fm1_base"] + "/host",
             "-c", here + "/emu.c", "-o", out + "/emu.o"])
jobs.append([cc, *wf, "-std=c99", "-Wall", "-c", here + "/libc/libc.c", "-o", out + "/libc.o"])
def one(c):
    r = subprocess.run(c, capture_output=True, text=True)
    return (r.returncode, " ".join(c[-3:]), r.stderr)
with ThreadPoolExecutor(8) as ex:
    res = list(ex.map(one, jobs))
bad = [r for r in res if r[0]]
for r in bad:
    sys.stderr.write(f"build.sh: {r[1]} failed\n{r[2][:4000]}")
sys.exit(1 if bad else 0)
EOF
EXP=
for e in emu_out_l emu_out_r emu_render emu_run_ms emu_hash emu_blocks emu_hash_reset emu_boot emu_buttons emu_key \
         emu_enc emu_master emu_midi emu_sx_buf emu_sysex emu_fb emu_blits emu_lights emu_now emu_data emu_data_len \
         emu_store emu_store_len emu_store_set_len emu_nobj emu_store_max emu_store_writes; do EXP="$EXP --export=$e"; done
# the memory: 32 MiB, fixed (the statics, the stack of 1 MiB); no imports (an undefined symbol fails the link)
$LD --no-entry --strip-all $EXP -z stack-size=1048576 --initial-memory=33554432 --max-memory=33554432 \
    -o "$OUT/emu.wasm" "$O"/*.o
echo "build.sh: $OUT/emu.wasm $(wc -c < "$OUT/emu.wasm") B ($OPT; app $(sed -n 's/^#define HYB_VERSION "\([^"]*\)".*/\1/p' "$F/app.h"))"

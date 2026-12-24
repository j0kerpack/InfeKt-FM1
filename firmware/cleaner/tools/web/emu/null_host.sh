#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
# null_host.sh EMU.wasm FLASH.bin [OUT_DIR]: the web emulator's module against the host simulator of the same source
# and variant (docs/web-emulator.md): the host simulator built from HYB_ROOT as mk.sh mble with -DHYB_TEST_BT_OFF (the
# module's variant, build.sh), the same scripts on both (null_1.txt: the erased flash; null_2.txt: the page's baked
# flash, written into the host's simulated flash with "data" and a "reboot", into the module before its boot), the
# output's hashes (FNV-1a over the app's 24-bit words, "ohkeep") and the last screens' pixels compared.
# Prints "null host: all ok" (bit-identical) or FAIL lines (exit 1).
#   HYB_ROOT   the checkout the module was built from (default: the one holding this script); FM1_BASE as build.sh
set -e
H=$(cd "$(dirname "$0")" && pwd)
R=${HYB_ROOT:-$(cd "$H/../../../.." && pwd)}
export FM1_BASE=${FM1_BASE:-$R/platform/fm1-base}
W=$(cd "$(dirname "$1")" && pwd)/$(basename "$1"); F=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")
O=${3:-$(mktemp -d)}; mkdir -p "$O"; O=$(cd "$O" && pwd)
[ -f "$W" ] && [ -f "$F" ] || { echo "usage: null_host.sh EMU.wasm FLASH.bin [OUT_DIR]"; exit 2; }
HOST_CFLAGS=--cflag=-DHYB_TEST_BT_OFF HYB_ROOT=$R sh "$R/rebuild/host_mk.sh" mble "$O/host" >/dev/null 2>&1
HS=$O/host/h/fm1t/build/host/cleaner-mble_host
[ -x "$HS" ] || { echo "FAIL null host: the host simulator did not build"; exit 1; }
# the flash image's sectors as files and the host's lines that write them (its objects: none expected, refused)
python3 - "$F" "$O" <<'EOF'
import struct, sys
b, o = open(sys.argv[1], "rb").read(), sys.argv[2]
n, i, lines = struct.unpack_from("<i", b, 4)[0], 8, []
for k in range(n):
    m = struct.unpack_from("<i", b, i)[0]; i += 4
    if m >= 0:
        raise SystemExit("null_host: the image has store objects (the host script cannot write them)")
ns = struct.unpack_from("<i", b, i)[0]; i += 4
for s in range(ns):
    k = struct.unpack_from("<i", b, i)[0]; i += 4
    off = 0x93000 + k * 4096
    open(f"{o}/s{off:05x}.bin", "wb").write(b[i:i + 4096]); i += 4096
    lines.append(f"data {o}/s{off:05x}.bin {off:#x}")
open(f"{o}/flash_pre.txt", "w").write("\n".join(lines) + "\nreboot\n")
EOF
fail=0
for t in 1 2; do
    S=$H/null_$t.txt
    if [ $t = 2 ]; then cat "$O/flash_pre.txt" "$S" > "$O/host_$t.txt"; FL=$F; else cp "$S" "$O/host_$t.txt"; FL=-; fi
    echo "fbdump fb_$t.raw" >> "$O/host_$t.txt"
    mkdir -p "$O/h$t" "$O/w$t"
    "$HS" "$O/host_$t.txt" "$O/h$t" | grep ohkeep > "$O/h$t/oh.txt"
    node "$H/emu_script.mjs" "$W" "$FL" "$S" "$O/w$t" > "$O/w$t/oh.txt"
    node -e '
const fs = require("fs"), [w, fl, s, raw] = process.argv.slice(1);
import(process.argv[5]).then(async (E) => {
  const X = await E.load(w, fl === "-" ? null : fl); X.emu_boot(); E.run(X, fs.readFileSync(s, "utf8"), "/tmp", () => {});
  const fb = new Uint16Array(X.memory.buffer, X.emu_fb(), 57600), h = fs.readFileSync(raw);
  let d = 0; for (let i = 0; i < 57600; i++) if ((((fb[i] & 255) << 8) | (fb[i] >> 8)) !== (h[2 * i] << 8 | h[2 * i + 1])) d++;
  console.log(d);
});' "$W" "$FL" "$S" "$O/h$t/fb_$t.raw" "$H/emu_script.mjs" > "$O/w$t/fbdiff.txt"
    if cmp -s "$O/h$t/oh.txt" "$O/w$t/oh.txt" && [ "$(cat "$O/w$t/fbdiff.txt")" = 0 ]; then
        echo "  ok null_$t: $(wc -l < "$O/w$t/oh.txt") hashes equal ($(tr '\n' ' ' < "$O/w$t/oh.txt" | sed 's/  ohkeep [0-9] //g')), the screen's pixels equal"
    else
        echo "FAIL null_$t: host"; cat "$O/h$t/oh.txt"; echo "  module"; cat "$O/w$t/oh.txt"; echo "  pixels differing: $(cat "$O/w$t/fbdiff.txt")"
        fail=1
    fi
done
[ $fail = 0 ] && echo "null host: all ok" || { echo "null host: FAILED"; exit 1; }

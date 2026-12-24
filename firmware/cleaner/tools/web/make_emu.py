#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""make_emu.py: the web emulator's page (emulator.html: the firmware itself in the browser; docs/web-emulator.md).

  make_emu.py page --wasm EMU.wasm --flash FLASH.bin --version X.Y.Z [--template T] -o emulator.html
      the page: the template (default: emu/emulator.tmpl.html beside this script) with the module (emu/build.sh) and
      the baked flash (emu/bake.mjs, format FM1E) put in, each gzip-compressed and base64-encoded into its
      <script type="application/octet-stream"> (the page unpacks them with DecompressionStream), and the version
      text ("firmware X.Y.Z" in the title line)
  make_emu.py extract PAGE DIR
      a built page taken apart: DIR/emuwasm.bin, DIR/emuflash.bin (unpacked) and DIR/emulator.tmpl.html (the page with
      the placeholders; how the committed template was made from the published 1.19.8 page)

The template's placeholders: @@EMU_WASM@@, @@EMU_FLASH@@ (each the whole content of its script element) and
@@VERSION@@. Deterministic: gzip at level 9 with no time stamp (the same inputs give the same page)."""
import argparse
import base64
import gzip
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
BLOB = r'(<script id="{}" type="application/octet-stream">)(.*?)(</script>)'
TITLE = r'(<div class="title"><b>Emulator</b> · firmware )([^<]*)(</div>)'


def pack(b):
    return base64.b64encode(gzip.compress(b, compresslevel=9, mtime=0)).decode()


def page(a):
    t = Path(a.template).read_text(encoding="utf-8")
    for key in ("@@EMU_WASM@@", "@@EMU_FLASH@@", "@@VERSION@@"):
        if t.count(key) != 1:
            raise SystemExit(f"make_emu: the template has {t.count(key)} {key} (one wanted)")
    if not re.fullmatch(r"\d+\.\d+(\.\d+)?(-[A-Za-z0-9]+)?", a.version):
        raise SystemExit(f"make_emu: --version {a.version!r}: X.Y[.Z][-suffix]")
    w = Path(a.wasm).read_bytes()
    f = Path(a.flash).read_bytes()
    if w[:4] != b"\0asm":
        raise SystemExit(f"make_emu: {a.wasm}: not a WebAssembly module")
    if f[:4] != b"FM1E":
        raise SystemExit(f"make_emu: {a.flash}: not a baked flash (FM1E)")
    out = t.replace("@@EMU_WASM@@", pack(w)).replace("@@EMU_FLASH@@", pack(f)).replace("@@VERSION@@", a.version)
    Path(a.o).write_text(out, encoding="utf-8")
    b = out.encode()
    print(f"make_emu: {a.o} {len(b)} B, sha256 {hashlib.sha256(b).hexdigest()} (wasm {len(w)} B, flash {len(f)} B, "
          f"firmware {a.version})")


def extract(a):
    s = Path(a.page).read_text(encoding="utf-8")
    d = Path(a.dir)
    d.mkdir(parents=True, exist_ok=True)
    for sid, key in (("emuwasm", "@@EMU_WASM@@"), ("emuflash", "@@EMU_FLASH@@")):
        m = re.search(BLOB.format(sid), s, re.S)
        if not m:
            raise SystemExit(f"make_emu: no <script id={sid}> in {a.page}")
        (d / f"{sid}.bin").write_bytes(gzip.decompress(base64.b64decode(m[2].strip())))
        s = s[:m.start(2)] + key + s[m.end(2):]
    m = re.search(TITLE, s)
    if not m:
        raise SystemExit(f"make_emu: no version in the title line of {a.page}")
    print(f"make_emu: {a.page}: firmware {m[2]}")
    s = s[:m.start(2)] + "@@VERSION@@" + s[m.end(2):]
    (d / "emulator.tmpl.html").write_text(s, encoding="utf-8")
    for f in ("emuwasm.bin", "emuflash.bin", "emulator.tmpl.html"):
        print(f"  {d / f} {(d / f).stat().st_size} B")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("page")
    p.add_argument("--wasm", required=True)
    p.add_argument("--flash", required=True)
    p.add_argument("--version", required=True)
    p.add_argument("--template", default=str(HERE / "emu" / "emulator.tmpl.html"))
    p.add_argument("-o", required=True)
    e = sub.add_parser("extract")
    e.add_argument("page")
    e.add_argument("dir")
    a = ap.parse_args()
    return page(a) if a.cmd == "page" else extract(a)


if __name__ == "__main__":
    sys.exit(main())

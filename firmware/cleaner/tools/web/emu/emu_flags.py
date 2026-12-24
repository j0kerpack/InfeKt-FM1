#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""emu_flags.py [--name NAME] [--cflag FLAG ...] APP_DIR OUT.json: the web emulator's compile plan, from fm1-base's own
tools/build.py exactly as `build_variant.py ... -- APP_DIR --host` (mk.sh) runs it: build.py's generate() is run (the
fonts, the words link, the app's generators: hat/mk_ext.py's hat_ext.h) and, in place of build_host(), the flags and the
files it would compile are written as JSON:

  main_src   fm1-base host/plat_host.c (it includes app.c)
  main_flags the main unit's defines and include directories (build_host's, without -O2 / -std / warnings / -o)
  o2_files   the o2 units (fm1.toml o2: the engine, bench.c)
  o2_flags   their defines and include directories (o2_objects': base flags, o2_cflags, o2_include; the unit's own
             directory is added per file by the caller)

FM1_BASE: fm1-base's checkout (default: platform/fm1-base beside cleaner/). --name / --cflag as build_variant.py's (the
variant's cflags replace fm1.toml no_ble_cflags, for both kinds of unit). fm1-base itself is not changed: its module is
loaded and these of its functions wrapped (read_conf, no_ble_flags, build_host)."""
import argparse
import importlib.util
import json
import os
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--name")
ap.add_argument("--cflag", action="append", default=[])
ap.add_argument("app", type=Path)
ap.add_argument("out", type=Path)
a = ap.parse_args()
base = Path(os.environ.get("FM1_BASE") or Path(__file__).resolve().parents[4] / "platform" / "fm1-base")
spec = importlib.util.spec_from_file_location("fm1b_build", base / "tools" / "build.py")
b = importlib.util.module_from_spec(spec)
spec.loader.exec_module(b)

read_conf = b.read_conf


def conf(path):
    c = read_conf(path)
    if a.name:
        c["name"] = a.name
    return c


b.read_conf = conf
if a.cflag:
    b.no_ble_flags = lambda: list(a.cflag)


def plan():
    """build_host's flags (fm1-base tools/build.py), not compiled: written out"""
    inc = [f"-I{d}" for d in (b.SRC / "device", b.SRC / "include", b.SRC / "lib", b.APP, b.GEN,
                              *(b.APP / d for d in b.CONF.get("include", [])))]
    main = ["-DPLAT_HOST", *b.opt_flags(), *b.no_ble_flags(), *["-DFM1B_BLE=1"] * b.BLE,
            *["-DFM1B_BLE_CENTRAL=1"] * (b.BLE and bool(b.CONF.get("ble_central"))), *["-DFM1B_WIFI=1"] * b.WIFI,
            *(f'-DAPP_VERSION="{b.VERSION}"',) * bool(b.VERSION), *inc]
    o2 = ["-DPLAT_HOST", *b.no_ble_flags(), *inc, *b.CONF.get("o2_cflags", []),
          *[x for h in b.CONF.get("o2_include", []) for x in ("-include", str(b.APP / h))]]
    a.out.write_text(json.dumps({"main_src": str(b.SRC / "host" / "plat_host.c"), "main_flags": main,
                                 "o2_files": [str(f) for f in b.o2_files()], "o2_flags": o2,
                                 "fm1_base": str(b.SRC)}, indent=1))
    print(f"emu_flags: {a.out}")
    return 0


b.build_host = plan
sys.argv = [str(base / "tools" / "build.py"), str(a.app), "--host"]
sys.exit(b.main())

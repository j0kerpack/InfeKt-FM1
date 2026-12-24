#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""glo_lines_cmp.py OLD_HOST NEW_HOST: (1.27.32, the GLO menu tidied) every GLO line a player reaches in OLD_HOST is
reached in NEW_HOST too and edits the same setting. Each host simulator's "rdtree" lists GLO's pages and lines (name,
the line's code g, the page it opens, its value as booted); the lines reached from the first page through the lines
that open pages are compared by name (the renamed ones by RENAME): each old line must be there once, with the same
value as booted and the same kind (a page, a value, an action). The setting a line edits is its code's handler
(gv_get / gv_set / glo_rec take g), which the tidy did not touch: a line found by name with the same value and kind is
the same setting; its code may differ (new codes went in before the later ones). Prints the old and new paths of
the lines that moved and the new lines; exit status 1 on a missing or changed line."""
import subprocess
import sys
import tempfile
from pathlib import Path

RENAME = {"CLK OFFSET": "OFFSET", "CLK LOCK": "LOCK", "MIDI CC": "CC LIST"}   # (the old name -> the new)


def tree(host):
    with tempfile.TemporaryDirectory() as d:
        Path(d, "t.txt").write_text("wait 1500\nrdtree\n")
        out = subprocess.run([host, str(Path(d, "t.txt")), d], capture_output=True, text=True).stdout
    glo = {}
    for ln in out.splitlines():
        w = ln.split()
        if len(w) > 3 and w[0] == "rdtree" and w[1] == "glo":
            pg, i = int(w[2]), int(w[3])
            rest = ln.split(f"glo {pg} {i} ", 1)[1]
            name, tail = rest.rsplit(" g ", 1)
            t = tail.split()
            glo.setdefault(pg, []).append((name, int(t[0]), int(t[2]), int(t[4])))
    return glo


def reach(glo):
    """name -> (path of names, opens a page, value); BACK left out"""
    out, seen, todo = {}, {0}, [(0, [])]
    while todo:
        pg, path = todo.pop(0)
        for name, g, opens, val in glo.get(pg, []):
            if name == "BACK":
                continue
            key = name.split(" ")[0] + " (version)" if pg and name.startswith("INFEKT-FM1 ") else name   # (ABOUT's
                                     # first line: the version, which differs by design)
            while key in out:
                key += "'"           # (the same name on two pages: IN, OUT, MODE; kept apart by their order)
            out[key] = (path + [name], opens != 0, val)
            if opens and opens not in seen:
                seen.add(opens)
                todo.append((opens, path + [name]))
    return out


def main():
    old, new = reach(tree(sys.argv[1])), reach(tree(sys.argv[2]))
    bad = moved = 0
    used = set()
    for name, (path, opens, val) in old.items():
        n = name
        for a, b in RENAME.items():
            if name.rstrip("'") == a and not opens:
                n = b + name[len(a):]
        if n not in new:
            # (MIDI CC: the list's line in old, CC LIST now; MIDI CC is the new page's line)
            print(f"MISSING {name} (old {' > '.join(path)})")
            bad += 1
            continue
        npath, nopens, nval = new[n]
        used.add(n)
        if nopens != opens or nval != val:
            print(f"CHANGED {name}: old {' > '.join(path)} value {val}, new {' > '.join(npath)} value {nval}")
            bad += 1
        elif npath[:-1] != path[:-1] or n != name:
            print(f"moved   {name}: {' > '.join(path)}  ->  {' > '.join(npath)}")
            moved += 1
    for n, (npath, nopens, nval) in new.items():
        if n not in used:
            print(f"new     {n}: {' > '.join(npath)} ({'a page' if nopens else 'a line'})")
    print(f"{'FAIL' if bad else 'ok'}: {len(old)} old lines, {len(new)} new, {moved} moved, {bad} missing or changed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())

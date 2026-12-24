#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-only
# Copyright (C) 2026 J0KERPACK
"""mk_splash.py: a 240 x 240 boot image in the firmware's "IKSP" form (cleaner/fm1/splash.c), from a picture.

(1.19.63: the firmware draws only its built-in logo, splash_logo.h made by --header; no upload.)

The picture is scaled to fit the width (or --width), composited over the splash background (--bg, default the
firmware's APP_SPLASH_BG, app.h), placed at --y (default: centred), quantised to --colors colours (at most 64) without
dithering, and written as
  --out FILE.iksp      the stream alone (as an upload of 1.19.62 and before stored it at 0xF7000; 1.19.63 took the
                       upload out: emu_splash.sh puts one into the emulator's flash, an old unit's leftover)
  --header FILE.h      the stream as a C array (const, the firmware's built-in logo: splash_logo.h)
  --png FILE.png       the picture as the firmware draws it (decoded back from the stream, RGB565)
The source: a picture file, or --page HTML: the web page's own logo (<img class="logo" ... src="data:image/...">).

The stream (splash.c's header comment): "IKSP", version 1, k (the bits of a colour's index), ncol, 0, w and h (240,
240: u16 LE), len (u32 LE: the runs' bytes), the palette (ncol RGB565 values, high byte first: the panel's order, as
the canvas holds them), the runs in raster order (a byte r << k | index; r = rmax = 255 >> k: the run rmax + 1 + the
next byte, else r + 1), then the CRC-32 (zlib) of all before it. No byte pair "AT" at 0xF06 of a 4 KiB sector of the
stream (the update loader's record): a run that would put one there is split (the uploader of 1.19.62 and before
refused such a chunk; kept so that an --out file is one an old firmware took).
Deterministic: the same picture and options give the same bytes (Pillow's median cut, no dithering).

(1.27.24) --reds N (1 or 2, the owner's 8-colour logo with --reds 2 --colors 8): the palette made in parts instead of
the median cut: red pixels (r > 70 and r > 1.7 max(g, b)) -> N colours (2: the per-channel median of those with
r > 150 and of those with r <= 150; 1: the median of all), the background (not red, within a summed absolute
difference of 24 of --bg) -> the background colour, every other pixel -> the colours left (--colors - N - 1) by a
deterministic k-means (no random seed: its start the pixels at even quantiles of their brightness, 30 rounds)."""
import argparse
import base64
import io
import re
import struct
import sys
import zlib
from pathlib import Path

from PIL import Image

W = H = 240


def rgb565(c):
    r, g, b = c[:3]
    return (r >> 3) << 11 | (g >> 2) << 5 | b >> 3


def from565(v):
    r, g, b = v >> 11 & 31, v >> 5 & 63, v & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def page_logo(path):
    s = Path(path).read_text(encoding="utf-8")
    m = re.search(r'<img class="logo"[^>]*src="data:image/[a-z]+;base64,([^"]+)"', s)
    if not m:
        raise SystemExit(f"mk_splash: no <img class=\"logo\" ... src=\"data:...\"> in {path}")
    return Image.open(io.BytesIO(base64.b64decode(m.group(1))))


def app_bg(app_h):
    m = re.search(r"#define APP_SPLASH_BG RGB\((\d+), *(\d+), *(\d+)\)", Path(app_h).read_text())
    return tuple(int(x) for x in m.groups()) if m else (0, 0, 0)


def compose(src, bg, width, y, colors, reds=0):
    """-> (palette as RGB565 values, a 240 x 240 list of indices)"""
    src = src.convert("RGBA")
    h = max(1, round(src.height * width / src.width))
    src = src.resize((width, h), Image.LANCZOS)
    canvas = Image.new("RGBA", (W, H), bg + (255,))
    x0 = (W - width) // 2
    y0 = (H - h) // 2 if y is None else y
    canvas.alpha_composite(src, (x0, y0))
    rgb = canvas.convert("RGB")
    # RGB565 first (what the panel can show), then the palette from it: no colour the panel would merge twice
    raw = rgb.tobytes()
    rgb = Image.frombytes("RGB", rgb.size, bytes(b for i in range(0, len(raw), 3) for b in from565(rgb565(raw[i:i + 3]))))
    if reds:
        pal565, idx = parts(rgb, bg, reds, colors)
        return pal565, idx, (x0, y0, width, h)
    q = rgb.quantize(colors=colors, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    pal = q.getpalette()[:3 * colors]
    qi = q.tobytes()
    used = sorted(set(qi))
    remap = {old: new for new, old in enumerate(used)}
    pal565 = [rgb565(pal[3 * i:3 * i + 3]) for i in used]
    # the background's own colour exactly (the area around the picture, the firmware's fill)
    bgi = remap[q.getpixel((0, 0))]
    pal565[bgi] = rgb565(bg)
    idx = [remap[v] for v in qi]
    return pal565, idx, (x0, y0, width, h)


def kmeans(px, n, rounds=30):
    """-> n centres (RGB) of px (a list of RGB tuples), deterministic"""
    order = sorted(set(px), key=lambda c: (c[0] * 299 + c[1] * 587 + c[2] * 114, c))
    cen = [order[min(len(order) - 1, (2 * i + 1) * len(order) // (2 * n))] for i in range(n)]
    cnt = {}
    for c in px:
        cnt[c] = cnt.get(c, 0) + 1
    for _ in range(rounds):
        acc = [[0, 0, 0, 0] for _ in range(n)]
        for c, m in cnt.items():
            j = min(range(n), key=lambda i: sum((c[t] - cen[i][t]) ** 2 for t in range(3)))
            a = acc[j]
            a[0] += c[0] * m; a[1] += c[1] * m; a[2] += c[2] * m; a[3] += m
        new = [tuple(round(a[t] / a[3]) for t in range(3)) if a[3] else cen[i] for i, a in enumerate(acc)]
        if new == cen:
            break
        cen = new
    return cen


def median(px):
    return tuple(sorted(c[t] for c in px)[len(px) // 2] for t in range(3))


def parts(rgb, bg, reds, colors):
    """(1.27.24) --reds: -> (palette as RGB565 values, indices); the background index 0, the reds 1.., the rest after"""
    raw = rgb.tobytes()
    px = [tuple(raw[i:i + 3]) for i in range(0, len(raw), 3)]
    red = lambda c: c[0] > 70 and c[0] > 1.7 * max(c[1], c[2])
    near = lambda c: sum(abs(c[t] - bg[t]) for t in range(3)) <= 24
    rp = [c for c in px if red(c)]
    groups = [[c for c in rp if c[0] > 150], [c for c in rp if c[0] <= 150]] if reds == 2 else [rp]
    rcol = [median(g) for g in groups if g]
    other = [c for c in px if not red(c) and not near(c)]
    gcol = kmeans(other, colors - 1 - len(rcol))
    pal = [tuple(bg)] + rcol + gcol
    def pick(c):
        if red(c):
            if len(rcol) == 2:
                return 1 if c[0] > 150 else 2
            return 1
        if near(c):
            return 0
        return 1 + len(rcol) + min(range(len(gcol)), key=lambda i: sum((c[t] - gcol[i][t]) ** 2 for t in range(3)))
    memo = {}
    idx = [memo[c] if c in memo else memo.setdefault(c, pick(c)) for c in px]
    return [rgb565(c) for c in pal], idx


def runs(idx, k, splits=()):
    """-> the runs' bytes; splits: pixel positions where a run is cut (a new token begins there)"""
    rmax = 255 >> k
    out, i, n = bytearray(), 0, len(idx)
    cut = set(splits)
    while i < n:
        c, j = idx[i], i + 1
        lim = i + rmax + 1 + 255
        while j < n and j < lim and idx[j] == c and j not in cut:
            j += 1
        r = j - i
        if r >= rmax + 1:
            out.append(rmax << k | c)
            out.append(r - rmax - 1)
        else:
            out.append((r - 1) << k | c)
        i = j
    return bytes(out)


def token_starts(idx, k, splits=()):
    """-> for each byte of runs(): the pixel its token starts at"""
    rmax = 255 >> k
    pos, i, n, cut = [], 0, len(idx), set(splits)
    while i < n:
        c, j = idx[i], i + 1
        lim = i + rmax + 1 + 255
        while j < n and j < lim and idx[j] == c and j not in cut:
            j += 1
        pos.append(i)
        if j - i >= rmax + 1:
            pos.append(i)
        i = j
    return pos


def stream(pal, idx, k, splits=()):
    body = runs(idx, k, splits)
    head = b"IKSP" + bytes([1, k, len(pal), 0]) + struct.pack("<HHI", W, H, len(body))
    s = head + b"".join(struct.pack(">H", v) for v in pal) + body
    return s + struct.pack("<I", zlib.crc32(s) & 0xFFFFFFFF), len(head) + 2 * len(pal)


def make(pal, idx):
    k = max(1, (len(pal) - 1).bit_length())
    splits = []
    for _ in range(64):
        s, at = stream(pal, idx, k, splits)
        bad = [o for o in range(0xF06, len(s) - 1, 0x1000) if s[o:o + 2] == b"AT"]
        if not bad:
            return s, k
        starts = token_starts(idx, k, splits)
        o = bad[0] - at                          # (the byte in the runs; its token's pixel, cut one further)
        splits.append(starts[max(0, min(o, len(starts) - 1))] + 1)
    raise SystemExit("mk_splash: could not keep \"AT\" off 0xF06")


def decode(s):
    """-> the 240 x 240 RGB565 values as splash.c draws them (and checks the stream as splash.c does)"""
    assert s[:4] == b"IKSP" and zlib.crc32(s) & 0xFFFFFFFF == 0x2144DF1C, "header or CRC"
    k, ncol = s[5], s[6]
    w, h, n = struct.unpack_from("<HHI", s, 8)
    assert (w, h) == (W, H) and k <= 6 and ncol <= 64 and len(s) == 16 + 2 * ncol + n + 4
    pal = [struct.unpack_from(">H", s, 16 + 2 * i)[0] for i in range(ncol)]
    p, out, rmax = 16 + 2 * ncol, [], 255 >> k
    while len(out) < W * H:
        v = s[p]; p += 1
        r = (v >> k) + 1
        if r == rmax + 1:
            r += s[p]; p += 1
        out += [pal[v & ((1 << k) - 1)]] * r
    assert len(out) == W * H and p == 16 + 2 * ncol + n, "runs"
    return out


def header_c(s, name, note):
    lines = [f"/* {note} */", f"#define {name}_K {s[5]}u                /* (the bits of a colour's index) */",
             f"#define {name}_NCOL {s[6]}u            /* (its colours) */",
             f"static const uint8_t {name}[{len(s)}] = {{"]
    for i in range(0, len(s), 24):
        lines.append("    " + ", ".join(f"0x{b:02X}" for b in s[i:i + 24]) + ",")
    lines.append("};")
    return "\n".join(lines) + "\n"


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("picture", nargs="?", help="the source picture (any Pillow reads)")
    ap.add_argument("--page", help="take the logo from this HTML page (<img class=\"logo\" src=\"data:...\">)")
    ap.add_argument("--bg", help="background R,G,B (default: app.h's APP_SPLASH_BG)")
    ap.add_argument("--app-h", default=str(Path(__file__).resolve().parents[2] / "fm1" / "app.h"))
    ap.add_argument("--width", type=int, default=W)
    ap.add_argument("--y", type=int, default=None, help="the picture's top row (default: centred)")
    ap.add_argument("--colors", type=int, default=16)
    ap.add_argument("--reds", type=int, default=0, help="(1.27.24) 1 or 2: the palette in parts (the reds, the "
                    "background, k-means for the rest) instead of the median cut")
    ap.add_argument("--out"); ap.add_argument("--header"); ap.add_argument("--png")
    ap.add_argument("--name", default="BI_LOGO", help="the C array's name (--header)")
    a = ap.parse_args()
    if not (a.picture or a.page):
        ap.error("a picture or --page")
    if not 2 <= a.colors <= 64:
        ap.error("--colors 2..64")
    src = page_logo(a.page) if a.page else Image.open(a.picture)
    bg = tuple(int(x) for x in a.bg.split(",")) if a.bg else app_bg(a.app_h)
    if a.reds and not (1 <= a.reds <= 2 and a.colors >= a.reds + 2):
        ap.error("--reds 1..2, --colors at least --reds + 2")
    pal, idx, box = compose(src, bg, min(a.width, W), a.y, a.colors, a.reds)
    s, k = make(pal, idx)
    px = decode(s)
    what = Path(a.page or a.picture).name
    print(f"mk_splash: {what} {src.width}x{src.height} -> {box[2]}x{box[3]} at {box[0]},{box[1]} on "
          f"RGB{bg}; {len(pal)} colours (k {k}); stream {len(s)} B (runs {len(s) - 20 - 2 * len(pal)} B)")
    if a.out:
        Path(a.out).write_bytes(s)
    if a.header:
        args = " ".join(x for x in sys.argv[1:] if not x.startswith("--header") and x != a.header and
                        not (a.png and x in ("--png", a.png)))
        note = (f"generated by python3 cleaner/tools/splash/mk_splash.py {args} --header {a.header} (the whole command) from {what} ({src.width}x"
                f"{src.height}, scaled to {box[2]}x{box[3]} at {box[0]},{box[1]}), {len(pal)} colours, on RGB{bg}: the "
                f"IKSP stream (splash.c), {len(s)} B. Do not edit; make it again")
        Path(a.header).write_text(header_c(s, a.name, note))
    if a.png:
        im = Image.new("RGB", (W, H))
        im.frombytes(bytes(b for v in px for b in from565(v)))
        im.save(a.png)
    return 0


if __name__ == "__main__":
    sys.exit(main())

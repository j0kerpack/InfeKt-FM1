// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 J0KERPACK
// bake.mjs EMU.wasm IN.bin OUT.bin [--after-boot] [--ms MS]: the web emulator's flash image (format FM1E, below) for
// make_emu.py, checked against the module that will run it (docs/web-emulator.md).
//   IN.bin    the flash to carry over: an FM1E image (make_emu.py extract: a published page's emuflash.bin)
//   default   OUT is IN's objects and sectors unchanged, once the module has booted from them and run MS (default
//             6000) device milliseconds: what that first boot wrote is listed. A boot that writes the store (a
//             migration, an update's one-time switch) or a data sector outside PLAT_XDATA0 fails: such a write would
//             happen again at every "Switch on" of the page; bake the state after it instead (--after-boot)
//   --after-boot  OUT is the state after that boot: every store object saved, every data sector not erased, but
//             PLAT_XDATA0's (0x93000 .. 0x96FFF: the sampled hat's object, which the app on the host platform writes
//             itself at every boot, app.c hx_host; on a device the update writes it)
// FM1E (little-endian): "FM1E", i32 objects N, N times (i32 length, -1 none; its bytes), i32 sectors S, S times
// (i32 k; 4096 bytes: the data area's sector k, at flash offset 0x93000 + k * 4096). The page's worklet reads it
// (EmuProc.image) into emu_store / emu_data before emu_boot.
import fs from "fs";
import { load, image } from "./emu_script.mjs";

const args = process.argv.slice(2), flag = (f) => { const i = args.indexOf(f); if (i < 0) return null; args.splice(i, 1); return true; };
const after = flag("--after-boot");
const mi = args.indexOf("--ms"), MS = mi >= 0 ? +args.splice(mi, 2)[1] : 6000;
const [wasm, inp, out] = args;
if (!out) { console.error("usage: bake.mjs EMU.wasm IN.bin OUT.bin [--after-boot] [--ms MS]"); process.exit(2); }
const BASE = 0x93000, XD0 = [0x93000, 0x97000], hex = (v) => "0x" + v.toString(16);

const X = await load(wasm, null), IN = fs.readFileSync(inp);
image(X, IN);
const NOBJ = X.emu_nobj(), data = () => new Uint8Array(X.memory.buffer, X.emu_data(), X.emu_data_len());
const obj = (o) => { const n = X.emu_store_len(o); return n < 0 ? null : new Uint8Array(X.memory.buffer, X.emu_store(o), n).slice(); };
const o0 = [...Array(NOBJ).keys()].map(obj), d0 = data().slice();
X.emu_boot();
for (let t = 0; t < MS; t += 50) X.emu_run_ms(50);
const d1 = data(), nsec = d1.length / 4096, changed = [], objw = [];
for (let s = 0; s < nsec; s++) {
  let c = 0;
  for (let i = s * 4096; i < s * 4096 + 4096; i++) if (d0[i] !== d1[i]) c++;
  if (c) changed.push(s);
}
for (let o = 0; o < NOBJ; o++) { const a = o0[o], b = obj(o); if (String(a) !== String(b)) objw.push(o); }
const inXd0 = (s) => BASE + s * 4096 >= XD0[0] && BASE + s * 4096 < XD0[1];
console.log(`bake: booted ${MS} ms from ${inp}: store writes ${X.emu_store_writes()}, objects changed [${objw}], ` +
            `data sectors changed [${changed.map((s) => hex(BASE + s * 4096))}]`);

let res;
if (!after) {
  const bad = changed.filter((s) => !inXd0(s));
  if (objw.length || bad.length) {
    console.error("bake: the first boot writes the flash (above): every Switch on would do it again; use --after-boot");
    process.exit(1);
  }
  res = IN;                               // (carried over as it was)
} else {
  const parts = [Buffer.from("FM1E"), Buffer.alloc(4)];
  parts[1].writeInt32LE(NOBJ);
  for (let o = 0; o < NOBJ; o++) {
    const b = obj(o), h = Buffer.alloc(4);
    h.writeInt32LE(b ? b.length : -1);
    parts.push(h);
    if (b) parts.push(Buffer.from(b));
  }
  const secs = [];
  for (let s = 0; s < nsec; s++) if (!inXd0(s) && d1.subarray(s * 4096, s * 4096 + 4096).some((v) => v !== 0xFF)) secs.push(s);
  const h = Buffer.alloc(4);
  h.writeInt32LE(secs.length);
  parts.push(h);
  for (const s of secs) { const k = Buffer.alloc(4); k.writeInt32LE(s); parts.push(k, Buffer.from(d1.subarray(s * 4096, s * 4096 + 4096))); }
  res = Buffer.concat(parts);
}
fs.writeFileSync(out, res);
// what the image holds
{
  const dv = new DataView(res.buffer, res.byteOffset, res.byteLength);
  let i = 8, objs = [];
  for (let o = 0; o < dv.getInt32(4, true); o++) { const n = dv.getInt32(i, true); i += 4; if (n >= 0) objs.push(`${o}:${n}`), i += Math.max(n, 0); }
  const ns = dv.getInt32(i, true), ks = [];
  i += 4;
  for (let s = 0; s < ns; s++) { ks.push(hex(BASE + dv.getInt32(i, true) * 4096)); i += 4100; }
  console.log(`bake: ${out} ${res.length} B (${after ? "the state after the boot" : "carried over"}): objects [${objs}], ` +
              `sectors ${ns} [${ks}]`);
}

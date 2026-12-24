// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 J0KERPACK
// test_emu_node.mjs EMU.wasm FLASH.bin: the web emulator's module under node (docs/web-emulator.md): it has the page's
// exports and no imports; it boots from the baked flash; the screen is drawn (blits, lit pixels); emu_render gives
// audio, silent at rest, not silent with a key held (peak, RMS); a chord; the same run twice gives the same output hash
// (deterministic); emu_run_ms's count; and the render's speed on this machine (real-time factor, idle and a chord of
// four keys: node's, not a browser's). Prints "emu node: all ok" or FAIL lines (exit 1).
import { performance } from "node:perf_hooks";
import fs from "node:fs";
import { load } from "./emu_script.mjs";

const [wasm, flash] = process.argv.slice(2);
if (!wasm || !flash) { console.error("usage: test_emu_node.mjs EMU.wasm FLASH.bin"); process.exit(2); }
let fails = 0;
const ok = (c, what) => { if (!c) { fails++; console.log("FAIL " + what); } return c; };
const NEED = ["memory", "emu_out_l", "emu_out_r", "emu_render", "emu_run_ms", "emu_hash", "emu_blocks", "emu_hash_reset",
  "emu_boot", "emu_buttons", "emu_key", "emu_enc", "emu_master", "emu_midi", "emu_sx_buf", "emu_sysex", "emu_fb",
  "emu_blits", "emu_lights", "emu_now", "emu_data", "emu_data_len", "emu_store", "emu_store_len", "emu_store_set_len",
  "emu_nobj", "emu_store_max", "emu_store_writes"];
const mod = new WebAssembly.Module(fs.readFileSync(wasm));
ok(WebAssembly.Module.imports(mod).length === 0, "imports: " + JSON.stringify(WebAssembly.Module.imports(mod)));
const ex = WebAssembly.Module.exports(mod).map((e) => e.name);
ok(NEED.every((n) => ex.includes(n)), "exports missing: " + NEED.filter((n) => !ex.includes(n)));

const render = (X, n) => {                // n frames through emu_render in the worklet's 128s: peak, RMS
  let pk = 0, e = 0;
  for (let o = 0; o < n; o += 128) {
    X.emu_render(128);
    for (const p of [X.emu_out_l(), X.emu_out_r()])
      for (const v of new Float32Array(X.memory.buffer, p, 128)) { pk = Math.max(pk, Math.abs(v)); e += v * v; }
  }
  return { pk, rms: Math.sqrt(e / (2 * n)) };
};
const db = (v) => (20 * Math.log10(Math.max(v, 1e-12))).toFixed(1) + " dBFS";
async function scenario() {               // boot, rest, a key, a chord: the hash and the figures
  const X = await load(wasm, flash), r = {};
  X.emu_boot();
  render(X, 44100 * 3);
  const fb = new Uint16Array(X.memory.buffer, X.emu_fb(), 57600);
  r.blits = X.emu_blits();
  r.lit = new Set(fb).size;            // (the colours on the screen)
  X.emu_hash_reset();
  r.rest = render(X, 44100);
  X.emu_key(12, 100);
  r.key = render(X, 44100);
  X.emu_key(12, 0);
  render(X, 44100);
  for (const k of [0, 4, 7, 11]) X.emu_key(k, 100);
  r.chord = render(X, 44100);
  for (const k of [0, 4, 7, 11]) X.emu_key(k, 0);
  render(X, 44100);
  r.hash = X.emu_hash() >>> 0;
  r.blocks = X.emu_blocks();
  r.now = X.emu_now();
  r.writes = X.emu_store_writes();
  return { X, r };
}
const { X, r } = await scenario(), { r: r2 } = await scenario();
console.log(`  boot: ${r.blits} blits, ${r.lit} colours; store writes ${r.writes}`);
console.log(`  rest ${db(r.rest.pk)}; key F4 vel 100 peak ${db(r.key.pk)} RMS ${db(r.key.rms)}; chord of 4 peak ${db(r.chord.pk)} RMS ${db(r.chord.rms)}`);
console.log(`  hash ${r.hash.toString(16)} / ${r2.hash.toString(16)} over ${r.blocks} blocks (${r.now} ms)`);
ok(r.blits > 0 && r.lit > 8, "the screen is not drawn");
ok(r.rest.pk === 0, "not silent at rest: " + r.rest.pk);
ok(r.key.pk > 1e-3, "a key gives no sound: " + r.key.pk);
ok(r.chord.rms > r.key.rms * 0.5, "the chord is quieter than expected");
ok(r.hash === r2.hash && r.blocks === r2.blocks, "two runs differ");
ok(Math.abs(r.blocks - 5 * 44100 / 128) < 4, "blocks " + r.blocks);   // (5 s since the reset, the ring's rest)
// emu_run_ms: the frames made (and left over), then dropped
X.emu_render(100);
const left = X.emu_run_ms(0), made = X.emu_run_ms(29), none = X.emu_run_ms(0);
ok(left === 28 && (made === 1280 || made === 1152) && none === 0, `emu_run_ms ${left} ${made} ${none}`);
// speed: the module's render on this machine (node), seconds of audio a second
for (const [name, keys] of [["idle", []], ["chord of 4", [0, 4, 7, 11]]]) {
  for (const k of keys) X.emu_key(k, 100);
  render(X, 4410);
  const t0 = performance.now();
  render(X, 44100 * 2);
  const dt = performance.now() - t0;
  for (const k of keys) X.emu_key(k, 0);
  render(X, 44100);
  console.log(`  speed ${name}: ${(dt / 20).toFixed(1)} % of real time (node)`);
}
console.log(fails ? `emu node: ${fails} failed` : "emu node: all ok");
process.exit(fails ? 1 : 0);

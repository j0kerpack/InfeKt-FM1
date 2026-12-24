// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 J0KERPACK
// emu_script.mjs EMU.wasm FLASH.bin|- SCRIPT [OUTDIR]: a host simulator script (fm1-base host/plat_host.c's commands,
// the subset below, with their timing) run on the web emulator's module, for the null test against the host simulator
// (null_host.sh, docs/web-emulator.md). Commands:
//   wait MS | press BTN | release BTN | tap BTN | key K down|up [VEL] | tapkey K [VEL] | turn ENC N [MS] | master N
//   midi B0 B1 B2 (USB) | ohreset | ohkeep N (prints "  ohkeep N HASH (BLOCKS blocks)" as hostcmd.c) | shot FILE.png
//   (OUTDIR, default .) | peak (prints the output's peak since the last "peak")
// The module boots before the first line, as the host simulator does; the flash image (make_emu.py's FM1E, or "-":
// erased) is written before.
import fs from "fs";
import zlib from "zlib";

export async function load(wasm, flash) {
  const { instance } = await WebAssembly.instantiate(fs.readFileSync(wasm), {});
  const X = instance.exports;
  if (flash) image(X, fs.readFileSync(flash));
  return X;
}
export function image(X, b) {             // as the page's worklet (EmuProc.image)
  const dv = new DataView(b.buffer, b.byteOffset, b.byteLength), mem = new Uint8Array(X.memory.buffer);
  if (b.subarray(0, 4).toString() !== "FM1E") throw new Error("not an FM1E image");
  let i = 4;
  const n = dv.getInt32(i, true); i += 4;
  for (let o = 0; o < n; o++) {
    const len = dv.getInt32(i, true); i += 4;
    if (len > 0 && o < X.emu_nobj()) { mem.set(b.subarray(i, i + len), X.emu_store(o)); X.emu_store_set_len(o, len); }
    if (len > 0) i += len;
  }
  const ns = dv.getInt32(i, true), dp = X.emu_data(); i += 4;
  for (let s = 0; s < ns; s++) { const k = dv.getInt32(i, true); i += 4; mem.set(b.subarray(i, i + 4096), dp + k * 4096); i += 4096; }
}
export function png(X, path) {            // the screen (RGB565, bytes swapped) as a PNG
  const fb = new Uint16Array(X.memory.buffer, X.emu_fb(), 57600), raw = Buffer.alloc(240 * 721);
  for (let y = 0; y < 240; y++)
    for (let x = 0; x < 240; x++) {
      const v = fb[y * 240 + x], c = ((v & 255) << 8) | (v >> 8), r = (c >> 11) & 31, g = (c >> 5) & 63, b = c & 31, o = y * 721 + 1 + x * 3;
      raw[o] = r << 3 | r >> 2; raw[o + 1] = g << 2 | g >> 4; raw[o + 2] = b << 3 | b >> 2;
    }
  const T = new Int32Array(256).map((_, n) => { let c = n; for (let k = 0; k < 8; k++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1; return c; });
  const crc = (d) => { let c = -1; for (const x of d) c = T[(c ^ x) & 255] ^ (c >>> 8); return (c ^ -1) >>> 0; };
  const chunk = (t, d) => { const l = Buffer.alloc(4), e = Buffer.alloc(4), td = Buffer.concat([Buffer.from(t), d]); l.writeUInt32BE(d.length); e.writeUInt32BE(crc(td)); return Buffer.concat([l, td, e]); };
  const ih = Buffer.alloc(13); ih.writeUInt32BE(240, 0); ih.writeUInt32BE(240, 4); ih[8] = 8; ih[9] = 2;
  fs.writeFileSync(path, Buffer.concat([Buffer.from([137, 80, 78, 71, 13, 10, 26, 10]), chunk("IHDR", ih),
    chunk("IDAT", zlib.deflateSync(raw)), chunk("IEND", Buffer.alloc(0))]));
}
export const BTN = ["FX", "SEL", "ENV", "LFO", "EDIT", "GLO", "HOME", "SAVE", "ARP", "SEQ", "PLAY", "REC", "OCT-", "OCT+"];
export const ENC = ["SELECT", "ALGO", "PRESET", "K1", "K2", "K3", "K4"];
const WHITE = [0, 2, 4, 6, 7, 9, 11, 12, 14, 16, 18, 19, 21, 23, 24, 26], BLACK = [1, 3, 5, 8, 10, 13, 15, 17, 20, 22, 25];
const keyOf = (s) => s[0] === "w" ? WHITE[+s.slice(1)] : s[0] === "b" ? BLACK[+s.slice(1)] : +s;

export function run(X, script, out = ".", log = console.log) {
  let btn = 0, peak = 0;
  const ms = (n) => {                     // n device milliseconds (plat_host.c run_ms; the audio made meanwhile dropped)
    for (; n > 0; n -= 50) X.emu_run_ms(Math.min(50, n));
  };
  for (const raw of script.split("\n")) {
    const w = raw.trim().split(/\s+/);
    if (!w[0] || w[0][0] === "#") continue;
    const [cmd, a, b, c] = w;
    if (cmd === "wait") ms(+a);
    else if (cmd === "press" || cmd === "release" || cmd === "tap") {
      const i = BTN.indexOf(a);
      if (i < 0) throw new Error("no button " + a);
      if (cmd !== "release") btn |= 1 << i;
      X.emu_buttons(btn);
      if (cmd === "tap") ms(40);
      if (cmd !== "press") btn &= ~(1 << i);
      X.emu_buttons(btn);
      ms(cmd === "tap" ? 40 : 2);
    } else if (cmd === "key" || cmd === "tapkey") {
      const k = keyOf(a), down = cmd === "tapkey" || b === "down", vel = +(cmd === "tapkey" ? b : c) || 100;
      X.emu_key(k, down ? vel : 0);
      if (cmd === "tapkey") { ms(60); X.emu_key(k, 0); ms(30); } else ms(2);
    } else if (cmd === "turn") {
      const e = ENC.indexOf(a), s = +b > 0 ? 1 : -1, gap = c ? +c : 80;
      if (e < 0) throw new Error("no encoder " + a);
      for (let n = +b; n; n -= s) { X.emu_enc(e, s); ms(gap); }
    } else if (cmd === "master") { X.emu_master(+a); ms(40); }
    else if (cmd === "midi") {
      const [s0, d1, d2] = [a, b, c].map((x) => parseInt(x || "0", 16));
      X.emu_midi((s0 >> 4) | s0 << 8 | d1 << 16 | d2 << 24);
      ms(2);
    } else if (cmd === "ohreset") X.emu_hash_reset();
    else if (cmd === "ohkeep") log(`  ohkeep ${a} ${(X.emu_hash() >>> 0).toString(16).padStart(8, "0")} (${X.emu_blocks()} blocks)`);
    else if (cmd === "shot") png(X, `${out}/${a}`);
    else if (cmd === "render") {          // render N: N frames through emu_render (as the page takes them), their peak
      for (let n = +a; n > 0; n -= 128) {
        const m = Math.min(128, n);
        X.emu_render(m);
        for (const p of [X.emu_out_l(), X.emu_out_r()])
          for (const v of new Float32Array(X.memory.buffer, p, m)) peak = Math.max(peak, Math.abs(v));
      }
    } else if (cmd === "peak") { log(`  peak ${peak.toFixed(6)}`); peak = 0; }
    else throw new Error("emu_script: unknown command " + cmd);
  }
}

if (import.meta.url === `file://${process.argv[1]}`) {
  const [wasm, flash, script, out] = process.argv.slice(2);
  const X = await load(wasm, flash === "-" ? null : flash);
  X.emu_boot();
  run(X, fs.readFileSync(script, "utf8"), out || ".");
}

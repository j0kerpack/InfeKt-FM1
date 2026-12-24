// SPDX-License-Identifier: GPL-3.0-only
// Copyright (C) 2026 J0KERPACK
// test_emulator.mjs EMULATOR.html [OLD.html] [--shots DIR] [--version X.Y.Z]: the web emulator's page (make_emu.py;
// docs/web-emulator.md) in Chromium (Playwright from the working directory's node_modules or the global ones), served
// over http from a local server (as the site serves it):
//   "Switch on" starts it (the overlay gone, window.emu there); the screen (the page's canvas) shows HOME as the module
//   draws it: its title band (the patch's name) equal to a reference run of the page's own module and flash on the
//   main thread (booted, 3 s); GLO > ABOUT (GLO, SELECT 14 detents by the mouse wheel, REC): the version's line equal to
//   the reference's (the module's own ABOUT line, APP_NAME and its version; done first, before the other input);
//   a key clicked (the mouse held on F4) gives sound (the page's status: its peak); PRESET turned by the wheel changes
//   the patch (the title band), K1 dragged changes the screen, a button (ARP) changes the screen and lights; no console
//   errors. The page's own load figure (its "st" message: the worklet's render time over the audio's) idle and with a
//   chord of four computer keys (A D G J: F3 A3 C4 E4), averaged over 4 s each (coarse: the worklet times with
//   Date.now), and the module's speed measured on the main thread (BENCH); with OLD.html the same figures for it.
//   --shots DIR: the running page at deviceScaleFactor 2 on HOME and on the version page (DIR/emu-VERSION-home.png,
//   emu-VERSION-about.png). Prints "emulator: all ok" or FAIL lines (exit 1).
import { createRequire } from "node:module";
import http from "node:http";
import fs from "node:fs";
import path from "node:path";
const { chromium } = createRequire(process.cwd() + "/")("playwright");

const args = process.argv.slice(2), opt = (f) => { const i = args.indexOf(f); return i < 0 ? null : args.splice(i, 2)[1]; };
const shots = opt("--shots"), wantVer = opt("--version");
const [pageFile, oldFile] = args;
if (!pageFile) { console.error("usage: test_emulator.mjs EMULATOR.html [OLD.html] [--shots DIR] [--version X.Y.Z]"); process.exit(2); }
let fails = 0;
const ok = (c, what) => { if (!c) { fails++; console.log("FAIL " + what); } return c; };
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

function serve(files) {                   // name -> file: a local http server
  const srv = http.createServer((q, s) => {
    const f = files[decodeURIComponent(q.url.split("?")[0]).slice(1)];
    if (!f) { s.writeHead(404); s.end(); return; }
    s.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    s.end(fs.readFileSync(f));
  });
  return new Promise((r) => srv.listen(0, "127.0.0.1", () => r(srv)));
}

// the reference: the page's own module and flash run on the main thread (the worklet's image(), its 128-frame renders)
const REF = async ({ script }) => {
  const bytesOf = async (id) => {
    const bin = Uint8Array.from(atob(document.getElementById(id).textContent.trim()), (c) => c.charCodeAt(0));
    return new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
  };
  const [w, f] = await Promise.all([bytesOf("emuwasm"), bytesOf("emuflash")]);
  const X = (await WebAssembly.instantiate(w, {})).instance.exports, b = new Uint8Array(f);
  const dv = new DataView(f), mem = new Uint8Array(X.memory.buffer);
  let i = 4;
  const n = dv.getInt32(i, true); i += 4;
  for (let o = 0; o < n; o++) { const len = dv.getInt32(i, true); i += 4; if (len > 0) { mem.set(b.subarray(i, i + len), X.emu_store(o)); X.emu_store_set_len(o, len); i += len; } }
  const ns = dv.getInt32(i, true), dp = X.emu_data(); i += 4;
  for (let s = 0; s < ns; s++) { const k = dv.getInt32(i, true); i += 4; mem.set(b.subarray(i, i + 4096), dp + k * 4096); i += 4096; }
  X.emu_boot();
  const ms = (t) => { for (let k = Math.round(t * 44.1); k > 0; k -= 128) X.emu_render(128); };
  let btn = 0;
  for (const [op, a, c] of script) {
    if (op === "wait") ms(a);
    else if (op === "tap") { X.emu_buttons(btn | 1 << a); ms(80); X.emu_buttons(btn); ms(80); }
    else if (op === "turn") for (let k = 0; k < Math.abs(c); k++) { X.emu_enc(a, Math.sign(c)); ms(120); }
  }
  // the screen as the page paints it (its LUT): RGBA words
  const fb = new Uint16Array(X.memory.buffer, X.emu_fb(), 57600), out = [];
  for (let k = 0; k < 57600; k++) {
    const v = fb[k], cc = ((v & 0xFF) << 8) | (v >> 8), r = (cc >> 11) & 31, g = (cc >> 5) & 63, bb = cc & 31;
    out.push((0xFF000000 | (((bb << 3) | (bb >> 2)) << 16) | (((g << 2) | (g >> 4)) << 8) | ((r << 3) | (r >> 2))) >>> 0);
  }
  return out;
};
// the module's speed in this browser, measured on the main thread with performance.now (the worklet's own figure, the
// "st" message, times each render with Date.now there: whole milliseconds): booted from the page's flash, 3 s, then
// 4 s idle and 4 s of a chord of four keys (F3 A3 C4 E4, velocity 100), the render's share of the audio's time
const BENCH = async () => {
  const bytesOf = async (id) => {
    const bin = Uint8Array.from(atob(document.getElementById(id).textContent.trim()), (c) => c.charCodeAt(0));
    return new Response(new Blob([bin]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
  };
  const [w, f] = await Promise.all([bytesOf("emuwasm"), bytesOf("emuflash")]);
  const X = (await WebAssembly.instantiate(w, {})).instance.exports, b = new Uint8Array(f), dv = new DataView(f);
  const mem = new Uint8Array(X.memory.buffer);
  let i = 4;
  const n = dv.getInt32(i, true); i += 4;
  for (let o = 0; o < n; o++) { const len = dv.getInt32(i, true); i += 4; if (len > 0) { mem.set(b.subarray(i, i + len), X.emu_store(o)); X.emu_store_set_len(o, len); i += len; } }
  const ns = dv.getInt32(i, true), dp = X.emu_data(); i += 4;
  for (let s = 0; s < ns; s++) { const k = dv.getInt32(i, true); i += 4; mem.set(b.subarray(i, i + 4096), dp + k * 4096); i += 4096; }
  X.emu_boot();
  const run = (sec) => { const t0 = performance.now(); for (let k = Math.round(sec * 44100); k > 0; k -= 128) X.emu_render(128); return (performance.now() - t0) / (sec * 1000); };
  run(3);
  const idle = run(4);
  for (const k of [0, 4, 7, 11]) X.emu_key(k, 100);
  run(0.2);
  const chord = run(4);
  return { idle, chord };
};
const canvas = (p) => p.evaluate(() => Array.from(new Uint32Array(document.getElementById("lcd").getContext("2d").getImageData(0, 0, 240, 240).data.buffer)));
const band = (px, y0, y1) => px.slice(y0 * 240, y1 * 240);
const same = (a, b) => a.length === b.length && a.every((v, i) => v === b[i]);
const differs = (a, b) => a.filter((v, i) => v !== b[i]).length;

async function cpu(p, secs) {             // the page's load figure, averaged over the st messages of secs seconds
  const v = [];
  const t0 = Date.now();
  let last = await p.evaluate(() => window.emuStat);
  while (Date.now() - t0 < secs * 1000) {
    await sleep(200);
    const s = await p.evaluate(() => window.emuStat);
    if (s && s !== last && JSON.stringify(s) !== JSON.stringify(last)) { v.push(s); last = s; }
  }
  return { cpu: v.reduce((a, s) => a + s.cpu, 0) / Math.max(1, v.length), peak: Math.max(0, ...v.map((s) => s.peak)), n: v.length };
}
async function chordLoad(p) {
  for (const k of ["KeyA", "KeyD", "KeyG", "KeyJ"]) await p.keyboard.down(k);
  await sleep(800);
  const r = await cpu(p, 4);
  for (const k of ["KeyA", "KeyD", "KeyG", "KeyJ"]) await p.keyboard.up(k);
  await sleep(1500);
  return r;
}
async function start(browser, url, scale) {
  const p = await browser.newPage({ deviceScaleFactor: scale, viewport: { width: 1060, height: 900 } }), errs = [];
  p.dsf = scale;
  p.on("pageerror", (e) => errs.push(String(e)));
  p.on("console", (m) => { if (m.type() === "error") errs.push(m.text()); });
  await p.goto(url);
  await p.click("#power");
  await p.waitForFunction(() => window.emu && document.getElementById("on").hidden, null, { timeout: 20000 });
  await sleep(3500);
  return { p, errs };
}
const center = async (p, sel) => { const b = await p.locator(sel).boundingBox(); return [b.x + b.width / 2, b.y + b.height / 2]; };
async function wheel(p, sel, n) {         // n detents (40 CSS px a notch, the page's step: Chromium divides the wheel's
  const [x, y] = await center(p, sel);    // pixels by the device scale factor), 120 ms apart (no acceleration)
  const d = 40 * (p.dsf || 1);
  await p.mouse.move(x, y);
  for (let k = 0; k < Math.abs(n); k++) { await p.mouse.wheel(0, n > 0 ? -d : d); await sleep(120); }
}
async function clickBtn(p, i) { const [x, y] = await center(p, `g.b[data-b="${i}"] rect`); await p.mouse.move(x, y); await p.mouse.down(); await sleep(80); await p.mouse.up(); await sleep(400); }

const browser = await chromium.launch();
const srv = await serve({ "emulator.html": pageFile, ...(oldFile ? { "old.html": oldFile } : {}) });
const base = `http://127.0.0.1:${srv.address().port}/`;
try {
  const { p, errs } = await start(browser, base + "emulator.html", 2);
  const title = await p.evaluate(() => document.querySelector(".title").textContent);
  console.log(`  page: ${pageFile} (${fs.statSync(pageFile).size} B), "${title}", context ${await p.evaluate(() => window.emu.ctx.sampleRate)} Hz`);
  if (wantVer) ok(title.endsWith("firmware " + wantVer), "the version text: " + title);
  // HOME: the title band as the reference draws it
  const home = await canvas(p), refHome = await p.evaluate(REF, { script: [["wait", 3000]] });
  ok(home.filter((v) => v !== 0xFF000000).length > 10000, "the screen is not drawn");
  ok(same(band(home, 0, 56), band(refHome, 0, 56)), `HOME's title band differs from the reference (${differs(band(home, 0, 56), band(refHome, 0, 56))} pixels)`);
  console.log(`  HOME: title band equal to the reference's: ${same(band(home, 0, 56), band(refHome, 0, 56))}; screen pixels differing ${differs(home, refHome)} (the live tiles: CPU, level)`);
  if (shots) await p.screenshot({ path: path.join(shots, `emu-${wantVer || "page"}-home.png`) });
  // GLO > ABOUT (the Bluetooth two-part build's GLOBAL page: ABOUT is its 15th line)
  {
    await clickBtn(p, 5);
    await wheel(p, 'g.e[data-e="0"] circle', 14);
    await sleep(300);
    await clickBtn(p, 11);
    await sleep(800);
    const about = await canvas(p);
    const ref = await p.evaluate(REF, { script: [["wait", 3000], ["tap", 5], ["turn", 0, 14], ["tap", 11], ["wait", 800]] });
    const eq = same(band(about, 62, 100), band(ref, 62, 100));
    ok(eq, `GLO > ABOUT: the version line differs from the reference (${differs(band(about, 62, 100), band(ref, 62, 100))} pixels)`);
    console.log(`  GLO > ABOUT: the version line equal to the reference's: ${eq}; screen pixels differing ${differs(about, ref)}`);
    if (shots) await p.screenshot({ path: path.join(shots, `emu-${wantVer || "page"}-about.png`) });
    await clickBtn(p, 6);              // HOME (twice: up a page, then out of GLO)
    await clickBtn(p, 6);
    await sleep(800);
  }
  // a key clicked: sound (the page's peak, the status line)
  {
    const [x, y] = await center(p, 'g.k[data-k="12"] rect');
    await p.mouse.move(x, y + 30); await p.mouse.down(); await sleep(1500);
    const s = await p.evaluate(() => window.emuStat);
    await p.mouse.up(); await sleep(1200);
    ok(s && s.peak > 1e-3, "a clicked key gives no sound: " + JSON.stringify(s));
    console.log(`  key F4 clicked: the page's peak ${s && s.peak.toFixed(4)} (${(20 * Math.log10(Math.max(1e-9, s ? s.peak : 0))).toFixed(1)} dBFS), status "${await p.textContent("#st")}"`);
  }
  // the load: idle, a chord of four computer keys
  const idle = await cpu(p, 4), chord = await chordLoad(p);
  console.log(`  load (the page's st cpu): idle ${(idle.cpu * 100).toFixed(1)} % (${idle.n} figures), chord of 4 ${(chord.cpu * 100).toFixed(1)} % (peak ${chord.peak.toFixed(3)})`);
  ok(chord.peak > 1e-3, "the chord of computer keys gives no sound");
  const bn = await p.evaluate(BENCH);
  console.log(`  speed (the module on the main thread, performance.now): idle ${(bn.idle * 100).toFixed(2)} %, chord of 4 ${(bn.chord * 100).toFixed(2)} % of real time`);
  // PRESET by the wheel: the patch changes (the title band)
  {
    const before = band(await canvas(p), 0, 56);
    await wheel(p, 'g.e[data-e="2"] circle', 2);   // (the first detent opens the list, the second moves)
    await sleep(1200);
    const after = band(await canvas(p), 0, 56);
    ok(!same(before, after), "PRESET turned: the title did not change");
    await wheel(p, 'g.e[data-e="2"] circle', -1);
    await sleep(1200);
  }
  // K1 dragged up: the screen changes; ARP: the screen and its light
  {
    const before = await canvas(p);
    const [x, y] = await center(p, 'g.e[data-e="3"] circle');
    await p.mouse.move(x, y); await p.mouse.down();
    for (let k = 1; k <= 6; k++) { await p.mouse.move(x, y - 10 * k); await sleep(60); }
    await p.mouse.up(); await sleep(600);
    ok(differs(before, await canvas(p)) > 200, "K1 dragged: the screen did not change");
    const b2 = await canvas(p);
    await clickBtn(p, 8);
    await sleep(500);
    const lit = await p.evaluate(() => document.querySelector('g.b[data-b="8"]').getAttribute("class"));
    ok(differs(b2, await canvas(p)) > 1000, "ARP: the screen did not change");
    console.log(`  PRESET, K1, ARP: the screen changed; ARP's classes "${lit}"`);
    await clickBtn(p, 6);              // HOME
    await sleep(800);
  }
  ok(!errs.length, "console errors: " + errs.join(" | "));
  console.log(`  console errors: ${errs.length}`);
  await p.close();
  if (oldFile) {
    const o = await start(browser, base + "old.html", 1);
    const oi = await cpu(o.p, 4), oc = await chordLoad(o.p), ob = await o.p.evaluate(BENCH);
    console.log(`  old page ${oldFile}: "${await o.p.evaluate(() => document.querySelector(".title").textContent)}", load idle ${(oi.cpu * 100).toFixed(1)} %, chord of 4 ${(oc.cpu * 100).toFixed(1)} % (peak ${oc.peak.toFixed(3)}); speed (main thread) idle ${(ob.idle * 100).toFixed(2)} %, chord of 4 ${(ob.chord * 100).toFixed(2)} %; console errors ${o.errs.length}`);
    await o.p.close();
  }
} finally {
  await browser.close();
  srv.close();
}
console.log(fails ? `emulator: ${fails} failed` : "emulator: all ok");
process.exit(fails ? 1 : 0);

#!/usr/bin/env node
/*
  render.mjs — film a seekable page (assets/template.html contract) frame by frame.

  usage:
    node render.mjs <page.html> [--out DIR] [modes] [options]
    node render.mjs --snapshot <any.html> <out.png> [--width 1920] [--scale 1.5]   (a plain page, e.g. the storyboard sheet)

  modes (combine freely; with no mode flag it does --video --audio):
    --stills T,T,..  JPEG stills at those times + a labelled contact sheet       -> DIR/stills/
                     add --ui reels|tiktok|shorts|feed|youtube to shade where that platform's UI covers the frame
    --seekcheck      every frame must look the same reached forwards, backwards or shuffled
    --video          H.264 MP4 at the page's fps                                 -> DIR/picture.mp4
    --alpha          transparent overlay (ProRes 4444 with alpha) for an editor  -> DIR/picture_alpha.mov
    --audio          the page's own synthesised sound, rendered offline          -> DIR/sfx.wav
    --events         window.film.events (named beats) and window.film.cues (the sound cue list) -> DIR/events.json, DIR/cues.json

  options:
    --scale N      output = stage x N (2 = 1080p-class from the half-size stage, 4 = 4K-class). Default 2.
    --draft        fast review copy: scale 1, no blur, CRF 26
    --blur N       motion blur: N sub-frames per frame over --shutter (0.5 = 180 degrees). Render time x N.
    --workers N    render frame ranges in N parallel pages (default: up to 4, from the CPU count)
    --gpu          software WebGL (SwiftShader) for three.js / canvas-3D pages
    --net          fetch GSAP and Google Fonts from the network instead of the local npm cache

  The page must expose window.film = { seek(t), duration, fps, width, height, renderAudio(), renderMode(opts), ready }.
  GSAP (cdnjs) and Google Fonts are served from a local npm cache (@fontsource) so a render works offline and looks
  the same on every machine. A family that isn't on @fontsource falls back to the network.
*/
import { createRequire } from "module";
import { pathToFileURL } from "url";
import { spawn, spawnSync } from "child_process";
import fs from "fs"; import path from "path"; import os from "os";

let args = process.argv.slice(2);
if (args[0] === "--snapshot") args = [args[1], "--snapshot", args[2], ...args.slice(3)];
if (!args[0] || args[0].startsWith("--")) {
  console.error("usage: node render.mjs <page.html> [--out DIR] [--stills T,..] [--seekcheck] [--video] [--alpha] [--audio] [--events] [--draft] [--blur N] [--workers N] [--gpu]\n       node render.mjs --snapshot <page.html> <out.png>");
  process.exit(2);
}
const pageFile = path.resolve(args[0]);
const opt = k => { const i = args.indexOf(k); return i > 0 && args[i + 1] !== undefined && !args[i + 1].startsWith("--") ? args[i + 1] : null; };
const has = k => args.includes(k);
const SNAP = has("--snapshot");
const OUT = path.resolve(opt("--out") || path.join(path.dirname(pageFile), "out", path.basename(pageFile, ".html")));
const DRAFT = has("--draft");
const SCALE = DRAFT ? 1 : +(opt("--scale") || (SNAP ? 1.5 : 2));   // snapshots: 1.5x is sharp enough to read and light enough to view
const BLUR = DRAFT ? 1 : Math.max(1, Math.round(+(opt("--blur") || 1)));
const SHUTTER = Math.min(1, Math.max(.05, +(opt("--shutter") || .5)));
const CRF = DRAFT ? "26" : "16";
const WORKERS = Math.max(1, Math.min(8, +(opt("--workers") || Math.min(4, Math.max(1, Math.floor(os.cpus().length / 2))))));
const modes = { stills: opt("--stills"), seek: has("--seekcheck"), video: has("--video"), alpha: has("--alpha"), audio: has("--audio"), events: has("--events") };
if (!SNAP && !Object.values(modes).some(Boolean)) modes.video = modes.audio = true;
const LAUNCH = has("--gpu") ? { args: ["--use-gl=angle", "--use-angle=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] } : {};
const CACHE = process.env.VD_CACHE || path.join(os.homedir(), ".cache", "video-director");
fs.mkdirSync(CACHE, { recursive: true });
if (!SNAP) fs.mkdirSync(OUT, { recursive: true });
if (!fs.existsSync(path.join(CACHE, "package.json"))) fs.writeFileSync(path.join(CACHE, "package.json"), '{"name":"vd-cache","private":true}');

const log = (...a) => console.log("[render]", ...a);
const which = c => spawnSync(process.platform === "win32" ? "where" : "which", [c]).status === 0;
if (!SNAP && (modes.video || modes.alpha || modes.stills || modes.seek) && !which("ffmpeg")) { console.error("ffmpeg not found. Install it (brew install ffmpeg / sudo apt install ffmpeg / winget install ffmpeg) and run again."); process.exit(3); }
const npmInstall = spec => spawnSync("npm", ["install", "--silent", "--no-audit", "--no-fund", "--prefix", CACHE, spec], { encoding: "utf8", shell: process.platform === "win32" }).status === 0;
function req(name){
  for (const base of [import.meta.url, pathToFileURL(path.join(process.cwd(), "x.js")).href, pathToFileURL(path.join(CACHE, "x.js")).href]) { try { return createRequire(base)(name); } catch (e) {} }
  return null;
}
let pw = req("playwright");
if (!pw) { log("playwright not found; installing into", CACHE); if (npmInstall("playwright@1")) pw = req("playwright"); }
if (!pw) { console.error("Could not load Playwright. Install it with:  npm i -g playwright && npx playwright install chromium"); process.exit(4); }
let browser;
try { browser = await pw.chromium.launch(LAUNCH); }
catch (e) {
  log("Chromium not available; trying: npx playwright install chromium");
  spawnSync("npx", ["--yes", "playwright", "install", "chromium"], { stdio: "inherit", cwd: CACHE, shell: process.platform === "win32" });
  try { browser = await pw.chromium.launch(LAUNCH); }
  catch (e2) { console.error("Chromium can't start here:", e2.message.split("\n")[0], "\nRender on a computer with Node, ffmpeg and `npx playwright install chromium`."); process.exit(5); }
}

/* ---------- offline routing for GSAP and Google Fonts (shared by every page in the context) ---------- */
const context = await browser.newContext({ viewport: { width: 1280, height: 800 }, deviceScaleFactor: SCALE });
const installed = new Map();
function ensurePkg(name, ver){
  const key = name + "@" + (ver || "*"); if (installed.has(key)) return installed.get(key);
  const dir = path.join(CACHE, "node_modules", name); let ok = false;
  try { const pj = JSON.parse(fs.readFileSync(path.join(dir, "package.json"), "utf8")); ok = !ver || pj.version === ver; } catch (e) {}
  if (!ok) ok = npmInstall(ver ? `${name}@${ver}` : name) && fs.existsSync(dir);
  installed.set(key, ok ? dir : null); return ok ? dir : null;
}
function parseFamilies(url){
  const u = new URL(url), out = [];
  for (const f of u.searchParams.getAll("family")) {
    const [name, axes] = f.split(":"); const fam = name.replace(/\+/g, " "); const want = [];
    if (!axes) want.push([400, false]);
    else {
      const [keys, vals] = axes.split("@"); const ks = keys.split(",");
      for (const tuple of vals.split(";")) {
        const v = tuple.split(","); let w = 400, it = false;
        ks.forEach((k, i) => { if (k === "wght") w = v[i]; if (k === "ital") it = v[i] === "1"; });
        if (String(w).includes("..")) { const [a, b] = String(w).split("..").map(Number); for (let x = Math.ceil(a / 100) * 100; x <= b; x += 100) want.push([x, it]); }
        else want.push([+w, it]);
      }
    }
    out.push({ fam, slug: fam.toLowerCase().replace(/\s+/g, "-"), want });
  }
  return out;
}
if (!has("--net")) {
  await context.route(/https:\/\/cdnjs\.cloudflare\.com\/ajax\/libs\/gsap\/([^/]+)\/(.+)$/, async r => {
    const m = r.request().url().match(/gsap\/([^/]+)\/(.+)$/); const dir = ensurePkg("gsap", m[1]); const f = dir && path.join(dir, "dist", m[2]);
    return f && fs.existsSync(f) ? r.fulfill({ path: f, contentType: "application/javascript" }) : r.continue();
  });
  await context.route(/https:\/\/fonts\.googleapis\.com\/css2?\?.*/, async r => {
    let css = "";
    for (const { fam, slug, want } of parseFamilies(r.request().url())) {
      const dir = ensurePkg("@fontsource/" + slug);
      if (!dir) { log("font not on @fontsource, using the network:", fam); return r.continue(); }
      for (const [w, it] of want) {
        const f = path.join(dir, `${w}${it ? "-italic" : ""}.css`);
        if (fs.existsSync(f)) css += fs.readFileSync(f, "utf8").replace(/url\(\.\/files\//g, `url(https://vd.local/fs/${slug}/files/`) + "\n";
        else log(`missing ${fam} ${w}${it ? " italic" : ""} on @fontsource`);
      }
    }
    return r.fulfill({ body: css, contentType: "text/css" });
  });
  await context.route(/https:\/\/vd\.local\/fs\/.*/, r => {
    const [slug, ...rest] = r.request().url().split("/fs/")[1].split("/");
    const f = path.join(CACHE, "node_modules", "@fontsource", slug, ...rest);
    return fs.existsSync(f) ? r.fulfill({ path: f, contentType: "font/woff2" }) : r.abort();
  });
}
const errors = [];
async function openPage(){
  const page = await context.newPage();
  page.on("pageerror", e => errors.push("pageerror: " + e.message));
  page.on("console", m => { if (m.type() === "error") errors.push("console: " + m.text()); });
  return page;
}

/* ---------- snapshot of a plain page ---------- */
if (SNAP) {
  const outPng = path.resolve(opt("--snapshot") || "snapshot.png");
  const page = await openPage(); await page.setViewportSize({ width: +(opt("--width") || 1920), height: 1000 });
  await page.goto(pathToFileURL(pageFile).href, { waitUntil: "networkidle" });
  await page.evaluate(() => document.fonts.ready); await page.waitForTimeout(300);
  await page.screenshot({ path: outPng, fullPage: true }); log("snapshot:", outPng);
  log(errors.length ? "PAGE ERRORS: " + errors.join(" | ") : "page errors: none"); await browser.close(); process.exit(0);
}

async function filmPage(alpha){
  const page = await openPage();
  await page.goto(pathToFileURL(pageFile).href);
  try { await page.waitForFunction(() => window.film && window.film.ready, null, { timeout: 60000 }); }
  catch (e) { console.error("The page never became ready (window.film.ready). Errors:", errors.join(" | ") || "none"); await browser.close(); process.exit(6); }
  const meta = await page.evaluate(() => ({ duration: window.film.duration, fps: window.film.fps, width: window.film.width, height: window.film.height, film: window.film.meta || {} }));
  await page.evaluate(a => window.film.renderMode({ alpha: a }), !!alpha);
  await page.setViewportSize({ width: meta.width, height: meta.height });
  return { page, meta };
}
const { page, meta } = await filmPage(false);
const clip = { x: 0, y: 0, width: meta.width, height: meta.height };
// Seek, then wait two animation frames so Chromium has painted every moved or newly shown layer.
// Screenshotting straight after seek() occasionally captures a frame with a composited layer missing.
const seekOn = (p, t) => p.evaluate(t => new Promise(res => {
  Promise.resolve(window.film.seek(t)).then(() => requestAnimationFrame(() => requestAnimationFrame(() => res())));
}), t);
const fonts = await page.evaluate(() => { const s = new Set(); for (const f of document.fonts) if (f.status === "loaded") s.add(f.family.replace(/"/g, "")); return [...s]; });
fs.writeFileSync(path.join(OUT, "meta.json"), JSON.stringify({ ...meta, scale: SCALE, outWidth: meta.width * SCALE, outHeight: meta.height * SCALE, page: pageFile }, null, 2));
log(`${path.basename(pageFile)}: ${meta.duration}s @${meta.fps}fps -> ${meta.width * SCALE}x${meta.height * SCALE}${DRAFT ? " (draft)" : ""}${BLUR > 1 ? `, blur x${BLUR} (about ${BLUR}x the render time)` : ""}; fonts loaded: ${fonts.join(", ") || "none (check the <link>)"}`);

if (modes.stills) {
  const dir = path.join(OUT, "stills"); fs.mkdirSync(dir, { recursive: true });
  for (const f of fs.readdirSync(dir)) if (/^t_.*\.jpg$|^sheet\.jpg$/.test(f)) fs.rmSync(path.join(dir, f));   // no stale stills from an earlier run
  const ts = modes.stills.split(",").map(Number).filter(t => !isNaN(t)), files = [];
  for (const t of ts) { await seekOn(page, t); const f = path.join(dir, `t_${t.toFixed(2).padStart(5, "0")}.jpg`); await page.screenshot({ path: f, type: "jpeg", quality: 92, clip }); files.push([f, t]); }
  const land = meta.width >= meta.height, cols = Math.min(files.length, land ? 4 : 6), rows = Math.ceil(files.length / cols), tw = land ? 480 : 270;
  const ins = files.flatMap(([f]) => ["-i", f]);
  // platform UI zones ({t, l, w, h} in %; same as references/formats.md and assets/options.html)
  const VERT = [[0, 0, 100, 13], [74, 0, 100, 26], [13, 0, 5.5, 61], [13, 94.5, 5.5, 61], [48, 83, 11.5, 26]];
  const UI = { reels: VERT, tiktok: VERT, shorts: VERT, feed: [[0, 0, 100, 5], [95, 0, 100, 5], [5, 0, 5, 90], [5, 95, 5, 90]],
               youtube: [[88, 0, 100, 12], [0, 0, 100, 5], [5, 0, 5, 83], [5, 95, 5, 83]] }[opt("--ui") || ""] || [];
  const th = Math.round(tw * meta.height / meta.width / 2) * 2;
  const zones = UI.map(([t0, l0, w0, h0]) => `,drawbox=x=${Math.round(l0 / 100 * tw)}:y=${Math.round(t0 / 100 * th)}:w=${Math.round(w0 / 100 * tw)}:h=${Math.round(h0 / 100 * th)}:color=red@0.18:t=fill`).join("");
  const fl = files.map(([, t], i) => `[${i}:v]scale=${tw}:${th}${zones},drawbox=x=0:y=0:w=72:h=22:color=black@0.6:t=fill,drawtext=text='${t.toFixed(2)}s':x=6:y=5:fontsize=13:fontcolor=white[v${i}]`);
  fl.push(files.map((_, i) => `[v${i}]`).join("") + `xstack=inputs=${files.length}:layout=${files.map((_, i) => `${(i % cols)}_${Math.floor(i / cols)}`.replace(/(\d+)_(\d+)/, (m, c, r) => `${c === "0" ? "0" : Array(+c).fill("w0").join("+")}_${r === "0" ? "0" : Array(+r).fill("h0").join("+")}`)).join("|")}:fill=0x404040[out]`);
  const r = files.length > 1 ? spawnSync("ffmpeg", ["-v", "error", "-y", ...ins, "-filter_complex", fl.join(";"), "-map", "[out]", "-frames:v", "1", path.join(dir, "sheet.jpg")], { encoding: "utf8" }) : { status: 0 };
  if (files.length === 1) fs.copyFileSync(files[0][0], path.join(dir, "sheet.jpg"));
  log(`stills: ${files.length} in ${dir} (contact sheet: sheet.jpg${r.status ? ", sheet failed: " + (r.stderr || "").slice(0, 200) : ""})`);
}

if (modes.seek) {
  const N = 30, ts = Array.from({ length: N }, (_, i) => +((i + .5) * meta.duration / N).toFixed(3));
  const shot = () => page.screenshot({ type: "png", clip });
  const fwd = {}; await seekOn(page, 0); for (const t of ts) { await seekOn(page, t); fwd[t] = await shot(); }
  const tmp = fs.mkdtempSync(path.join(os.tmpdir(), "vdseek-")); const bad = [];
  const compare = async (label, order) => {
    for (const t of order) {
      await seekOn(page, t); const b = await shot(); if (b.equals(fwd[t])) continue;
      const a1 = path.join(tmp, "a.png"), b1 = path.join(tmp, "b.png"); fs.writeFileSync(a1, fwd[t]); fs.writeFileSync(b1, b);
      const r = spawnSync("ffmpeg", ["-hide_banner", "-i", a1, "-i", b1, "-lavfi", "psnr", "-f", "null", "-"], { encoding: "utf8" });
      const m = (r.stderr || "").match(/average:([\d.inf]+)/); const psnr = m ? (m[1] === "inf" ? 99 : +m[1]) : 0;
      if (psnr < 40) { bad.push(`${label} t=${t}s (${psnr.toFixed(1)} dB)`); fs.writeFileSync(path.join(OUT, `seekfail_${label}_${t}.png`), b); fs.writeFileSync(path.join(OUT, `seekfail_forward_${t}.png`), fwd[t]); }
    }
  };
  await seekOn(page, meta.duration); await compare("backward", [...ts].reverse());
  let a = 7; const rnd = () => (a = (a * 16807) % 2147483647) / 2147483647;
  await compare("shuffled", [...ts].sort(() => rnd() - .5));
  log(bad.length ? `SEEK CHECK FAILED (${bad.length}): ${bad.join("; ")} — compare the seekfail_*.png pairs in ${OUT}` : `seek check passed: ${N} times x 3 orders`);
}

if (modes.events) {
  const ev = await page.evaluate(() => window.film.events || null);
  fs.writeFileSync(path.join(OUT, "events.json"), JSON.stringify(ev || {}, null, 1));
  log(ev ? `events: ${Object.keys(ev).length} named beats -> events.json` : "events: the page has no window.film.events");
  const cues = await page.evaluate(() => window.film.cues || null);
  if (cues) { fs.writeFileSync(path.join(OUT, "cues.json"), JSON.stringify(cues, null, 1)); log(`cues: ${cues.length} sound cues -> cues.json (final sound: scripts/sound/sfx.py)`); }
}

const progress = { done: 0, total: 0, last: 0, t0: 0 };
function tick(){
  progress.done++;
  const pct = Math.floor(100 * progress.done / progress.total);
  if (pct >= progress.last + 10 || progress.done === progress.total) {
    progress.last = pct - (pct % 10);
    const el = (Date.now() - progress.t0) / 1000, eta = progress.done ? el * (progress.total - progress.done) / progress.done : 0;
    log(`  ${pct}% (${progress.done}/${progress.total} frames, ${el.toFixed(0)} s, about ${eta.toFixed(0)} s left)`);
  }
}
async function encodeRange(p, from, to, file, alpha){
  const vf = BLUR > 1 ? ["-vf", `tmix=frames=${BLUR},select='eq(mod(n\\,${BLUR})\\,${BLUR - 1})',setpts=PTS-STARTPTS`] : [];
  const enc = alpha ? ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0"]
                    : ["-c:v", "libx264", "-preset", DRAFT ? "ultrafast" : "veryfast", "-crf", CRF, "-pix_fmt", "yuv420p", "-g", String(meta.fps)];
  const ff = spawn("ffmpeg", ["-v", "error", "-y", "-f", "image2pipe", "-framerate", String(meta.fps * BLUR), "-c:v", alpha ? "png" : "mjpeg", "-i", "-", ...vf, ...enc, "-r", String(meta.fps), file], { stdio: ["pipe", "inherit", "inherit"] });
  for (let i = from; i < to; i++) {
    for (let s = 0; s < BLUR; s++) {
      await seekOn(p, Math.min(meta.duration, (i + (BLUR > 1 ? s * SHUTTER / BLUR : 0)) / meta.fps));
      const buf = alpha ? await p.screenshot({ type: "png", clip, omitBackground: true }) : await p.screenshot({ type: "jpeg", quality: 92, clip });
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once("drain", r));
    }
    tick();
  }
  ff.stdin.end();
  return new Promise(r => ff.on("close", r));
}
async function renderVideo(alpha){
  const N = Math.round(meta.duration * meta.fps), ext = alpha ? "mov" : "mp4";
  const out = path.join(OUT, alpha ? "picture_alpha.mov" : "picture.mp4"), W = Math.min(WORKERS, Math.max(1, Math.floor(N / 30)));
  const pages = [alpha ? (await filmPage(true)).page : page]; while (pages.length < W) pages.push((await filmPage(alpha)).page);
  const t0 = Date.now(), segs = [];
  Object.assign(progress, { done: 0, total: N, last: 0, t0 });
  log(`${alpha ? "alpha overlay" : "video"}: ${N} frames${BLUR > 1 ? ` x ${BLUR} sub-frames` : ""} in ${W} worker${W > 1 ? "s" : ""}...`);
  const codes = await Promise.all(pages.map((p, k) => { const a = Math.floor(N * k / W), b = Math.floor(N * (k + 1) / W); const f = path.join(OUT, `.seg${k}.${ext}`); segs.push(f); return encodeRange(p, a, b, f, alpha); }));
  if (codes.some(c => c !== 0)) { log("ffmpeg failed while encoding"); return; }
  const list = path.join(OUT, ".segs.txt"); fs.writeFileSync(list, segs.map(f => `file '${f}'`).join("\n"));
  const tmp = out.replace(/\.(mp4|mov)$/, ".part.$1");
  const r = spawnSync("ffmpeg", ["-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", list, "-c", "copy", ...(alpha ? [] : ["-movflags", "+faststart"]), tmp], { encoding: "utf8" });
  segs.forEach(f => fs.rmSync(f, { force: true })); fs.rmSync(list, { force: true });
  if (r.status !== 0) { log("concat failed:", r.stderr); return; }
  fs.renameSync(tmp, out);
  log(`${alpha ? "alpha overlay" : "video"}: ${out} (${N} frames, ${W} worker${W > 1 ? "s" : ""}, ${((Date.now() - t0) / 1000).toFixed(0)} s)`);
}
if (modes.video) await renderVideo(false);
if (modes.alpha) await renderVideo(true);

if (modes.audio) {
  const data = await page.evaluate(async () => {
    if (!window.film.renderAudio) return null;
    const b = await window.film.renderAudio(48000); return [Array.from(b.getChannelData(0)), Array.from(b.getChannelData(b.numberOfChannels > 1 ? 1 : 0)), b.sampleRate];
  });
  const sr = data ? data[2] : 48000, n = data ? data[0].length : Math.round(48000 * meta.duration);
  const L = data ? data[0] : new Float32Array(n), R = data ? data[1] : L, buf = Buffer.alloc(44 + n * 4);
  buf.write("RIFF", 0); buf.writeUInt32LE(36 + n * 4, 4); buf.write("WAVE", 8); buf.write("fmt ", 12); buf.writeUInt32LE(16, 16); buf.writeUInt16LE(1, 20); buf.writeUInt16LE(2, 22); buf.writeUInt32LE(sr, 24); buf.writeUInt32LE(sr * 4, 28); buf.writeUInt16LE(4, 32); buf.writeUInt16LE(16, 34); buf.write("data", 36); buf.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) { buf.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(L[i] * 32767))), 44 + i * 4); buf.writeInt16LE(Math.max(-32768, Math.min(32767, Math.round(R[i] * 32767))), 46 + i * 4); }
  fs.writeFileSync(path.join(OUT, "sfx.wav"), buf); log(`audio: sfx.wav (${(n / sr).toFixed(2)} s${data ? "" : ", silent: the page has no renderAudio"})`);
}
log(errors.length ? "PAGE ERRORS: " + [...new Set(errors)].join(" | ") : "page errors: none");
await browser.close();

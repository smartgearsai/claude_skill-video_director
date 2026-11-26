# Motion primitives: sixteen devices for product and SaaS ads

Reusable building blocks for the ad cards (`acid-teaser`, `figma-explainer`, `chromatic-blueprint` in
`style-cards.md`) and for any card that wants one of these devices. They follow the native engine's contract
(`engine-native.md`). Tested in `assets/template.html` at 9:16 (all sixteen):
- `render.mjs --seekcheck` passes (30 times × forwards, backwards, shuffled);
- there are no page errors;
- the fonts load offline.

Read only the primitives the storyboard uses.

## Install into a page (three steps)
1. Paste the shared block and the primitives you need **above `let tl = null`** (inside the page's script, so
   `stage`, `W`, `H`, `FPS`, `mulberry`, `gsap` are in scope).
2. Make the first line of `syncText(t)`: `for (const d of DRAW) d(t);`. Captions, counters, geometry and canvas
   are pure functions of the frame-snapped time, as the engine's rules require for text that changes per frame.
3. In `build()`, after `inn/on/off` are defined: `const K = { T, inn, on, off };`, then call the primitives with the
   times from `B`.

Sizes are **stage px** (half the output): a 1.5 px line in the output is 0.75 here, 7 px handles are 4 here.

**Motion blur:** what `DRAW` paints steps once per frame, so it won't blur under `--blur`. A moving element that
needs real blur is tweened on the timeline instead (primitive 5 fakes its blur with ghosts on purpose).

## The sixteen

| # | Primitive | For | Sound (role) | Watch out |
|---|---|---|---|---|
| 1 | Kinetic caption bar | the VO phrase on screen, the spoken word lit | none (the voice carries it) | colour + scale only, never weight (bold reflows the line); max 2 lines, ~7 words a page; headlines then show nouns, not the sentence (`story.md`) |
| 2 | Rack-focus entrance | hero counters and cards | `pop` or `land` | blur only on cards, never a full-screen layer (slow to screenshot) |
| 3 | Figma selection box | wrap the hero metric or keyword | `click`, `tick` per handle | handles and the size tag are part of the ad cards' look only; elsewhere corner labels read as an AI tell |
| 4 | Isometric slab, two-face type | stacked buyer questions: `What does` / `it do?` | `land` per slab, `step` rising | stack spacing ≥ slab height + depth·sin 30°, or the front slab hides the text behind |
| 5 | Ghost-trail smear | fast slides | `whoosh` (`dur` = the move) | ghosts are the motion 2 and 4 frames back, shown only while it's fast |
| 6 | 12-axis radar morph | strong profile → generic blob | `whoosh` under it, `ding` on settle | same point count both states; labels ≥ 14 px stage; never magenta on periwinkle (1.02:1) |
| 7 | Dot-matrix feed | "people scrolled past": 3-5 columns of phone cards scrolling at staggered speeds | a quiet `typing` texture or nothing | canvas at 2× the stage, seeded content |
| 8 | Bezier logo reveal | wordmark drawn, then hard fill | `tick` per anchor (quiet), `impact` on the fill | needs outlined SVG paths with absolute commands; never redraw a logo from memory |
| 9 | 3-rail conveyor | ad formats or features sliding on −22° rails | short `whoosh` per crossing | keep cards out of the bottom zone and the right rail |
| 10 | Marker X + rubber stamp | strike weak copy, `NOT NEEDED` | `swish` per stroke, `stamp` on landing | one stamp per film; check the overshoot frame against the safe zone |
| 11 | Clutter-to-one collapse | 20+ filenames magnetise into one clean file | `tick` every 3rd pill, `tap` per backspace, `chime` on the clean name | 2 frames per character; rings pulse once per bar |
| 12 | Mosaic wipe + split-flap counter | pause beats, volume proof (`100x`, `10,000`) | `tick` per row, `count` per flap step (thinned) | `tabular-nums`; at most ~12 flap sounds a second |
| 13 | Window pipeline | the mechanism as stacked macOS windows: Terminal → Script → Render, typing and a progress bar | `tap` per window, `key`/`typing` under the terminal, `chime` at 100 % | each window leaves ~110 px of the one behind readable; real commands only, never invented tool output |
| 14 | Retention diagnostic + fix list | a curve drops, a red marker circles the drop (`-62% at 0:03`), then a checklist ticks | `swish` on the circle, `tick` per check | the figure is the user's own analytics or carries `^ Values illustrative` |
| 15 | Rolling odometer | a number rolls up with a mechanical carry (`0 → 1,000,000`) | `riser` under it, `land` when it stops | digits moving > ½ step a frame snap (no half-digits); leading zeros keep their width |
| 16 | Chevron wipe + CTA card | `»»»` band carries the cut into the CTA; a comment-keyword pill and the DM it triggers | `whoosh` on the wipe, `stamp` on the pill, `ding` on the reply | the keyword needs a real auto-DM behind it (`story.md` → endings) |
| · | Shockwave ring | the drop (acid-teaser), the clean-file moment (11) | `impact` + `sub` | one per film; 1-2 px line, never a glow |

**Easing and springs:**

| Name | Value | Use |
|---|---|---|
| `SNAP` | cubic-bezier(.22, 1, .36, 1) | every entrance |
| `COLLAPSE` | back.in(1.7) | magnetise and collapse |
| linear | | conveyors and scrolls only |
| `STAMP` | stiffness 420, damping 20 | ~17 % overshoot, settles in ~0.4 s: the film's one allowed bounce |
| `BADGE` | stiffness 380, damping 26 | ~5 % overshoot: handles and slabs |

Staggers snap to whole frames: words 2 frames at 30 fps, cards 1–2 frames.

## Code

```js
/* ===== MOTION PRIMITIVES · shared (paste once, above build()) ===== */
const SVGNS = "http://www.w3.org/2000/svg";
const lerp = (a, b, p) => a + (b - a) * p;
// CSS cubic-bezier as a GSAP ease (bisection: robust for every valid curve)
function bez(x1, y1, x2, y2){
  const cx = 3 * x1, bx = 3 * (x2 - x1) - cx, ax = 1 - cx - bx, cy = 3 * y1, by = 3 * (y2 - y1) - cy, ay = 1 - cy - by;
  const X = t => ((ax * t + bx) * t + cx) * t, Y = t => ((ay * t + by) * t + cy) * t;
  return p => { if (p <= 0) return 0; if (p >= 1) return 1; let lo = 0, hi = 1, t = p; for (let i = 0; i < 24; i++) { t = (lo + hi) / 2; if (X(t) < p) lo = t; else hi = t; } return Y(t); };
}
const SNAP = bez(.22, 1, .36, 1);               // entrances
const COLLAPSE = "back.in(1.7)";                 // magnetise / collapse
// damped spring, the same physics as Remotion's spring(); 0 → 1
function springAt(t, { stiffness: k = 100, damping: c = 10, mass: m = 1 } = {}){
  if (t <= 0) return 0;
  const w0 = Math.sqrt(k / m), z = c / (2 * Math.sqrt(k * m));
  if (z < 1) { const wd = w0 * Math.sqrt(1 - z * z); return 1 - Math.exp(-z * w0 * t) * (Math.cos(wd * t) + (z * w0 / wd) * Math.sin(wd * t)); }
  if (z === 1) return 1 - Math.exp(-w0 * t) * (1 + w0 * t);
  const s = Math.sqrt(z * z - 1), r1 = -w0 * (z - s), r2 = -w0 * (z + s);
  return 1 - (r2 * Math.exp(r1 * t) - r1 * Math.exp(r2 * t)) / (r2 - r1);
}
function springEase(cfg){   // a GSAP ease that IS the spring; tween with duration: e.duration
  let T = 5;
  outer: for (let t = .05; t < 5; t += 1 / 240) { for (let u = t; u < t + .5; u += 1 / 120) if (Math.abs(1 - springAt(u, cfg)) > .005) continue outer; T = t; break; }
  const e = p => p >= 1 ? 1 : springAt(p * T, cfg); e.duration = T; return e;
}
const STAMP = springEase({ stiffness: 420, damping: 20 });   // ~17 % overshoot, ~0.4 s
const BADGE = springEase({ stiffness: 380, damping: 26 });   // ~5 % overshoot
// Per-frame drawing (geometry, canvas, captions): pure functions of t, run from syncText(t).
const DRAW = [];
// stage-relative box of an element (works while the player scales the stage; measure in build(), after fonts)
function boxOf(el){ const s = stage.getBoundingClientRect(), r = el.getBoundingClientRect(), k = W / s.width;
  return { x: (r.left - s.left) * k, y: (r.top - s.top) * k, w: r.width * k, h: r.height * k }; }

/* 1 · Kinetic caption bar: the phrase sits dimmed, the spoken word lights up. Weight never changes (no reflow). */
function captionBar(el, words, { ink, dim, accent }){
  const spans = words.map(x => { const s = document.createElement("span"); s.className = "cw"; s.innerHTML = (x.icon ? `<i class="cpill">${x.icon}</i>` : "") + x.w; el.append(s, " "); return s; });
  DRAW.push(t => spans.forEach((s, i) => { const x = words[i], active = t >= x.s && t < x.e, spoken = t >= x.e;
    s.style.color = active ? (x.accent ? accent : ink) : spoken ? ink : dim; s.style.transform = active ? "scale(1.04)" : "none"; }));
}
/* 2 · Rack-focus entrance */
function rackFocus(K, el, at, dur = .27){
  K.inn(el, { opacity: 0, scale: .92, filter: "blur(6px)" }, { opacity: 1, scale: 1, filter: "blur(0px)", duration: dur, ease: SNAP }, at);
}
/* 3 · Figma selection box around a hero element (call in build(), target laid out; scenes hide with visibility, so it measures) */
function figmaBox(K, parent, target, at, { color = "#2B6CEE", label = "" } = {}){
  const b = boxOf(target), p = boxOf(parent), pad = 7, box = document.createElement("div");
  box.className = "fbox";
  Object.assign(box.style, { left: b.x - p.x - pad + "px", top: b.y - p.y - pad + "px", width: b.w + 2 * pad + "px", height: b.h + 2 * pad + "px", borderColor: color });
  box.innerHTML = ["tl", "tr", "bl", "br"].map(c => `<i class="fh ${c}" style="border-color:${color}"></i>`).join("") + (label ? `<b class="ftag" style="background:${color}">${label}</b>` : "");
  parent.append(box);
  K.inn(box, { opacity: 0, scale: 1.06 }, { opacity: 1, scale: 1, duration: .2, ease: SNAP }, at);
  box.querySelectorAll(".fh").forEach((h, i) => K.inn(h, { scale: 0 }, { scale: 1, duration: BADGE.duration, ease: BADGE }, at + .1 + i / FPS));
}
/* 4 · Isometric extruded slab with two-face type (SVG; exact projection, text on the face planes) */
const C30 = Math.cos(Math.PI / 6), S30 = Math.sin(Math.PI / 6), iso = (x, y, z) => [(x - y) * C30, (x + y) * S30 - z];
const shade = (hex, f) => { const n = parseInt(hex.slice(1), 16), c = v => Math.round(v * (1 - f)); return `rgb(${c(n >> 16)},${c((n >> 8) & 255)},${c(n & 255)})`; };
function isoSlab(K, svg, { ox, oy, w, d, h, color, ink, left = "", right = "", at, size = 27 }){
  const g = document.createElementNS(SVGNS, "g"); g.setAttribute("transform", `translate(${ox},${oy})`);
  g.innerHTML = `<polygon class="t"/><polygon class="l"/><polygon class="r"/><text class="tl" font-size="${size}" fill="${ink}">${left}</text><text class="tr" font-size="${size}" fill="${ink}">${right}</text>`;
  svg.append(g);
  const P = pts => pts.map(p => iso(...p).join(",")).join(" "), st = { h: 0 };
  K.T.to(st, { h, duration: BADGE.duration, ease: BADGE }, at);
  DRAW.push(t => {
    g.style.visibility = t < at ? "hidden" : "visible";            // no flat diamond before it rises
    const H = Math.max(0, st.h), q = s => g.querySelector(s);
    q(".t").setAttribute("points", P([[0, 0, H], [w, 0, H], [w, d, H], [0, d, H]])); q(".t").setAttribute("fill", color);
    q(".l").setAttribute("points", P([[0, d, 0], [w, d, 0], [w, d, H], [0, d, H]])); q(".l").setAttribute("fill", shade(color, .12));
    q(".r").setAttribute("points", P([[w, 0, 0], [w, d, 0], [w, d, H], [w, 0, H]])); q(".r").setAttribute("fill", shade(color, .24));
    const [lx, ly] = iso(w * .08, d, H * .5), [rx, ry] = iso(w, d * .92, H * .5);
    q(".tl").setAttribute("transform", `matrix(${C30},${S30},0,1,${lx},${ly + size * .35})`);
    q(".tr").setAttribute("transform", `matrix(${C30},${-S30},0,1,${rx},${ry + size * .35})`);
    q(".tl").style.opacity = q(".tr").style.opacity = H > h * .6 ? 1 : 0;
  });
}
/* 5 · Ghost-trail smear: the same motion sampled 2 and 4 frames earlier */
function ghostTrail(el, { from, to, at, dur, ease = SNAP }){
  const pos = t => { const p = ease(Math.max(0, Math.min(1, (t - at) / dur))); return [lerp(from[0], to[0], p), lerp(from[1], to[1], p)]; };
  const ghosts = [.35, .15].map(o => { const g = el.cloneNode(true); g.removeAttribute("id"); g.style.opacity = 0; g.dataset.o = o; el.before(g); return g; });
  DRAW.push(t => {
    const [x, y] = pos(t); el.style.transform = `translate(${x}px,${y}px)`;
    ghosts.forEach((g, i) => { const [gx, gy] = pos(t - (i + 1) * 2 / FPS); g.style.transform = `translate(${gx}px,${gy}px)`; g.style.opacity = Math.hypot(x - gx, y - gy) > 3 ? g.dataset.o : 0; });
  });
}
/* 6 · 12-axis radar morph (same point count in both states) */
const AXES = ["SPEED", "DESIGN", "ONBOARDING", "VALUE", "PRICING", "SETUP", "EASE OF USE", "SYNC", "PRIVACY", "RELIABILITY", "SUPPORT", "FEATURES"];
function radar(K, svg, { cx, cy, r, from, to, at, dur = .8, fill, stroke, ink, font = 14 }){
  const n = AXES.length, a = i => -Math.PI / 2 + i * 2 * Math.PI / n, pt = (i, v) => [cx + Math.cos(a(i)) * r * v, cy + Math.sin(a(i)) * r * v].join(",");
  let html = "";
  for (const k of [.25, .5, .75, 1]) html += `<polygon fill="none" stroke="${ink}" stroke-opacity=".18" points="${AXES.map((_, i) => pt(i, k)).join(" ")}"/>`;
  AXES.forEach((lab, i) => html += `<text x="${cx + Math.cos(a(i)) * (r + 26)}" y="${cy + Math.sin(a(i)) * (r + 26)}" fill="${ink}" font-size="${font}" text-anchor="middle" dominant-baseline="middle" opacity=".75" class="mono">${lab}</text>`);
  const poly = document.createElementNS(SVGNS, "polygon");
  Object.entries({ fill, stroke, "stroke-width": 1.5, "stroke-linejoin": "round" }).forEach(([k, v]) => poly.setAttribute(k, v));
  svg.insertAdjacentHTML("beforeend", html); svg.append(poly);
  const st = { p: 0 }; K.T.to(st, { p: 1, duration: dur, ease: SNAP }, at);
  DRAW.push(() => poly.setAttribute("points", AXES.map((_, i) => pt(i, lerp(from[i], to[i], st.p))).join(" ")));
}
/* 8 · Bezier anchor-node logo reveal: outlined SVG paths with ABSOLUTE commands */
function logoReveal(K, svg, paths, { at, dur = .9, fill, stroke = "#FFFFFF", snapAt }){
  const st = { p: 0 }, fillT = snapAt ?? at + dur + .1;
  const info = paths.map(p => {
    const L = p.getTotalLength();
    const pts = [...p.getAttribute("d").matchAll(/[MLCQSTZ][^MLCQSTZ]*/g)].map(m => { const n = m[0].slice(1).trim().split(/[\s,]+/).map(Number); return n.length >= 2 ? [n[n.length - 2], n[n.length - 1]] : null; }).filter(Boolean);
    const samples = Array.from({ length: 200 }, (_, i) => { const q = p.getPointAtLength(i / 199 * L); return [q.x, q.y, i / 199 * L]; });
    const anchors = pts.map(([x, y]) => {
      const best = samples.reduce((a, s) => Math.hypot(s[0] - x, s[1] - y) < Math.hypot(a[0] - x, a[1] - y) ? s : a);
      const sq = document.createElementNS(SVGNS, "rect"); Object.entries({ x: x - 2, y: y - 2, width: 4, height: 4, fill: "#FFFFFF" }).forEach(([k, v]) => sq.setAttribute(k, v));
      svg.append(sq); return { sq, len: best[2] };
    });
    Object.assign(p.style, { fill: "transparent", stroke, strokeWidth: .75, strokeDasharray: L, strokeDashoffset: L });
    return { p, L, anchors };
  });
  K.T.to(st, { p: 1, duration: dur, ease: SNAP }, at);
  DRAW.push(t => { const filled = t >= fillT;
    for (const { p, L, anchors } of info) { p.style.strokeDashoffset = L * (1 - st.p); p.style.fill = filled ? fill : "transparent"; p.style.strokeOpacity = filled ? 0 : 1;
      for (const a of anchors) a.sq.style.opacity = !filled && st.p * L >= a.len ? 1 : 0; } });
}
/* 9 · 3-rail diagonal card conveyor (linear: conveyors are the one place for it) */
function conveyor(parent, cards, { angle = -22, speed = 130, spacing = 260, railGap = 150, cx = W / 2, cy = H * .45, len = 1300 }){
  const a = angle * Math.PI / 180, dx = Math.cos(a), dy = Math.sin(a), nx = -dy, ny = dx;
  [-1, 0, 1].forEach(k => { const r = document.createElement("div"); r.className = "rail";
    Object.assign(r.style, { left: cx + nx * k * railGap - len / 2 + "px", top: cy + ny * k * railGap + "px", width: len + "px", transform: `rotate(${angle}deg)` }); parent.append(r); });
  const els = cards.map((c, i) => { const el = document.createElement("div"); el.className = "ccard";
    el.innerHTML = `<b class="ctab" style="background:${c.color}">${c.tab}</b><div class="cmock"></div>`; parent.append(el); return { el, rail: [-1, 0, 1][i % 3], i }; });
  DRAW.push(t => { for (const { el, rail, i } of els) { const s = ((speed * t + i * spacing) % len) - len / 2;
    el.style.transform = `translate(${cx + dx * s + nx * rail * railGap - 70}px,${cy + dy * s + ny * rail * railGap - 45}px) rotate(${angle}deg)`; } });
}
/* 10 · Hand-drawn red marker X + rubber stamp */
function markerX(K, svg, { x, y, size = 150, at, color = "#EF4444" }){
  const s = size / 2;
  [`M${x - s},${y - s} Q${x},${y - 3} ${x + s},${y + s}`, `M${x + s},${y - s} Q${x + 4},${y} ${x - s},${y + s}`].forEach((d, i) => {
    const p = document.createElementNS(SVGNS, "path"); p.setAttribute("d", d);
    Object.assign(p.style, { fill: "none", stroke: color, strokeWidth: 9, strokeLinecap: "round" }); svg.append(p);
    const L = p.getTotalLength(), t0 = at + i * .23;
    // round caps paint a dot even when the dash is hidden: invisible until the stroke starts
    K.inn(p, { strokeDasharray: L, strokeDashoffset: L, opacity: 0 }, { strokeDashoffset: 0, duration: .2, ease: SNAP }, t0);
    K.T.set(p, { opacity: 1 }, t0);
  });
}
function stamp(K, el, { at, seed = 3 }){
  K.inn(el, { scale: 1.65, opacity: 0, rotation: -4 }, { scale: 1, opacity: 1, rotation: -4, duration: STAMP.duration, ease: STAMP }, at);
  const R = mulberry(seed), land = at + .12, shake = Array.from({ length: 6 }, () => [(R() - .5) * 4, (R() - .5) * 4]);
  DRAW.push(t => { const k = Math.floor((t - land) * FPS + 1e-6); const [sx, sy] = k >= 0 && k < 6 ? shake[k].map(v => v * (1 - k / 6)) : [0, 0]; el.style.translate = `${sx}px ${sy}px`; });
}
/* 11 · Clutter-to-one collapse, backspace to the clean file, pulsing rings */
function clutterCollapse(K, parent, center, names, { at, clean, seed = 11, cx = W / 2, cy = H * .45 }){
  const R = mulberry(seed);
  names.forEach((n, i) => { const el = document.createElement("div"); el.className = "pill2"; el.textContent = n;
    const a = i / names.length * Math.PI * 2 + R() * .3, rr = 140 + R() * 80, x = cx + Math.cos(a) * rr, y = cy + Math.sin(a) * rr * 1.25;
    Object.assign(el.style, { left: x + "px", top: y + "px" }); parent.append(el); gsap.set(el, { xPercent: -50, yPercent: -50 });
    K.T.to(el, { x: cx - x, y: cy - y, scale: 0, duration: .45, ease: COLLAPSE }, at + i / FPS); });
  const messy = center.textContent, keep = [...messy].findIndex((ch, i) => ch !== clean[i]);
  const tBack = at + .45 + names.length / FPS, tType = tBack + (messy.length - keep) * 2 / FPS;
  DRAW.push(t => { const f = k => Math.floor(Math.max(0, t - k) * FPS / 2 + 1e-6);   // 2 frames per character
    center.textContent = t < tType ? messy.slice(0, Math.max(keep, messy.length - f(tBack))) : clean.slice(0, Math.min(clean.length, keep + f(tType))); });
  return tType + (clean.length - keep) * 2 / FPS;   // when the clean name is complete
}
function pulseRings(els, bar){ DRAW.push(t => { const p = (t % bar) / bar; els.forEach(r => { r.style.transform = `scale(${1 + 1.2 * p})`; r.style.opacity = .6 * (1 - p); }); }); }
/* 12 · Pixel mosaic wipe + split-flap counter */
function mosaic(K, parent, { at, cols = 6, rows = 14, cell = 30, x0 = W - 6 * 30, y0 = 150, colors }){
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) {
    const q = document.createElement("i"); q.className = "mq hide0";
    Object.assign(q.style, { left: x0 + c * cell + "px", top: y0 + r * cell + "px", width: cell - 2 + "px", height: cell - 2 + "px", background: colors[(r + c) % colors.length] });
    parent.append(q); K.on(q, at + (r + (cols - 1 - c)) / FPS);   // diagonal order, one frame each
  }
}
function splitFlap(el, { from, to, at, stepFrames = 3 }){
  const a = String(from).padStart(String(to).length, "0"), b = String(to);
  el.innerHTML = [...b].map(() => `<span class="flap"><b></b><i></i></span>`).join(""); const cells = [...el.children];
  DRAW.push(t => { const f = Math.floor((t - at) * FPS + 1e-6);
    cells.forEach((c, i) => { const d0 = +a[i] || 0, d1 = +b[i], steps = (d1 - d0 + 10) % 10, lag = i * 2;
      const k = Math.max(0, Math.min(steps, Math.floor((f - lag) / stepFrames))), flipping = f - lag >= 0 && k < steps;
      c.querySelector("b").textContent = (d0 + k) % 10; c.style.transform = flipping ? `scaleY(${[1, .55, .8][(f - lag) % stepFrames] ?? 1})` : "none"; }); });
}
/* 7 · Dot-matrix feed: columns of phone cards scrolling at staggered constant speeds (canvas at 2x the stage) */
function dotFeed(canvas, { cols = 4, speed = 90, ink = "#E5E7EB", seed = 7, cell = 7, gap = 14 }){
  canvas.width = W * 2; canvas.height = H * 2; canvas.style.width = W + "px"; canvas.style.height = H + "px";
  const ctx = canvas.getContext("2d"), R = mulberry(seed), CW = canvas.width, CH = canvas.height;
  const colW = (CW - gap * 2 * (cols + 1)) / cols, cardH = colW * 1.9, cards = 6;
  const columns = Array.from({ length: cols }, (_, c) => ({
    x: gap * 2 + c * (colW + gap * 2), v: speed * 2 * (.75 + R() * .5), off: R() * cardH,
    blobs: Array.from({ length: cards }, () => Array.from({ length: 3 }, () => [R(), R() * .7 + .15, R() * .25 + .12])) }));
  DRAW.push(t => {
    ctx.clearRect(0, 0, CW, CH); ctx.fillStyle = ink; ctx.globalAlpha = .55;
    for (const col of columns) {
      const cyc = cards * (cardH + gap * 2), o = (col.off + col.v * t) % cyc;
      for (let k = 0; k < cards + 2; k++) {
        const top = k * (cardH + gap * 2) - o, b = col.blobs[k % cards]; if (top > CH || top + cardH < 0) continue;
        for (let y = 0; y < cardH; y += cell) for (let x = 0; x < colW; x += cell) {
          const u = x / colW, v = y / cardH; let lum = .1;
          for (const [bx, by, br] of b) lum += Math.max(0, 1 - Math.hypot(u - bx, (v - by) * .6) / br) * .8;
          if (v < .07 || v > .93) lum = .5;                       // status bar and tab bar of the phone card
          const rad = cell / 2 * Math.min(1, lum); if (rad < .5) continue;
          ctx.beginPath(); ctx.arc(col.x + x + cell / 2, top + y + cell / 2, rad, 0, 7); ctx.fill();
        }
      }
    }
    ctx.globalAlpha = 1;
  });
}

/* 13 · Window pipeline: stacked macOS windows (Terminal → Script → Render) dealing in, typing, rendering.
   wins: [{ title, kind: "terminal"|"doc"|"render", lines: [...] }], parent laid out at stage size. */
function windowStack(K, parent, wins, { at, x = W * .08, y = H * .27, w = W * .76, h = 170, dx = 16, dy = 112, gap = .55, accent = "#2B6CEE", dark = true }){
  // each window leaves the first ~110 px of the one behind it readable (title bar + 3 lines)
  const els = wins.map((wn, i) => {
    const el = document.createElement("div"); el.className = "win" + (dark ? " win-d" : "");
    Object.assign(el.style, { left: x + i * dx + "px", top: y + i * dy + "px", width: w + "px", height: h + "px", zIndex: 10 + i });
    el.innerHTML = `<div class="wbar"><i style="background:#FF5F56"></i><i style="background:#FFBD2E"></i><i style="background:#27C93F"></i><span>${wn.title}</span></div><div class="wbody"></div>`;
    parent.append(el);
    const t0 = at + i * gap;
    K.inn(el, { opacity: 0, y: 26, scale: .96, filter: "blur(6px)" }, { opacity: 1, y: 0, scale: 1, filter: "blur(0px)", duration: .3, ease: SNAP }, t0);
    const body = el.querySelector(".wbody");
    if (wn.kind === "render") {
      body.innerHTML = `<div class="wlab">${wn.lines?.[0] || "Rendering 1080×1920"}</div><div class="wbarbg"><div class="wfill" style="background:${accent}"></div></div><div class="wpct">0%</div>`;
      const fill = body.querySelector(".wfill"), pct = body.querySelector(".wpct"), st = { p: 0 };
      gsap.set(fill, { scaleX: 0, transformOrigin: "0 50%" });
      K.T.to(fill, { scaleX: 1, duration: 1.1, ease: "power1.inOut" }, t0 + .3);
      K.T.to(st, { p: 1, duration: 1.1, ease: "power1.inOut" }, t0 + .3);
      DRAW.push(() => { pct.textContent = Math.round(st.p * 100) + "%"; });
    } else {
      const text = (wn.lines || []).join("\n"), pre = document.createElement("pre"); pre.className = "wtext"; body.append(pre);
      DRAW.push(t => { const n = Math.max(0, Math.floor((t - t0 - .15) * FPS)); pre.textContent = text.slice(0, n); });   // 1 char / frame
    }
    return el;
  });
  return at + (wins.length - 1) * gap + 1.4;
}

/* 14 · Retention diagnostic: axes, the curve drawing on, a red marker circle on the drop-off, then a "Fix list". */
function retention(K, svg, { x, y, w, h, data, dropAt, label, at, ink = "#111827", curve = "#2B6CEE", red = "#EF4444" }){
  const P = (i, v) => [x + i / (data.length - 1) * w, y + h - v * h];
  const mk = (tag, attrs) => { const e = document.createElementNS(SVGNS, tag); Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v)); svg.append(e); return e; };
  const axes = mk("path", { d: `M${x},${y} L${x},${y + h} L${x + w},${y + h}`, fill: "none", stroke: ink, "stroke-opacity": .35, "stroke-width": 1 });
  const line = mk("path", { d: "M" + data.map((v, i) => P(i, v).join(",")).join(" L"), fill: "none", stroke: curve, "stroke-width": 2.5, "stroke-linejoin": "round", "stroke-linecap": "round" });
  const [cx, cy] = P(dropAt, data[dropAt]), r = 22;
  const ring = mk("path", { d: `M${cx + r},${cy - 4} A${r},${r} 0 1,1 ${cx + r - 1},${cy - 9}`, fill: "none", stroke: red, "stroke-width": 3.5, "stroke-linecap": "round" });
  const tag = mk("text", { x: cx + r + 8, y: cy + 5, fill: red, "font-size": 16, "font-weight": 700, class: "mono" }); tag.textContent = label;
  for (const [p, t0, d] of [[axes, at, .35], [line, at + .3, .8], [ring, at + 1.25, .28]]) {
    const L = p.getTotalLength();
    K.inn(p, { strokeDasharray: L, strokeDashoffset: L, opacity: 0 }, { strokeDashoffset: 0, duration: d, ease: p === line ? "power1.inOut" : SNAP }, t0);
    K.T.set(p, { opacity: 1 }, t0);   // round caps: invisible until the stroke starts
  }
  K.inn(tag, { opacity: 0, x: -6 }, { opacity: 1, x: 0, duration: .2, ease: SNAP }, at + 1.5);
  return at + 1.7;
}
function fixList(K, el, items, { at, step = .35, check = "#16A34A" }){
  el.innerHTML = items.map(s => `<div class="fx"><b class="fxbox"><i class="fxck" style="background:${check}"></i></b><span>${s}</span></div>`).join("");
  [...el.children].forEach((row, i) => {
    K.inn(row, { opacity: 0, y: 10 }, { opacity: 1, y: 0, duration: .22, ease: SNAP }, at + i * step);
    K.inn(row.querySelector(".fxck"), { scale: 0 }, { scale: 1, duration: BADGE.duration, ease: BADGE }, at + i * step + .18);
  });
  return at + items.length * step + .3;
}

/* 15 · Rolling odometer: each digit is a column of 0-9 that rolls, with a mechanical carry (tabular digits) */
function odometer(K, el, { from = 0, to, at, dur = 1.4, sep = ",", digitH = 64 }){
  const n = String(Math.round(to)).length, val = t => from + (to - from) * SNAP(Math.max(0, Math.min(1, (t - at) / dur)));
  const groups = []; for (let i = n - 1; i >= 0; i--) { groups.push(i); if (i > 0 && i % 3 === 0 && sep) groups.push(-i); }   // -i: the separator right of digit i
  el.classList.add("odo"); el.style.height = digitH + "px";
  const parts = groups.map(g => {
    const c = document.createElement("span");
    if (g < 0 || Object.is(g, -0)) { c.className = "osep"; c.textContent = sep; el.append(c); return { c, sepOf: -g }; }
    c.className = "ocol"; c.innerHTML = Array.from({ length: 11 }, (_, d) => `<b style="height:${digitH}px;line-height:${digitH}px">${d % 10}</b>`).join("");
    el.append(c); return { c, i: g };
  });
  const cols = parts.filter(q => q.i !== undefined), seps = parts.filter(q => q.sepOf !== undefined);
  DRAW.push(t => {
    const v = Math.max(0, val(t)), speed = Math.abs(v - val(t - 1 / FPS));   // units per frame
    for (const { c, i } of cols) {
      const p = 10 ** i, base = Math.floor(v / p) % 10, rem = v % p;
      // carry only while the digits below roll over; a digit moving > half a step per frame snaps (no half-digits)
      const frac = speed / p > .5 ? 0 : i === 0 ? v % 1 : Math.max(0, Math.min(1, rem - (p - 1)));
      c.style.transform = `translateY(${-(base + frac) * digitH}px)`;
      c.style.opacity = i > 0 && v < p ? 0 : 1;          // leading zeros hidden, but they keep their width (no jumping)
    }
    for (const { c, sepOf } of seps) c.style.opacity = v >= 10 ** sepOf ? 1 : 0;
  });
}

/* 16 · Chevron wipe (»») into the next scene, and the CTA card with a DM preview */
function chevronWipe(K, parent, { at, dur = .5, color = "#2B6CEE", ink = "#FFFFFF", from, into }){
  const band = document.createElement("div"); band.className = "chev";
  band.style.background = color;
  band.innerHTML = `<span style="color:${ink}">»»»»»»</span>`;
  Object.assign(band.style, { width: W * 1.6 + "px", left: 0 }); parent.append(band);
  K.inn(band, { x: -W * 1.6, opacity: 1 }, { x: W, duration: dur, ease: "power2.inOut" }, at);
  if (from) K.off(from, at + dur * .5); if (into) K.on(into, at + dur * .5);   // the scene swaps while the band covers the frame
}
function ctaCard(K, el, { at, keyword, reply, handle = "@you", accent = "#2B6CEE" }){
  el.innerHTML = `<div class="ctap" style="background:${accent}">Comment "${keyword}"</div>
    <div class="dm"><div class="dmh"><i></i><b>${handle}</b></div><div class="dmb you">${keyword}</div><div class="dmb them"><span class="dmt"></span></div></div>`;
  const pill = el.querySelector(".ctap"), dm = el.querySelector(".dm"), you = el.querySelector(".you"), them = el.querySelector(".them"), typed = el.querySelector(".dmt");
  K.inn(pill, { opacity: 0, scale: 1.4, rotation: -3 }, { opacity: 1, scale: 1, rotation: 0, duration: STAMP.duration, ease: STAMP }, at);
  K.inn(dm, { opacity: 0, y: 30, filter: "blur(6px)" }, { opacity: 1, y: 0, filter: "blur(0px)", duration: .3, ease: SNAP }, at + .5);
  K.inn(you, { opacity: 0, scale: .8 }, { opacity: 1, scale: 1, duration: .2, ease: SNAP }, at + .85);
  K.inn(them, { opacity: 0, scale: .8 }, { opacity: 1, scale: 1, duration: .2, ease: SNAP }, at + 1.25);
  DRAW.push(t => { const n = Math.max(0, Math.floor((t - at - 1.35) * FPS)); typed.textContent = reply.slice(0, n); });
  return at + 1.35 + reply.length / FPS + .4;
}

/* Shockwave ring: the drop (acid-teaser) or the clean-file moment (11) */
function shockwave(K, parent, { x, y, at, color = "#B8FF2C", size = 1100, dur = .6 }){
  const r = document.createElement("i"); r.className = "shock";
  Object.assign(r.style, { left: x - size / 2 + "px", top: y - size / 2 + "px", width: size + "px", height: size + "px", borderColor: color });
  parent.append(r);
  K.inn(r, { scale: 0, opacity: 1 }, { scale: 1, opacity: 0, duration: dur, ease: "expo.out" }, at);
}
```

## Example (from the test page)

```js
// syncText(t) starts with:  for (const d of DRAW) d(t);
// build():
const K = { T, inn, on, off };
captionBar($("#cap"), [{ w: "You", s: .1, e: .3 }, { w: "don't", s: .3, e: .5 }, { w: "need", s: .5, e: .7 },
  { w: "100", s: .7, e: 1, accent: true }, { w: "posts.", s: 1, e: 1.4 }], { ink: "#111827", dim: "rgba(17,24,39,.45)", accent: "#2B6CEE" });
rackFocus(K, $("#hero"), B.card);
figmaBox(K, $("#s1"), $("#hero"), B.box, { label: "Hero metric · 700×260" });
markerX(K, $("#svg1"), { x: 270, y: 325, size: 150, at: B.mark });
stamp(K, $("#stamp"), { at: B.stamp });
isoSlab(K, $("#svg2"), { ox: 270, oy: 260, w: 210, d: 210, h: 75, color: "#7CE8FF", ink: "#18181B", left: "What does", right: "it do?", at: B.slab1 });
// SFX: [B.card, "pop"], [B.box, "click"], [B.mark, "swish"], [B.mark + .23, "swish"], [B.stamp + .12, "stamp"], [B.slab1 + .1, "land"]

// 13-16 (from the second test page):
windowStack(K, $("#s1"), [{ title: "Terminal", kind: "terminal", lines: ["$ claude \"make the launch reel\"", "> reading brief.md", "> 6 scenes planned"] },
  { title: "script.md", kind: "doc", lines: ["HOOK  You don't need 100 posts.", "PROOF 3 reels, 1 system."] },
  { title: "Render", kind: "render", lines: ["Rendering 1080×1920 · 30 fps"] }], { at: B.win });
retention(K, $("#svg"), { x: 60, y: 170, w: 420, h: 220, data: [1, .38, .33, .31, .3, .29, .28, .27], dropAt: 1, label: "-62% at 0:03", at: B.ret });
fixList(K, $("#fix"), ["Result in the first frame", "Caption on every word", "One CTA"], { at: B.fix });
odometer(K, $("#odo"), { from: 0, to: 1000000, at: B.odo });
shockwave(K, $("#s4"), { x: W / 2, y: H * .45, at: B.drop });
chevronWipe(K, $("#stage"), { at: B.wipe, from: $("#s4"), into: $("#s5") });
ctaCard(K, $("#cta"), { at: B.cta, keyword: "REELS", reply: "Here's the full system", handle: "@smartgears.ai" });
```

The CSS these need (stage px), to adapt to the brand tokens:

```css
.win{position:absolute; background:#fff; border:1px solid #E2E8F0; border-radius:10px; box-shadow:0 10px 30px rgba(0,0,0,.25); overflow:hidden}
.win-d{background:#13161F; border-color:#222634; color:#E5E7EB}
.wbar{height:26px; display:flex; align-items:center; gap:6px; padding:0 10px; border-bottom:1px solid rgba(127,127,127,.2)}
.wbar i{width:9px; height:9px; border-radius:50%} .wbar span{margin-left:8px; font:600 12px/1 var(--f-display); opacity:.7}
.wbody{padding:12px 14px} .wtext{margin:0; font:500 14px/1.45 var(--f-mono); white-space:pre-wrap}
.wbarbg{height:10px; border-radius:5px; background:rgba(127,127,127,.25); overflow:hidden} .wfill{height:100%}
.wpct{font:700 30px/1 var(--f-mono); margin-top:14px; font-variant-numeric:tabular-nums}
.fx{display:flex; align-items:center; gap:12px; margin:0 0 12px; font:600 20px/1.2 var(--f-display)}
.fxbox{width:24px; height:24px; border:2px solid currentColor; border-radius:6px; position:relative} .fxck{position:absolute; inset:3px; border-radius:3px}
.odo{display:inline-flex; overflow:hidden; font:800 56px/1 var(--f-display); font-variant-numeric:tabular-nums}
.ocol{display:flex; flex-direction:column} .osep{align-self:flex-end; line-height:64px}
.chev{position:absolute; top:0; height:100%; z-index:40; display:flex; align-items:center; justify-content:center; overflow:hidden}
.chev span{font:800 240px/1 var(--f-display); letter-spacing:-.1em; white-space:nowrap}
.ctap{color:#fff; font:800 30px/1 var(--f-display); padding:18px 28px; border-radius:999px; white-space:nowrap}
.dm{width:360px; background:#fff; border:1px solid #E2E8F0; border-radius:18px; padding:14px}
.dmh{display:flex; align-items:center; gap:8px; font:700 14px/1 var(--f-display)} .dmh i{width:22px; height:22px; border-radius:50%; background:var(--accent)}
.dmb{max-width:80%; padding:9px 12px; border-radius:14px; font:600 15px/1.3 var(--f-display); margin:6px 0}
.dmb.you{margin-left:auto; width:max-content; background:var(--accent); color:#fff} .dmb.them{background:#F1F5F9}
.shock{position:absolute; border:2px solid; border-radius:50%; box-sizing:border-box}
```

Word timings for the caption bar come from the voiceover: `scripts/footage/transcribe.py` on the take gives
word-level times; an ElevenLabs voice can return them directly (with-timestamps).

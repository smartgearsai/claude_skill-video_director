# Match: reverse-engineer a motion and rebuild it until the numbers agree

Read this when the user wants a specific motion rebuilt, not just a format copied: "make it move exactly like this",
"same animation as this reel / this site", "clone this transition / loader / hero / card reveal", "match this gif",
"0:03 to 0:05 of this video, ours should do that". The teardown (`references/teardown.md`) says how a whole film was
made and why it works; Match goes down to the frame for one shot, one transition or one widget: every element's start,
duration, easing, stagger and distance, measured, rebuilt, re-measured.

The deliverable is the rebuilt motion **plus evidence**: a spec of numbers, side-by-side sheets and a last comparison
round. Never "it looks about right". Method adapted from reanimate (MIT, Niaz Morshed): record → spec → build →
record the clone the same way → compare → fix the biggest difference → repeat.

## 0. Scope (three lines at the top of `match/<name>/spec.md`, before any capture)

- **Target**: exactly what to rebuild, as narrowly as the user said it (file + time range + "the card in the middle",
  or URL + selector + trigger). Rebuild that, not the rest of the video or page.
- **Destination**: where the rebuilt motion lives:
  - a shot in our film → the native engine page (or the HyperFrames / Remotion composition already in use);
  - a component in the user's website or app → their codebase, in the animation stack it already uses
    (read `package.json`; don't add GSAP to a CSS project);
  - a reusable device for later films → a block in the project's page plus a note in `TASTE.md`.
- **Fidelity**, from the user's words, stated in the first message:

| Level | When | Must match | May differ |
|---|---|---|---|
| **motion** (default) | "move like this", "same animation", "feel like theirs" | trigger, order, stagger, every step's timing (±80 ms), easing family, direction and distance relative to element size, layout proportions | copy, colours, fonts, images, brand |
| **pixel** | "match it exactly", "pixel-perfect", "1:1" | all of the above + fonts, sizes, colours, spacing, radii, shadows, assets; mean mismatch ≤ 2 % | nothing they didn't ask to change |
| **mixed** | "like this but with our three features", "clone it and add X" | the cloned part at one of the levels above | the additions, kept separate and shown, checked only for not breaking the cloned motion |

Pixel fidelity on someone else's brand is a copy, not a reference: our films keep the user's brand (motion level).
Pixel level is for the user's own material (re-creating their old After Effects intro in code, porting their site's
animation into a reel) or a private study. Never ship another company's logo, product shots or footage.

## 1. Setup

Everything goes in `match/<name>/` inside the project, one folder per round (`ref/`, `clone-1/`, `compare-1/` …):
the rounds are the proof. Video, gif and our own renders need only Python + numpy + ffmpeg (Step 0 already checked).
Live websites need Bun once (`references/match.md` › Live website).

## 2. Capture the reference

| Source | How | What you get |
|---|---|---|
| **Video, screen recording, reel** | `python3 $VD/scripts/motion/frames.py ref.mp4 --probe`, then a quick look at 2 fps to pick the range and crop, then the real extraction at 25-30 fps: `frames.py ref.mp4 --out match/<name>/ref/frames --fps 30 --start 0:03 --end 0:05.5 --crop x,y,w,h --width 540` | numbered frames + `frames.json` |
| **Gif** | the same, at the gif's own fps (`--probe` prints it, usually 10-20) | timing is quantised to its frame delays: ±1 frame |
| **Live website** (hover, scroll, load, click, drag, loops; also canvas/WebGL/three.js) | the browser capture, below | frames + `inspect.json` (the declared CSS/WAAPI animations with exact durations, delays and easings) + `track.json` (every tracked element's position, size, opacity and transform on every frame) |
| **Lottie / prototype export** | the file is the spec: read layers, keyframes and bezier handles (`fr`, `ip`, `op`, `ks`); don't re-derive from pixels | |
| **YouTube / Loom / Vimeo / a login page** | can't be fetched here: ask for the file or a screen recording, and do everything else meanwhile | |

Crop out browser chrome, cursors, platform UI and watermarks. Note any screen-recording scale (Retina = 2×) so pixel
distances convert: `distance_css = distance_video × viewport_width / crop_width`.

Then look, all of it: `python3 $VD/scripts/motion/sheet.py filmstrip --frames match/<name>/ref/frames --out match/<name>/ref/sheets`.
Read every sheet, not the first one. The easing lives in the middle frames.

### Live website

Bun scripts, from reanimate, bundled in `$VD/scripts/web/` (never write into `$VD`; copy it out once):

```bash
cp -r "$VD/scripts/web" ~/.cache/video-director/web && bash ~/.cache/video-director/web/setup.sh   # once: playwright, chromium (~250 MB)
W=~/.cache/video-director/web
bun $W/capture.ts --url https://example.com --out match/<name>/ref --viewport 1440x900 --selector "section.hero" \
    --trigger load|scroll|hover|leave|move|drag|click|none --duration 3000 --track "section.hero h1, section.hero .cta"
```

Find the selector with `bun $W/capture.ts --url … --no-video --selector body` (dumps every node with its rect). Triggers:
`load` (page-load animations), `scroll` (scroll reveal; `--scroll-to PX` for scroll-linked), `hover --target ".card"`,
`leave --pre-hover ".card"`, `move --target … --path "0.1,0.1;0.9,0.9"` (pointer-follow), `drag` (globes, sliders),
`click --target …`, `none` (loops: capture 2-3 periods). `--pre-js "…"` dismisses cookie banners or opens a state.
`--clock virtual --seed 1` makes every frame exact and every capture identical (use it for canvas, particles, anything
random or JS-driven); add `--gl --assets` for canvas/WebGL/three.js and read `references/webgl.md`.
`bun $W/capture.ts --help` lists everything. Sites that block headless browsers: record the screen in a real browser
and use the video path.

## 3. Measure: turn frames into numbers

Get each number from the best source available, in this order:

1. **Declared** (websites): `inspect.json › animations` (CSS animations, transitions, Web Animations: `timing.duration`,
   `delay`, per-keyframe `easing`, iterations). When present it is the spec; copy it.
2. **Tracked**: a curve per element and property, fitted.
   - Websites: the capture's `track.json`.
   - Video, gif, our render: `python3 $VD/scripts/motion/track.py --frames match/<name>/ref/frames --box "card=x,y,w,h" --box "title=x,y,w,h" --at <frame where they rest> --empty <frame where they're absent> --out match/<name>/ref/track.json`
     (template matching with scale, optional `--rotate`; `--empty` adds an opacity estimate, which catches fades).
     Box each moving element tightly on a frame where it is complete and at rest (usually the last). Lost frames
     (`score` < 0.45) are where it isn't visible yet; read those on the frames.
   - Then, per element and property: `python3 $VD/scripts/motion/easing.py --track …/track.json --el card --prop cy`
     (props: `x y cx cy w h scale rotate opacity`; browser tracks also `translateX translateY scaleX scaleY`). It prints
     the delay, the duration, overshoot, the five best-fitting easings, and `useInClone` (the GSAP / CSS / Framer
     values). Overshoot > 2 % prints a spring (stiffness, damping) that reproduces it. One move per fit: limit with
     `--from-ms/--to-ms` when an element rises and later leaves.
3. **Read off the frames** (anything the tracker can't hold: a mask wipe, a morph, text typed on): first frame that
   changes, last frame that changes → `start = first/fps`, `duration = (last − first + 1)/fps`. Easing from where the
   midpoint lands: more than half the distance by a third of the time = ease-out; less than a quarter = ease-in;
   symmetric = in-out; even steps = linear; past the end and back = back/spring.

**Staggers**: the gap between siblings' start frames; note whether it is constant (+80 ms each), growing (an ease on
the stagger), or per word/character.

### The spec (`match/<name>/spec.md`)

```markdown
# <name> motion spec
Target: <file 0:03-0:05.5, crop … | url + selector + trigger>   Size: 540x960   Fps: 30
Destination: part2.html shot 4 (native engine, GSAP) | src/components/Hero.tsx (Framer Motion)
Fidelity: motion | pixel | mixed (additions: …)
Reference capture: match/<name>/ref (command: …)

## Structure (static)
| element | box at rest (x,y,w,h) | notes (clipped by, z-order, transform origin) |

## Timeline (t = 0 is the trigger / the start of the range)
| # | element | property | from → to | start ms | duration ms | easing | stagger | source |
| 1 | card | translateY, opacity | 60px → 0, 0 → 1 | 400 | 750 | power2.out (easeOutCubic) | – | track.py + easing.py |
| 2 | title words | translateY (clipped) | 110% → 0 | 520 | 600 | expo.out | +60 ms per word | frames #16-#34 |
Total length: … ms   Last visible change: … ms

## Style facts the motion depends on (all of them, if pixel)
## Additions (mixed only)
```

Every row becomes a check in step 5. A row with "?" means the frames haven't been read yet. Also write down what does
**not** move: a clone that animates something the reference holds still fails just as much.

### Patterns worth naming (saves rounds)

| Pattern | Tell-tale frames | Typical numbers |
|---|---|---|
| fade-up stagger | siblings rise 16-48 px while fading, each a little later | 500-800 ms, expo/quint out, stagger 60-150 ms |
| text reveal (lines, words, chars) | pieces appear in order, clipped by their line box | 600-1000 ms, 20-50 ms per piece |
| clip/mask reveal | content uncovers along an edge, no fade | 800-1200 ms, in-out |
| scale-in (modal, card, menu) | grows from 0.9-0.96 with a fade, from its anchor | 150-250 ms, out |
| hover lift | up 2-8 px, shadow grows | 150-300 ms, out |
| marquee / conveyor | constant slide of a duplicated row | linear; measure the period, not an easing |
| scroll-linked, pinned, parallax | moves only while scrolling | value per scroll px, ratios 0.2 / 0.5 / 1 |
| count-up, typewriter, odometer | numbers or letters change per frame | duration + easing on the value |
| spring | overshoots, settles (sometimes twice) | stiffness/damping from overshoot and settle time |
| loop / pulse | value oscillates | period 1-2 s, in-out, alternate |
| match cut / shape morph between shots | one shape carries across the cut | the hand-off frame, the curve on each side |
| camera push or whip | everything scales or slides together | one transform on a parent; measure on the biggest element |
| shader clock, uniform tween, pointer lag (WebGL) | see `references/webgl.md` | |

## 4. Build

In the destination's own stack, from the spec, keeping the reference's structure where tracked elements need an
equivalent (a clipped wrapper stays a clipped wrapper).

- **Native engine** (`references/engine-native.md`): put each row on the page's GSAP timeline at its start time with
  the fitted `duration` and `ease` (`useInClone.gsap`); staggers as `stagger: { each: 0.06 }` or explicit
  `base + i × step`; springs as `back.out` / `elastic.out` or a sampled curve. Give the page the reference's size and
  fps for the match, or a stage whose cropped area is the same pixel size after `--width`.
- **The user's website / app**: CSS keyframes or transitions → Web Animations → the motion library they already use.
  Easing equivalents come out of `easing.py` (`css`, `gsap`, `framer`); spring from the measured overshoot:
  ζ from overshoot (10 % → 0.59, 5 % → 0.69, 20 % → 0.46), stiffness from settle time, mass 1. Render the pre-motion
  state in CSS so the first frame already matches, keep `forwards` fill, transform-origin, `overflow: hidden` wrappers
  and transform order as in the reference, and respect `prefers-reduced-motion`.
- **Mixed**: additions in their own blocks/components, listed under "Additions" in the spec.

## 5. Verify, fix, repeat

Record the clone exactly like the reference, changing only the source and the output folder:

| Reference was | Record the clone with |
|---|---|
| a video / gif | `node $VD/scripts/render.mjs part.html --video --draft --out match/<name>/clone-1` then `frames.py match/<name>/clone-1/picture.mp4 --out match/<name>/clone-1/frames` with the **same** `--fps`, `--width` (and crop, if the clone has the same framing) |
| a website capture | the same `capture.ts` command with `--url <the clone page or dev server>` and `--out match/<name>/clone-1` |

Then:

```bash
M=$VD/scripts/motion
python3 $M/compare.py --ref match/<name>/ref/frames --clone match/<name>/clone-1/frames --out match/<name>/compare-1
python3 $M/sheet.py compare --ref match/<name>/ref/frames --clone match/<name>/clone-1/frames --diff match/<name>/compare-1/diff --out match/<name>/compare-1/sheets
python3 $M/track.py --frames match/<name>/clone-1/frames --box "card=…" --at … --out match/<name>/clone-1/track.json   # video clones
python3 $M/easing.py --track match/<name>/ref/track.json --el card --prop cy --compare-track match/<name>/clone-1/track.json
```

Canvas/WebGL: also `bun $W/gl.ts compare --ref ref --clone clone-1`. Look at the compare sheets yourself every round:
the numbers say something is off, the sheets say what.

**Reading `compare.py`**: `offset` = the clone frame matched to reference frame 0 (a large one means the clone starts
early or late: fix the delay, don't hide it behind alignment). `meanMismatch` = share of pixels that differ (pixel
level reads it directly; motion level reads it as a trend: low at rest, spiking only where states differ). The
**motion window** and its **timing error** (start, end, duration, peak) are the main motion metric, independent of
colours and copy. The **activity curve** shows the easing as bars: same shape = same easing and stagger.

**Pass, motion level** (per spec row): start/end/duration error ≤ 0.08 s; same easing family and
`meanAbsDiffPctOfTravel` ≤ 5 %; stagger order and gaps within 0.04 s; distance within 10 % relative to the element,
same direction; nothing moves that the reference holds still; the sheets show the same state at the same time.
**Pixel level** adds: mean mismatch ≤ 2 %, no frame over 5 %, at-rest frames ≤ 0.5 %, same fonts, colours, sizes and
assets. Compressed video references: `--pixel-threshold 0.15`; grain or particles placed differently: report
`--blur 4` beside the sharp number.

| Symptom | Usual cause | Fix |
|---|---|---|
| everything shifted by the same amount, same shape | a delay or trigger latency | adjust the start time |
| clone shorter and front-loaded | easing too strong (expo for quint), or the visible duration used instead of the fitted one | use `easing.py`'s fitted `durationMs` |
| bars even in the clone, spiky in the reference | linear or in-out where the reference eases out | change the easing family |
| the reference overshoots, the clone doesn't | bezier where it's a spring | back/elastic, or the spring from `easing.py` |
| stagger gaps differ | per-item delay maths | `base + index × step`; check which index |
| only the last frames differ | end state / fill mode | hold the end value (`forwards`) |
| high mismatch at rest | crop, size, font fallback, colour | fix the capture first, then the style |
| activity where the reference is still | a stray tween, a hover state, a looping idle | remove it |

Loop: change the smallest thing the evidence points at, re-record, re-compare. Expect 2-5 rounds. After 5 rounds
without progress on a row, stop and report it with its numbers and the reason (a font you may not use, a shader or
footage you may not copy, a spring approximated). Never loosen a threshold quietly; if a looser bar seems fine, say
which and why. If the reference itself varies between captures (random content, A/B variants), compare it against a
second capture of itself first: that is the noise floor.

## 6. Report (and back into the film)

The final message stands on its own:
- fidelity level, what was rebuilt, what was added;
- where it lives (page + shot number, or the files) and how it is triggered;
- the last round as a table: element / property · timing error (start/end/duration) · easing ref → clone ·
  mismatch mean / worst · pass/fail;
- the compare sheets (show them);
- residual differences, each with a number and a reason.

When the match is a shot in our film, the spec rows go into `SPEC.md` for that shot and the normal workflow resumes
(stills review, render, sound). The sound of the reference is measured by `reference.py` (effects tied to cuts and
switches): place ours with the same density on the same events.

## Pitfalls that waste rounds

- Different fps, crop or width between the reference and the clone: `compare.py` warns; fix the capture before the code.
- Judging from the first and last frame only: the easing is in the middle frames. Read the sheets.
- Fonts: a fallback font changes every frame's pixels. Pixel level: load the same font before judging. Motion level:
  ignore text pixels and read the timing.
- A reference recorded on a warm page vs a clone captured cold: start both from rest (`--wait-before`, or restart the
  animation with `--pre-js`).
- Scroll-driven motion is a function of scroll position, not time: same `--scroll-steps`/`--scroll-ms` on both, compare
  per `scrollY`.
- GSAP / Framer springs ignore `--playback-rate`: use `--clock virtual` and fit springs by overshoot and settle time.
- Video of someone's screen: crop out the cursor and chrome; raise `--pixel-threshold` a little rather than chasing
  compression noise.
- Rebuilding a shader from screenshots: the `--gl` trace already holds its source and constants.

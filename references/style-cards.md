# Style cards

Each card is a set of decisions to write into the storyboard: what it looks like (and is NOT), how to build it in
the native engine, how it moves, its camera and transitions, its type, its sound (kit from `sound.md`, bed from
`music_bed.py`) and its usual mistakes. Read only the cards you are offering. Pick by what the film has to DO
(`styles.md` → "Choosing"), not by what looks fashionable.

Shared build tricks, referred to below:
- **Stepped motion**: hand-made looks move on twos: `const ts = Math.floor(t * 12) / 12` for the elements, while the
  camera stays smooth. All-smooth reads corporate; all-stepped judders.
- **Line boil**: per stepped frame, jitter a path's points by 0.5-1.5 px with `mulberry(seed + step)`.
- **Write-on**: SVG `stroke-dasharray = length`, `stroke-dashoffset = length * (1 - p)`.
- **Textures** (paper grain, halftone, film grain): draw once at load on a canvas, use as an image; never animate a
  big CSS `filter` (slow to screenshot). Grain can also go on afterwards with ffmpeg (`noise=alls=8:allf=t`).
- **Low-res pixel stage**: draw on a small canvas (e.g. 320×180), `imageSmoothingEnabled = false`, scale up by CSS
  with `image-rendering: pixelated`.
- **Log zoom**: zoom by a constant ratio per frame, `z = z0 * (z1 / z0) ** ease(p)`; linear zoom starts slow and
  ends violently.

## Contents
A. Product and UI: calm-demo · one-take · hype · strobe · walkthrough · glass · keynote · terminal · hud ·
   acid-teaser · figma-explainer · chromatic-blueprint (SaaS and app ads; devices in `motion-primitives.md`)
B. Explainers: flat-science · evidence-board · whiteboard · storytime · kinetic-type · transform · data-chart ·
   isometric · teardown · blueprint · map · article
C. Editorial and print: editorial · swiss · risograph · collage · silkscreen · newsreel · spy-titles · art-deco
D. Hand-made and painting: watercolour · ink-wash · impasto · one-line · crayon · pen-and-wash · posterised-2d
E. Retro and games: pixel · crt · vaporwave · rubber-hose · mid-century · cel-80s · silent-film
F. Materials and 3D: paper-popup · papercut-light · brick-toy · tilt-shift · low-poly · stained-glass
G. Art movements as a material layer: flow-strokes · dabs · pointillism · ben-day · bauhaus · constructivism ·
   cubist · cut-outs · ukiyo-e · mosaic · nouveau · gold-leaf · warp · shadow-puppet
H. Footage-led: talking-head · showreel

---

## A. Product and UI

### calm-demo · calm premium product demo · kit soft · bed mallets or ambient
- **Looks like**: a light, airy canvas (#F7F7F8), one short line of text at a time, then the product's own UI rebuilt
  cleanly and shown big. **Not**: a slideshow of screenshots, glassmorphism everywhere, a busy background.
- **Build**: text scenes and UI scenes alternate and almost never share the frame. Rebuild the real UI (layout, labels,
  colours, radii) in HTML, cropped to the part that matters. Believable example content; no invented metrics.
- **Motion**: typing ~25 characters/s, a 0.5 s hold after each result; a macOS-like cursor moving on gentle curves,
  arriving a beat early, a press dip and a soft ripple.
- **Camera/transitions**: no hard cuts. A small title line types in, the camera pushes in until it spans ~75 % of the
  width, then glides on to the UI; inside a UI scene push in, ride, pull back to show the whole screen for a beat.
  Scene changes are camera moves or a soft blur-dissolve on the plain canvas.
- **Type**: the brand font, else Inter/Geist; small regular weight (it gets big through the camera, not the font size).
- **Sound**: soft clicks, key ticks while typing, a light tick per result; a warm 100-110 bpm bed with a lift into the
  closer. **Watch out**: more than one accent colour, bouncy easing, emoji, big drop shadows.

### one-take · one-take journey (a hero element travels the workflow) · kit soft · bed pulse
- **Looks like**: one simple hero (a ball, a cursor, a file, a message) travels through the product's workflow laid out
  as stations on one big canvas (~3× the frame); each station visibly reacts as it passes; the camera follows; at the
  end it pulls out to reveal the whole course. **Not**: scenes that replace each other.
- **Build**: stations = real UI elements (toggle, slider, notification stack, keyboard, list, chart, chat, send button)
  that change because of the hero. Paths: rolls with an ease or spring, hops as parabolas with one gravity constant,
  contacts on beats; squash ~1.25×0.8 for 60 ms on impact, stretch along velocity in flight. Bake anything that needs
  history into a table at load.
- **Camera**: target = hero + a 0.15 s velocity lead blended with the station's anchor, smoothed by a critically damped
  spring; tight on interactions (hero 50-70 px on a 1080p frame), wider in flight. Hold 0.5 s on the payoff, then the
  reveal: ease out to ~0.3× with a 15-25° 3D tilt.
- **Loop**: the last station launches the hero back to the first while every station resets in reverse; the loop point
  is the landing on the first station (`seek(duration)` = `seek(0)`).
- **Sound**: a small pitched sound per contact from one material set, whooshes under flights only.
  **Watch out**: the hero passing through things (lay out falls as a staircase), the camera jerking on impacts.

### hype · beat-locked hype / showreel · kit punch · bed drive 120-140 bpm
- **Looks like**: 6-8 scenes of 1.5-3 s, every big change on a beat, a shape that carries the eye across every
  transition (a spark becomes a line, the line a frame, the frame a word). **Not**: random cuts, particles, glows.
- **Build**: scene types to choose from: a spark open on a faint grid; a brand slam (heavy grotesk, letters revealed by
  masks on 1/16 notes); a kinetic triplet (three words, two beats each, own background each); one signature visual (a
  3D field of cubes rippling, drawn with your own projection); a tilted UI micro-moment; real proof only; a morph bridge
  to the logo; an end card held 2 s.
- **Motion**: overshoot slightly (spring damping 0.6-0.7) on impacts, then settle; typography on 1/8 or 1/16 notes.
- **Transitions**: objects, not cuts: a flood, a wipe by a growing bar, a dot that grows into the next background, a
  word that zooms through the camera. A tiny HUD (corner brackets, scene counter) is part of this look only; elsewhere
  corner labels read as an AI tell. **Sound**: kick every beat, clap on 2 and 4, risers into the slam and the end card,
  an impact on each flood. **Watch out**: more than 3 colours in a scene, any scene without motion.

### strobe · kinetic strobe · kit punch · bed drive
- **Looks like**: a dark ground, one acid accent, giant heavy words, hard cuts every 0.3-0.5 s on the beat, walls of
  scrolling text. Best for launch teasers built on pain → product.
- **Build**: full-bleed type at 30-60 % of the frame height; an accent flood on the payoff; a slice glitch (the frame cut
  into horizontal bands offset for 2-3 frames) on the reveal. **Motion**: stepped hits, no easing on the cuts.
- **Sound**: hits on the cuts, a glitch ending on the reveal, a sub under the logo. **Watch out**: unreadable lines
  (each must stay 0.5 s + 0.06 s per character), the same cut length every time (vary 0.3/0.5/0.8).

### walkthrough · UI walkthrough / living screencast · kit crisp · bed pulse or mallets
- **Looks like**: the real product, shown up close and used: typing, results appearing, a cursor; optionally a small
  mascot or pointer that lives on the screen. **Not**: whole pages as thumbnails expecting their motion to read.
- **Build**: full-frame UI or one live component in a card; the cursor drawn from a recorded or scripted path; the
  cause of every change is visible (a click, a keystroke). **Camera**: push in to the active area, ride, pull back.
- **Sound**: one click per press on the press frame, one key per character, dings stepping up a semitone, a soft chime on
  success. **Watch out**: personal data and badges in screenshots, a page reacting to nothing (reads as a screensaver).

### glass · glass UI in 3D / glass product · kit soft · bed ambient or cinematic
- **Looks like**: real screens as panels floating in depth or a product in a dark studio, shallow depth of field, one
  key light, glass that refracts. **Build**: CSS 3D (`perspective`, `rotateX/Y`) for panels; depth of field as
  pre-blurred copies of far panels; refraction and caustics drawn once at load as images. `backdrop-filter` is slow to
  screenshot: avoid big areas of it. **Camera**: slow orbit or drift; panels slot into place.
- **Sound**: minimal electronic, bowed-glass tones, a filtered tick grid, glass dings; never piano-and-strings.
  **Watch out**: everything glowing; slivers at panel edges when tilted (tilt so the bottom recedes).

### keynote · launch keynote · kit soft · bed mallets or cinematic
- **Looks like**: one thing per screen. Either the product screenshot or object full-bleed with the camera pushing in to
  the part being talked about, or a dark stage with big numbers and short names landing as they are spoken; light
  spots and frosted cards are optional wrapping, used sparingly.
- **Build**: eyebrow → product name → subtitle order; a number counts up and lands exactly when it's said (start the
  count 0.9 s earlier); screenshots scaled proportionally, key UI never cropped. **Camera**: blur-push between screens,
  a card that expands into the next screen. **Watch out**: a big number on a plain colour card (reads as a slide):
  land numbers on things in the film's world (a screen, a battery, a price tag).

### terminal · terminal / code · kit crisp · bed pulse
- **Looks like**: a terminal window, commands typed, check marks, rows staggering in, a slight 3D tilt.
- **Build**: ~1 frame per character, rows 6-12 frames apart; real-looking prompts; a caret that blinks only while idle.
  **Sound**: keys, ticks per row, a success chime. **Watch out**: unreadable 10 px monospace (≥ 13 px on the stage).

### hud · sci-fi hologram HUD · kit crisp or punch · bed cinematic
- **Looks like**: thin line UI over a subject, scanning sweeps, readouts locking on; glow allowed (it's about light).
- **Build**: SVG lines with write-on, rotating rings, numbers that settle; a scan band moving across. **Sound**: FM
  pings on lock-on, dry ticks that subdivide to accelerate, one beat of true silence before the big readout.
  **Watch out**: clutter; it must still read as one thing per moment.

### acid-teaser · acid kinetic teaser (no voice) · kit punch · bed drive, or a ~170 bpm DnB/UK-garage track
- **Looks like**: a deep olive-black ground (`#18220F`, radial vignette to `#0E1408`), cards `#233016` with a 1 px
  `#3A4D24` border, one acid-lime accent (`#B8FF2C`), off-white ink (`#E5E6DF`). Four dry seconds of file clutter and
  keystrokes, then the drop: a shockwave ring, full-frame strobes on the beat, tilted UI cards, lime glitch bars, the
  logo snapping on a downbeat. **Not**: neon glow, a rainbow, a voice-led explainer. `strobe` is any palette's
  hard-cut word wall; this is one specific look with a drop structure.
- **Build**: `FILM.fps = 60` (strobes and staggers need the finer grid; render time doubles). Strobe = `on/off` of a
  full lime layer for one beat with olive words on it. Tilted cards: `perspective(600px) rotateY(-4deg)
  rotateX(2deg)` on the stage. Glitch bars: 2-6 bars, 2-12 px tall, seeded, 2-4 frames each. Shockwave: a 1 px lime
  ring scaling from 0 to the frame diagonal in 0.6 s (expo out), fading 1 → 0. Primitives 7, 8, 11, 12, 13
  (the UI proof after the drop), 15, 16 and the shockwave (`motion-primitives.md`). Behind strobes and strikethroughs,
  a scrolling mono clutter wall at .22 opacity. Text: white `#FFFFFF` (16.5:1), muted `#7E8F6B` (4.7:1), ink on lime
  `#0E1408`. The CTA button may carry one soft lime glow (`0 0 35px rgba(184,255,44,.5)`): the film's only glow.
- **Motion**: stepped hits on cuts; type on 1/8 notes; at most 3 strobes in a row, then a clean bar.
  **Photosensitivity: never more than 3 flashes a second** (one per beat at 170 bpm is 2.8; a 0.25 s strobe is 4 a
  second and is out, whatever the reference does).
- **Type**: Plus Jakarta Sans 800, tracking -3 %, hero 80-110 px on the stage; JetBrains Mono for clutter and metadata.
  Strobe words ≤ 4, still held 0.5 s + 0.06 s per character.
- **Sound**: `key`/`click` in silence for the intro; `stop` → `sub` + `impact` on the drop (a sub alone is felt, not
  heard, on phone speakers); `hit` on strobes; `glitch` on the bars; music from the user, or AI music only if asked:
  "liquid drum and bass / UK garage breakbeat, 170 bpm, dark, driving, instrumental, 4 s silent intro".
  **Watch out**: unreadable strobe words; every cut the same length; more than one accent colour.

### figma-explainer · dual-polarity Figma explainer (voice-led proof reel) · kit crisp · bed ambient or pulse ~105 bpm
- **Looks like**: two polarities that swap at the story's turns:
  - **light** (systems, maths, the fix, the CTA): `#F7F8FA` ground, 1 px `#E5E7EB` grid, white cards with a 1 px
    `#E2E8F0` border and `0 6px 16px rgba(15,23,42,.06)`, ink `#111827`;
  - **dark** (baseline, reality check, pain, grit): `#0B0D12` ground, `#161922` grid, cards `#13161F` / `#222634`,
    ink `#E5E7EB`, and a faint top-centre beam (`radial-gradient(60% 45% at 50% 0%, rgba(43,108,238,.16), transparent 70%)`).
  - Accents: cobalt `#2B6CEE` (the spoken word, selection boxes, charts) and alert red `#EF4444` (marker strokes,
    circles, stamps).

  **Not**: bullet slides, or both polarities in one frame.
- **Polarity order**: light hook → dark baseline → light maths → dark pain → light fix → dark grit → light CTA (a 15-20 s
  reel uses 3-4 flips). The flip is never a cut: the hero card slides and drags the new ground behind it as a
  vertical wipe (8-12 frames, `SNAP`); the beam fades in over 12 frames after the dark ground lands.
- **Build**: primitives 1 (caption bar), 2, 3, 6, 10, 12, 13 (window pipeline, macOS dots `#FF5F56 #FFBD2E #27C93F`),
  14 (retention + fix list), 15 (odometer) and 16 (CTA card). Grid cells 20-24 px on the stage. Mockups carry believable metadata (`• saved 2s ago`,
  `v3 · client loved it`); any made-up figure carries `^ Values illustrative` on screen.
- **Contrast** (measured): cobalt on light 4.4 and on dark 4.2, so large words, boxes and lines only; red on light 3.5,
  so strokes and stamps only. Dimmed caption words are the ink at .45 (light, 2.9:1) or .42 (dark, 3.5:1), never a
  fixed grey (`#9CA3AF` at .42 is 1.4:1 on the light ground).
- **Motion**: rack-focus entrances 0.22-0.32 s; handles pop on the badge spring; the stamp (stiffness 420, damping 20)
  once per film. **This card's exceptions to the taste rules**: Figma handles and size tags are the look (elsewhere
  corner labels read as an AI tell), and the stamp's overshoot is the film's one allowed bounce.
- **Type**: Inter 600/700 (or the brand font); JetBrains Mono for metadata; Archivo Black for stamps.
- **Sound**: `click` on a selection box, `swish` per marker stroke, `stamp` on landing, `count` per split-flap rung
  (thinned), `pop` on entrances; a dry voice; bed "warm ambient piano and soft synth pulse, 105 bpm, hopeful,
  minimal", ducked under the voice. **Watch out**: the caption bar and a headline saying the same words (headlines
  show the noun); red small text; two stamps.

### chromatic-blueprint · chromatic blueprint and isometric (brand ad with voice) · kit crisp or soft · bed ~112 bpm funky muted guitar
- **Looks like**: one saturated colour block per scene, every scene on a 1 px architectural grid:

  | Scene | Ground and elements |
  |---|---|
  | effort | magenta `#FF1E8A`, ice-cyan `#7CE8FF` extruded slabs |
  | scroll noise | off-white `#F8FAFC` split / navy `#091126` dot-matrix panel |
  | data contrast | periwinkle `#4B89DC` snapping to midnight `#0D1538`, amber `#F59E0B` for "mediocre" |
  | rapid questions | terracotta `#E08A5E`, stacked cyan slabs |
  | walkthrough + CTA | cobalt `#1329A8` blueprint, white UI cards, coral `#F4976C` accents, grid labels `(A)(B)(C)(D)`, pink corner crosshairs |

  Ink is `#18181B` on light blocks and white on cobalt and navy. **Not**: two block colours in one scene.
- **Contrast fixes** (measured):
  - Magenta on periwinkle is **1.02:1, invisible**: put the data scene on midnight (magenta 4.9:1), or fill the
    radar with ink and stroke it magenta.
  - Pink on cobalt (3.0) is for strokes, crosshairs and type ≥ 32 px on the stage; coral on cobalt (5.0) is the safe
    small accent.
  - White on periwinkle (3.6) is for large type only.
- **Build**: primitives 4 (slabs with two-face questions: *What does it do? · Is it for me? · Can I see it work?*), 5,
  6, 7, 8 and 9. Flat light: three fixed tints per solid (top 100 %, left -12 %, right -24 %). One projection per
  film: true isometric, or the more dynamic `rotateX(55deg) rotateZ(-35deg)`, never both. 16:9 is primary; 9:16
  stacks the blocks (`formats.md`).
- **Motion**: slabs rise on the badge spring, 6 frames apart; conveyors linear; a block change is a colour flood
  carried by an object (`styles.md` → Transitions). **This card's exceptions**: stacked slabs carrying words are
  typography here, not an explanation (the `isometric` card's warning still holds for mechanisms); grid labels and
  corner crosshairs are the blueprint look.
- **Type**: Space Grotesk 700; IBM Plex Mono for grid labels and coordinates. Tiny technical tags on slab edges
  (`APP #02`, `01/03`); conveyor tabs pink `#FF1E8A`, coral `#F4976C`, lavender `#C4B5FD` (ink on lavender 9.6:1).
- **Sound**: `pop` sweeps on card entries, short `whoosh` per conveyor crossing, `land` per slab with a rising `step`;
  bed "upbeat funky muted-guitar groove, dry bassline, 112 bpm, confident, instrumental".
  **Watch out**: slab text hidden by the slab in front (space stacks by ≥ the slab height + depth × sin 30°).

## B. Explainers
Choose the grammar from what the narration is doing (see `styles.md` → "Choosing"); a film can change grammar between
sections, never inside one.

### flat-science · flat science explainer (the look popularised by channels like Kurzgesagt) · kit soft · bed ambient
- **Looks like**: an abstract idea drawn as a concrete object in a softly lit, flat world with no outlines; the camera
  travels between scales (cell → body → planet).
- **Build**: flat shapes with soft gradients and a rim light, rounded geometry, a dark-to-mid ground; the environment
  always gently alive (stars, particles drifting); the subject changes only on narration beats.
- **Camera**: log zoom; a lens-reveal (dive into an opening: the zoom factor must exceed the distance to the farthest
  screen corner ÷ the opening's radius); fill-the-frame and pull out into a match cut. Shots 7-9 s, a new visual unit
  every ~5-7 s. Ease (0.75, 0, 0.25, 1). **Watch out**: using it for news or claims with sources (flat cartoons weaken
  credibility); every shot moving the camera the same way.

### evidence-board · investigative collage (the look popularised by Vox explainers) · kit paper · bed minimal
- **Looks like**: the argument laid out on a desk of real material: printed photos with torn edges and tape, clipped
  articles, a red line or string connecting them, highlighter strokes on the sentence that matters.
- **Build**: paper texture ground; halftone photos; elements on stepped 12 fps (paper, highlighter, typing) while the
  camera moves smoothly, like an investigator's eye; real sources only, shown legibly.
- **Camera**: slow cards 3-7 s; push into a photo then hard cut; pan along the red line. Hard cuts on sentence breaks.
- **Sound**: paper, tape, stamps, a pen squeak, a typewriter. **Watch out**: fake archive material (never invent a
  document, a quote or a headline); without real material, choose another grammar.

### whiteboard · whiteboard / RSA style · kit paper · bed minimal or none
- **Looks like**: a hand or marker tip draws the explanation line by line on one big board, a sentence spoken, a
  sentence drawn; at the end the camera pulls out to show the whole board.
- **Build**: write-on strokes with a nib leading them; black plus one accent (orange or red); the drawing starts ~0.5 s
  after its phrase. **Camera**: pan across the board 1.2-2.4 s (sine in-out); long jumps as a 0.8 s whip with blur.
- **Sound**: every stroke sounds (filtered felt-on-board noise shaped by stroke speed), cap clicks, an eraser rub.
  **Watch out**: whole-screen swaps (the board must be one continuous surface).

### storytime · first-person story with a simple character · kit organic or soft · bed none or light
- **Looks like**: the voice is the star; the picture is a set of reaction drawings: a simple figure snaps to a pose in
  0.1 s and holds; the punchline cuts to a reaction close-up and the voice stops for it.
- **Build**: an original simple character (no known character), 24 fps poses with squash-and-settle; ~70 % of frames
  completely still; quick cuts (average ~2 s). **Camera**: hard cuts, smash zooms, whips, jump-ins. **Watch out**:
  pushing in constantly; music over the jokes.

### kinetic-type · kinetic typography · kit punch or crisp · bed drive or pulse
- **Looks like**: words are the actors. Key words land on the stress, the main word huge enough to read at a glance,
  one focus on screen at a time. Lists, "X stages", one-liners, number openers, chapter cards.
- **Build**: one shot per bar (≈ 2 s at 120 bpm); main word ≥ 3× the size of the supporting line; entrances 0.3-0.4 s
  (expo out), exits faster (~0.18 s, expo in); a slam: scale 1.55 → 0.94 → 1.0 in 0.17 s, at most once per shot.
- **Transitions**: fly into a colour block that becomes the next ground, colour bands, push the page. **Watch out**: two
  things entering at once; equal shot lengths (vary them).

### transform · transform maths (the look popularised by 3Blue1Brown) · kit soft · bed ambient or none
- **Looks like**: a dark ground with only the thing being discussed; each idea literally transforms into the next
  (a grid bends into a function, a dot becomes a vector); colour = concept name, kept consistent.
- **Build**: morph SVG paths resampled to the same point count; equations written token by token with coloured symbols;
  ease 6t⁵-15t⁴+10t³ almost everywhere; 1-3 s per animation, then ~1 s still. **Camera**: follows the object; a quick
  push only when the conclusion lands. **Watch out**: more than 3-4 meaning colours; decorative motion.

### data-chart · data chart (Economist-like) · kit soft or organic · bed mallets
- **Looks like**: the axes and frame first, then the data grows, then exactly one thing is highlighted; titles, units
  and a source line.
- **Build**: bars from zero always (a non-zero axis is written on the chart); counts land when spoken; the highlight is a
  dot → leader line → label; illustrative data is labelled "illustrative" on every shot (real data never is).
  2.5-6 s per chart; quint-out for bars, smooth for lines. **Camera**: holds; a slow push to the point being made; a fast
  push only for the one or two numbers that matter most.
- **Sound**: a ruler hiss as axes draw, a pitched note per bar (the chart becomes an arpeggio), a tick per label.
  **Watch out**: wording errors on numbers ("up 8.7×" vs "8.7 times as much"), recounting from 0 after a zoom.

### isometric · isometric technical figure / infographic · kit soft or crisp · bed mallets
- **Looks like**: the concept as a real, well-made physical object drawn in isometric: a lock for a cache, a chest of
  drawers for memory sizes, a gantry plotter for a shared resource. "The object is the explanation."
- **Build**: project `(x - y)·cos30°, (x + y)·sin30° - z`; every solid gets four side tones by facing plus a lighter top;
  base dark, structure mid, subject light, one accent part; small precise detail (bevels, screws, ticks) that belongs
  to the mechanism; painter's order by depth; lines end on something; the figure fills ~55-65 % of the frame and still
  reads at phone width. **Motion**: the mechanism moves as the real thing would: glide and settle, a spring that
  overshoots once, a needle that swings. **Watch out**: stacked slabs and labelled boxes (too abstract), pipes passing
  through things, empty regions at 4× zoom.

### teardown · exploded teardown · kit crisp · bed mallets
- **Looks like**: a product taken apart along its axes, parts floating in order, callouts drawing on, then reassembled.
- **Build**: parts as layered SVG/3D groups; explode along one axis with staggered springs; a dimension line draws with a
  pen hiss; a tick per label. **Sound**: hollow plastic clacks, switch thocks, small metal rings, airy swooshes as layers
  lift. **Watch out**: parts that change scale while exploding; labels overlapping parts.

### blueprint · blueprint / engineering drawing · kit paper · bed mallets
- **Looks like**: white line work on blue, grids, dimension lines, a part drafted then coming to life.
- **Build**: write-on strokes; hatching drawn in passes; tracing-paper layers. **Sound**: pen scratches by stroke length,
  compass squeaks, paper rustle; contrapuntal mechanical music (harpsichord, pizzicato, music box).

### map · map / route · kit soft · bed pulse or ambient
- **Looks like**: a clean map or transit diagram, a route drawing itself, places popping as it reaches them.
- **Build**: SVG paths with write-on, the camera following the head of the line; pins pop with `land`. **Watch out**:
  real map data needs its licence (OpenStreetMap: credit "© OpenStreetMap contributors").

### article · article highlight · kit paper · bed minimal
- **Looks like**: a real article or document on paper; a marker stroke highlights the key line; the line comes alive.
- **Build**: blur-in of the page, then the marker draws (stepped), then the live text. Real, attributed sources only.

## C. Editorial and print

### editorial · editorial minimal · kit soft · bed ambient (or felt piano)
- **Looks like**: paper or near-black, a serif + grotesk pair, lots of space, words rising from blur, slow wipes, holds.
- **Sound**: almost no effects; a piano or pad. **Watch out**: so empty nothing moves (keep one slow element alive).

### swiss · Swiss grid motion · kit crisp · bed mallets or minimal
- **Looks like**: a strict grid, two curves only, flat primaries, numbers as graphics; elements wipe in on note values.
- **Build**: everything snapped to a 12-column grid; wipes instead of fades; one exception per film (the moment the grid
  breaks) carries the message. **Sound**: clean clicks on the grid beat; drop the drums for the exception.

### risograph · risograph print · kit paper or organic · bed mallets
- **Looks like**: 2-3 spot inks (fluorescent pink, blue, yellow) overprinting with slight misregistration and grain.
- **Build**: each colour layer as its own canvas with `mix-blend-mode: multiply`, offset 1-3 px per layer and stepped;
  grain texture per plate. **Sound**: a plate arrival "ka-chunk", paper feed, a warm lo-fi band; one instrument per plate.

### collage · halftone paper collage (assemble-from-empty) · kit paper · bed minimal or cinematic
- **Looks like**: black-and-white halftone photo cut-outs on a strong flat colour field, a few coloured card-stock pieces,
  crisp cut edges with a cream keyline, soft low shadows, paper grain. One sharp visual metaphor per line of script.
- **Build**: halftone at load (dots sized by luminance on a canvas); torn or cut edges as SVG paths; pieces assemble
  from empty (slide in tilted, land flat, tape snaps on), stepped at 12 fps. **Watch out**: drifting or wobbling
  instead of assembling; subtitles, logos or UI inside the collage; two metaphors in one shot.

### silkscreen · silkscreen travel poster · kit organic · bed small acoustic band
- **Looks like**: flat inks pulled one at a time, a registration snap, big simple shapes, period lettering.
- **Build**: one layer per ink revealed by a squeegee wipe; registration marks. **Sound**: squeegee on mesh, a strum or
  hit per pull; accelerate by subdividing.

### newsreel · newsreel / caption news · kit paper · bed cinematic or a brisk pulse
- **Looks like**: either 1920s-30s newsreel (sepia, flicker, iris wipes, title cards, an excited announcer) or modern
  caption news (bold captions over footage, a brisk narrator, a ticker of numbers).
- **Build**: flicker and grain afterwards with ffmpeg; iris wipes as circular masks; caption bars sized to the safe zone.
  **Watch out**: footage you have no rights to; period voice effects over a modern message (pick one era).

### spy-titles · 1960s spy title sequence · kit punch · bed (original big-band stabs)
- **Looks like**: bold silhouettes, concentric shapes, gun-barrel-like circles, flat saturated colours, staggered credits.
- **Build**: SVG silhouettes, mask reveals, stabs on edit points. **Sound**: staccato brass stabs placed ~8 ms early so
  their peak hits the frame; original motifs only (avoid the famous spy theme's chromatic crawl and its ending chord).

### art-deco · Art Deco · kit soft · bed (symphonic jazz)
- **Looks like**: gold on black, sunbursts, stepped geometry, elegant thin-thick lettering. **Build**: symmetric SVG
  ornaments revealed from the centre; a gold sheen sweep. **Sound**: 1920s-30s dance band, harp glissandi.

## D. Hand-made and painting

### watercolour · watercolour brush · kit organic · bed (felt piano, kalimba, glockenspiel)
- **Looks like**: transparent washes with darker dried edges, granulation, white paper showing through, soft blooms.
- **Build**: per shape: blurred fill + a darker edge stroke + granulation noise multiplied in; paper texture over all;
  painting-in = a mask growing with a wet edge; stepped 12 fps for hand-made feel. **Transition**: wet paper bleeding
  into the next scene. **Sound**: brush swishes per painting-in, water drops, nature beds; no drum kit.

### ink-wash · Chinese ink wash · kit organic · bed (pentatonic plucks, breathy flute)
- **Looks like**: black ink on rice paper, dry-brush streaks, ink bleeding into the paper, large empty space, a red seal.
- **Build**: brush strokes as many offset thin strokes with noise gaps (dry brush); bleed = blur + threshold growing over
  time; the opening stroke writes itself. **Sound**: a pluck per painted stroke, a small gong on the seal; silence as
  a beat (zero the whole bus, tails included).

### impasto · impasto oil / palette knife · kit organic · bed (acoustic strings, accordion)
- **Looks like**: thick paint with visible ridges and highlights, short directional strokes following the forms.
- **Build**: short thick strokes along a flow field (directions from the forms), each with a light ridge on one edge;
  three passes (large shapes, medium, accents); repaints as knife scrapes. **Sound**: palette-knife scrapes per repaint.

### one-line · one-line drawing · kit soft · bed (one solo instrument, one unbroken line)
- **Looks like**: everything drawn with one continuous line that never lifts, morphing from object to object.
- **Build**: a single path written on and morphed (resample to equal point counts). **Sound**: the pen on paper; one solo
  melody whose notes land on corners; the most important touch gets the highest note.

### crayon · crayon picture book · kit organic · bed (toy piano, ukulele, music box)
- **Looks like**: waxy crayon strokes with paper tooth, wobbly outlines, a child's palette. **Build**: strokes as textured
  brushes (noise-masked), line boil on twos. **Sound**: small wooden and metal instruments; a full beat of silence after a
  failure.

### pen-and-wash · urban sketch, pen and wash · kit paper · bed (light acoustic)
- **Looks like**: quick ink lines, then loose colour washes added after. **Build**: write-on pen lines first (fast,
  stepped), washes bleed in a beat later. **Sound**: pen-on-paper noise per stroke (it becomes a hiss in a fast sketch),
  the place's ambience arriving once it has colour (J-cut).

### posterised-2d · flat 2D on twos · kit organic or soft · bed mallets
- **Looks like**: flat illustration animated on twos (8-12 poses/s) with slight line boil; snappy poses, stamp-ons.
- **Sound**: marimba, pops, ink splats. **Watch out**: confetti and particles as decoration.

## E. Retro and games

### pixel · 8-bit / 16-bit pixel · kit retro · bed chip
- **Looks like**: a low-res world (240×135 to 320×180) with a fixed palette (14-32 colours), 1 px dark outlines on parts,
  stepped motion (12-15 fps), a HUD with hearts or coins. **Build**: the low-res pixel stage; sprites from code
  (arrays of palette indices); transitions as pixel blocks growing or a scanline whip. **Sound**: square blips, coins,
  noise hits; original melodies only. **Watch out**: smooth sub-pixel motion (snap positions to whole pixels).

### crt · ASCII / CRT terminal / retro screen · kit retro or crisp · bed (analog synth, never chiptune)
- **Looks like**: phosphor text, scanlines, a slight curvature and bloom (glow is right here), channel flips.
- **Build**: text on canvas, a scanline overlay image, chromatic offset of 1 px, a jittery type-on. **Sound**: a 50/60 Hz
  hum, beeps, static bursts; an analog synth score.

### vaporwave · vaporwave / neon · kit retro · bed (slow synth, VHS wow)
- **Looks like**: a perspective grid scrolling to a striped sunset, neon two-colour signs, VHS tracking noise.
- **Build**: grid lines projected and scrolled; neon as two stacked strokes (glow is right here); VHS tear/roll as a
  transition, channel split afterwards with ffmpeg. **Watch out**: glow bleeding onto everything.

### rubber-hose · 1930s rubber-hose cartoon · kit organic · bed (hot dance band, ragtime)
- **Looks like**: pie-cut eyes, noodle limbs, white gloves, everything bouncing to the beat, film scratches and flicker,
  12 fps. **Build**: bezier limbs, squash and stretch on every beat, a flicker/scratch overlay. Original characters
  only. **Sound**: slide whistles, woodblocks, a trombone smear "answering" the character.

### mid-century · 1950s flat cartoon · kit organic · bed (cool-jazz vibraphone combo)
- **Looks like**: flat angular shapes, limited palette, textured fills, starbursts, stylised backgrounds. **Build**: flat
  SVG with offset colour fills (misregistered), stepped motion. **Sound**: a vibraphone chord per step.

### cel-80s · 1980s cel anime · kit punch or soft · bed (city pop / synth funk)
- **Looks like**: hard cel shadows, film grain, speed lines, night cities with neon reflections, dramatic still frames.
  **Build**: two-tone cel shading on shapes, speed lines on a still for "motion", grain afterwards. Original designs
  only. **Sound**: brass hits on titles, one beat of silence before the payoff.

### silent-film · 1920s silent film · kit organic · bed (upright piano "playing" every event)
- **Looks like**: black and white, flicker, vignette, iris in/out, intertitle cards with ornate borders, sped-up motion.
- **Build**: grade and flicker afterwards with ffmpeg; intertitles as their own cards. **Sound**: the piano is the sound
  design (a rolled chord for a reveal, a descending run for a fall).

## F. Materials and 3D

### paper-popup · paper pop-up book · kit paper · bed (small acoustic)
- **Looks like**: card-stock layers standing up on hinges as a page opens, pull-tabs, soft shadows.
- **Build**: planes with CSS 3D `rotateX` around their bottom hinge; edges with a visible card thickness; shadows as
  blurred images. **Sound**: page swish, cardboard thump, pop-up snap, crease.

### papercut-light · paper-cut lightbox · kit paper or organic · bed (felt piano, music box)
- **Looks like**: layered cut paper lit from behind, warm light through the gaps, silhouettes at different depths.
- **Build**: stacked SVG silhouettes with increasing blur and light per layer (light is the point: glow allowed);
  parallax by depth. **Sound**: a switch click and a rising shimmer when a light turns on.

### brick-toy · plastic brick toy · kit crisp · bed (glockenspiel, toy piano, pizzicato)
- **Looks like**: a world of plastic bricks with studs and shiny highlights, built and animated like stop-motion.
- **Build**: bricks as 3D boxes (three.js or CSS 3D) with studs; 12 fps stepped motion; tiny camera shake. Avoid any
  real toy brand's logo or minifigures. **Sound**: brick clicks (bright, short), plastic clacks, a crash of many clacks.

### tilt-shift · tilt-shift miniature · kit organic · bed mallets
- **Looks like**: a real or modelled city that looks like a toy: strong blur at top and bottom, saturated colour,
  sped-up traffic. **Build**: pre-blurred top and bottom bands over footage or a scene; speed-up 4-10×. **Sound**: tuned
  percussion triggered by world events (cars crossing a line).

### low-poly · low-poly isometric island · kit organic · bed mallets
- **Looks like**: flat-shaded facets, pastel colours, an island growing piece by piece. **Build**: three.js with flat
  shading (or SVG triangles shaded by facing); growth events on beats. **Sound**: a pitched mallet note per growth event,
  pentatonic so any order works.

### stained-glass · stained glass · kit soft · bed (organ, chimes)
- **Looks like**: jewel-coloured panes divided by dark lead lines; light shining through panes as they wake.
- **Build**: SVG cells with thick dark strokes; per-pane light (glow allowed: it's about light). **Sound**: one note that
  means "the light" each time a pane wakes.

## G. Art movements as a material layer
These change how anything is drawn, so they work on any subject (a product, data, a story). Use the techniques of
public-domain movements and painters; never reproduce a specific painting unless it is public domain and cited, and
never a living artist's or a studio's characters.

| Card | Technique (native build) | How it lives | Signature transition |
|---|---|---|---|
| flow-strokes (post-impressionist) | short thick strokes along a flow field, 3 passes, regional palette, dark outlines | the strokes swirl slowly, lights ring outward | a swirl rolls in |
| dabs (impressionist) | fixed short pastel dabs per region over a soft base | light spots drift and flicker | dabs fill the frame |
| pointillism | equal dots of pure colours placed by region proportions (optical mixing) | dots breathe, light seeps | the image crystallises into dots |
| ben-day (pop art) | dot pattern fills via canvas pattern, thick black outlines, flat primaries, speech bursts | four-panel colour swaps, onomatopoeia shakes | a lightning flash and the frame turns to dots |
| bauhaus | pure circles, squares, triangles in primaries on off-white; grid | geometry rotates and snaps | red/yellow/blue shapes rotate and zoom |
| constructivism | red wedges, black circles, diagonal type, halftone photos | slogans stamp on letter by letter | a red wedge cuts across |
| cubist | translucent overlapping planes, a scene split into facets from two viewpoints | facets slide and recombine | geometric shards reassemble |
| cut-outs (late Matisse-like) | irregular scissor-cut shapes, saturated flat colour, pinned with a shadow | pieces float and sway | a sheet of blue paper with pinned shapes sweeps across |
| ukiyo-e | flat colour areas, bold contour lines, woodgrain texture, a key block then colour blocks | waves curl, rain as lines | a scroll unrolls |
| mosaic | stones placed along contours from a distance field, grout between | a border pattern flows around | tiles flip outward from a point |
| nouveau | variable-width organic lines (thick outside, thin inside), floral frames, halos | flowers sway, hair waves | gold organic frames grow |
| gold-leaf | flat gold areas with an embossed pattern and a moving sheen, a realistic face set in flat ornament | the sheen sweeps, eye motifs blink | gold leaf spirals out from the subject |
| warp (expressionist) | long curved strokes; the whole world bent by a slow sine warp | everything waves | colour bands press down from the top |
| shadow-puppet | translucent cut leather, rivet joints, a lamp behind a screen, 10 fps | rods move stiff joints, wrists flick | the lamp lights behind the screen |

Sound for this group: foley from the material (brush on canvas, knife scrapes, paper, leather creaks) and instruments
of the era or place; see `sound.md` → "Sound by style".

## H. Footage-led

### talking-head · talking head + motion · kit soft or crisp (light) · voice leads
- **Looks like**: the speaker's footage with graphics cut in on key nouns or overlaid; captions; occasional cutaways.
- **Build**: see `editing.md`; b-roll as one-line visual metaphors (one idea per line: core meaning → one image of 3-6
  objects → assembly order); overlays rendered with alpha. **Sound**: the voice leads; light ticks; music ducked.

### showreel · showreel ("what we can make") · kit punch · bed drive
- **Looks like**: several looks in 15-30 s held together by one rhythm and one accent colour; a different trick per beat.
- **Watch out**: a different colour palette per section (keep one accent), equal shot lengths.

# The native engine: HTML + GSAP, rendered frame by frame

Read this at Step 6 when the engine is native (the default). One page = one part of at most 15 s.

## Start from the template
Copy `assets/template.html` into the project folder as `part1.html` (then `part2.html`…). Edit, in this order:
1. `FILM` (title, part/parts, aspect, duration, loop, poster time, bpm, scene ticks).
2. The brand tokens in `:root` and the Google Fonts `<link>` (render.mjs serves the same families offline).
3. `B`, the named beats: every time the film uses, named once. The timeline, the sound cues and
   `window.film.events` all read from it, so re-timing is a one-line change. Put the beats on the bpm grid if there's music.
4. The stage markup (replace the three demo scenes), `syncText(t)` for anything typed/counted, `build()` for motion,
   and `SFX` (the sound cue list by role, `[B.reveal, "impact"]`, using `B` times; see `sound.md` → "Roles").
   Per-format sizes: the page sets `data-aspect` on `<html>`, so CSS can size per format
   (`[data-aspect="9:16"] .headline { font-size: 50px }`).
Keep the player code at the bottom as it is.

## The rules that keep every frame seekable (and why)
The renderer jumps to arbitrary times in any order, the scrubber goes backwards, and parts render in parallel workers.
So the picture must be a pure function of time:
- **One paused GSAP timeline**, `defaults: { immediateRender: false }`, driven only by `tl.time(t)`.
- **First appearance** uses `inn(el, from, to, at)`: it sets the from-state now and tweens at `at`. The from-state is
  what shows before `at`, so it must be invisible or correct there (opacity 0, scale 0). Something that must stay
  hidden until a moment and has a visible from-state (a ripple at opacity .9) goes inside a wrapper that is switched
  with `on()/off()`.
- **Later changes** use `T.to()`. Never two tweens on the same property of the same element at the same time
  (an exit that overlaps the next entrance on `x` makes seeking depend on order).
- **Hard cuts** are `on()/off()` (autoAlpha sets). Scenes start hidden (`.scene`) except the one with `.first`.
- **Text that changes per frame** (typing, backspacing, counters, tooltips, captions) is computed in `syncText(t)`.
  Reserve the full width of typed words with a transparent remainder so layouts don't jump. The template hands
  `syncText` a time snapped to whole frames, so motion-blur sub-frames never stack two numbers into a ghost; keep it.
  For a value that should move smoothly between frames (a gauge, a progress bar), animate it in the timeline instead.
- **Randomness** only from the seeded `mulberry()`; no `Math.random()`, `Date.now()`, timers, CSS animations or
  transitions, `requestAnimationFrame` logic, or video elements playing freely.
- **Measure after fonts load** (`build()` runs after `document.fonts`), never before.
- **History-dependent motion** (springs that react to past moves, trails, physics) is computed once at load into a
  table at 1/240 s and read by time.
- Keep heavy effects out of the page: CSS `filter: blur()` on big areas, huge box-shadows, `mask-image`, and dozens
  of separately moving (composited) layers are slow to screenshot and the likeliest to be caught half-painted. Group
  elements that move together under one parent and move the parent. A glow can be one pre-drawn image. Grain goes in
  afterwards with ffmpeg, not in the page.
- `render.mjs` waits two animation frames after every seek before the screenshot (a layer missed in a screenshot shows
  as a dimmed or flickering element, worst under motion blur). If you write your own capture loop, do the same.

`render.mjs --seekcheck` proves the rules hold: 30 times × forwards, backwards, shuffled must match.

## Layout
- Author at stage size (half the output). Positions in px on the stage; centre elements with `xPercent/yPercent: -50`.
- Respect the safe zone of the format (`formats.md`). Put headlines in a fixed zone so they don't jump between scenes.
- An outgoing headline must be gone before something grows into its space (start the exit a few frames earlier).
- When an object morphs into a card (pill → card), animate one element's width/height/radius/position, fade the old
  content out in 2 frames, reveal the new content inside it as it grows (overflow hidden), and start the content
  ~0.1 s after the growth starts so the box is never empty.
- 3D tilts with `perspective` on the parent: decide which edge recedes. A card tilted so its bottom comes forward
  pokes out at the sides; tilt the other way (bottom recedes).

## Assets
- Logos: SVG or a large PNG from the user. Never redraw a logo from memory; never crop one out of a screenshot.
- Screens: rebuild the parts the camera gets close to in HTML (sharp at any scale); use screenshots as images for the
  rest, with personal data, avatars and badges removed.
- Images go next to the page (relative paths) or as data URIs for a single-file hand-off.
- Footage inside a page: don't play `<video>`; extract frames once (`ffmpeg -i clip.mp4 -vf fps=30 frames/%05d.jpg`)
  and show the frame for `t` as an `<img>` or on a canvas.
- 3D: three.js from cdnjs (`https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js`), render the scene in
  `render(t)` from the camera keyframes, and render with `--gpu`.

## Render commands
```
node scripts/render.mjs part1.html --stills 0.5,1.2,2.6,4.1 --seekcheck --ui reels   # review sheet, platform UI shaded
node scripts/render.mjs part1.html --draft --video                       # fast review copy
node scripts/render.mjs part1.html --video --audio --events [--blur 6]   # final picture + preview sound + cues.json
python3 scripts/sound/sfx.py out/part1/cues.json --duration 6 --kit soft --out out/part1/sfx.wav --sheet out/part1/sound
# with --blur: render once without it too and run  python3 scripts/blur_check.py out/part1/picture.mp4 <sharp.mp4>
node scripts/render.mjs part1.html --alpha                               # transparent overlay for an editor
python3 scripts/stitch.py --parts out/part1 out/part2 --bed pulse --out film.mp4   # tempo from FILM.bpm; stop-downs from duck.json
```
Output size comes from the stage × `--scale` (2 by default, 4 for 4K). Render 1-2 finals at a time on a laptop.

## If you can't render here
`check_env.sh` says PAGE-ONLY when there is no browser or ffmpeg. Then deliver the HTML pages (they play, scrub and
sound in any browser) plus the project folder, and give the user the exact commands above to run on a computer with
Node, ffmpeg and `npx playwright install chromium`. Never pretend a render happened.

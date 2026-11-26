# Checking the work

Look before showing. Stills aren't playback, and Claude can't hear: say exactly what was checked.

## At the build (every part)
1. `render.mjs part.html --stills <busiest moments + every transition at 3-4 points> --seekcheck` and LOOK at
   `stills/sheet.jpg` at full size, not just the thumbnails.
2. For each still, ask:
   - Is anything clipped, overlapping, or text-on-text? Is every line inside the safe zone (`formats.md`)?
   - Can each line be read in the time it is on screen (0.5 s + 0.06 s per character)?
   - Does this shot show the same state the previous one left (the right version, the right number, the right logo)?
   - Is the subject centred (or deliberately placed)? Is something moving?
   - During a morph: is the box ever empty? Does the old headline overlap the new element?
   - 3D: does anything poke through or out (tilts, edges)?
   - With `--ui reels` (or the target platform): does anything that must be read sit under the shaded platform UI?
3. Across the sheet (the "is it a slideshow?" check):
   - Does something carry every boundary (a shape, a colour, the camera), or do scenes just replace each other?
   - Is the film still about a third of the time, with bursts that land, or always moving / never moving?
   - Shot lengths: varied, or a metronome? Camera: the same move on every shot? Three pushes in a row?
   - Fast moves over ~80 px per frame need `--blur`, or they strobe into copies.
   - Is the subject always in frame, including after a snap or a fast push?
   - Numbers and wording: does every number say exactly what's true ("8.7 times as much", not "up 8.7×")?
4. Fix what the rules would flag before showing anyone; then show the sheet with a short table: checked / fixed.

## At the render
- `analyze.py film.mp4 --out review/`: rhythm (shot lengths vary, at least one calm second), black frames,
  loudness, true peak, mono fold-down, dead air. Look at `review.png` (filmstrip, motion curve, waveform).
- Pull frames from the FINAL file (not the page) at 8-12 moments and look at them. Not optional: the seek check and
  the stills screenshot the page one frame at a time, so they can't see what goes wrong only in the real render
  (a layer missing from some screenshots, blur sub-frames that disagree, encoding).
- Rendered with `--blur`? Render once without it (`--out out/sharp`, same scale) and run
  `python3 scripts/blur_check.py out/partN/picture.mp4 out/sharp/picture.mp4`: every flagged frame is a real defect.
- Duration = what was planned; frame count = round(duration × fps); audio within one frame of the video.
- Sound: `placed.json` shows every cue landed (0 ms error) and lists what was dropped; `sound.png` shows hits on their
  frames, the reveal as the loudest event and silence where planned; first sound within 0.5 s; the loop seam or the
  ending checked (no dead air, no abrupt restart). Hand the user `sound.html` and 3-5 timestamps.

## Optional: an independent critic
If you can start a sub-agent, give it the contact sheet, the brief and this rubric, not your own opinion, and ask it to
roast, not praise. Score 1-10: hook, clarity of the one thing, readability, transitions, rhythm, consistency, brand fit,
ending. Fix anything under 8; at most 3 rounds.

## Pitfalls (each one happened)
| Symptom | Cause | Fix |
|---|---|---|
| fx render dies with `ENOTFOUND remotion.media` | Remotion can't download its Chrome here | the engine picks `FX_BROWSER` or an installed headless Chrome on its own; if none: `npx playwright install chromium-headless-shell` or set `FX_BROWSER` |
| fx effect lands a beat late or early | times taken from the raw clip, or from a transcript of another version | transcribe the cut you are effecting; `from` = word start - 0.05 s |
| Subtitles vanish for a few seconds | a card or big text is on screen and the face sits in the top band, so they step aside | intended; to keep them, give the subtitles a fixed `y` clear of the card, or `"evitar_tarjetas": false` |
| Title behind the person clipped at the top, or an accent mark lost | giant type with tight line height near the frame edge | lower it with `y`, shorten the line, check accents (Á, É, Ñ) in the still |
| Colour pop / background swap leaves a held object grey or half cut | the person cut-out stops at the hands | `sujeto: "objeto"` with a point or box on the object, or another moment |
| Label or magnifier drifts off the product | a camera zoom in the same stretch, or no tracking installed | no zooms under `lupa`/`etiqueta-sigue`; `setup.sh --tracking`; describe the object by a box, add a negative point on the hand |
| A frame looks different when scrubbing backwards | two tweens on one property, or a `from` tween rendered early | `immediateRender:false`, `inn()` for first appearances, no overlap |
| Something visible before its moment | its from-state is visible (opacity .9) | put it in a wrapper switched with `on()/off()` |
| Old headline over the growing card | the exit starts with the growth | start the exit 3-4 frames earlier |
| An empty box mid-morph | the content starts after the growth ends | start the content ~0.1 s into the growth |
| Slivers at the sides of a 3D stack | cards tilted with the bottom coming forward | tilt so the bottom recedes |
| Wrong font in the render | the family isn't loaded (typo, weight missing) | render.mjs prints the loaded fonts: check them |
| Black/empty frames on a 3D page | no WebGL in headless Chrome | `--gpu` |
| Ghost copies of fast moves | too few blur sub-frames | `--blur 6-8` or none |
| Elements dimmed or flickering in the final, fine in stills | a layer missing from some screenshots (painted late) | `render.mjs` waits two frames after each seek; check with `blur_check.py`; group moving layers |
| A counter looks smeared/doubled under blur | per-frame text changed between sub-frames | the template snaps `syncText` to whole frames: don't bypass it |
| True peak over the ceiling after upload | sparse, peaky effects; AAC overshoot | `stitch.py` limits and re-measures; read its `notes` |
| Storyboard text runs together ("daysin a row") | bare text beside a `<span>` in a flex box | wrap the line in its own element |
| Text too small on phones | stage sizes treated as output sizes | headlines ≥ 32 px on a 9:16 stage (64 px output) |
| A CTA that reads as "don't" | negative wording ("Don't. Follow…") | positive, specific ask |
| Continuity error | a later shot shows a different version/state | check story consistency on the storyboard |
| Captions collide with a cut | a line spans two segments | captions.py never crosses a cut; re-run after edits |
| Audio clicks at cuts | no fades at the boundaries | render_edit.py adds 20 ms fades |
| Loudness off after upload | not measured on the final file | analyze.py on the exported MP4 |
| Caption line jitters as each word is spoken | the spoken word turns bold and reflows the line | change colour and scale only, never weight |
| Red dots before a marker stroke draws | round line caps paint even when the dash is fully hidden | keep the stroke at opacity 0 until it starts (`motion-primitives.md` 10) |
| Text vanishes into its ground despite "different" colours | equal luminance (magenta `#FF1E8A` on periwinkle `#4B89DC` = 1.02:1) | measure contrast for every text and stroke pair of a new palette: ≥ 4.5 body, ≥ 3 large/strokes |
| A stamp or badge pokes into the platform UI for a few frames | the spring's overshoot (~17 % for the stamp) | take a still at the overshoot peak (~0.18 s in) with `--ui` |
| Text under the like/comment buttons | the right rail starts at ~83 % of the width from mid-frame down | keep x ≤ 449 (stage) below y 461 on 9:16 |
| One whoosh plays two or three times | a stock file holding several takes | `library.py scan` the folder again (it marks "takes"); the sound pass then plays one take |
| Half-rolled digits in a counter on every frame | fast digits drawn mid-roll | the odometer (15) snaps any digit moving > ½ step a frame |
| A brand name misspelt in the captions | transcript spelling | `voice.py` keeps the script's spelling and only takes the timing |
| No voiceover tool, the film stalls | waiting on one route | `voice.py`: free route or `vo_script.md`; build on the draft timing, re-time `B` later |
| A render stopped halfway | a heavy job or a sleep | re-run; render 1-2 finals at a time; test with `--draft` first |

## Delivery checklist
- [ ] Final MP4(s) per format, named `<brand>-<topic>-<format>-v<n>.mp4`
- [ ] The HTML page(s): they play and scrub in any browser (good for review and for re-rendering later)
- [ ] SPEC.md, storyboard.png, the contact sheet, review.png
- [ ] Stems: silent master, effects WAV, music, voice; SRT if there are captions; overlays with alpha if asked
- [ ] CREDITS.txt (fonts, sounds, music, footage, with licences)
- [ ] What wasn't checked (e.g. "nobody has listened to it yet")

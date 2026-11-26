# Editing the user's footage (the native way)

Read this when the mode is "Edit my footage" or "Footage + motion graphics". Claude edits with ffmpeg and the scripts
in `scripts/footage/`; a human editor or another tool can take over at any point (`engines.md`).

## Golden rules
- Never touch the original files. Work on copies in the project folder; save every version (`edit-v1`, `edit-v2`…).
- Text first: the user approves WHAT is said before anything is rendered. On the approved text they may only remove
  or restore; never add words, never reorder sentences, never put words in their mouth.
- Captions and overlays go on LAST, after every cut and reframe.
- Never cut inside a word. Never cut away from the face in the first second or on emotional/opinion lines.
- Report honestly: what was cut and why, what wasn't checked.

## The pipeline
| Step | Command | Gate |
|---|---|---|
| 1 Inventory | `ffprobe` each clip (length, fps, size, audio); a contact sheet of each | show a table |
| 2 Transcribe | `python3 scripts/footage/transcribe.py clip.mp4 --out words.json --prompt "<brand names>"` | fix misspelled names |
| 3 Plan the cut | `python3 scripts/footage/edit_plan.py clip.mp4 --words words.json --out edl.json --md plan.md` | **user approves plan.md** |
| 4 Reframe (if the format changes) | `python3 scripts/footage/reframe.py clip.mp4 --aspect 9:16 --out crop.json [--mode track]` | look at a still |
| 5 Captions | `python3 scripts/footage/captions.py words.json --edl edl.json --size 1080x1920 --out captions.ass --srt master.srt --style karaoke` | |
| 6 Motion graphics (optional) | build them as native pages with a transparent ground; `render.mjs --alpha` | stills approved |
| 6b Effects on the footage (optional) | colour pop, background blur/swap, zooms, speed, freeze, tracked labels, price/CTA cards, styled subtitles: render the cut WITHOUT captions, then the fx engine on it (`footage-fx.md`) | control stills approved |
| 7 Render | `python3 scripts/footage/render_edit.py edl.json --out edit-v1.mp4 --size 1080x1920 --crop crop.json --captions captions.ass [--overlay overlay_alpha.mov] [--music bed.wav]` | **picture lock** |
| 8 Check | `python3 scripts/analyze.py edit-v1.mp4 --out review/` + look at review.png and the cut points | |
| 9 Hand-off (optional) | `python3 scripts/footage/export_timeline.py edl.json --name "<cut>" --outdir handoff/` | |

Draft first: `render_edit.py … --draft` renders half size, fast, for the first look.

## Transcription
- `transcribe.py` tries faster-whisper, then whisper.cpp, then Parakeet v3 (`pip install sherpa-onnx`; its ~640 MB
  model comes from GitHub, so it works where Hugging Face is blocked). If none can run: run it on the user's computer,
  ask for an existing transcript (`--from-srt`), or cut on silence only (`edit_plan.py --silence-only`).
- A paid alternative with speaker labels is ElevenLabs Scribe (the audio leaves the machine: ask first).
- Brand and product names: pass them in `--prompt`, then correct spellings in `words.json` (captions copy them).

## Cutting rules (built into edit_plan.py; tune per creator)
- Silences ≥ 0.4 s are cut cleanly; 0.15-0.4 s only with a look; under 0.15 s never.
- Keep 80 ms before the first word and 120 ms after the last; edges move to the quietest 10 ms nearby and onto a frame.
- Fillers (um, uh, erm…) are removed only as stand-alone words. Retakes: the last take wins.
- Keep reactions after a punchline; keep a breath between sentences (the padding does this).
- Speed: only if the user's style is fast; 1.05-1.15× with `--speed`, pitch is preserved by `atempo`.
- Learn a creator's taste from pairs of their raw clips and published videos when they provide them (gap length,
  padding, speed); write the values into the project's TASTE.md.

## Reframing (16:9 → 9:16 / 3:4)
- Static crop by default (the median face position): calm and safe for talking heads. `--mode track` follows the face,
  smoothed over 2 s, for people who move.
- Never zoom out; zoom is clamped to 1.0-1.35 and applied to the full-resolution source before scaling.
- No face found → centre crop, and say so; check one still per shot.

## Captions
2-3 words per line, one line, never across a cut, breaks on punctuation and pauses ≥ 0.25 s, no line ending on a weak
word, on screen 1 frame before the word and for at least 0.35 s, inside the safe zone. Styles: `bold` (white, dark
outline), `box` (ink on a white box), `karaoke` (the spoken word in the accent). For 16 designed looks (impact, neon,
elegant serif, behind the person, emoji, handwriting…) or captions in the same render as footage effects, use the fx
engine's subtitles (`footage-fx.md`) instead, fed with the corrected `words.json`. Provide fonts as TTF/OTF via
`--fontsdir` for an exact match; otherwise libass substitutes a similar system font.

## B-roll and cutaways
- One change per spoken beat, 0.4-1.2 s apart; cut on key nouns; at least 2 s of face between cutaways.
- Motion-graphic panels: build them as native pages on a transparent ground, render `--alpha`, overlay with
  `render_edit.py --overlay`, or hand them to the editor named by their in-point (e.g. `0m32s40_chart.mov`).
- Screenshots in b-roll: check them for secrets (API keys, emails, customer data) before use.
- Pick each cutaway's picture with the metaphor table (`story.md` → "One line, one visual metaphor"): one idea per
  line, objects assembling from empty rather than drifting. The `collage` style card is built for this; it can be
  rendered with alpha and laid over the footage.

## Sound for footage
Voice first: if it's noisy, try ffmpeg's `afftdn` (light) or `arnndn` with a model; never over-process. Music ducks
12-15 dB under speech (`render_edit.py --music` does this with a sidechain). Final loudness -14 LUFS / -1.5 dBTP.
Effects on footage (a pop on a cutaway, a whoosh on a slide-in): write a `cues.json` by time on the cut's timeline and
run `scripts/sound/sfx.py` (any engine works the same way: HyperFrames, Remotion or an editor's markers); keep them
out of 1-4 kHz while the speaker talks and never on a key word.

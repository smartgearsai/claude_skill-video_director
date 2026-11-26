# Sound: effects, music, voiceover, mix

You can't hear. Every sound decision here is either a measured fact about professional films or something you
check with numbers and pictures, and the user gets a listening page and timestamps to judge by ear. Never say it
"sounds good"; say what you measured.

## Contents
1. What professional film sound does (the rules)
2. Roles: the cue vocabulary, and where each sits against the frame
3. Kits and sources (designed, CC0 recordings, the user's library, AI)
4. The sound pass, step by step
5. Music (beds, the user's track, beat grid, AI music)
6. Sound by style
7. Voiceover
8. Mixing, finishing and checking

## 1. What professional film sound does
Measured on professional launch and motion films (the `earshot` study, MIT; numbers are what pros did, from a small
sample), plus long-standing practice:
- **Music leads; effects are placed, not sprinkled.** In music-led films the cuts are carried by the music and only a
  few moments get a designed sound: the reveal, the logo, the key UI action, section changes. About 1.2-1.7 salient
  hits per second at most. A beep on every event is the most common amateur tell.
- **One gesture per sound**, mostly a pitch move or a gate: zips sweep 20-60 octaves/s, pop chirps fall ~5 octaves in
  0.1 s, successive notification dings step up a semitone, risers and glitches are gated at 20-45 ms and the gate
  speeds up toward the cut.
- **Band-limited on purpose.** Typing has nothing under 2 kHz; pop-ins, taps, impacts and big whooshes live under
  150-250 Hz with only a thin tick or air layer 20-40 dB down; dings have nothing under 500 Hz. UI sounds leave
  300 Hz-1 kHz to the voice and the music's chords.
- **Hard ends.** Short UI sounds hold, then stop; designed impacts end on a gate, not a long ring-out. Long tails are
  for the final chord only.
- **Mono objects, wide textures.** Pops, keys, clicks, whooshes and stings are near-mono; shimmers and glitches are
  wide and moving.
- **Placed a little early.** Taps, knocks and clicks lead the frame by 30-60 ms; pop-ins land 25-40 ms after it;
  whoosh peaks sit within ±150 ms of the cut; risers, zip-ups and glitches END on the cut and hand straight over to
  the next sound; an impact's body peaks within ~80 ms of the reveal; a sub drop blooms ~0.35 s after it.
- **Levels.** Over music, hits, clicks, pops and dings sit +13 to +17 dB over the quiet bed between beats (whooshes
  up to +21), tonal zips only +7 to +9.
- **One material set, one room.** All effects share one small room so they belong to one world; every event getting
  its own unrelated synth tone is the audio version of a slideshow.
- **The big reveal:** riser → a stop-down (cut the music for 0.1-0.5 s) → impact + sub on the reveal frame. Once or
  twice per film, not on every scene.
- **Start at once, land the ending.** First sound within ~0.1-0.5 s, no silent cold open; the last seconds at full
  level, ending on a sting or struck chord with a 2-4 s tail, fades short (~0.3 s), no dead air.
- **Silence is a tool**: a full beat of nothing before a punchline or a reveal makes it land.
- **Accelerate by subdividing** (8ths → 16ths), not by changing tempo.
- **Foley follows the material** the style is made of (paper swishes for collage, pen scratches for whiteboard,
  plastic clacks for a teardown, felt piano for watercolour). See section 6.
- **J-cuts**: the next scene's sound can arrive 0.3-0.5 s before its picture.

## 2. Roles
Cues are written by role. The sound pass (`scripts/sound/sfx.py`) knows each role's sound, where it sits against the
frame and how close repeats may come (closer ones are dropped and reported).

| Role | For | Lands | Min gap |
|---|---|---|---|
| `tick` | hover, small UI, list items | on the frame | 66 ms |
| `click` | a cursor press | 15 ms early | 80 ms |
| `tap` | a light touch, a card set down | 50 ms early | 110 ms |
| `key` / `typing` | one key / a typed run (`dur`, `keys`) | on each key, jittered | 55 ms |
| `pop` | an element appearing | +5 ms | 110 ms |
| `land` | a pop-in with weight (a card arriving) | +30 ms | 150 ms |
| `knock` | wood/plastic block, a toggle | 40 ms early | 100 ms |
| `ding` | notification (`step` rises a semitone each) | on the frame | 200 ms |
| `chime` | success, confirmation | on the frame | 300 ms |
| `count` | one rung of a counter (`step` climbs a pentatonic ladder) | on the frame | 60 ms |
| `error` | a gentle "no" | on the frame | 300 ms |
| `whoosh` | a move, a slide, a whip (`dur`) | peak 35 ms after | 250 ms |
| `swell` | the big designed whoosh into a cut | peak 100 ms after | 600 ms |
| `swish` | paper, a page, a card flip | peak 20 ms after | 200 ms |
| `zip` | a tonal sweep into a cut (variants up/down/arc) | up ENDS on it | 200 ms |
| `riser` | tension into a reveal (`dur`) | ENDS on it | 1 s |
| `hit` | a short punchy cut hit | on the frame | 200 ms |
| `impact` | the reveal | body peak on the frame | 800 ms |
| `sub` | a sub drop under a reveal (felt, not heard, on phone speakers: pair it with `impact` or `hit`) | blooms after | 800 ms |
| `stamp` | a stamp, a slam of paper | on the frame | 150 ms |
| `shutter` | a photo taken | on the frame | 150 ms |
| `sting` | the logo (chirp) or the ending (chord) | +28 ms | 2 s |
| `glitch` | a digital break | ENDS on it | 300 ms |
| `shimmer` | a sparkle on a payoff (wide) | swell peak on it | 800 ms |
| `drop` | a water drop (organic pops) | on the frame | 120 ms |
| `note` | a musical accent (marimba, glock, kalimba, pluck, bell) | on the frame | 80 ms |
| `chip` | 8-bit blip, arpeggio, coin, noise | on the frame | 60 ms |
| `stop` | not a sound: the music dips for `dur` s (a stop-down) | — | — |

Options on any cue: `dur`, `step`, `pitch`, `db` (relative), `x` (0..1, where it happens on screen: pans it),
`src` (`"synth:pop.chirp"`, `"lib:<part of a file name>"`, `"lib"`, `"synth"`), `variant`.

## 3. Kits and sources
`python3 scripts/sound/sfx.py --kits` prints every kit and what each role uses in it.

**Multi-take files:** stock packs often put 3-4 takes in one file ("swipe various", "menu sounds"). `library.py scan`
finds them (takes split by ≥ 0.3 s of quiet) and the sound pass plays one take per cue, a different one on each
repeat. Re-scan a user's folder after adding sounds; check `sound.png` when a cue sounds doubled.

| Kit | Character | Default for |
|---|---|---|
| `soft` | rounded designed pops and taps, recorded air for whooshes, a struck-chord ending | calm premium demos, editorial, keynote |
| `crisp` | recorded clicks, ticks, pops and dings, mechanical keys | UI walkthroughs, terminal, screencasts |
| `punch` | cut hits, impact + sub, glitch bursts, stutter risers | kinetic strobe, high-energy promos, showreels |
| `paper` | paper swishes, stamps, shutters, noise ticks | collage, print, Vox-style evidence, newsreel |
| `organic` | wood knocks, water drops, marimba and kalimba | watercolour, picture-book, iso infographic, lifestyle |
| `retro` | square blips and arpeggios, noise bursts | 8-bit, CRT, arcade |
| `real` | recordings wherever the library has one | when the user wants "real sounds, not synth" |

Sources, in the order to offer them:
| Source | What it is | Licence |
|---|---|---|
| Designed (`scripts/sound/synth.py`) | 27 sounds (46 variants) built to the measured targets above; a new seed = a new take | none needed |
| Bundled CC0 library (`assets/sfx/`) | 109 recordings: Kenney packs and Freesound sounds marked CC0 (whoosh, click, pop, ding, tick, typing, riser, impact, glitch, transitions, room tones) | CC0, credit optional; `credits.txt` lists them anyway |
| The user's library | `python3 scripts/sound/library.py scan ~/Sounds --licence "…"`, then `--lib ~/Sounds` | the user's licence must cover the use (ads, client work) |
| Free sites | Freesound (filter CC0), Kenney (all CC0); Mixkit, Pixabay, Sonniss GDC are free to use in videos but not to redistribute: download into the user's project only, never into this skill | check the page's current terms for the use |
| AI effects (when asked) | ElevenLabs sound effects, Stable Audio 3 (below) | the tool's terms |

Recordings usually read more "real" than synthesis; designed sounds win on precise tonal gestures (zips, dings,
counts, stings) and exact timing. `mix` (the default) lets each kit choose per role.

## 4. The sound pass
After the picture is locked (every visual change moves the beats):
1. **Cue the meaning, not every motion.** In the page's `SFX` list: the reveal, the logo, the key UI actions, section
   changes, typing, and the few motions that need weight. Let the music carry the rest. A `stop` before the reveal.
2. `node scripts/render.mjs partN.html --video --audio --events` writes `cues.json` and `events.json` (and a rough
   preview `sfx.wav` from the page itself).
3. `python3 scripts/sound/sfx.py out/partN/cues.json --duration <s> --kit <kit> --out out/partN/sfx.wav --sheet out/partN/sound`
   replaces the preview with the final effects stem, plus `placed.json` (what landed where, what was dropped),
   `duck.json` (stop-downs) and `credits.txt`.
4. **Look** at `sound/sound.png` (waveform + spectrogram with a line per cue): hits on their frames, nothing piled
   up, the reveal the loudest event, silence where you meant it.
5. **Give the user `sound/sound.html`**: the effects stem, every cue with its sound and two alternatives to compare
   on headphones. Their notes come back as "cue 4 → alt 2" or "cue 7 quieter": re-run with
   `--swap 4=lib:pop/fs202230.ogg` or a `db` on the cue. In claude.ai, publish the folder as an artifact page or
   send the files; locally, open the HTML.
6. Then music and the mix (sections 5 and 8).

`python3 scripts/sound/synth.py audition --out audition/` writes every designed sound (two takes each) with an HTML
page, for a user who wants to pick a palette by ear before the film exists. `synth.py check` measures every recipe
against its targets.

## 5. Music
- **Choose the tempo from the picture**: 96 bpm (calm, 6 bars per 15 s), 112 (7 bars), 128 (energetic, 8 bars).
  Put cuts on beats, part seams on bar lines, the reveal on a downbeat. `beat(n)` in the template gives beat times.
- **Synth beds** (`scripts/music_bed.py`, through `stitch.py --bed`): `pulse` (tech, launch), `drive` (high
  energy), `ambient` (calm, editorial), `minimal` (lets effects lead), `mallets` (marimba + glock, an additive build:
  calm product, iso, teardown, data), `chip` (8-bit), `cinematic` (drone, low hits, a swell: teasers, reveals).
  `--ending loop` (default when the length is whole bars) wraps the tails so a looping Reel restarts seamlessly;
  `hit` stops the music on the last bar line and lands one struck chord; `fade` is a short fade.
  They are functional beds; when the music matters, offer the user's own licensed track or an AI prompt.
- **The user's track**: `python3 scripts/sound/beats.py track.mp3 --events out/part1/events.json --plot beatgrid.png`
  gives tempo, beats, downbeats (checked against the kick drums: beat trackers sometimes lock half a beat off, and
  it shifts the grid when they do), each cut's distance to the nearest beat, and the best place to start the
  track (`stitch.py --music track.mp3 --music-start S`). Look at `beatgrid.png`. If one big cut misses, move the
  picture; if most miss by the same amount, move the music start. Edit music on bar lines; keep the track's own
  ending rather than fading it.
- **Music-generator prompt** (the user makes it): exact length, tempo, mood, instruments, where the lift lands,
  "instrumental", and the ending ("ends on a held chord at 0:15"). Give 2-3 options. Check the tool's commercial terms.
- **Stable Audio 3** (open model; music beds, stingers, effects; no vocals). Free commercially only while the user's
  business earns under US$1M a year, and commercial users must register at stability.ai/community-license. Commands
  for the user's computer: `./sa3 --dit sm-music --prompt "TrackType: Music, VocalType: Instrumental, <style>, 128 BPM"
  --seconds 64 --seed 42 --out bed.wav` (CPU/any, `optimized/tflite`; Apple Silicon: the `optimized/mlx` build);
  NVIDIA: `stable-audio --model medium -p "..." --duration 64 --seed 42 -o bed.wav`. Several seeds; let the user pick.
  Never download model weights inside a cloud sandbox.

## 6. Sound by style
Foley follows what the style is made of; music follows its era and material. Use these as a starting palette.

| Style family | Kit | Foley | Music |
|---|---|---|---|
| Calm product demo, glass, keynote | soft | soft clicks, key ticks, a light tick per result, glass ding | gentle 100-110 bpm bed, mallets or felt piano, a lift into the closer |
| Kinetic strobe, high-energy, showreel | punch | cut hits, glitch bursts, sub under the logo | 120-140 bpm, kick on every beat, risers into slams |
| UI walkthrough, terminal, screencast | crisp | real clicks on cursor presses, one key per character, notification dings stepping up | light pulse or mallets |
| Data story, finance chart | soft/organic | a ruler hiss as axes draw, a pitched note per bar or step (the chart becomes an arpeggio), a tick per label | mallets; sonify values (pitch = value) |
| Whiteboard, sketch | paper | a pen stroke per line (filtered noise shaped by stroke speed), cap clicks, an eraser rub | sparse pluck or piano |
| Collage, Vox evidence, halftone, newsreel | paper | paper swishes, tape, stamps, shutters, a typewriter | cinematic pulse or minimal; one red-line "zip" |
| Watercolour, picture-book, crayon | organic | brush swishes, water drops, page turns | felt piano, kalimba, glockenspiel; no drum kit |
| Isometric, teardown, blueprint | soft/crisp | plastic clacks, small metal rings, a pen hiss when a dimension draws | mallets, dry and precise |
| 8-bit, pixel, CRT | retro | square blips, coin, noise hits | chip bed; never chiptune for a CRT terminal (analog synth instead) |
| Retro cartoon (1930s, mid-century) | organic | slide whistles, woodblocks, a boing (synthesise or record) | a small band or vibraphone combo |
| Ink wash, ukiyo-e, East Asian | organic | brush, a small gong on the seal | pentatonic plucks, breathy flute; silence as *ma* |
| Paper / pop-up / papercut | paper | snap, crease, cardboard thump | small acoustic instruments |
| acid-teaser | punch | keystrokes and clicks in silence, then hits on strobes, glitch on bars, stop + sub + impact on the drop | ~170 bpm DnB / UK garage (the user's track; AI music only if asked), entering on the drop: `stitch.py --music-at <drop s>` |
| figma-explainer | crisp | click on a selection box, a marker swish per stroke, one stamp, count rungs on a split-flap | warm ambient piano / synth pulse ~105 bpm, ducked under the voice |
| chromatic-blueprint | crisp or soft | pop sweeps on card entries, short whooshes on conveyor slides, a rising land per slab | funky muted guitar + dry bass ~112 bpm |

## 7. Voiceover
- Pace: about 2.2 words per second with room to breathe; the last ~2 s (end card) silent. One line per shot.
  A dry, compressed proof reel (figma-explainer) can run to ~2.6. Its caption bar needs word times: `transcribe.py`
  on the take, or a voice tool that returns timestamps.
- Write it in the brand's voice, true and provable; then re-time `B` to the real recording (the voice is the clock).
- **Routes, with or without an ElevenLabs account** (`scripts/voice.py`; `--check` lists what works here). Every route
  ends in `vo.wav` + `vo.words.json` (the script's spelling, the take's timing), so the film never waits on one:

  | Route | Needs | Quality | Timings |
  |---|---|---|---|
  | ElevenLabs API (`--engine elevenlabs`) | `ELEVENLABS_API_KEY` in the env or the project's `.env`; their credits | the most natural; any language incl. European Portuguese | exact, from the API |
  | ElevenLabs in Claude (connector, no key) | the account connected in Claude | same voices | save the file → `--take` |
  | Kokoro, free and local (`--engine auto`) | `pip install "kokoro>=0.9.4" soundfile` (+ espeak-ng) | natural; EN (US/UK), ES, FR, IT, **Brazilian** PT only | transcribed, aligned to the script |
  | VoiceStudio or any other tool | the app running (check its model licence for client work) | varies | save the file → `--take` |
  | The user records | a phone | the most trusted on camera-less ads | `--take` (cleaned, levelled) |
  | The computer's voice (`system`) | nothing | robotic: a timing draft, never for posting | estimated or aligned |
  | No voice | nothing | caption-led cut: acid-teaser, or the caption bar carrying the story | n/a |

  ElevenLabs spends the user's credits, so it runs only when they chose it. If it fails (no key, key rejected,
  quota used up) the script says why and falls to the free routes. With nothing installed it writes
  `vo_script.md` (lines, target seconds, delivery) for the user to record. Build on the draft voice's timing and
  re-time `B` from the real take's `words.json` when it arrives: the voice is the clock.
  Accurate word times need `pip install faster-whisper`; without it they are estimated (fine for a draft).
- **Cloning a voice needs the speaker's consent.** Ask "your own voice, or written permission from the speaker?";
  never clone public figures or third parties; keep any watermarking the tool adds; suggest labelling AI voices.
- VoiceStudio: its default engine (OmniVoice) is non-commercial; VoxCPM2 is Apache-2.0. It runs on the user's
  computer (localhost:3900); check `voicestudio models license show` before using it for client work.
- With a voice: keep effects out of 1-4 kHz while it speaks, never put a big hit on a key word, duck the music.
- Captions from a voiceover: transcribe the take (`transcribe.py`) and run `captions.py` without `--edl`.

## 8. Mixing, finishing and checking
`stitch.py` balances by measurement (without voice: music about 6 LU under the effects, `--music-offset` moves it;
with voice: effects 6 LU and music 15 LU under it, the music ducking while it speaks), applies each part's
stop-downs (`duck.json`), then the loudness pass: -14 LUFS integrated, true peak -1.5 dBTP. Sparse effects are peaky:
it limits the peaks first (at most 8 dB, `--max-limit`) and, if that isn't enough, lands quieter and says so in
`notes` (then: a fuller bed with `--music-offset +3`, quieter hits, or `--max-limit 12`). It re-measures the encoded
file, since AAC can push the true peak up, and writes stems to `<name>-stems/`.

Before delivery:
- `python3 scripts/analyze.py film.mp4` (loudness, peak, mono fold-down, dead air) and look at `review.png`.
- Check: first sound within 0.5 s; the reveal is the loudest event; nothing piles up in one 100 ms; the ending lands
  at full level; no dead air at the end; mono fold-down fine (phones are mono).
- List the 3-5 riskiest moments (the reveal, a dense passage, a cue near speech, the loop seam) with timestamps to
  check on headphones, and hand over `sound.html`.
- Optional, on the user's computer: `earshot` (MIT; install from github.com/Leonxlnx/earshot with CPU PyTorch; it
  downloads ~1.1 GB of open models on first use) can describe sounds in words, score how real they sound and critique a whole film against professional
  launch films (`earshot critique film.mp4`). Treat its verdicts as evidence, not as a substitute for a human ear.
- Credits: every recording and the music with its licence in CREDITS.txt (merge each part's `credits.txt`).

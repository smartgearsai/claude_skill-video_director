# Teardown: how a reference was made, why it works, what to take from it

Read this when the user hands you a video and asks "how was this made?", "is this AI?", "why did this do well?", or
"make one like this". Teardown mode stops at the delivered teardown; a recreate carries it into Step 1 (the brief).
You are a reverse engineer: every claim comes with its evidence, and what you can't settle is written as
"unconfirmed" with what would confirm it. "AI video 70 % (hands melt at 3.2 s, no sensor noise); live 30 %" beats a
confident guess.

## 1. Get the file, measure, then look

- **The file:** the user's own copy, or a connected tool that can fetch the post (some reel tools return the video,
  frames and transcript). Never describe a video you only read a caption of. You can't hear: sound calls come from
  measurements and the transcript, and say so.
- **Measure:** `python3 $VD/scripts/reference.py ref.mp4 --out ref/` writes `TEARDOWN.md` (provenance, rhythm, one
  line per shot, layers that stay put, sound events tied to cuts) plus `overview.jpg` (2 frames a second),
  `shots.jpg` (first/middle/last of each shot), `layers.jpg` and `sound.jpg`. Zoom into a transition with
  `--zoom 12.3,13.1` (every frame of that span).
- **Words:** `python3 $VD/scripts/footage/transcribe.py ref.mp4` for the spoken script with times.
- **Look:** overview first (the whole film at a glance: layout, how often it changes, where the eye goes), then the
  shots sheet, then zoom where the tool and your eyes disagree. The tool gives hints; you give the verdict.
- **Cut detectors miss switches inside one layout** (a list that fills, a card that changes, a word that swaps).
  `reference.py` reports those as `switches`; a catalog reel can have one "shot" and twenty switches.

## 2. The picture: what each shot is made of

Pick one per shot, with a probability when it's close.

| Source | What it looks like | Evidence for it | Often confused with: how to tell |
|---|---|---|---|
| Camera footage | people, places, real light | sensor noise in flat areas, handheld shake, motion blur, lens flare from real lights, depth of field that breathes | AI video: AI has no consistent noise, warps hands/text/jewellery, background objects drift or merge, physics slips |
| Film or TV clip | cinematic grade, letterbox, film grain | a different look from the rest, aspect bars, famous-scene framing | camera footage shot by the creator: is the grade and grain the same as their other shots? Never name people you recognise; say "a clip from a film/series" |
| AI video | plausible but dreamy | clips of 4-10 s, 24 fps, morphing details, gibberish text, generator watermark corner, AIGC/C2PA tag | 3D render: renders keep geometry rigid and textures fixed over time; AI melts and re-invents |
| Talking avatar | a photo or person speaking to camera | stiff body, perfect framing, mouth area softer than the rest, blinks on a rhythm | real talking head: real ones shift posture, glance away, breathe |
| 3D render | clean CG, product spins, toy worlds | perfect geometry, consistent shading, no sensor noise, camera on smooth splines | AI video (see above) |
| 2D animation | drawn characters, cel shading | flat fills with line art, held drawings, squash and stretch | code/motion graphics: MG is geometric and typographic, not character drawing |
| Stop motion | clay, felt, paper | frame holds on twos (12 fps), finger-print texture, slight jitter between frames | 3D with a clay shader: does the light flicker frame to frame? |
| Code / template render | kinetic type, UI, charts, cards (HTML, AE templates, Remotion, CapCut templates) | flat colour, razor edges, eased motion, no noise, everything snaps to a grid | screen recording: a recording has a cursor, OS chrome, scroll physics and compression around text |
| Screen recording / screenshot | software, websites, chats | cursor, real UI, scroll, status bar | a rebuilt UI (code): rebuilt UIs are sharper than any recording and move with eased curves |
| Still pushed (Ken Burns) | a photo that slowly zooms or slides | one smooth transform of an unchanging picture, no parallax | a camera move: real moves show parallax (near things move faster than far ones) |
| Still frame / card | a held image or card | nothing changes | a paused video frame (same thing for the remake) |

On camera footage, also ask whether AI touched it: face swap, lip-sync, restyle, outfit or background swap, an
object added or removed, a beauty filter. Say which and where ("lip-sync from 4.1 s: teeth smear").

Provenance tags (`TEARDOWN.md`): a generator name, an AIGC label or C2PA credentials is strong evidence. A missing tag
proves nothing: Instagram, TikTok and WhatsApp strip metadata and re-encode, which also crushes shadows and smears
fine texture. Never judge by style alone: a cartoon 3D look can be AI video or Blender.

## 3. What is laid on top (packaging)

Read the whole film as one timeline of layers, not shot by shot (a caption or sticker often spans a cut).

| Layer | What to write down |
|---|---|
| Captions | words per group, time on screen, position, font family (closest you can name: "looks like Inter Black"), colour, outline or box, the highlighted word and its colour, how each group enters |
| Titles and bars that stay | from `layers.jpg`: title bars, handles, watermarks, a list, a frame; their position as % of the frame |
| Callouts and labels | arrows, circles, labels that follow an object |
| Stickers, GIFs, emoji, picture-in-picture | what, when, where; looping or one-shot |
| Template / layout | the grid everything sits in (a window, a split screen, a card stack) |

Text inside the picture (a phone screen, a package) is picture, not packaging. Text in a code-rendered shot is the
shot itself.

## 4. Real assets the remake needs

- **Embedded real pixels** must come from the user as files: their footage, photos, screenshots, screen recordings,
  logos, products. Never "generate" a user's product or face to stand in for the real one.
- **References, not embeds:** the things that appear inside AI or 3D shots (a product, a character) become reference
  images for whatever makes those shots.
- Someone else's footage, music or artwork in the reference is not ours to reuse.

## 5. The sound

| Part | What to settle | How |
|---|---|---|
| Voice | human or synthetic, who speaks, the script | transcript + `voiced` stretches; human voices breathe, vary pace and pitch, carry room tone; TTS is even, clean and evenly paced. You can't hear, so mark it "likely human/TTS, unconfirmed" |
| Music | a bed or none; tempo; where it lifts or drops; library or AI-made | `music bed`, `bpm`, cuts on beat; a track name in the caption or sticker settles it; otherwise "unconfirmed" (a music-ID app confirms) |
| Effects | how many visual events carry a sound, which kind, on what | the transients table: `tied to` a cut or switch within 0.2 s; transients inside speech may be consonants |
| Mix | loudness, how far effects sit under the voice | `TEARDOWN.md` sound section |

## 6. If it was filmed: how it was shot

| Aspect | What to write |
|---|---|
| Framing | shot size (wide → extreme close-up), angle, headroom, where the subject sits in 9:16 |
| Camera | tripod, gimbal, handheld, selfie; phone or camera (focus breathing, background blur, lens width) |
| Speed | normal, slow motion, time-lapse, speed ramps |
| Light | the setup below, key side and height, hard or soft, colour temperature, rim or hair light, practical lights in frame |
| Grade | from the `look` line (natural, warm, cool, teal-orange, film/faded, black and white, dark, high-key) and your eyes |
| Edit | jump cuts, punch-ins, B-roll share, pace, cuts on beat |

| Lighting setup | Looks like | Gear to recreate it |
|---|---|---|
| Soft front | even, flattering, few shadows | one large soft source near the lens (window or LED panel + softbox) |
| Key + fill | shape on one side, shadows lifted | key at 45° through diffusion, a reflector or second light 1-2 stops lower |
| Hard side | dramatic, crisp shadows | one bare light to the side, no fill |
| Backlit / rim | glowing edges, separated from the background | a light behind the subject + soft front fill |
| Low-key | mostly dark, one pool of light | one soft key, a black background, a flag to stop spill |
| High-key | bright, white, airy | bright even background lit separately, soft frontal key |
| Colour mood | RGB or neon colour in the background | coloured tubes or LEDs behind, a neutral key on the face |
| Tabletop / product | clean product, soft reflections | overhead softbox, white bounce cards, black cards for edges |
| Outdoor sun | bright, high contrast | sun behind or to the side, a reflector for the face |
| Outdoor shade / overcast | soft, even | open shade, nothing else |
| Night, practical | city light, neon, lamps as key | existing lights, a fast lens or a phone's night video mode |

## 7. Why it works

- **Narrative role of each shot:** hook · context · detail · evidence · turn · payoff · CTA (and the loop seam, if
  it loops). Put the roles in a line; that line is what the user keeps, with their own content in it.
- **The hook:** what the first second shows and the first line says, and the retention device that holds people
  (a list that fills, a counter, an open question, a before/after, a countdown).
- **2-4 highlights**, each with the second it happens and why it works.
- **Its numbers only if known** (views against the creator's usual); never invent them.
- **Its mistakes too:** text under the platform's caption, a weak first frame, no CTA. These are where the remake can
  beat it.

## 8. Deliver the teardown (Teardown mode)

1. One line: what it is and how it was made, with confidence.
2. Shot table: # · time · made with (and probability when close) · what's on top · sound · role.
3. Packaging, sound, real assets needed, and the shooting recipe if it was filmed.
4. Why it works: the hook, the retention device, the highlights; and its mistakes.
5. What's unconfirmed and how to confirm it.
6. If they want one like it: the keep/change table (below) and **an offer to start the brief**.

## 9. From teardown to our film (recreate)

- **Model the format, never copy the content.** Keep the structure, pacing, layout grammar and retention device.
  Change the words, items, look, brand and ending. Show the user a table: what we keep / what we change / why.
  A one-to-one copy of a viral reel reads as a knock-off to the audience that already saw it.
- **Route every shot to how we will make it:**

| In the reference | In ours |
|---|---|
| Code / template / motion graphics | the native engine (or HyperFrames/Remotion), matched to its rhythm |
| Screen recording | the user records their own screen, or the UI is rebuilt in HTML where the camera gets close |
| Camera footage | a shooting plan for the user (section 6), or their existing footage in Edit mode |
| AI video, 3D, avatar | a code-drawn equivalent, their own footage, or paid generation only if they ask |
| Still pushed | their photo, pushed natively |
| Someone else's footage or music | never reused: licensed stock or music they own |

- **Sound plan from the teardown:** the same density of effects per event, the same voice style (theirs, recorded or
  generated as they choose), music or not.
- **Fix its mistakes in ours:** safe zones, the first frame, a real ending.
- **Corrections:** when the user corrects a call ("that's real footage, I shot it"), use it, and add it to `TASTE.md` if
  it's a pattern ("my talking heads are always real").

## 10. Down to the frame: when the motion itself is what they want

The teardown names how each shot was made; it does not give the numbers a motion runs on. When the user wants a shot,
a transition or a device to move **exactly** like the reference ("that card flip at 0:04", "the way the words come
in"), run a Match round on that span (`references/match.md`): frames at a fixed fps, the elements tracked
(`scripts/motion/track.py`), each curve fitted (`scripts/motion/easing.py`: delay, duration, easing, overshoot, the
GSAP/CSS values), the shot rebuilt and recorded the same way, and compared (`scripts/motion/compare.py`) until the
timing error is under 0.08 s. Take `--zoom` spans from `TEARDOWN.md` as the ranges to match.

Match the motion, not the brand: the user's copy, colours and assets go into the rebuilt motion. A pixel-level match
is only for the user's own material (their old film or site) or a private study.


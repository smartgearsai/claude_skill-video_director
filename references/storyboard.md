# Storyboard, production spec and prompt mode

Read this at Step 5. The storyboard is the cheapest place to change anything: nothing is rendered yet, and numbered
shots let the user say "the move from 4 into 5 doesn't work".

## What to produce
1. **SPEC.md** in the project folder (the source of truth for the build), in the format below.
2. **storyboard.png**: copy `assets/storyboard.html`, fill `BOARD` (one card per shot with a small static sketch of its
   key frame using the real logo/screens), render it with `node scripts/render.mjs --snapshot storyboard.html storyboard.png`.
3. In chat: the image, a compact table (#, time, shot, moves, becomes) and the directing checklist as questions.
Then wait for approval. Never build before the user approves (unless working unattended: then say so and go on).

## SPEC.md format
```
# <Title> · <format> · <length>
One thing to remember: …
Ending: …            Engine: native | hyperframes | remotion | resolve | after-effects
Style: … (decisions: palette logic, type, motion, transitions, camera, sound palette)

## Design tokens
--bg … --surface … --line … --accent … --text … --muted … --ink …   fonts: display …, mono …

## Beats  (seconds; every time used in the build is named here)
| name | t | what happens |
| hook | 0.00 | … |

## Shots
| # | time | on screen (verbatim copy) | what moves | becomes (transition) | sound |

## Sound plan
music: none | bed <style> <bpm> | user track <file> | generated (prompt in sound.md)  ·  VO: none | script below
kit: soft | crisp | punch | paper | organic | retro | real   ·   stop-down before: <beat>
cue map: one line per sound → beat name and role (the page's SFX list is written from this)

## Voiceover script (if any)
| shot | line | words | seconds |

## Rules for this film
readable holds · safe zone · loop or end card · anything the user asked for explicitly
```

## Prompt mode (the user only wants a prompt)
Some users want the production prompt to paste into another chat or tool. After the interview and the ending, write
the prompt below (fill every bracket from the brief), show it in a code block, and stop. It is the same spec, written
as instructions. Offer once to build it here.

```
Build a self-contained, single-file HTML/CSS/JS motion-graphics [teaser] (GSAP 3.12.5 from cdnjs) for [PRODUCT]: [one line].

FORMAT
- [9:16 | 3:4 | 16:9], [15] s, 30 fps. Author the stage at half size ([540x960 | 540x720 | 960x540]), scale it to fit;
  rendered at [1080x1920 | 1080x1440 | 1920x1080].
- Outside the stage: Play/Pause, Restart, scrubber with scene ticks, ±1-frame step, Loop and Sound toggles, keys.
- Sound: Web Audio synthesised effects scheduled on the audio clock, started from Play. [music: …]

SCRUB-SAFE RULES
- One paused master timeline driven by tl.time(t); no CSS animations or transitions on the stage.
- Timeline defaults { immediateRender: false }; first appearance = gsap.set(from) + fromTo; later changes = to();
  never two tweens on one property at once; hard cuts = autoAlpha sets.
- Typed text, counters and tooltips come from a pure function of time. Seeded random only. Build after fonts load.
- Every time lives in one named BEATS object used by the timeline and the sound cues.
- Expose window.film = { seek(t), duration, events: BEATS, cues: the sound cue list by role, renderAudio() }.

DESIGN TOKENS
[colours with hex, one accent, fonts]

STORY
[numbered shots with exact times, verbatim copy, what moves, how each turns into the next]

COPY (verbatim)
[every on-screen line]

READABILITY
- Text holds ≥ 0.5 s + 0.06 s per character; CTA ≥ 2.5 s; inside the safe zone [values]; exits clear before the
  next element grows into the space; each shot shows the same state the previous one left.

CHECK BEFORE HANDING OVER
- Seek to the 10 busiest moments and look at each frame; fix overlaps and clipping; no console errors.
```

# Formats, safe zones and platforms

The native engine authors every stage at half the output size and renders at `--scale 2` (or 4 for 4K).
Set `FILM.aspect` in the page; everything else follows.

| Aspect | Output (scale 2) | Stage | Use it for |
|---|---|---|---|
| 9:16 | 1080 × 1920 | 540 × 960 | Instagram Reels, TikTok, YouTube Shorts, Stories |
| 3:4 | 1080 × 1440 | 540 × 720 | Instagram feed portrait; the profile grid's crop |
| 4:5 | 1080 × 1350 | 540 × 675 | Feed portrait on Facebook and LinkedIn |
| 1:1 | 1080 × 1080 | 540 × 540 | Square feed posts, LinkedIn |
| 16:9 | 1920 × 1080 (4K: `--scale 4`) | 960 × 540 | YouTube, websites, presentations, ads |

Frame rate: 30 fps by default (24 for a hand-made, posterised look; 60 only when asked: it doubles render time).

## Safe zones (keep anything that must be read inside them)

Values are on the stage (half size); double them for the output.

| Aspect | Keep text inside | Why |
|---|---|---|
| 9:16 | x 30-510, y 125-710 (of 960); below y 461 keep x ≤ 449 | Platform header on top; caption and progress bar at the bottom; the like/comment/share rail on the right from mid-frame down (measured at ~900 px of 1080 by Style Lab) |
| 9:16 (paid Reels ads) | y 135-625 | Meta's stricter ad zone (top 14 %, bottom 35 %) |
| 3:4, 4:5, 1:1 | 5 % margin all round | Little overlay, but feeds crop corners on some phones |
| 16:9 | 5 % margin; the bottom 12 % stays clear if captions will be added | Player controls, subtitles |

Instagram currently shows a 3:4 crop of each Reel in the profile grid: keep the key visual of the cover frame inside
the middle 3:4 of a 9:16 frame (stage y 120-840). Platform layouts change: when unsure, check a current example.

## Loop or end card

- Reels, TikTok, Shorts, and Instagram feed videos (3:4, 4:5, 1:1) loop: end on a frame that flows back into the first
  (or a hard cut that feels like a restart). Keep the CTA readable for 2.5 s or more before the loop point. A music bed
  that fades out and restarts at the loop is audible: end the bed on a downbeat or let the last hit ring into the loop.
- YouTube and websites don't loop: hold the end card 3-4 s, let something subtle keep moving (a slow drift, one light sweep).

## Several formats from one film: recompose, never letterbox

Approve the primary format first. Then make each other format as its own page with the same beats, timing and sound
(copy `B`, the `SFX` list and `syncText`), and re-lay out every scene for the new frame:

- 9:16 → 16:9: stacked layouts become side by side (headline in the left column, the visual on the right);
  one-line hooks fit (e.g. "Which one is [pill]" on one line); giant words get larger; scatter fields spread across the width.
- 16:9 → 9:16: side-by-side becomes stacked; long lines break into two; keep the subject centred.
- 3:4 is close to 9:16 with less height: tighten vertical gaps first, then scale type by about 0.9.
- When a format doesn't loop (YouTube), add an end-card hold to its timeline (e.g. +2.5 s) and say so.
Check every format's stills at full size: text that fit in one frame often collides in another.

## Delivery specs

| Platform | Container | Video | Audio | Loudness |
|---|---|---|---|---|
| Instagram / TikTok / Shorts | MP4 | H.264, yuv420p, 30 fps | AAC 48 kHz | -14 LUFS, true peak ≤ -1.5 dBTP |
| YouTube | MP4 | H.264 (CRF 16-18) or the 4K render | AAC 320 k | -14 LUFS (YouTube turns louder files down, not quieter ones up) |
| Editor hand-off | MOV | ProRes 4444 with alpha (`render.mjs --alpha`) | separate WAV | unmastered stems |

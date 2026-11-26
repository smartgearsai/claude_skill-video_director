# Video Director · a Claude skill

Make videos with Claude the way a director would: it interviews you, storyboards, builds the film as code (or edits
your footage), checks every frame, and renders an MP4 with sound. Reels and Shorts (9:16), Instagram feed (3:4, 4:5),
square (1:1) and YouTube (16:9 or 4K), up to 60 seconds.

- 68 looks to choose from: product and UI films (including three SaaS/app ad looks built from sixteen tested ad devices), explainer styles, print and collage, painting, retro and games, 3D
  materials and art movements, each with how to build it, move it, cut it and score it.
- Sound placed like a sound designer would: a few sounds on the moments that matter, each where it belongs against
  the frame, from designed sounds, 109 bundled CC0 recordings or your own library, plus a listening page where you
  compare and swap them.
- Reverse-engineering: hand it a video, a gif, a Lottie file or a website and it measures a motion frame by frame
  (when each element starts, how long, which easing, the stagger), rebuilds it and keeps comparing the copy with the
  original until the numbers agree, with side-by-side sheets as proof.
- Effects on your own footage from one plan: colour pop, background blur or swap, zooms on a word, slow motion and
  speed ramps, freeze frames, tracked labels and magnifiers, price tags, WhatsApp buttons, 16 subtitle styles and
  titles behind you (built on Converzzo's free plugins).
- Music beds that loop seamlessly or end on a struck chord, or your own track with its beat grid checked.
- Voiceover with or without an ElevenLabs account: ElevenLabs if you have it, a free local voice (Kokoro), your own
  recording, or a script sheet to record later. The film never waits on one of them.

## Install
- **Claude (web / desktop app):** Settings > Capabilities > Skills > Upload a skill, choose `video-director.zip`.
  Code execution must be on. Rendering needs a browser in Claude's sandbox; if it isn't available there, Claude builds
  the film page and tells you the one command to render it on your computer.
- **Claude Code:** unzip into `~/.claude/skills/video-director/` (or your project's `.claude/skills/`).
- **Or add the folder:** add this `video-director` folder to Claude and say "start video director".

## Start
Say what you want, e.g. "make a 15-second launch teaser for my app", "edit this talking-head clip into a Reel with
captions", "turn this teaser into a YouTube version", "make our intro move exactly like 0:03-0:06 of this reel", or "just give me a prompt for a video about my product".
Claude takes it step by step and waits for your OK at the brief, the storyboard, the stills and the final picture.

## What your computer needs (for rendering)
Node 18+, ffmpeg, Python 3 with numpy; Chromium comes with Playwright (`npx playwright install chromium`).
For footage editing: `pip install faster-whisper opencv-python-headless` (downloads a speech model once).
For footage effects: Claude runs `bash scripts/fx/setup.sh` once (1-3 minutes; `--tracking` adds object tracking).
For matching an animation from a live website: Bun (https://bun.sh); the first run installs Playwright's Chromium.
Optional: DaVinci Resolve Studio (automation) or the free version (import by hand), After Effects, HyperFrames, Remotion.

## What it never does
Invent stats or reviews, copy another brand's campaign, use music or sounds you aren't licensed for, clone a voice
without permission, or delete your files.

Made by SmartGears · @smartgears.ai

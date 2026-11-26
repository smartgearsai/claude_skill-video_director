# Credits and influences

The text and code in this skill were written for it, with two exceptions: the 109 sound effects in `assets/sfx/` are
CC0 recordings (Kenney, Freesound), credited one by one in `assets/sfx/CREDITS.md`, and the website capture in
`scripts/web/` (with `references/webgl.md`) comes from reanimate under the MIT licence. The projects below shaped its
ideas; their licences are listed so you know what you may reuse from them directly.

| Project | What it taught | Its licence |
|---|---|---|
| Motion Design skill | one-step-per-message guided workflow with gates, ending before storyboard, named events for sound placement, style rules from designer notes | no licence file (ideas only) |
| Barty-Bart/motion-graphics | seekable page contract, sub-frame motion blur, measured sound QA, the CC0 sound library (bundled), three explainer recipes (calm demo, one-take journey, beat-locked hype) | MIT (code), CC0 (its sound effects) |
| Leonxlnx/earshot | measured anatomy of professional motion-design sound effects (length, attack, band, pitch gesture, stereo, placement against the cut, level over music); kits by role; "music leads, effects are placed" | MIT |
| alchaincyf/huashu-art-motion | explainer grammars and how to choose between them, camera-move table with durations and density limits, cross-style rules, style recipe cards (technique, how it lives, signature transition), rhythm and music on a grid | MIT |
| lemomo-ai/lemo-opuscar | style specification structure, per-style sound palettes ("foley follows the material"), "my styles" | MIT (code and docs), CC BY 4.0 (demo films) |
| Hainrixz/editor-pro-max (Enrique Rocha) | content formats (before/after, testimonial, podcast clip, countdown, lower thirds, split screen) | MIT |
| Anatomy (Ryan) | "the object is the explanation", isometric construction and tone hierarchy | MIT |
| VOX-COLLAGE-BROLL (MegaTroll222) | one line = one visual metaphor, the metaphor table as an approval gate, the assemble-from-empty paper collage look | MIT |
| Style Lab (Shaan Johari) | options rounds the user rates Keep / Maybe / Drop, sounds heard on a small animation, the measured Reels UI (the right rail reaches ~900 px of 1080) | no licence file (ideas only) |
| claude-code-saas-motion-ads-kit (IA Mayúscula workflow, Boris Cherny's explore-plan-build-verify loop) | the hook-sample gate, multi-take SFX files, music held until the drop, the window pipeline, retention diagnostic, odometer and chevron/CTA devices, the 15 s teaser beat sheet, the banned-phrase list; code written fresh | no licence file (ideas only) |
| hexgrad/Kokoro-82M | the optional free local voice in `voice.py` (run by the user, not bundled) | Apache-2.0 |
| High-craft SaaS motion ads (an analysis the user supplied) | the three ad looks (acid teaser, dual-polarity Figma explainer, chromatic blueprint), twelve ad devices, the SaaS conversion beat sheet; contrast, safe-zone and frame-grid corrections and all code written fresh | analysis notes (ideas only) |
| Liamrjohnston/remotion-motion-graphics-skill | camera keyframe rig, story mechanisms, rejection gates, critic rubric, terminal/article insert formats | MIT |
| Hainrixz/video-editor-architect (Tododeia) | text-first editing, cut-edge rules, retakes ("the last take wins"), caption rules, face-aware reframing, QA reports | MIT with attribution notice |
| browser-use/video-use | transcript-first editing, silence thresholds, render hard rules, self-evaluation loop | MIT |
| feitangyuan/onetake | three concepts before a beat sheet, "a palette in a room" for sound, rhythm and continuity checks | PolyForm Noncommercial (ideas only) |
| JohnHeibel/ClaudeAnimationBase | timed "reads" per shot, per-element seeds, review tooling | MIT |
| yihui-dev/awesome-opus5-5-videos | prompt patterns behind strong Claude-made videos | MIT (list); prompts belong to their authors |
| Stability-AI/stable-audio-3 | optional AI music and effects (run by the user) | code MIT, weights Stability AI Community Licence |
| debpalash/VoiceStudio | optional local voiceover (run by the user) | AGPL-3.0; per-engine model licences |
| JuneYaooo/rea-video | the teardown: picture source per shot (11 kinds) with evidence and probabilities, AI edits on real footage, packaging as one timeline of layers, real assets vs references, sound sources and effects tied to visual events, shooting and lighting recipes, narrative roles, remake routing per shot, container provenance tags; no code or text copied (`scripts/reference.py` and `references/teardown.md` were written fresh) | Apache-2.0 |
| NiazMorshed2007/reanimate (Niaz Morshed) | Match mode: capture → motion spec → build → record the clone the same way → compare → repeat until the numbers agree; fidelity levels, the spec template, pass criteria, the symptom→fix table, motion patterns. Its browser and WebGL capture (`scripts/web/`: capture.ts, gl.ts, lib.ts, inpage/) and `references/webgl.md` are bundled with small changes (ffmpeg on Windows/PATH, paths); `scripts/motion/compare.py` and `easing.py` re-implement its compare.ts and easing.ts in Python; `track.py` (video element tracking) is new | MIT (`scripts/web/LICENSE-reanimate`) |
| Converzzo: efectos-converzzo 1.9.0 + tipografia-converzzo 1.0.0 (productoraudiovisual-droid, @converzzo) | the footage-effects engine in `scripts/fx/` (Remotion composition, cut-out, tracking, stabilise, LUT, beat, depth and time-remap scripts, effect sounds, textures, 40 fonts, Twemoji), merged into one engine. Changes: English plan keys and effect aliases; one engine for effects and text; brand style file and own fonts; transcript passed in or delegated to `transcribe.py`; Remotion browser fallback for blocked downloads; captions step aside from cards; kinetic-text first-frame fix; true peak -1.5 dBTP; `setup.sh` installs in a writable folder and makes tracking optional. Its third-party parts are listed in `scripts/fx/NOTICE.md` (RVM weights GPL-3.0 are downloaded, never bundled; Twemoji CC-BY 4.0; fonts OFL/Apache) | MIT (`scripts/fx/LICENSE-converzzo`) |
| k2-fsa/sherpa-onnx + NVIDIA Parakeet TDT 0.6B v3 | the transcription fallback in `transcribe.py` (downloaded on first use) | Apache-2.0 · CC-BY-4.0 |
| HyperFrames, Remotion, DaVinci Resolve, After Effects | external engines the skill can hand off to | Apache-2.0 · Remotion licence · proprietary · proprietary |

Reviewed and deliberately not used: Open-Generative-AI (a front-end for a paid generation API; its local mode needs separate model installs). "AI Video Editing Skill" (Adilet Aussarbekov), whose licence forbids putting
anything copied or adapted from it into another skill or product.

Libraries used at run time: GSAP (cdnjs), Playwright + Chromium, ffmpeg, numpy, Google Fonts / @fontsource; for Match on
live websites, Bun with playwright, pngjs, pixelmatch and ffmpeg-static (installed by `scripts/web/setup.sh`).

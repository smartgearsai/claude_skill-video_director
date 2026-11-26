# Engines: when to use which, and how to drive each

The native engine (HTML + GSAP, `engine-native.md`) is the default: it runs anywhere with Node, ffmpeg and Chromium,
costs nothing and needs no account. Use another engine when the user asks for it or the job needs what only it gives.
Facts below were checked in November 2026; tools change, so re-check versions and licences when it matters.

| Engine | Choose it when | Runs on | Cost / licence |
|---|---|---|---|
| Native (this skill) | default for motion graphics from scratch | anywhere, incl. cloud sandboxes | free |
| Native footage tools (`editing.md`) | cutting talking footage, captions, reframing | anywhere with ffmpeg + Python | free |
| HyperFrames | the user wants a timeline they can keep editing, its 450+ ready blocks, batch renders from data, cloud renders | anywhere (Node 22+, ffmpeg) | Apache-2.0; cloud renders use HeyGen credits |
| Remotion | the user already has a React/Remotion codebase or needs a data-driven video product at scale | anywhere (glibc 2.35+) | free for individuals and companies of 3 or fewer people; others need a Company Licence |
| DaVinci Resolve | real footage: long cuts, colour grading, Fairlight audio, a human editor finishes the job | the user's computer with a GPU | free version: import by hand; automation needs Studio ($295) |
| After Effects | the client needs an editable .aep or MOGRT, or AE-only effects (3D camera tracking, Roto Brush, plugins) | the user's Windows/Mac | Creative Cloud subscription |

In a cloud sandbox only the first four can run. Resolve and After Effects run on the user's computer: through Claude
Code there, a connected computer, or by handing over files and instructions.

## HyperFrames
If the `hyperframes` skills are installed, load them: they hold the full contract. In short:
1. `npx hyperframes doctor --json`, then `npx hyperframes init <name>`.
2. Port the scenes: every timed element gets `class="clip"` with `data-start` and `data-duration` (seconds); each
   composition builds one paused GSAP timeline registered as `window.__timelines[id]`; the same determinism rules as
   the native engine (no Date.now, seeded random); fonts via `@font-face` from `assets/fonts/`.
3. `npx hyperframes check --json` and fix every error; `npx hyperframes snapshot --at 0.5,2,4` and look at them.
4. `npx hyperframes render --quality delivery -o out.mp4` (also `webm`/`mov` with alpha, `png-sequence` for editors).
The native page translates almost directly: `B` beats become `data-start` values, `SFX` becomes its audio track.

## Remotion
1. Tell the user the licence rule above before starting. Install the official skills: `npx remotion skills add`.
2. `npx create-video@latest`, port each scene to a React component using `useCurrentFrame()` and `interpolate()`;
   pass copy and data as props (`--props=props.json`).
3. `npx remotion still <entry> <comp> --frame=60 out.png` at key frames, look at them.
4. `npx remotion render <entry> <comp> out.mp4 --props=props.json --color-space=bt709`
   (alpha: `--codec prores --prores-profile 4444 --image-format png --pixel-format yuva444p10le`).
Headless Chrome turns the GPU off: heavy blur, shadows and WebGL render slowly.

## DaVinci Resolve
The cut list (`edl.json`) is the master; Resolve gets a timeline file made from it.
1. Make the hand-off: `python3 scripts/footage/export_timeline.py edl.json --name "<cut>" --outdir handoff/ [--overlay overlay.mov]`
   → FCP7 XML (best for Resolve and Premiere), CMX 3600 EDL (fallback), OTIO (if installed).
2. **Free version**: tell the user: File > Import > Timeline > choose the .xml, keep "Automatically import source
   clips" on; set the project frame rate first. Captions: import `master.srt` onto a subtitle track.
3. **Studio**: on the user's computer, `python3 scripts/adapters/resolve_import.py --xml handoff/<cut>.xml --project "<name>"
   --fps 30 --size 1080x1920 --events out/part1/events.json [--render out/ --name final]` (setup notes at the top of the
   script). Studio 21.1+ also has a built-in MCP server for assistants (File > Setup AI Assistants); the community
   `davinci-resolve-mcp` server offers hundreds of tools. Use them if they are connected.
4. Traps: a reused timeline name makes the import fail silently; set the frame rate before the first timeline;
   one Resolve per machine; on Linux the free version has no H.264/AAC.

## After Effects
1. Check AE is installed and signed in, and Settings > Scripting & Expressions > "Allow Scripts to Write Files and
   Access Network" is on.
2. Render the motion graphics as transparent overlays (`render.mjs --alpha`) and the sound as WAV; write
   `ae_manifest.json` next to `scripts/adapters/ae_build.jsx` (format at the top of the script): layers, editable text
   layers, markers from `events.json`, render settings.
3. Run it: Windows `AfterFX.exe -r "<path>\ae_build.jsx"`; macOS
   `osascript -l JavaScript -e 'Application("Adobe After Effects 2026").doscriptfile("<path>/ae_build.jsx")'`.
4. Read `ae_result.json` (ok, aep path, log), then render: `aerender -project "<aep>" -comp "<name>" -output "<file>.mov"`.
5. MCP servers exist (e.g. after-effects-mcp) and drive AE through a panel; use one if it is connected.
Traps: modal dialogs stall automation (the script suppresses them); output-module template names must exist on that
machine; 29.97 vs 30 fps.

## Editors without automation (Premiere Pro, Final Cut, CapCut)
- Premiere: File > Import the FCP7 XML; Final Cut: needs FCPXML (convert with OTIO's FCPX adapter if installed);
  CapCut: no timeline import: deliver the rendered MP4 plus the transparent overlays and the SRT.
- Always deliver the pieces too: the overlays (ProRes 4444 with alpha), the music/effects WAVs, the SRT, so a human
  editor can rebuild anything by hand.

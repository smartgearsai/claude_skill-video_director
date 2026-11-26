# The director's interview

Read this at Step 1 (Brief). The interview is the most valuable part of the job: a one-line ask gives a generic film;
a good brief gives a specific one. Ask like a director, not a form: few questions, each with a recommended answer,
and push back when a choice will hurt the film.

## How to ask

- Use the interface's multiple-choice question tool when there is one (up to 4 questions per round, the first option
  marked "(Recommended)"). Otherwise a short numbered list, each with the default in brackets.
- Skip anything the user already said. Never ask what the files can tell you (fps, size, length of footage).
- Two rounds is normal, three is the limit. After that, use the defaults and say which ones you used.
- "You decide" is a valid answer: take the recommended option and name it in the brief table.
- Talk in the user's language. Keep on-screen copy in the language of the audience (ask if it differs).

## Round 1 · What and where (always)

| Question | Options (first = default) | Why it matters |
|---|---|---|
| What are we making? | Motion graphics from scratch · Edit my footage · Footage + motion graphics · Just the production prompt | Picks the mode |
| What is it about, and the ONE thing a viewer must remember? | free text | Every shot serves this one thing |
| Where will it play? | Instagram Reels / TikTok / Shorts (9:16) · YouTube (16:9) · Instagram feed (3:4) · Several | Sets format, safe zones, loop vs end card |
| How long? | 15 s · 30 s · 45 s · 60 s | Built as 15 s parts (60 s = 4 parts) |

## Round 2 · How it looks and sounds (ask what's still open)

| Question | Options | Notes |
|---|---|---|
| Style | 3 picks from `styles.md` that fit the subject, + "show me others" | Describe each in one line, never by name alone |
| Tone / energy | Bold and fast · Calm and premium · Playful · Documentary | Sets pace and music |
| Sound | Effects + music bed · Effects only · My own track/sound library · Silent (captions do the work) | AI music only on request (licence, see `sound.md`) |
| Sound character | the kit that fits the style (soft · crisp · punch · paper · organic · retro), or "real recordings only" | offer an options round to hear 2-3 kits when unsure |
| Voiceover | None · Script for me to record · ElevenLabs (API key or the connector; uses their credits) · Free local voice (Kokoro) · I have one | VO makes the voice the clock; `voice.py --check` shows what works on this computer, and no answer blocks the film |
| What does the viewer do at the end? | (decided at Step 3, but ask early if obvious) | Design the ending first |

## Round 3 · Only if needed

- Brand: colours, fonts, logo, an example post they like (a reference reel is gold: take it apart with `scripts/reference.py`
  and `teardown.md` before you design).
- Copy: write it for them, or use their exact lines (their lines go in verbatim, never "improved" silently).
- Engine: if they mention HyperFrames, Remotion, DaVinci Resolve or After Effects, or need an editable project file,
  see `engines.md`. Otherwise the native engine is the default and needs no question.
- Deadline or posting date, and whether this is part of a series (then vary the look between episodes).

## Length budget (what fits)

| Length | Story beats | Features you can show | Words of voiceover (≈2.2/s, end card silent) |
|---|---|---|---|
| 15 s | 5-8 | 1 | 25-30 |
| 30 s | 9-14 | 2 | 55-60 |
| 45 s | 13-20 | 2-3 | 85-90 |
| 60 s | 16-26 | 3 | 115-120 |

## Push back (say it once, kindly, with the reason, then do what they choose)

- 60 s for a feed teaser: most people decide in the first 2-3 s; a 15-30 s cut usually performs better. Offer both.
- The point arrives late: the first second must show the subject, with something already moving.
- Too much text: more than ~7 words on screen at once won't be read in a fast cut.
- A CTA that can read as negative ("Don't. Follow…" sounds like "don't follow"). Make the ask positive and specific.
- A keyword CTA ("Comment FINAL") needs an auto-DM tool on Instagram; YouTube has no DMs, so say "link in the description".
- Their claims: anything stated as fact on screen must be true and theirs to prove; no invented numbers or reviews.
- Someone else's brand: fine as a labelled spec/portfolio piece, not as their real ad (see "Keep it above board" in SKILL.md).

## The brief table (show it back; the user confirms)

| Brief | |
|---|---|
| Mode | … |
| Subject · the one thing | … |
| Audience | … |
| Plays on · format(s) | … (e.g. Reels 9:16, then YouTube 16:9) |
| Length · parts | … (e.g. 30 s = 2 × 15 s) |
| Style · tone | … |
| Sound · voiceover | … |
| Ending | … (decided at Step 3) |
| Engine | Native HTML/GSAP (default) or … |
| Defaults I chose | … (anything the user left to you) |

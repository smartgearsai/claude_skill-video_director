# Direction: concept, style, camera, transitions, type

Read this at Step 4 (Direction). The cards themselves are in `style-cards.md` (68 styles, each with how to build it
natively, how it moves, its camera, transitions, type, sound and usual mistakes).

## 1. Three concepts before a style
A concept is one sentence about the picture, the single idea the film is made of, not about the product. Offer three
that differ in that idea (not three stories with the same cards), each with its hook frame, what carries every
boundary, what it rules out, and its look:
- **one element transforms through everything**: a dot is the caret, splits into the list, hollows into a loading
  ring, lands as the dot on the i of the wordmark;
- **one camera move through scale**: start inside a detail, pull out to the product, dive through a button into the
  work, come out through the result;
- **before / after**: the same beats as a messy version and a clean one, until the clean one takes over;
- **a chain reaction**: every beat is the collision that starts the next;
- **the object is the explanation**: invent a real physical thing whose working IS the idea (a lock for a cache, a
  chest of drawers for memory sizes, a relay race for a pipeline) and film it;
- **one continuous surface**: a desk, a board, a map, a page the camera never leaves;
- **a typographic system**: the words themselves carry the film.
Never default to the last film's concept or look; name the choice. The user picks one; then offer 3 styles for it.

## 2. Choosing a style
By what the film (or a section of it) has to do:

| The film... | Choose | Not | Why |
|---|---|---|---|
| launches a product, teases it | strobe, hype, glass, keynote | flat-science | energy and polish, one accent |
| teases a launch with no voice, built on a drop | acid-teaser, strobe | calm-demo | the drop and the beat do the talking |
| sells a SaaS or app with proof, voice-led | figma-explainer, keynote, walkthrough | strobe | the light/dark flips carry the argument; proof needs reading time |
| a brand ad with voice, often 16:9 | chromatic-blueprint, keynote | whiteboard | one colour block per beat gives each claim its own world |
| demos a product or a workflow | calm-demo, walkthrough, one-take | transform | the product's real UI is the hero |
| explains a mechanism or a concept | transform (it derives), flat-science (scale, friendly), isometric (an object) | evidence-board | a mechanism reads through transformation and scale |
| argues from real sources, news, history | evidence-board, article, newsreel | flat-science | viewers need to see the source |
| tells a personal story, a failure, a joke | storytime, talking-head | keynote | the laugh lives in the pause |
| lists points, stages, a one-liner, a number | kinetic-type | transform | the information is the structure |
| shows numbers, growth, comparison | data-chart (or one big number in keynote) | keynote charts | axes and units must survive scrutiny |
| reasons step by step | whiteboard | whole-screen swaps | the board is the argument |
| shows how a thing is made | teardown, blueprint, isometric | strobe | parts and assembly order |
| sells a mood, a brand, a place | editorial, a painting style, a material style | UI styles | texture carries the feeling |
| needs to be fun or nostalgic | pixel, rubber-hose, mid-century, crt, brick-toy | editorial | play needs a playful medium |

A film can change grammar between sections, never inside one. Offer three that fit, each in one plain line, plus
"show me others". If the user can't decide, run an options round (section 8).

## 3. Camera language
Move the camera only when the viewer's eye needs to go somewhere new.

| Move | For | Numbers |
|---|---|---|
| hold | reading, the image moving by itself, the silence after a joke | as long as it takes |
| slow push | lead the eye to the next detail, push the feeling forward | 0.6-1.5 s, sine in-out, 10-40 % closer |
| pull out | back to the whole, "where it is", end of a section, the ending | 0.8-2 s, fast start, long tail |
| pan / glide | from one item to the next on the same surface; follow something | 0.5-0.9 s (along a line 1.3-1.8 s) |
| fast push | accent: a reveal, a twist, the key number | 0.25-0.35 s, 18-32 % closer, then stop |
| whip | the eye jumps ("I open my laptop → screen"), comedy | 0.26-0.30 s with motion blur |
| slam (an element) | a big word, a number, a stamp landing | 0.17 s, scale 1.55 → 0.94 → 1.0; once per shot at most |
| hard cut / jump-in | change of shot size without a move: a reaction close-up | 0 frames |
| slow drift | mood shots, painting styles, long emotional shots | 1-4 % per second |

Density: fast pushes + slams + whips on a third of the shots at most; never three pushes in a row (push in, then pull
out or pan); in explainers about 8 push-ins a minute at most. The same move on every shot is a slideshow, whether it's
an even slow push or a quick punch each time. Hooks (first 3 s), kinetic type and beat-cut sections may be denser.

Mechanics:
- One continuous curve per move: drive it from one eased value (a join between two paths shows as a kink).
- Direction never reverses inside a shot.
- A camera rig: the world 2-2.5× the frame, keyframes `[t, focusX, focusY, zoom]`, one ease; duplicate a key to hold;
  end on two near-identical keys so the last frame settles. Zoom with the log zoom (`style-cards.md`).
- A follow camera trails the subject with a critically damped spring and a small lead; it never loses the subject
  (declare what must stay in frame and check it on the stills).
- Two frame rates: camera smooth, hand-made elements stepped at 12 fps. All-smooth reads like a corporate video.
- End cards are perfectly still and centred by the visible bounding box, not the image box.

## 4. Rules that hold in every style
1. **One focus per moment.** One thing enters at a time; the rest is still. Main word vs supporting line at least 3:1;
   the background a step lower in saturation, contrast and line weight than the subject.
2. **Enter slower than you leave, then hold.** Entrances 0.3-0.4 s, exits ~0.18 s; a number holds ≥ 0.5 s after it
   lands; a punchline holds ≥ 0.9 s; a transforming explanation waits ~1 s after each step.
3. **Structure, then data, then the one annotation.** Axes before bars, question before demonstration, eyebrow before
   name before subtitle.
4. **The reveal frame lands on the beat or the spoken word.** Start a transition at (beat − reveal fraction ×
   transition length); start a count-up at (the moment the number is said − its count time).
5. **Colour = concept.** One colour per idea, 3-4 meaning colours at most, one accent otherwise.
6. **Transitions on breaths and topic changes**, never mid-sentence.
7. **Real material as the main picture**, kept proportional, key UI never cropped; code only explains, annotates and
   moves the camera. Data changes how it appears, never what it is.
8. **Something carries every boundary.** A shape, a colour, a line, the camera: scenes that simply replace each other
   are slides, however good each one is (exceptions: a burst of hard cuts on the beat, the end card).
9. **Rest makes the bursts land.** A good film is still about a third of the time; never a metronome cut length.
10. **Check the logic and the numbers, not only the look**: "up 8.7×" vs "8.7 times as much", a count that restarts
    after a zoom, a multiplier the viewer can't derive from what's on screen.

## 5. Transitions (every shot turns into the next)
Prefer, in this order:
1. **Shape morph**: the outgoing shot's key object grows to fill the frame and becomes the next shot (pill → card,
   circle → square). Flood it with the next background colour first; give it an ~8 % anticipation squash.
2. **Match cut**: the same shape in the same place, new content.
3. **Camera through**: dive into an opening (log zoom) or fill the frame with an object and pull out of it elsewhere.
4. **Hard cut on the beat**: for kinetic styles; with a one- or two-frame accent flash.
5. **Accent flood / wipe**: a colour field sweeps across and leaves the new scene.
6. **Whip**: a fast pan with motion blur (render with `--blur`).
7. **The style's own signature transition** (each card names one: wet paper bleeding, a VHS tear, tiles flipping).
Avoid: plain cross-dissolves between unrelated shots, fades to black between parts, star wipes, page curls.

## 6. Type
- The brand font if there is one; otherwise one characterful display face + one mono or text face (Google Fonts).
- Sentence case, short lines ending with a full stop, tight tracking (-2 to -4 %) on display sizes.
- Minimum sizes on the half-size stage (output is 2x): 9:16 headlines ≥ 32 px, body ≥ 14 px; 3:4 and 4:5 headlines
  ≥ 30 px, body ≥ 13 px; 1:1 headlines ≥ 28 px, body ≥ 13 px; 16:9 headlines ≥ 40 px, body ≥ 16 px. UI text inside a
  mock screen: 12 px at least if it's meant to be read; smaller only if it's texture.
- Words enter one by one: from blurred to sharp with a small rise, 0.06-0.25 s apart; they leave the same way.
  No bounces, no letter-by-letter fades, no hard reveal edges (a style card may say otherwise: kinetic type slams).
- One keyword per headline in the accent colour. Gradients only on dark grounds.
- Long text that must fit a box: shrink to fit (never past ~60 % of the design size), then wrap to two lines, then
  rewrite shorter.

## 7. Taste rules (from many rounds of designer notes)
- One accent colour. Glows only where the style is about light (CRT, neon, HUD, stained glass, lightbox).
- Keep what matters dead centre (an invisible crosshair), unless the layout is deliberately split.
- Small elements, big ground: let the frame breathe. Full-bleed footage is for one calm hold, not every shot.
- Real UI, cleaned: the user's screens rebuilt or used as images, personal data and notification badges removed.
- The cause of every change is visible: a hand, a cursor, the subject itself. A page that reacts to nothing reads as a
  screensaver.
- Small celebratory details on the payoff (a check stamping on, a light sweep across the logo), not everywhere.
- Avoid: 2010 drop shadows, lens flares, light leaks, bouncy text, particles or confetti for decoration, frames and
  labels in the corners (a common AI tell, except as the HUD look), the same move twice in a row, a new look copied
  from the last film.
- The three ad cards (acid-teaser, figma-explainer, chromatic-blueprint) name their own exceptions (selection
  handles, grid labels, one stamp overshoot, slab typography); they hold inside those cards only.

## 8. Options round (when the user can't choose, or wants "their style")
Show, don't describe. Build a review page (`assets/options.html`): 2-4 short looping clips per decision (concepts,
text entrances, transitions, palettes) and the sound kits as players (render each kit on the same 3-second cue
list with `sfx.py`). Each card has Keep / Maybe / Drop and a note; the page turns the choices into one block of text
the user pastes back. Fill its `ROUND` data, render the clips with `render.mjs --video --draft` (scale 1) and publish
or open it. Next round: keep what they kept, push what they noted, drop the rest; at most 3 rounds.
Show 9:16 options with the platform UI on (the page's safe-zone toggle): a frame judged without the buttons on top
hides collisions. Sound options play on the small animation they belong to, peak on the hit.
**First film for a brand:** what the round settles (the card, tokens, text entrance, the primitives, the kit, the bed and
its bpm) goes into the brand's STYLE.md (section 9), so later films for that brand start from it and skip the round.

## 9. The user's own style
When the user wants "my style": take a base card + at most two borrowed traits, ask at most ~10 questions one at a
time (each with a recommended answer), change at most 5 things per round, and save the result as a STYLE.md in the
project folder (and, if they want, in a `my-styles/` folder next to the skill so it survives updates), in the card
format: looks like / not, build, motion, camera and transitions, type, sound, watch out. Show a styleframe of the new
style next to the base before building a whole film with it. A style the user names after a living artist or a
studio: take the technique (medium, palette logic, motion quality), not their characters or signature images.

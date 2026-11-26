# Footage effects (the fx engine)

Read this in Edit mode when the user wants **effects on their own footage**: the person in colour on a black-and-white
background, a blurred or replaced background, zooms on a word, slow motion, freeze frames, a price tag or WhatsApp
button that pops in, a magnifier or a label that follows a product, styled subtitles (16 looks), a title behind the
person. One plan of layers, one render, on the user's video.

The engine ships as one file, `scripts/fx/engine.tar.gz` (Claude skill uploads allow at most 200 files), and
`setup.sh` unpacks it into a writable folder (`$FX`); every command below runs there. It is a merge of Converzzo's two free plugins (efectos-converzzo 1.9.0 and
tipografia-converzzo 1.0.0, MIT), adapted to video-director: one engine instead of two, English plan keys and effect
names accepted, transcription through `scripts/footage/transcribe.py`, a browser fallback for sandboxes, captions that
step aside from cards, and loudness at -14 LUFS / -1.5 dBTP like the rest of the skill. Internals (option names, log
messages) stay in Spanish so future Converzzo updates can be diffed in.

## When to use it, and when not

| Need | Use |
|---|---|
| The cut itself (silences, fillers, retakes, text approved first) | `edit_plan.py` + `render_edit.py` (`editing.md`), not fx `cortar-silencios` |
| Plain burned-in captions (bold / box / karaoke) | `captions.py` (ASS, fast, no browser) |
| Styled subtitles (impact, neon, elegant, behind the person, emoji…), or captions together with fx effects | fx `subtitulos` |
| Effects that need the person or an object cut out (colour pop, background blur/replace, sticker, neon outline, echo, dolly zoom, title behind) | fx |
| Speed changes (slow motion, speed ramp, freeze with text, VHS rewind, speed-up) | fx (all times stay in the original video's time) |
| Business overlays on a talking head (price, WhatsApp, steps, comparison, product card, location, sizes, poll, countdown) | fx |
| Tracking (pixelate a plate or screen, magnifier, spotlight, label stuck to a product, reframe on an object) | fx with `setup.sh --tracking` |
| Motion graphics built from scratch, ads, explainers | the native engine (`engine-native.md`); lay them over footage with `render_edit.py --overlay` |

## Cost, licences, machine
- Free and local. Remotion renders it: free for individuals and companies of up to 3 people; bigger companies need a
  Remotion licence (say so when working for a client company; `engines.md`).
- Person cut-out: Robust Video Matting weights (GPL-3.0) are **downloaded** by `setup.sh`, never bundled. Without
  them, MediaPipe's selfie segmenter (bundled, Apache-2.0) is used: rougher hair edges.
- Tracking (SAM 2.1) and depth (Depth Anything V2) need PyTorch (~1-2 GB): only with `setup.sh --tracking`.
- The `emoji` subtitle style uses Twemoji (CC-BY 4.0): add "Emoji graphics: Twemoji, CC-BY 4.0" to the delivery credits.
- GPU: NVIDIA (CUDA), Windows DirectML or Mac CoreML are used when present; else the CPU. Cut-outs and tracking are
  the slow part (frame by frame).

## Setup (once per machine, ~1-3 min; tracking adds a few more)
```
bash $VD/scripts/fx/setup.sh              # prints READY, or MISSING_FFMPEG / MISSING_NODE / MISSING_PYTHON
bash $VD/scripts/fx/setup.sh --tracking   # only when the plan tracks objects or uses parallax-3d
FX=$(bash $VD/scripts/fx/setup.sh --where)   # the engine folder (writable copy, default ~/.video-director/fx/motor)
```
The skill folder may be read-only, so setup copies the engine to `${VD_FX_HOME:-~/.video-director/fx}` and installs
there; it refreshes the copy when `scripts/fx/ENGINE_VERSION` changes. On Windows run it in Git Bash.
Install what a MISSING_ line names yourself (winget / brew / apt) and run it again; never ask the user to.

**Browser.** Remotion downloads its Chrome from remotion.media on first render. Where that host is blocked (cloud
sandboxes, company networks) the engine notices up front and uses `FX_BROWSER` or an installed headless Chrome
(Playwright's, `/usr/bin/chromium`…). If neither exists: `npx playwright install chromium-headless-shell`, or set
`FX_BROWSER` to any Chrome/Chromium.

**Transcription** goes through `scripts/footage/transcribe.py`: faster-whisper, then whisper.cpp, then Parakeet v3
(sherpa-onnx, model from GitHub, so it works where Hugging Face is blocked). Better: transcribe yourself, fix brand
names in `words.json`, and pass it in the plan as `"transcripcion_archivo": "words.json"` so the corrected spelling
reaches the subtitles.

## The workflow (inside Edit mode, after picture lock of the cut)
1. **Cut first** with `editing.md` (text approved, `render_edit.py` WITHOUT captions) → `edit-v1.mp4`. Effects go on
   the cut, never the raw clip, so their times match what the viewer sees.
2. **Transcribe the cut**: `python3 $VD/scripts/footage/transcribe.py edit-v1.mp4 --out words.json --prompt "<names>"`;
   fix spellings. Place each effect on a word: `from` = that word's start - 0.05 s.
3. **Plan** `fx-plan.json` beside the video (below). Show it as a table (Time · Effect · Detail · Why) and wait for an
   OK. 3-6 effects for 30 s; never fill every second.
4. **Control stills** at each effect's middle (and frame 0):
   `cd "$FX" && node render.mjs <abs>/edit-v1.mp4 <abs>/fx-plan.json <abs>/out/fx/control.png --still 0,3.1,9.5`
   Look at every still: face not covered or cut, texts whole and inside the safe zone (`formats.md`), nothing off the
   edge. Stills compute and cache the cut-out of those frames only, so they are cheap.
5. **Draft** when movement matters: same command with `--borrador` (720p).
6. **Final**: same command, output `<name>_fx.mp4`. Audio comes out at -14 LUFS / -1.5 dBTP with subtle effect sounds
   (`"sonido": false` removes them; then use `scripts/sound/sfx.py` for the skill's own sound pass).
7. Notes: edit the plan and render again. Transcript, faces and cut-outs stay cached (`$FX/.cache`, up to 4 GB / 14 days).

Use absolute paths for the video, the plan and the output (the command runs inside `$FX`). Files a layer names
(`fondo_archivo`, `logo_archivo`, `antes_archivo`, `imagenes_archivos`…) are relative to the plan.

## The plan
```json
{
  "format": "vertical",
  "transcripcion_archivo": "words.json",
  "style": { "acento": "#2B6CEE", "sticker": "#FFD60A", "fuente": "Montserrat-ExtraBold.ttf", "fuenteTitulo": "anton" },
  "layers": [
    { "effect": "zoom-in",   "from": 2.76, "to": 4.2 },
    { "effect": "price-pop", "from": 8.1,  "to": 11.6, "producto": "Plan Pro", "antes": "89 €", "ahora": "59 €" },
    { "effect": "captions",  "from": 0,    "to": 30,   "estilo": "karaoke", "correcciones": {"smart gears": "SmartGears"} }
  ]
}
```
- Keys: `layers`/`capas`, `effect`/`efecto`, `from`/`desde`, `to`/`hasta`, `style`/`estilo`. Layer options keep their
  Spanish names (tables below).
- `format` / `formato`: `original` (default: keeps the source aspect), `vertical` 1080×1920, `horizontal` 1920×1080,
  `cuadrado` 1080×1080, `retrato` 1080×1350. A `reframe` layer forces vertical.
- `style` keys: `fondo`, `texto`, `suave`, `acento`, `sticker`, `stickerTexto`, `fuente`, `fuenteTitulo`,
  `fuenteSubtitulos`. Fonts: a library id (`anton`), a name (`Bebas Neue`), a bundled file, or the brand's own
  `.ttf/.otf` path (copied in). Brand colours come from the brand's STYLE.md / style-spec: never guess them.
- `"estilo_archivo": "brand-fx.json"` (or env `FX_STYLE`) loads a saved brand style; the plan's `style` wins.
- `"sonido": false` drops the engine's built-in effect sounds; `"calidad": "borrador"` = `--borrador`.

## Effects (efectos-converzzo)
Alias = the English name the plan also accepts. Defaults in brackets.

| id (alias) | What it does | Options |
|---|---|---|
| `cortar-silencios` (cut-silences) | removes long pauses, alternating zoom on each cut | `umbral` (0.45 s), `margen`, `zoom_alterno`, `zoom` |
| `limpiar-voz` (clean-voice) | denoise, de-rumble, presence | `intensidad` suave/media/fuerte |
| `musica` (music) | bed that ducks under the voice | `musica_archivo`, `volumen` (0.22), `bajar_con_voz` |
| `zoom-in` | punchy zoom to the face on a key word | `zoom` (1.25; 1.1-1.5), `rapidez` (0.45 s), `volver` corte/suave |
| `zoom-suave` | slow cinematic push during a sentence | `zoom` (1.18), `volver` |
| `zoom-out` | starts close, opens to reveal | `zoom` (1.45) |
| `sacudida` (shake) | camera shake on a hit, 0.4-0.8 s; only if asked | `intensidad` (1; 0.5-2) |
| `dolly-zoom` | vertigo: person stays, background stretches; 1.5-3 s, end on a cut | `zoom` (1.35), `direccion` abre/cierra |
| `reencuadre` (reframe) | horizontal → vertical following the face | `posicion` (0.5), `suavidad` (0.6 s) |
| `reencuadre-objeto` (reframe-object) | the same following an object | `punto`/`caja`, `referencia`, `posicion`, `suavidad` |
| `barrido` (whip-pan) | whip-pan transition, 0.35-0.5 s | `direccion` izquierda/derecha |
| `zoom-transicion` (zoom-transition) | zoom through a change, 0.5-0.8 s | `zoom` (2.2) |
| `flash` | flash on a cut, 0.3-0.5 s | `color`, `intensidad` |
| `glitch` | digital glitch bursts, 0.3-0.8 s | `intensidad` |
| `color-auto` (auto-color) | exposure + white balance; first, whole video | `intensidad`, `transicion` |
| `look` | `calido`, `frio`, `cine`, `bn` (black and white), `vintage`, `vivo` | `estilo`, `intensidad`, `transicion` |
| `look-pelicula` (film-look) | full film look: grade, halation, grain, vignette, bars | `intensidad`, `bandas`, `transicion` |
| `color-referencia` (color-match) | copies the colour of a reference image (3D LUT) | `referencia_archivo`, `intensidad` (0.75) |
| `grano` (grain) | film grain | `intensidad` |
| `color-pop` | person (or object) in colour, the rest black and white | `transicion` (0.35), `sujeto` |
| `fondo-borroso` (background-blur) | portrait-mode background blur | `desenfoque` (12 px), `transicion`, `sujeto` |
| `cambiar-fondo` (change-background) | new background, no green screen | `fondo_archivo` or `color`, `desenfoque`, `sujeto` |
| `pantalla-verde` (green-screen) | chroma key a green/blue cloth | `fondo_archivo` or `color`, `color_clave`, `desenfoque` |
| `quitar-fondo` (remove-background) | delivers the cut-out with alpha (.mov ProRes 4444 or .webm) | `sujeto` persona/objeto/verde, `fondo` |
| `sticker` | person/object as a sticker with a white border | `escala` (1.08), `giro`, `borde`, `color`, `sujeto` |
| `contorno-neon` (neon-outline) | light line around the silhouette | `color`, `grosor`, `pulso`, `sujeto` |
| `eco` (echo) | trail of fading copies behind movement | `copias` (4), `separacion` (3), `color`, `sujeto` |
| `collage-halftone` | person as printed halftone paper on kraft, stop-motion | `titulo`, `papel`, `tinta`, `acento` |
| `parallax-3d` | one frame (or photo) split by depth, moved in 3D | `en` or `imagen_archivo`, `empuje`, `lateral`, `vertical`, `direccion`, `capas` |
| `pixelar` (pixelate) | pixelates/blurs something and follows it | `punto`/`caja`, `referencia`, `estilo` pixeles/desenfoque, `tamano` (24), `forma` |
| `lupa` (magnifier) | circle magnifying a detail, following it | `punto`/`caja`, `referencia`, `zoom` (2.4), `tamano` (0.2), `lado`, `texto` |
| `foco` (spotlight) | darkens all but the subject | `sujeto`, `punto`/`caja`, `oscuridad` (0.65), `desenfoque` |
| `etiqueta-sigue` (tracked-label) | label with a line stuck to a moving object | `texto`, `subtexto`, `punto`/`caja`, `referencia`, `arriba` |
| `camara-lenta` (slow-motion) | smooth slow motion (frame interpolation) | `velocidad` (0.5), `audio` lento/silencio, `fluido`, `etiqueta` |
| `acelerar` (speed-up) | x2, x4… | `velocidad` (2), `audio`, `etiqueta` |
| `rampa-velocidad` (speed-ramp) | eases into slow motion and back | `velocidad` (0.3), `rampa` (0.5 s), `audio`, `fluido` |
| `congelar` (freeze) | freeze frame with text + arrow; `to - from` = pause length | `texto`, `color` |
| `rebobinar` (rewind) | VHS rewind and replay | `velocidad` (3), `repetir`, `texto` |
| `estabilizar` (stabilize) | removes handheld shake (runs first) | `fuerza` suave/media/fuerte |
| `zoom-al-ritmo` (beat-zoom) | zoom pulse on every music beat | `zoom` (0.07), `cada` (1), `caida` (0.2 s), `fuerza_variable` |
| `efectos-sonido` (sound-effects) | timed sounds + overall effect volume | `sonidos` [{tipo, en}], `nivel` sutil/medio/fuerte, `en_cortes` |
| `precio-pop` (price-pop) | price tag with the discount | `producto`, `antes`, `ahora`, `descuento`, `nota`, `lado`, `y` |
| `cta-whatsapp` | WhatsApp button with the number and a tap | `texto`, `numero`, `subtexto`, `color`, `y` |
| `paso-a-paso` (steps) | numbered list advancing with the voice | `titulo`, `pasos` [{texto, en}], `y` |
| `comparativo` (comparison) | two columns, VS, ticks and crosses | `izquierda`/`derecha` {titulo, puntos}, `ganador`, `y` |
| `ficha` (product-card) | product/outfit card with a line to it | `titulo`, `detalles`, `precio`, `punto` |
| `ubicacion` (location) | mini map, pin, address, hours | `nombre`, `direccion`, `horario`, `y` |
| `antes-despues` (before-after) | split screen with a sliding bar | `antes_en`/`despues_en` or `antes_archivo`/`despues_archivo`, `division`, `etiquetas` |
| `ingredientes` (callouts) | labels pointing at parts; can track | `titulo`, `puntos` [{texto, x, y, en}], `seguir`, `objeto` |
| `tallas-colores` (sizes-colors) | sizes (sold-out struck) and colours | `titulo`, `tallas`, `agotadas`, `colores` |
| `grafica-datos` (chart) | bars, line or donut, animated | `tipo`, `titulo`, `datos`, `prefijo`, `sufijo`, `destacar`, `fuente` (the data's source) |
| `logo-sting` | animated logo, full screen or corner | `logo_archivo`, `texto`, `fondo`, `estilo` pop/revelado, `posicion` |
| `tier-list` | S/A/B/C board, items drop when named | `titulo`, `items` [{texto, tier, en}], `tiers` |
| `mockup-interfaz` (ui-mockup) | generic chat, notifications or AI prompt | `tipo` chat/notificacion/prompt, `mensajes`, `prompt`, `nombre` |
| `widgets-vidrio` (glass-widgets) | glass metric cards around the person | `widgets` [{titulo, valor/progreso/datos}] |
| `carrusel-video` (carousel-video) | Instagram carousel slides swiping | `imagenes_archivos`, `modo`, `dedo` |
| `gancho` (hook) | big opening title, word by word | `texto`, `resaltar`, `y` |
| `cartel-nombre` (name-tag) | lower third: name, role, handle | `nombre`, `cargo`, `usuario`, `y` |
| `dato` (stat) | a number that counts up | `valor`, `etiqueta`, `desde_valor`, `y` |

## Text (tipografia-converzzo)
**Subtitles**: `"effect": "captions"` (or `subtitulos`) with `estilo`:

| `estilo` | Look | Good for |
|---|---|---|
| `clasico` | white with outline, spoken word in yellow | anything |
| `caja` | spoken word in a coloured box | education, business |
| `pop` | each word pops in | humour, trends |
| `karaoke` | words fill as they're said | tutorials |
| `impacto` | 1-2 giant words | sales, motivation |
| `minimal` | thin, no outline | premium brands, beauty |
| `maquina` | typewriter with cursor in a dark box | stories, tech |
| `neon` | neon glow (breaks the skill's no-glow rule: only on request) | night, music, gaming |
| `resaltador` | marker behind the key word | classes, tips |
| `burbuja` | chat bubble | customer care |
| `detras` | giant words behind the person (cut-out) | short punch lines |
| `emoji` | classic + emoji on key words (`emojis` {"word": "🔥"} from `public/emoji/lista.json`) | food, sales |
| `elegante` | serif with gold italic | fashion, jewellery, food |
| `3d` | chunky letters with depth | kids, fast food |
| `retro` | pixel game font | gaming, nostalgia |
| `manuscrito` | handwriting, underlined | recipes, notes |

Options: `fuente`, `color` (highlight), `tamano`, `mayusculas`, `palabras_por_bloque`, `posicion` auto/centro/arriba or
`y`, `correcciones` {"heard": "Right"}, `idioma`, `frases` (translated lines), `evitar_tarjetas` (default true: with
no fixed position, subtitles move to the top band while a card or big text is on screen, or hide if the face is up
there). One subtitle style per video unless asked.

**On-screen text**

| id (alias) | What | Options |
|---|---|---|
| `titulo-detras` (title-behind) | giant title behind the person | `texto` (`/` breaks lines), `fuente`, `color`, `linea_color`, `tamano`, `y` |
| `cita` (quote) | quote with marks and author | `texto`, `autor`, `resaltar`, `color`, `fuente`, `tamano` |
| `palabra-clave` (keyword) | one huge word, slammed in | `texto`, `pantalla_completa`, `fondo_color`, `color`, `fuente` |
| `capitulo` (chapter) | "Part 2" separator | `etiqueta`, `titulo`, `modo` barra/pantalla, `color` |
| `cuenta-regresiva` (countdown) | 3-2-1 or an offer clock | `modo` numeros/reloj, `inicio`, `final`, `tiempo`, `texto` |
| `pregunta` (poll) | a poll to drive comments | `pregunta`, `opciones`, `porcentajes`, `elegida` |
| `texto-animado` (animated-text) | free text, 9 animations: maquina, deslizar, rebote, ola, desenfoque, mascara, contorno, glitch, cinetica | `texto`, `animacion`, `fuente`, `color`, `acento`, `tamano`, `posicion` |

All accept `posicion` (arriba/centro/abajo) or `y` (0-1), and `fuente`. Text effects were designed for 9:16; check
stills carefully in other formats.

**Fonts**: 40 free fonts (OFL/Apache) in `$FX/public/fonts`; ids such as `anton`, `bebas-neue`, `montserrat`,
`archivo-black`, `oswald`, `inter`, `poppins`, `space-grotesk`, `playfair`, `dm-serif-display`, `caveat`, `pacifico`,
`press-start`, `vt323`, `righteous` (full list in `$FX/src/lib/catalogo.ts`). A sheet of all of them:
`cd "$FX" && npx remotion still src/index.ts Catalogo <abs>/fonts.png` (add
`--browser-executable="$FX_BROWSER"` where Remotion can't download its Chrome).

**SRT and translation**: `cd "$FX" && node srt.mjs <video> <out.srt> --idioma es --bloques frases.json` writes the SRT
and the lines with their times; translate the `texto` of each line (keep times), then either
`node srt.mjs --frases frases_en.json <out_en.srt>` or put the translated lines in a subtitles layer as `frases`.

## Objects (cut-out and tracking)
For an object (a plate, a product, a document, a screen):
1. Pick a `referencia` second where the object is whole and sharp.
2. Grab that frame in the output format and look at it:
   `ffmpeg -v error -ss <ref> -i <video> -frames:v 1 -vf "scale=W:H:force_original_aspect_ratio=increase,crop=W:H" ref.png`
3. In the layer, in 0-1 coordinates on that frame: `"punto": [x, y]` at the object's centre, or `"caja": [x0,y0,x1,y1]`
   (better for multi-coloured objects), optional `"negativos": [[x, y]]` on what is NOT the object (the hand holding it),
   several objects with `"objetos": [{…}, {…}]`.
4. Check the stills; adjust the point, use a box or add a negative.
Without tracking installed: objects get the automatic cut-out (the most salient object), `lupa`/`etiqueta-sigue` follow
with optical flow, `pixelar` covers a fixed box. People never need a point: their cut-out is automatic.

## Combining rules
- Typical full edit: `limpiar-voz` on the whole cut, then 3-6 accents; all times in the input video's time, even
  around speed effects (the engine remaps). Speed effects never overlap each other.
- Camera effects multiply their zooms. No two zooms of the same kind overlapping.
- One cut-out effect per moment among `color-pop`, `fondo-borroso`, `cambiar-fondo`, `collage-halftone`, `dolly-zoom`,
  `titulo-detras`, `detras` subtitles. `pixelar`, `foco`, `contorno-neon`, `sticker`, `eco` make their own and combine.
- `lupa` and `etiqueta-sigue` never under a camera zoom (the label would drift off the object).
- `look-pelicula` already has grade, grain and vignette: not with `look` or `grano`. `color-auto` first, then a `look`.
- `dolly-zoom` ends on a cut and never with `reencuadre` in the same stretch. `reencuadre` usually spans the whole video.
- Cards never cover the face; two cards need 0.5 s between them or opposite sides.
- Big text (`gancho`, `titulo-detras`, `cita`, `palabra-clave`) and subtitles: the subtitles step aside on their own;
  still check the stills.
- Business data (prices, numbers, addresses, hours, sizes) only as the user wrote it. Never invent one.
- Less is more: 3-6 well placed effects in 30 s beat 15.

## Render times (a normal laptop)
Fastest: zooms, transitions, cards, texts (about real time). Slower: anything with a person cut-out, smooth slow
motion, effects across the whole video. Slowest: object tracking (SAM), frame by frame; give it the stretch it needs,
not the whole video. Short of memory: `EFECTOS_HILOS=2`. Force the CPU: `EFECTOS_CPU=1`. Bigger Whisper model:
`EFECTOS_WHISPER=medium`.

## Updating from Converzzo
`scripts/fx/NOTICE.md` lists the third-party parts. To bring in a newer Converzzo release: unpack `engine.tar.gz`,
diff its `motor/` against it, re-apply our changes (listed in `CREDITS.md` → Converzzo), re-pack
(`tar -czf engine.tar.gz -C <dir> .`) and bump `ENGINE_VERSION`.

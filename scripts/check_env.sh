#!/usr/bin/env bash
# check_env.sh - what can this machine do? Prints one line per tool and a verdict.
#   FULL       can build, check stills and render MP4s here
#   PAGE-ONLY  can build the HTML film; rendering has to happen on a computer with Node + ffmpeg + Chromium
here="$(cd "$(dirname "$0")" && pwd)"
ok=1
say(){ printf '%-10s %s\n' "$1" "$2"; }
if command -v node >/dev/null 2>&1; then say node "$(node -v)"; else say node "MISSING"; ok=0; fi
if command -v npm >/dev/null 2>&1; then say npm "$(npm -v)"; else say npm "MISSING (needed to fetch GSAP/fonts/playwright offline copies)"; fi
if command -v ffmpeg >/dev/null 2>&1; then say ffmpeg "$(ffmpeg -version | head -1 | cut -d' ' -f3)"; else say ffmpeg "MISSING"; ok=0; fi
if command -v python3 >/dev/null 2>&1; then
  if python3 -c "import numpy" 2>/dev/null; then say python3 "$(python3 -V 2>&1 | cut -d' ' -f2), numpy ok"; else say python3 "$(python3 -V 2>&1 | cut -d' ' -f2), numpy MISSING (pip install numpy) - needed only for the music bed"; fi
else say python3 "MISSING (needed for stitch.py)"; ok=0; fi
if command -v node >/dev/null 2>&1; then
  cat > /tmp/.vd_pw_check.mjs <<'EOF'
import { createRequire } from "module"; import path from "path"; import os from "os"; import { pathToFileURL } from "url";
const cache = process.env.VD_CACHE || path.join(os.homedir(), ".cache", "video-director");
let pw = null;
for (const b of [import.meta.url, pathToFileURL(process.cwd() + "/x.js").href, pathToFileURL(cache + "/x.js").href]) { try { pw = createRequire(b)("playwright"); break; } catch (e) {} }
if (!pw) { console.log("playwright NOT INSTALLED (render.mjs will try: npm i playwright + npx playwright install chromium)"); process.exit(1); }
try { const b = await pw.chromium.launch(); console.log("playwright ok, chromium " + b.version()); await b.close(); }
catch (e) { console.log("playwright ok, CHROMIUM WON'T START: " + e.message.split("\n")[0]); process.exit(1); }
EOF
  res="$(cd "$here" && node /tmp/.vd_pw_check.mjs 2>&1)"; code=$?; say browser "$res"; [ $code -ne 0 ] && ok=0
  rm -f /tmp/.vd_pw_check.mjs
fi
if command -v python3 >/dev/null 2>&1; then   # voiceover routes (none is required: a recording sheet always works)
  python3 "$here/voice.py" --check 2>/dev/null | sed 's/^/voice·     /'
fi
fxm="${VD_FX_HOME:-$HOME/.video-director/fx}/motor"   # footage effects engine (optional, installed by scripts/fx/setup.sh)
if [ -d "$fxm/node_modules/@remotion/renderer" ]; then
  if [ -x "$fxm/.venv/bin/python" ] || [ -x "$fxm/.venv/Scripts/python.exe" ]; then say fx "ready ($fxm)"; else say fx "half installed: run bash $here/fx/setup.sh"; fi
else say fx "not installed (optional: footage effects; bash $here/fx/setup.sh)"; fi
if command -v bun >/dev/null 2>&1; then say bun "$(bun --version) (Match mode can record live websites)"; else say bun "not installed (optional: only Match mode on a live website needs it, https://bun.sh)"; fi
if [ $ok -eq 1 ]; then echo "VERDICT    FULL - build, check and render here"; else echo "VERDICT    PAGE-ONLY - build the HTML film here; render where Node + ffmpeg + Chromium exist (see SKILL.md, 'If you can't render here')"; fi

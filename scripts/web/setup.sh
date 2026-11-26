#!/usr/bin/env bash
# Installs the script dependencies once (bun) and checks that Chromium and ffmpeg are usable.
# Safe to re-run; it is a no-op when everything is already in place.
# video-director: run it on a COPY of this folder (the skill folder may be read-only), e.g.
#   cp -r "$VD/scripts/web" ~/.cache/video-director/web && bash ~/.cache/video-director/web/setup.sh
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$HERE"
if ! command -v bun >/dev/null; then echo "bun is required (https://bun.sh)"; exit 1; fi
if [ ! -d node_modules/playwright ] || { [ ! -x node_modules/ffmpeg-static/ffmpeg ] && [ ! -f node_modules/ffmpeg-static/ffmpeg.exe ]; }; then
  bun install --silent
fi
if ! bun -e 'const {chromium}=await import("playwright"); const b=await chromium.launch(); await b.close(); console.log("chromium ok")' 2>/dev/null; then
  echo "Chromium missing for this Playwright version, installing it..."
  bunx playwright install chromium
fi
{ node_modules/ffmpeg-static/ffmpeg -hide_banner -version 2>/dev/null || node_modules/ffmpeg-static/ffmpeg.exe -hide_banner -version 2>/dev/null || ffmpeg -hide_banner -version; } | head -1
echo "ready: $HERE"

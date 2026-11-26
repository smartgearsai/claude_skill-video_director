#!/usr/bin/env bash
# footage-fx engine setup (video-director). Safe to run again; prints READY at the end, or MISSING_<thing>.
#
#   bash scripts/fx/setup.sh              base: Remotion engine, face finder, person cut-out (RVM), transcription
#   bash scripts/fx/setup.sh --tracking   also SAM 2.1 object tracking + Depth Anything (PyTorch, ~1-2 GB):
#                                         needed for pixelate/magnifier/spotlight/tracked-label on OBJECTS and parallax-3d
#   bash scripts/fx/setup.sh --where      only print the engine folder
#
# The skill folder can be read-only, so the engine is copied to a writable folder first:
#   ${VD_FX_HOME:-$HOME/.video-director/fx}   (node_modules, .venv, models and the render cache live there)
# The copy is refreshed whenever this folder's ENGINE_VERSION changes. To edit the engine: unpack engine.tar.gz,
# change it, re-pack it (tar -czf engine.tar.gz -C <dir> .) and bump ENGINE_VERSION.
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
VD_ROOT="$(cd "$SRC/../.." && pwd)"
DEST="${VD_FX_HOME:-$HOME/.video-director/fx}"
MOTOR="$DEST/motor"
VERSION="$(cat "$SRC/ENGINE_VERSION")"
[ "$1" = "--where" ] && { echo "$MOTOR"; exit 0; }
TRACK=0; [ "$1" = "--tracking" ] && TRACK=1

command -v ffmpeg >/dev/null 2>&1 || { echo "MISSING_FFMPEG (Mac: brew install ffmpeg · Windows: winget install ffmpeg · Linux: apt install ffmpeg)"; exit 1; }
command -v node   >/dev/null 2>&1 || { echo "MISSING_NODE (Node.js 18+ from nodejs.org)"; exit 1; }
node -e 'process.exit(+process.versions.node.split(".")[0] >= 18 ? 0 : 1)' || { echo "MISSING_NODE (needs Node.js 18+)"; exit 1; }
PY=""
for v in python3.12 python3.11 python3.13 python3.10 python3 python; do
  if command -v "$v" >/dev/null 2>&1 && "$v" -c 'import sys; sys.exit(0 if sys.version_info[:2] >= (3, 10) else 1)' 2>/dev/null; then PY="$v"; break; fi
done
[ -n "$PY" ] || { echo "MISSING_PYTHON (Python 3.10+ from python.org)"; exit 1; }

# 1. unpack (or refresh) the engine; keep node_modules, .venv, downloaded models and the cache.
#    The engine ships as one archive (engine.tar.gz) because Claude skill uploads allow at most 200 files.
if [ ! -f "$MOTOR/ENGINE_VERSION" ] || [ "$(cat "$MOTOR/ENGINE_VERSION")" != "$VERSION" ]; then
  echo "fx: unpacking engine $VERSION to $MOTOR"
  mkdir -p "$MOTOR"
  "$PY" -c 'import sys, tarfile; t = tarfile.open(sys.argv[1]); (t.extractall(sys.argv[2], filter="data") if hasattr(tarfile, "data_filter") else t.extractall(sys.argv[2]))' "$SRC/engine.tar.gz" "$MOTOR"
  cp "$SRC/NOTICE.md" "$SRC/LICENSE-converzzo" "$MOTOR/" 2>/dev/null || true
  cp "$SRC/ENGINE_VERSION" "$MOTOR/ENGINE_VERSION"
fi
echo "$VD_ROOT" > "$DEST/VD_ROOT"          # the engine's transcription delegates to video-director's transcribe.py

# 2. Node packages (Remotion)
if [ ! -d "$MOTOR/node_modules/@remotion/renderer" ]; then
  echo "fx 1/3 Remotion..."
  ( cd "$MOTOR" && npm install --no-audit --no-fund --loglevel=error )
fi

# 3. Python: face finder, selfie cut-out, transcription
echo "fx 2/3 Python packages..."
[ -d "$MOTOR/.venv" ] || "$PY" -m venv "$MOTOR/.venv"
VPY="$MOTOR/.venv/bin/python"; [ -x "$VPY" ] || VPY="$MOTOR/.venv/Scripts/python.exe"
"$VPY" -c 'import cv2, numpy, mediapipe, onnxruntime' 2>/dev/null || {
  "$VPY" -m pip install -q --upgrade pip
  "$VPY" -m pip install -q -r "$MOTOR/requirements.txt"
}
# graphics card for the cut-out models (falls back to the CPU silently)
tiene() { "$VPY" -c "import onnxruntime as o, sys; sys.exit(0 if '$1' in o.get_available_providers() else 1)" 2>/dev/null; }
case "$(uname -s)" in
  MINGW*|MSYS*|CYGWIN*|Windows_NT)
    tiene DmlExecutionProvider || "$VPY" -m pip install -q --force-reinstall --no-deps onnxruntime-directml || echo "   (no GPU acceleration; CPU it is)" ;;
  Linux)
    if command -v nvidia-smi >/dev/null 2>&1 && ! tiene CUDAExecutionProvider; then
      { "$VPY" -m pip install -q "onnxruntime-gpu[cuda,cudnn]" && "$VPY" -m pip install -q --force-reinstall --no-deps onnxruntime-gpu; } || echo "   (no GPU acceleration; CPU it is)"
    fi ;;
esac
# Parakeet fallback for transcription (only the small package; its model downloads on first use if Whisper can't)
"$VPY" -c 'import sherpa_onnx' 2>/dev/null || "$VPY" -m pip install -q sherpa-onnx || echo "   (sherpa-onnx not installed: Parakeet fallback unavailable)"

# 4. models
echo "fx 3/3 Models..."
RVM="$MOTOR/models/rvm_resnet50_fp32.onnx"     # precise person cut-out (GPL-3.0 weights, downloaded, never bundled)
if [ ! -s "$RVM" ] || [ "$(wc -c < "$RVM")" -lt 50000000 ]; then
  curl -fsSL --retry 2 -o "$RVM.tmp" https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_resnet50_fp32.onnx \
    && mv "$RVM.tmp" "$RVM" || { rm -f "$RVM.tmp"; echo "   (RVM not downloaded: the basic MediaPipe cut-out is used)"; }
fi
if [ $TRACK = 1 ]; then
  if ! "$VPY" -c 'import torch, transformers' 2>/dev/null; then
    echo "   SAM 2.1 + depth (PyTorch, takes a while)..."
    IDX=""
    case "$(uname -s)" in
      Linux) command -v nvidia-smi >/dev/null 2>&1 || IDX="--index-url https://download.pytorch.org/whl/cpu" ;;
      MINGW*|MSYS*|CYGWIN*|Windows_NT) command -v nvidia-smi >/dev/null 2>&1 && IDX="--index-url https://download.pytorch.org/whl/cu126" ;;
    esac
    { "$VPY" -m pip install -q $IDX torch torchvision && "$VPY" -m pip install -q "transformers>=4.56"; } || echo "   (SAM 2.1 not installed: objects use the automatic cut-out, no tracking)"
  fi
  if "$VPY" -c 'import torch, transformers' 2>/dev/null && [ ! -d "$MOTOR/models/hf" ]; then
    ( cd "$MOTOR" && "$VPY" -c 'from transformers import Sam2VideoModel, Sam2VideoProcessor as P, AutoModelForDepthEstimation as D, AutoImageProcessor as I; r="facebook/sam2.1-hiera-small"; Sam2VideoModel.from_pretrained(r, cache_dir="models/hf"); P.from_pretrained(r, cache_dir="models/hf"); d="depth-anything/Depth-Anything-V2-Small-hf"; D.from_pretrained(d, cache_dir="models/hf"); I.from_pretrained(d, cache_dir="models/hf")' >/dev/null 2>&1 ) \
      || { rm -rf "$MOTOR/models/hf"; echo "   (SAM/depth weights not downloaded now: Hugging Face unreachable; they download on first use)"; }
  fi
fi

# report
"$VPY" -c 'import torch, transformers' 2>/dev/null && echo "fx: tracking ON (SAM 2.1, depth)" || echo "fx: tracking OFF (run setup.sh --tracking for object tracking and parallax-3d)"
[ -s "$RVM" ] && echo "fx: person cut-out RVM" || echo "fx: person cut-out MediaPipe (basic)"
echo "fx: engine $MOTOR"
echo "READY"

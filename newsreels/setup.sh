#!/usr/bin/env bash
# One-time setup in a fresh cloud machine: voice model, Python packages, ffmpeg, fonts.
set -e
cd "$(dirname "$0")"
python3 -c "import kokoro_onnx, soundfile, PIL, numpy" 2>/dev/null || pip install -q kokoro-onnx soundfile pillow numpy
mkdir -p tts out
U=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
[ -s tts/kokoro-v1.0.onnx ] || curl -sL -o tts/kokoro-v1.0.onnx $U/kokoro-v1.0.onnx
[ -s tts/voices-v1.0.bin ] || curl -sL -o tts/voices-v1.0.bin $U/voices-v1.0.bin
command -v ffmpeg >/dev/null || (apt-get update -qq && apt-get install -y -qq ffmpeg)
[ -f /usr/share/fonts/opentype/inter/Inter-ExtraBold.otf ] || (apt-get update -qq && apt-get install -y -qq fonts-inter fonts-dejavu-core)
echo "setup ok"

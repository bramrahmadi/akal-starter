#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

if [ $# -eq 0 ]; then
  echo "Usage: ./run_stt.sh <audio_file.wav|ogg|mp3> [extra_args...]"
  exit 1
fi

python3 akal_stt.py "$@"

#!/usr/bin/env bash
# Dựng lại toàn bộ phim từ code: nhân vật → bối cảnh → diễn → look
set -euo pipefail
cd "$(dirname "$0")/.."
B="${BLENDER:-/c/Program Files/Blender Foundation/Blender 5.3/blender.exe}"
"$B" -b --factory-startup --python-exit-code 1 -P build/characters.py | grep '@@JSON@@' | cut -c1-200
"$B" -b --factory-startup --python-exit-code 1 -P build/set.py | grep '@@JSON@@'
"$B" -b blend/film.blend --python-exit-code 1 -P build/anim.py | grep '@@JSON@@' | cut -c1-200
"$B" -b blend/film_anim.blend --python-exit-code 1 -P build/look.py | grep -E '@@JSON@@|Error|Traceback' | cut -c1-1500

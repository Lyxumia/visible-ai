#!/usr/bin/env bash
# Launch the interactive MATEO VIEW Godot test scene (800 x 1280, black background).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GODOT_BIN="${GODOT_BIN:-godot}"
mkdir -p "$ROOT/work"
# First import/refresh assets headlessly (fast, silent), then open the scene.
"$GODOT_BIN" --headless --path "$ROOT/godot" --import > "$ROOT/work/godot_import.log" 2>&1 || true
exec "$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 "$@"

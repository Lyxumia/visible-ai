#!/usr/bin/env bash
# Run the local Godot runtime tests and static verification for MATEO VIEW.
# Writes evidence under mateo-view/evidence/. Never touches the productive Mateo service.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GODOT_BIN="${GODOT_BIN:-godot}"
PYTHON_BIN="${PYTHON_BIN:-$ROOT/../.venv/bin/python}"
if [ ! -x "$PYTHON_BIN" ]; then PYTHON_BIN="$(command -v python3)"; fi
mkdir -p "$ROOT/evidence/godot" "$ROOT/evidence/reports" "$ROOT/work"

echo "[1/6] Godot import (headless)"
"$GODOT_BIN" --headless --path "$ROOT/godot" --import > "$ROOT/work/godot_import.log" 2>&1 || { tail -40 "$ROOT/work/godot_import.log"; exit 1; }

echo "[2/6] Godot interactive autotest (800x1280, Space + Enter triggers, screenshots)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --autotest="$ROOT/evidence/godot" > "$ROOT/work/godot_autotest.log" 2>&1
grep -q '"passed":true' "$ROOT/work/godot_autotest.log" || { tail -40 "$ROOT/work/godot_autotest.log"; exit 1; }

echo "[3/6] Godot bust capture"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --capture="$ROOT/evidence/godot" --view=bust > "$ROOT/work/godot_capture_bust.log" 2>&1

echo "[4/6] Godot headroom benchmark (vsync off, uncapped; desktop measurement)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --benchmark="$ROOT/evidence/godot" > "$ROOT/work/godot_benchmark.log" 2>&1
grep -q '"fps_avg"' "$ROOT/work/godot_benchmark.log" || { tail -40 "$ROOT/work/godot_benchmark.log"; exit 1; }

echo "[5/6] Static inspections (GLB; BLEND if Blender is available)"
"$PYTHON_BIN" "$ROOT/tools/verify_glb.py" "$ROOT/evidence/reports/glb_inspection.json" > "$ROOT/work/verify_glb.log"
BLENDER_BIN="${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ -x "$BLENDER_BIN" ] && [ -f "$ROOT/blender/mateo_view.blend" ]; then
  "$BLENDER_BIN" -b "$ROOT/blender/mateo_view.blend" --python "$ROOT/tools/verify_blend.py" -- "$ROOT/evidence/reports/blend_inspection.json" > "$ROOT/work/verify_blend.log" 2>&1
  grep -q 'BLEND_INSPECTION_OK' "$ROOT/work/verify_blend.log" || { tail -30 "$ROOT/work/verify_blend.log"; exit 1; }
fi

echo "[6/6] Artifact + runtime verification tests"
"$PYTHON_BIN" -m unittest discover -s "$ROOT/tests" -p 'test_*.py' -v 2>&1 | tee "$ROOT/evidence/reports/test_output.txt"
echo "MATEO_VIEW_TESTS_OK"

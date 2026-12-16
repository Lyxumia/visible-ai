#!/usr/bin/env bash
# Full local rebuild of MATEO VIEW: textures -> Blender model/GLB -> renders -> inspections -> tests.
# All outputs stay inside mateo-view/. Public repo references are read-only.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$ROOT/../.venv/bin/python}"
if [ ! -x "$PYTHON_BIN" ]; then PYTHON_BIN="$(command -v python3)"; fi
BLENDER_BIN="${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER_BIN" ]; then BLENDER_BIN="$(command -v blender)"; fi
GODOT_BIN="${GODOT_BIN:-godot}"
mkdir -p "$ROOT/work" "$ROOT/evidence/renders" "$ROOT/evidence/reports" "$ROOT/evidence/godot"

echo "== 1. textures =="
"$PYTHON_BIN" "$ROOT/tools/generate_textures.py"

echo "== 2. Blender model, rig, actions, GLB =="
"$BLENDER_BIN" -b --factory-startup --python "$ROOT/blender/build_mateo.py" > "$ROOT/work/build.log" 2>&1
grep -E '^\[build\]|^\[shorts\]' "$ROOT/work/build.log"
grep -q '\[build\] done' "$ROOT/work/build.log"

echo "== 3. Blender verification stills =="
mkdir -p "$ROOT/evidence/renders" "$ROOT/evidence/reports"
"$BLENDER_BIN" -b "$ROOT/blender/mateo_view.blend" --python "$ROOT/blender/render_stills.py" -- --out "$ROOT/evidence/renders" > "$ROOT/work/render_stills.log" 2>&1
grep -c '^\[render\]' "$ROOT/work/render_stills.log"

echo "== 4. inspections + Godot runtime tests =="
"$BLENDER_BIN" -b "$ROOT/blender/mateo_view.blend" --python "$ROOT/tools/verify_blend.py" -- "$ROOT/evidence/reports/blend_inspection.json" > "$ROOT/work/verify_blend.log" 2>&1
"$PYTHON_BIN" "$ROOT/tools/verify_glb.py" "$ROOT/evidence/reports/glb_inspection.json" > "$ROOT/work/verify_glb.log"
GODOT_BIN="$GODOT_BIN" PYTHON_BIN="$PYTHON_BIN" "$ROOT/tools/run_tests.sh"

echo "== 5. contact sheets =="
"$PYTHON_BIN" "$ROOT/tools/make_contact_sheets.py"
echo "MATEO_VIEW_REBUILD_OK"

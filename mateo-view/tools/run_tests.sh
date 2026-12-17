#!/usr/bin/env bash
# Run the local Godot runtime tests, face QC captures and static verification for MATEO VIEW.
# Writes evidence under mateo-view/evidence/. Never touches the productive Mateo service.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
GODOT_BIN="${GODOT_BIN:-godot}"
PYTHON_BIN="${PYTHON_BIN:-$ROOT/../.venv/bin/python}"
if [ ! -x "$PYTHON_BIN" ]; then PYTHON_BIN="$(command -v python3)"; fi
mkdir -p "$ROOT/evidence/godot" "$ROOT/evidence/reports" "$ROOT/work"

echo "[1/9] Godot import (headless, fresh generated cache/extracted textures)"
rm -rf "$ROOT/godot/.godot"
rm -f "$ROOT/godot/assets"/mateo_view_*.png "$ROOT/godot/assets"/mateo_view_*.png.import
"$GODOT_BIN" --headless --path "$ROOT/godot" --import > "$ROOT/work/godot_import.log" 2>&1 || { tail -40 "$ROOT/work/godot_import.log"; exit 1; }

echo "[2/9] Godot interactive autotest (800x1280, Space + Enter triggers, smile, screenshots)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --autotest="$ROOT/evidence/godot" > "$ROOT/work/godot_autotest.log" 2>&1
grep -q '"passed":true' "$ROOT/work/godot_autotest.log" || { tail -40 "$ROOT/work/godot_autotest.log"; exit 1; }

echo "[3/9] Godot bust capture"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --capture="$ROOT/evidence/godot" --view=bust > "$ROOT/work/godot_capture_bust.log" 2>&1
grep -q '"ok":true' "$ROOT/work/godot_capture_bust.log" || { tail -40 "$ROOT/work/godot_capture_bust.log"; exit 1; }

echo "[4/9] Godot headroom benchmark (vsync off, uncapped; desktop measurement)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 -- --benchmark="$ROOT/evidence/godot" > "$ROOT/work/godot_benchmark.log" 2>&1
grep -q '"fps_avg"' "$ROOT/work/godot_benchmark.log" || { tail -40 "$ROOT/work/godot_benchmark.log"; exit 1; }

echo "[5/9] Godot face QC studio (separate neutral scene, 800x800, 15 expression/angle captures)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x800 res://qc_face.tscn -- --faceqc="$ROOT/evidence/godot" > "$ROOT/work/godot_faceqc.log" 2>&1
grep -q 'FACEQC_RESULT' "$ROOT/work/godot_faceqc.log" || { tail -60 "$ROOT/work/godot_faceqc.log"; exit 1; }

echo "[6/9] Godot full-body QC studio (neutral backdrop, 800x1280 front/3-quarter/side/back)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 res://qc_body.tscn -- --bodyqc="$ROOT/evidence/godot" > "$ROOT/work/godot_bodyqc.log" 2>&1
grep -q 'BODYQC_RESULT' "$ROOT/work/godot_bodyqc.log" || { tail -60 "$ROOT/work/godot_bodyqc.log"; exit 1; }

echo "[6b/9] Godot shirtless + ArmsBehindHead QC studio (no tank top, 800x1280)"
"$GODOT_BIN" --path "$ROOT/godot" --resolution 800x1280 res://qc_shirtless.tscn -- --shirtlessqc="$ROOT/evidence/godot" > "$ROOT/work/godot_shirtlessqc.log" 2>&1
grep -q 'SHIRTLESSQC_RESULT' "$ROOT/work/godot_shirtlessqc.log" || { tail -80 "$ROOT/work/godot_shirtlessqc.log"; exit 1; }

echo "[7/9] Static inspections (GLB; BLEND if Blender is available)"
"$PYTHON_BIN" "$ROOT/tools/verify_glb.py" "$ROOT/evidence/reports/glb_inspection.json" > "$ROOT/work/verify_glb.log"
grep -q 'GLB_INSPECTION_OK' "$ROOT/work/verify_glb.log" || { cat "$ROOT/work/verify_glb.log"; exit 1; }
BLENDER_BIN="${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ -x "$BLENDER_BIN" ] && [ -f "$ROOT/blender/mateo_view.blend" ]; then
  "$BLENDER_BIN" -b "$ROOT/blender/mateo_view.blend" --python "$ROOT/tools/verify_blend.py" -- "$ROOT/evidence/reports/blend_inspection.json" > "$ROOT/work/verify_blend.log" 2>&1
  grep -q 'BLEND_INSPECTION_OK' "$ROOT/work/verify_blend.log" || { tail -30 "$ROOT/work/verify_blend.log"; exit 1; }
fi

echo "[8/9] Master comparisons + expression contact sheets"
"$PYTHON_BIN" "$ROOT/tools/make_face_compare.py"
"$PYTHON_BIN" "$ROOT/tools/make_fullbody_compare.py"
"$PYTHON_BIN" "$ROOT/tools/make_contact_sheets.py"

echo "[9/9] Artifact + runtime verification tests"
"$PYTHON_BIN" -m unittest discover -s "$ROOT/tests" -p 'test_*.py' -v 2>&1 | tee "$ROOT/evidence/reports/test_output.txt"
echo "MATEO_VIEW_TESTS_OK"

#!/usr/bin/env bash
# Full local rebuild of MATEO VIEW (MPFB2 edition):
# derived textures -> MPFB2 human/rig/identity sculpt/face shapes/3D curly hair -> Blender renders -> Godot tests/QC.
# Prerequisite: ./tools/install_mpfb.sh (MPFB2 + required free asset packs in Blender 5.3 user profile).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON_BIN="${PYTHON_BIN:-$ROOT/../.venv/bin/python}"
if [ ! -x "$PYTHON_BIN" ]; then PYTHON_BIN="$(command -v python3)"; fi
BLENDER_BIN="${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}"
if [ ! -x "$BLENDER_BIN" ]; then BLENDER_BIN="$(command -v blender)"; fi
GODOT_BIN="${GODOT_BIN:-godot}"
MPFB_EXT_DIR="$HOME/Library/Application Support/Blender/5.3/extensions/user_default/mpfb"
mkdir -p "$ROOT/work" "$ROOT/evidence/renders" "$ROOT/evidence/reports" "$ROOT/evidence/godot"

if [ ! -d "$MPFB_EXT_DIR" ]; then
  echo "MPFB2 ist nicht installiert. Bitte zuerst ausführen: $ROOT/tools/install_mpfb.sh" >&2
  exit 1
fi

echo "== 1. MPFB-derived textures =="
"$PYTHON_BIN" "$ROOT/tools/prepare_mpfb_textures.py"

echo "== 2. MPFB2 human, identity sculpt/shape keys, 3D strand hair, rig, actions, GLB (Blender 5.3 + MPFB2) =="
"$BLENDER_BIN" -b --python "$ROOT/blender/build_mpfb_mateo.py" > "$ROOT/work/build.log" 2>&1
grep -E '^\[(mpfb|asset|body|shorts|identity|Fertig|shapes|hair|anim|build)\]' "$ROOT/work/build.log" | tail -24
grep -q '\[build\] done' "$ROOT/work/build.log"

echo "== 3. Blender verification stills =="
"$BLENDER_BIN" -b "$ROOT/blender/mateo_view.blend" --python "$ROOT/blender/render_stills.py" -- --out "$ROOT/evidence/renders" > "$ROOT/work/render_stills.log" 2>&1
grep -c '^\[render\]' "$ROOT/work/render_stills.log"

echo "== 4. Godot runtime tests, face QC, inspections, unittests =="
GODOT_BIN="$GODOT_BIN" PYTHON_BIN="$PYTHON_BIN" "$ROOT/tools/run_tests.sh"

echo "== 5. contact sheets =="
"$PYTHON_BIN" "$ROOT/tools/make_contact_sheets.py"
echo "MATEO_VIEW_REBUILD_OK"

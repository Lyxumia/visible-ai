#!/usr/bin/env bash
# Install MPFB2 (MakeHuman for Blender) + the free asset packs used by MATEO VIEW.
# All downloads are free/open assets; nothing is uploaded. Installs into the local
# Blender 5.3 user profile (extension + MPFB user data), NOT into this repository.
set -euo pipefail
BLENDER_BIN="${BLENDER_BIN:-/Applications/Blender.app/Contents/MacOS/Blender}"
EXT_DIR="$HOME/Library/Application Support/Blender/5.3/extensions/user_default/mpfb"
DATA_DIR="$HOME/Library/Application Support/Blender/5.3/extensions/.user/user_default/mpfb/data"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DL="$ROOT/work/downloads"
mkdir -p "$DL"

MPFB_URL='https://extensions.blender.org/download/sha256:c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad/add-on-mpfb-v2.0.18.zip?repository=%2Fapi%2Fv1%2Fextensions%2F&blender_version_min=4.2.0'
SYSTEM_URL='https://files.makehumancommunity.org/asset_packs/makehuman_system_assets/makehuman_system_assets_cc0.zip'
SHIRTS_URL='https://files.makehumancommunity.org/asset_packs/shirts03/shirts03_ccby.zip'
PANTS_URL='https://files.makehumancommunity.org/asset_packs/pants03/pants03_ccby.zip'

echo "== MPFB2 2.0.18 =="
if [ ! -d "$EXT_DIR" ]; then
  curl -fL --retry 3 -o "$DL/mpfb-2.0.18.zip" "$MPFB_URL"
  echo "c075b3e9b94b8e5556a5f03f4653602d02ea306de08126e8f55ed6dee28a2dad  $DL/mpfb-2.0.18.zip" | shasum -a 256 -c -
  "$BLENDER_BIN" --command extension install-file -r user_default -e "$DL/mpfb-2.0.18.zip"
else
  echo "already installed: $EXT_DIR"
fi

install_pack() {
  local name="$1" url="$2" asset_dir="$3" marker="$4"
  if [ -d "$DATA_DIR/$asset_dir/$marker" ]; then
    echo "pack asset already present: $marker"
    return
  fi
  mkdir -p "$DATA_DIR"
  echo "== $name =="
  curl -fL --retry 3 -o "$DL/$name.zip" "$url"
  unzip -q -o "$DL/$name.zip" -d "$DATA_DIR"
  rm -f "$DL/$name.zip"
}

install_pack makehuman_system_assets_cc0 "$SYSTEM_URL" skins young_caucasian_male
install_pack shirts03_ccby "$SHIRTS_URL" clothes elvs_male_athletic_tank1
install_pack pants03_ccby "$PANTS_URL" clothes elvs_male_swim_shorts1

rm -f "$DL/mpfb-2.0.18.zip"
echo "MPFB_INSTALL_OK"
echo "Extension: $EXT_DIR"
echo "User data: $DATA_DIR"

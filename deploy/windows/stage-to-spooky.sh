#!/usr/bin/env bash
# ---------------------------------------------------------------------------
# stage-to-spooky.sh
# Stellt das Windows-Deployment-Paket fuer den Spooky-PC auf dem Seagate-Share
# zusammen:  /Volumes/Seagate/VISIBLE_AI/SpookyPC
#
# Kopiert werden NUR Windows-relevante Dateien:
#   app/                    (ohne __pycache__)
#   web/
#   assets/avatar/          (Charakter-Assets)
#   assets/rig/             (komplette Laufzeit-Atlanten aller Perspektiven/Looks + atlas.json)
#   assets/voices/          (Piper-Stimmen de/ + es/)
#   tools/*.py, tools/*.swift, tools/rig_spec.json   (keine Mac-Binaerdateien, kein talkinghead-src)
#   requirements-windows.txt
#   deploy/windows/         (Installer, Skripte, WinSW-x64.exe, README, Vorlagen)
#   docs/WINDOWS_SPOOKY.md
#
# NICHT kopiert werden: data/, .venv/, tmp/, tools/talkinghead-src/, Secrets
# (data/secrets.json, data/visible.db, data/certs) sowie macOS-Metadateien.
#
# Aufruf:
#   deploy/windows/stage-to-spooky.sh                 # Ziel: /Volumes/Seagate/VISIBLE_AI/SpookyPC
#   deploy/windows/stage-to-spooky.sh /pfad/zum/ziel  # anderes Ziel
#   SPOOKY_DEST=/pfad/zum/ziel deploy/windows/stage-to-spooky.sh
# ---------------------------------------------------------------------------
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
DEST="${1:-${SPOOKY_DEST:-/Volumes/Seagate/VISIBLE_AI/SpookyPC}}"
SHARE_ROOT="/Volumes/Seagate/VISIBLE_AI"

EXCLUDES=(
  --exclude='.DS_Store'
  --exclude='._*'
  --exclude='__pycache__/'
  --exclude='*.pyc'
  --exclude='Thumbs.db'
)

if [[ "$DEST" == "$SHARE_ROOT"* ]]; then
  if [[ ! -d "/Volumes/Seagate" ]]; then
    echo "FEHLER: /Volumes/Seagate ist nicht gemountet." >&2
    echo "Bitte im Finder verbinden: smb://<SPOOKY-LAN-IP>/Seagate (oder: open smb://<SPOOKY-LAN-IP>/Seagate)" >&2
    exit 1
  fi
  if [[ ! -d "$SHARE_ROOT" ]]; then
    echo "FEHLER: $SHARE_ROOT existiert nicht auf dem Share." >&2
    exit 1
  fi
fi

if [[ ! -w "$SHARE_ROOT" && "$DEST" == "$SHARE_ROOT"* ]]; then
  echo "FEHLER: Kein Schreibzugriff auf $SHARE_ROOT." >&2
  exit 1
fi

if [[ ! -d "$ROOT/app" || ! -d "$ROOT/web" || ! -d "$ROOT/assets" ]]; then
  echo "FEHLER: Projektwurzel unvollstaendig: $ROOT" >&2
  exit 1
fi

if [[ ! -f "$ROOT/requirements-windows.txt" ]]; then
  echo "FEHLER: $ROOT/requirements-windows.txt fehlt." >&2
  exit 1
fi

if [[ ! -f "$ROOT/deploy/windows/Install-VisibleAI.ps1" || ! -f "$ROOT/deploy/windows/Install-Spooky.cmd" ]]; then
  echo "FEHLER: deploy/windows ist unvollstaendig." >&2
  exit 1
fi

mkdir -p "$DEST"
echo "Projektordner: $ROOT"
echo "Ziel (SpookyPC-Paket): $DEST"
echo

sync_dir() {
  # $1 = Quellordner (mit Slash am Ende), $2 = Zielordner
  local src="$1"
  local dst="$2"
  if [[ ! -d "$src" ]]; then
    echo "WARNUNG: Quelle fehlt, uebersprungen: $src" >&2
    return 0
  fi
  mkdir -p "$dst"
  # Staging updates the deployment files but never removes existing share files.
  rsync -rlt "${EXCLUDES[@]}" "$src" "$dst/"
  echo "  ok  $dst"
}

echo "[1/7] app/"
sync_dir "$ROOT/app/" "$DEST/app/"

echo "[2/7] web/"
sync_dir "$ROOT/web/" "$DEST/web/"

echo "[3/7] assets/avatar/"
sync_dir "$ROOT/assets/avatar/" "$DEST/assets/avatar/"

echo "[4/7] assets/rig/ (Laufzeit-Atlanten aller Perspektiven inkl. Looks)"
sync_dir "$ROOT/assets/rig/" "$DEST/assets/rig/"

echo "[5/7] assets/voices/"
sync_dir "$ROOT/assets/voices/" "$DEST/assets/voices/"

echo "[6/7] tools/ (nur *.py, *.swift, rig_spec.json)"
mkdir -p "$DEST/tools"
rsync -rlt \
  --include='/rig_spec.json' \
  --include='/*.py' \
  --include='/*.swift' \
  --exclude='*' \
  "$ROOT/tools/" "$DEST/tools/"
echo "  ok  $DEST/tools"

echo "[7/7] deploy/windows/, requirements-windows.txt, docs/WINDOWS_SPOOKY.md"
sync_dir "$ROOT/deploy/windows/" "$DEST/deploy/windows/"
rsync -lt --exclude='.DS_Store' --exclude='._*' "$ROOT/requirements-windows.txt" "$DEST/requirements-windows.txt"
if [[ -f "$ROOT/docs/WINDOWS_SPOOKY.md" ]]; then
  mkdir -p "$DEST/docs"
  rsync -lt --exclude='.DS_Store' --exclude='._*' "$ROOT/docs/WINDOWS_SPOOKY.md" "$DEST/docs/WINDOWS_SPOOKY.md"
else
  echo "  WARNUNG: docs/WINDOWS_SPOOKY.md fehlt" >&2
fi
if [[ ! -f "$DEST/deploy/windows/bin/WinSW-x64.exe" ]]; then
  echo "  WARNUNG: deploy/windows/bin/WinSW-x64.exe fehlt im Paket (Installer versucht dann den Download)." >&2
fi

echo
echo "--- Kontrolle ---------------------------------------------------------"
# Sicherstellen, dass keine Secrets oder Entwicklungsordner im Ziel gelandet sind
for forbidden in "data/secrets.json" "data/visible.db" "data/certs" ".venv" "tmp" "tools/talkinghead-src"; do
  if [[ -e "$DEST/$forbidden" ]]; then
    echo "WARNUNG: $DEST/$forbidden existiert im Ziel (nicht von diesem Skript kopiert)." >&2
  fi
done

if [[ ! -f "$DEST/app/main.py" ]]; then
  echo "WARNUNG: app/main.py fehlt im Quellordner bzw. Paket." >&2
  echo "         Install-VisibleAI.ps1 bricht ohne app/main.py mit Exitcode 4 ab." >&2
  echo "         Bitte app/main.py im Projekt ergaenzen und dieses Skript erneut ausfuehren." >&2
fi

DE_VALID=""
DE_BAD=""
if [[ -d "$DEST/assets/voices/de" ]]; then
  for f in "$DEST/assets/voices/de"/*.onnx; do
    [[ -e "$f" ]] || continue
    size=$(stat -f%z "$f" 2>/dev/null || echo 0)
    if [[ "$size" -ge 1000000 && -f "$f.json" ]]; then
      DE_VALID="$DE_VALID $(basename "$f")"
    else
      DE_BAD="$DE_BAD $(basename "$f")(${size}B)"
    fi
  done
fi
if [[ -n "$DE_VALID" ]]; then
  echo "Deutsche Piper-Stimme(n) im Paket:$DE_VALID"
else
  echo "WARNUNG: Keine gueltige deutsche Piper-Stimme im Paket (erwartet: echte .onnx > 1 MB + .onnx.json)."
  if [[ -n "$DE_BAD" ]]; then
    echo "         Unbrauchbare/Platzhalter-Dateien:$DE_BAD"
  fi
  echo "         Der Installer laeuft trotzdem durch und gibt einen Hinweis aus; deutsche TTS bleibt bis dahin ohne Stimme."
fi

echo
echo "Paketgroesse: $(du -sh "$DEST" 2>/dev/null | awk '{print $1}')"
echo "Staging abgeschlossen: $DEST"
echo "Auf dem Spooky-PC starten:  \\\\<SPOOKY-LAN-IP>\\Seagate\\VISIBLE_AI\\SpookyPC\\deploy\\windows\\Install-Spooky.cmd"
echo "Anleitung fuer Laien:        $DEST/deploy/windows/README.txt"

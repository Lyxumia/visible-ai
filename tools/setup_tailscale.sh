#!/bin/zsh
# One-time setup: join this Mac to the existing Tailscale tailnet and enable trusted HTTPS via Tailscale Serve.
# Free, tailnet-only (no Funnel, no router port forwarding). Afterwards Mateo's QR codes automatically use
# https://<mac>.<tailnet>.ts.net:8443 – trusted by iPhone without installing a CA profile.
set -u
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
TS_APP="/Applications/Tailscale.app"
TS_CLI="$TS_APP/Contents/MacOS/Tailscale"

if [ ! -x "$TS_CLI" ]; then
  echo "Tailscale ist nicht installiert. Installiere die kostenlose macOS-App über Homebrew (fragt einmalig nach dem Mac-Passwort)…"
  brew install --cask tailscale || { echo "Installation abgebrochen."; exit 1; }
fi

open -a Tailscale 2>/dev/null || true
sleep 3

echo "Verbinde mit dem Tailnet (falls nötig, erscheint ein Anmelde-Link im Browser)…"
"$TS_CLI" up || { echo "Tailscale-Anmeldung nicht abgeschlossen. Bitte Link bestätigen und Skript erneut starten."; exit 1; }
"$TS_CLI" status | head -5

TOKEN=$(cd "$ROOT" && .venv/bin/python -c "import json;print(json.load(open('data/secrets.json'))['admin_token'])")
echo "Aktiviere Tailscale Serve für Mateo (Port 8443, bestehende Dienste auf 443 bleiben unberührt)…"
curl -sk --max-time 40 -X POST -H "Authorization: Bearer $TOKEN" https://127.0.0.1:8443/api/admin/network/refresh | "$ROOT/.venv/bin/python" -c "
import sys, json
try:
    d = json.load(sys.stdin); n = d.get('network') or {}; ts = n.get('tailscale') or {}
    print('Primäre URL:', n.get('primary_url'))
    print('Tailscale:', ts.get('message'))
except Exception as e:
    print('Antwort konnte nicht gelesen werden:', e)
"

#!/bin/bash
# Install/refresh the native macOS Admin App for the productive Windows Mateo server.
# The Mac no longer runs or requires a local Mateo server; legacy local server LaunchAgents are
# stopped and moved out of autostart (their data/logs remain untouched).
set -euo pipefail
ROOT="${VISIBLE_ROOT:-$HOME/Visible AI}"
cd "$ROOT"
SERVER_URL="${VISIBLE_SERVER_URL:-${VISIBLE_ADMIN_SERVER_URL:-}}"
if [ -z "$SERVER_URL" ] && [ -f "/Applications/Visible AI.app/Contents/Info.plist" ]; then
  SERVER_URL="$(/usr/libexec/PlistBuddy -c 'Print :VisibleServerURL' "/Applications/Visible AI.app/Contents/Info.plist" 2>/dev/null || true)"
fi
if [ -z "$SERVER_URL" ]; then
  echo "Bitte VISIBLE_SERVER_URL=https://<host>.ts.net:8443 angeben (Tailscale-Adresse des Windows-Mateo-Servers)." >&2
  exit 1
fi
export VISIBLE_SERVER_URL="$SERVER_URL"
UID_NUM="$(id -u)"
mkdir -p "$ROOT/data/logs" "$ROOT/data/legacy-launchagents"
for LABEL in de.visibleai.server de.visibleai.lanproxy; do
  PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
  if /bin/launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
    /bin/launchctl bootout "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || true
  fi
  if [ -f "$PLIST" ]; then
    mv "$PLIST" "$ROOT/data/legacy-launchagents/${LABEL}.plist.disabled-$(date +%Y%m%d%H%M%S)" 2>/dev/null || rm -f "$PLIST"
  fi
done
# Stop leftover local Mac server/worker processes of this repo (legacy local dev service only).
pkill -f "$ROOT/.venv/bin/python -m app.main" >/dev/null 2>&1 || true
pkill -f "$ROOT/app/workers/" >/dev/null 2>&1 || true
pkill -f "VisibleAILANProxy/lan_proxy.py" >/dev/null 2>&1 || true
"$ROOT/tools/build_mac_app.sh"
ln -sfn "/Applications/Visible AI.app" "$HOME/Desktop/Visible AI.app"
echo "Admin-App installiert: /Applications/Visible AI.app"
echo "Windows-Server: ${SERVER_URL}"
echo "Lokaler Mac-Server-Autostart deaktiviert (Daten in $ROOT/data bleiben erhalten)."

#!/bin/bash
# Install/refresh VISIBLE AI on this Mac: LaunchAgent (server autostart + keepalive), admin app, desktop shortcut.
set -uo pipefail
ROOT="${VISIBLE_ROOT:-$HOME/Visible AI}"
cd "$ROOT"
UID_NUM="$(id -u)"; LABEL="de.visibleai.server"; PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
mkdir -p "$ROOT/data/logs" "$HOME/Library/LaunchAgents"
cat > "$PLIST" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>Label</key><string>${LABEL}</string>
  <key>ProgramArguments</key><array>
    <string>/bin/zsh</string><string>-lc</string>
    <string>cd "${ROOT}" &amp;&amp; exec "${ROOT}/.venv/bin/python" -m app.main &gt;&gt; "${ROOT}/data/logs/server.out" 2&gt;&amp;1</string>
  </array>
  <key>WorkingDirectory</key><string>${ROOT}</string>
  <key>EnvironmentVariables</key><dict>
    <key>PATH</key><string>$HOME/.lmstudio/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin</string>
    <key>VISIBLE_DATA</key><string>${ROOT}/data</string>
    <key>HF_HUB_OFFLINE</key><string>1</string>
    <key>PYTHONUNBUFFERED</key><string>1</string>
    <key>LANG</key><string>de_DE.UTF-8</string>
  </dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>ThrottleInterval</key><integer>8</integer>
  <key>StandardOutPath</key><string>${ROOT}/data/logs/launchd.out.log</string>
  <key>StandardErrorPath</key><string>${ROOT}/data/logs/launchd.err.log</string>
</dict></plist>
PLIST
/bin/launchctl enable "gui/$UID_NUM/$LABEL" >/dev/null 2>&1 || true
ok=0
for try in 1 2 3 4 5 6; do
  if /bin/launchctl print "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; then
    /bin/launchctl kickstart -k "gui/$UID_NUM/$LABEL" >/dev/null 2>&1; ok=1; break
  fi
  if /bin/launchctl bootstrap "gui/$UID_NUM" "$PLIST" >/dev/null 2>&1; then ok=1; break; fi
  sleep 2
done
if [ "$ok" != "1" ]; then echo "LaunchAgent konnte nicht geladen werden. Bitte: launchctl bootstrap gui/$UID_NUM \"$PLIST\"" >&2; fi
for i in $(seq 1 80); do
  if /usr/bin/curl -sk --max-time 2 https://127.0.0.1:8443/api/health | grep -q '"status":"ok"'; then break; fi
  sleep 0.5
done
/usr/bin/curl -sk --max-time 3 https://127.0.0.1:8443/api/health; echo
[ -d "/Applications/Visible AI.app" ] || "$ROOT/tools/build_mac_app.sh"
ln -sfn "/Applications/Visible AI.app" "$HOME/Desktop/Visible AI.app"
echo "LaunchAgent installiert: $PLIST"
/bin/launchctl print "gui/$UID_NUM/$LABEL" 2>/dev/null | grep -E 'state =|pid =' | head -2

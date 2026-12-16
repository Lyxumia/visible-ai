#!/bin/bash
# Build the native macOS admin app bundle "Visible AI.app".
# The app connects directly to the productive Windows Mateo server over Tailscale HTTPS
# (system-trusted Tailscale certificate) and stores the Windows admin token in the macOS Keychain.
set -euo pipefail
ROOT="${VISIBLE_ROOT:-$HOME/Visible AI}"
cd "$ROOT"
SERVER_URL="${VISIBLE_SERVER_URL:-${VISIBLE_ADMIN_SERVER_URL:-}}"
if [ -z "$SERVER_URL" ] && [ -f "/Applications/Visible AI.app/Contents/Info.plist" ]; then
  SERVER_URL="$(/usr/libexec/PlistBuddy -c 'Print :VisibleServerURL' "/Applications/Visible AI.app/Contents/Info.plist" 2>/dev/null || true)"
fi
if [ -z "$SERVER_URL" ]; then
  echo "Bitte VISIBLE_SERVER_URL=https://<host>.ts.net:8443 setzen (Windows-Mateo Tailscale-Adresse)." >&2
  exit 1
fi
case "$SERVER_URL" in
  https://*.ts.net:8443) ;;
  *) echo "Ungültige VISIBLE_SERVER_URL: erlaubt ist nur https://<host>.ts.net:8443" >&2; exit 1 ;;
esac
APP="$ROOT/dist/Visible AI.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -framework Cocoa -framework WebKit -framework Security macapp/VisibleAIApp.swift -o "$APP/Contents/MacOS/VisibleAIAdmin" 2>data/logs/macapp_build.log || { tail -40 data/logs/macapp_build.log; exit 1; }

# --- icon
ICONSET="$ROOT/dist/VisibleAI.iconset"; rm -rf "$ICONSET"; mkdir -p "$ICONSET"
.venv/bin/python - <<'PY'
from PIL import Image, ImageDraw, ImageFilter, ImageFont
S=1024
im=Image.new('RGBA',(S,S),(0,0,0,0)); d=ImageDraw.Draw(im)
d.rounded_rectangle((28,28,S-28,S-28), radius=220, fill=(18,14,12,255))
glow=Image.new('RGBA',(S,S),(0,0,0,0)); gd=ImageDraw.Draw(glow)
gd.ellipse((120,90,S-90,S-150), fill=(242,184,128,95)); glow=glow.filter(ImageFilter.GaussianBlur(110))
mask=Image.new('L',(S,S),0); ImageDraw.Draw(mask).rounded_rectangle((28,28,S-28,S-28), radius=220, fill=255)
im=Image.composite(Image.alpha_composite(im,glow), Image.new('RGBA',(S,S),(0,0,0,0)), mask)
d=ImageDraw.Draw(im)
d.ellipse((150,150,S-150,S-150), outline=(255,214,170,220), width=18)
font=None
for fp in ['/System/Library/Fonts/SFNS.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf','/System/Library/Fonts/Helvetica.ttc']:
    try: font=ImageFont.truetype(fp, 430); break
    except Exception: pass
text='M'
try: box=d.textbbox((0,0),text,font=font)
except Exception: box=(200,300,800,720)
w,h=box[2]-box[0],box[3]-box[1]
d.text(((S-w)/2-box[0], (S-h)/2-box[1]-12), text, font=font, fill=(255,240,224,255))
d.ellipse((S//2-30, S-235, S//2+30, S-175), fill=(242,184,128,255))
im.save('/tmp/visibleai_icon_1024.png')
PY
for s in 16 32 128 256 512; do
  sips -z $s $s /tmp/visibleai_icon_1024.png --out "$ICONSET/icon_${s}x${s}.png" >/dev/null
  d=$((s*2)); sips -z $d $d /tmp/visibleai_icon_1024.png --out "$ICONSET/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$APP/Contents/Resources/VisibleAI.icns" || true

cat > "$APP/Contents/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
  <key>CFBundleName</key><string>Visible AI</string>
  <key>CFBundleDisplayName</key><string>VISIBLE AI – Mateo</string>
  <key>CFBundleIdentifier</key><string>de.visibleai.admin</string>
  <key>CFBundleVersion</key><string>1.1.0</string>
  <key>CFBundleShortVersionString</key><string>1.1.0</string>
  <key>CFBundleExecutable</key><string>VisibleAIAdmin</string>
  <key>CFBundleIconFile</key><string>VisibleAI</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSPrincipalClass</key><string>NSApplication</string>
  <key>NSLocalNetworkUsageDescription</key><string>VISIBLE AI verbindet sich über die sichere Tailscale-Verbindung mit dem produktiven Windows-Mateo-Server.</string>
  <key>VisibleServerURL</key><string>${SERVER_URL}</string>
</dict></plist>
PLIST
/usr/bin/codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true
rm -rf /Applications/"Visible AI.app"; cp -R "$APP" /Applications/"Visible AI.app"
ln -sfn /Applications/"Visible AI.app" "$HOME/Desktop/Visible AI.app"
echo "Built and installed: /Applications/Visible AI.app (Windows-Server: ${SERVER_URL})"

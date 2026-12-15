#!/bin/bash
# Build the native macOS admin app bundle "Visible AI.app" (WKWebView + pinned local TLS).
set -euo pipefail
ROOT="${VISIBLE_ROOT:-$HOME/Visible AI}"
cd "$ROOT"
APP="$ROOT/dist/Visible AI.app"
rm -rf "$APP"
mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
swiftc -O -framework Cocoa -framework WebKit macapp/VisibleAIApp.swift -o "$APP/Contents/MacOS/VisibleAIAdmin" 2>data/logs/macapp_build.log || { tail -30 data/logs/macapp_build.log; exit 1; }

# --- icon
ICONSET="$ROOT/dist/VisibleAI.iconset"; rm -rf "$ICONSET"; mkdir -p "$ICONSET"
.venv/bin/python - <<'PY'
from PIL import Image, ImageDraw, ImageFilter, ImageFont
import math, os
S=1024
im=Image.new('RGBA',(S,S),(0,0,0,0)); d=ImageDraw.Draw(im)
# rounded dark espresso tile
d.rounded_rectangle((28,28,S-28,S-28), radius=220, fill=(18,14,12,255))
# warm copper glow
glow=Image.new('RGBA',(S,S),(0,0,0,0)); gd=ImageDraw.Draw(glow)
gd.ellipse((120,90,S-90,S-150), fill=(242,184,128,95)); glow=glow.filter(ImageFilter.GaussianBlur(110))
mask=Image.new('L',(S,S),0); ImageDraw.Draw(mask).rounded_rectangle((28,28,S-28,S-28), radius=220, fill=255)
im=Image.composite(Image.alpha_composite(im,glow), Image.new('RGBA',(S,S),(0,0,0,0)), mask)
d=ImageDraw.Draw(im)
# ring
d.ellipse((150,150,S-150,S-150), outline=(255,214,170,220), width=18)
# monogram M
font=None
for fp in ['/System/Library/Fonts/SFNS.ttf','/System/Library/Fonts/Supplemental/Arial Bold.ttf','/System/Library/Fonts/Helvetica.ttc']:
    try: font=ImageFont.truetype(fp, 430); break
    except Exception: pass
text='M'
try: box=d.textbbox((0,0),text,font=font)
except Exception: box=(200,300,800,720)
w,h=box[2]-box[0],box[3]-box[1]
d.text(((S-w)/2-box[0], (S-h)/2-box[1]-12), text, font=font, fill=(255,240,224,255))
# small copper dot (visible presence)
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
  <key>CFBundleVersion</key><string>1.0.0</string>
  <key>CFBundleShortVersionString</key><string>1.0.0</string>
  <key>CFBundleExecutable</key><string>VisibleAIAdmin</string>
  <key>CFBundleIconFile</key><string>VisibleAI</string>
  <key>CFBundlePackageType</key><string>APPL</string>
  <key>LSMinimumSystemVersion</key><string>13.0</string>
  <key>NSHighResolutionCapable</key><true/>
  <key>NSPrincipalClass</key><string>NSApplication</string>
  <key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
  <key>NSLocalNetworkUsageDescription</key><string>VISIBLE AI verbindet sich ausschließlich mit dem lokal auf diesem Mac laufenden Mateo-Server (127.0.0.1).</string>
  <key>VisibleProjectRoot</key><string>$HOME/Visible AI</string>
</dict></plist>
PLIST
/usr/bin/codesign --force --deep --sign - "$APP" >/dev/null 2>&1 || true
rm -rf /Applications/"Visible AI.app"; cp -R "$APP" /Applications/"Visible AI.app"
ln -sfn /Applications/"Visible AI.app" "$HOME/Desktop/Visible AI.app"
echo "Built and installed: /Applications/Visible AI.app (Desktop-Verknüpfung angelegt)"

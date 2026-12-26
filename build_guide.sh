#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
if [[ ! -x .venv/bin/python ]]; then
  uv venv --python 3.13 .venv
fi
uv pip install --python .venv/bin/python -r guide/requirements.lock
bash guide/compile.sh
source .venv/bin/activate
mkdir -p build/plugins build/icon.iconset dist
cp -R .venv/lib/python*/site-packages/PyQt6/Qt6/plugins/platforms build/plugins/
for s in 16 32 128 256 512; do
    sips -z "$s" "$s" assets/icon_1024.png --out "build/icon.iconset/icon_${s}x${s}.png" >/dev/null
    d=$((s * 2))
    sips -z "$d" "$d" assets/icon_1024.png --out "build/icon.iconset/icon_${s}x${s}@2x.png" >/dev/null
done
iconutil -c icns build/icon.iconset -o build/guide.icns
# Sign outside file-provider folders, which can add Finder flags while signing.
STAGE="$(mktemp -d -t TuanziGuide)"
echo "Build in $STAGE"
python -m PyInstaller --windowed --noconfirm \
  --name 'Tuanzi Guide' --icon "$ROOT/build/guide.icns" \
  --osx-bundle-identifier org.tuanzi.guide.mac \
  --add-data "$ROOT/assets:assets" --add-data "$ROOT/LICENSE:." \
  --add-data "$ROOT/GUIDE.md:." --add-binary "$ROOT/build/VisionBridge.dylib:." \
  --workpath "$STAGE/work" --distpath "$STAGE/dist" --specpath "$STAGE" tuanzi_guide.py
APP="$STAGE/dist/Tuanzi Guide.app"
PLIST="$APP/Contents/Info.plist"
plutil -replace LSUIElement -bool true "$PLIST"
plutil -replace CFBundleShortVersionString -string '0.4.1' "$PLIST"
plutil -replace CFBundleVersion -string '5' "$PLIST"
plutil -replace LSMinimumSystemVersion -string '14.0' "$PLIST"
plutil -replace NSScreenCaptureUsageDescription -string 'Read text from the window you choose when you ask for guidance.' "$PLIST"
plutil -replace NSAccessibilityUsageDescription -string 'Press the visible control you approve after checking its location and label.' "$PLIST"
codesign --force --deep --sign - "$APP"
codesign --verify --strict --deep "$APP"
ditto -c -k --keepParent --norsrc "$APP" "$ROOT/dist/Tuanzi-Guide-0.4.1-Mac.zip"
printf '%s\n' "$APP" > build/latest-app
echo "Ready: $APP"

#!/usr/bin/env bash
# build_appimage.sh - build a Linux AppImage of the GTS desktop control panel.
#
#   ./packaging/linux/build_appimage.sh
#
# Requirements (Debian/Ubuntu): python3, python3-venv, libfuse2 (to *run* the
# AppImage), curl.  The script downloads appimagetool into .cache/ on first use.
#
# Output: release/GTS-Port-x86_64.AppImage
#
# Note: like the Windows bundle this packages the tooling + game data, not a
# Unity player.  See docs/BUILD.md for the player build step.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
CACHE="$ROOT/.cache"
REL="$ROOT/release"
APPDIR="$REL/GTS-Port.AppDir"
VER="${VER:-1.0}"

mkdir -p "$CACHE" "$REL"

echo "[*] python venv"
if [ ! -d "$CACHE/venv" ]; then
  python3 -m venv "$CACHE/venv"
fi
# shellcheck disable=SC1091
source "$CACHE/venv/bin/activate"
pip install --quiet --upgrade pip
pip install --quiet UnityPy pillow pyinstaller dnfile

echo "[*] PyInstaller (linux)"
cd "$ROOT"
pyinstaller app/gts_gui.py \
  --name "gts-desktop" --onefile --windowed --noconfirm --clean \
  --distpath "$REL" --workpath "$CACHE/pyi" --specpath "$CACHE/pyi" \
  --collect-all UnityPy \
  --add-data "$ROOT/tools:tools" \
  --add-data "$ROOT/config:config"

echo "[*] AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps"

install -m 0755 "$REL/gts-desktop" "$APPDIR/usr/bin/gts-desktop"
cp -r "$ROOT/tools" "$APPDIR/tools"
cp -r "$ROOT/config" "$APPDIR/config"
mkdir -p "$APPDIR/work"
cp -r "$ROOT/work/Data" "$APPDIR/work/Data"

python3 - "$APPDIR/usr/share/icons/hicolor/256x256/apps/gts-desktop.png" <<'PY'
import sys
from PIL import Image, ImageDraw
S = 256
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
d.rounded_rectangle((8, 8, S - 8, S - 8), radius=48, fill=(20, 22, 26, 255))
d.rounded_rectangle((36, 96, 150, 168), radius=10, fill=(240, 161, 50, 255))
d.rounded_rectangle((150, 112, 214, 168), radius=12, fill=(230, 232, 236, 255))
d.rectangle((176, 120, 202, 140), fill=(20, 22, 26, 255))
d.rectangle((36, 168, 214, 178), fill=(90, 96, 108, 255))
for cx in (72, 128, 186):
    d.ellipse((cx - 20, 168, cx + 20, 208), fill=(12, 13, 15, 255))
    d.ellipse((cx - 8, 180, cx + 8, 196), fill=(150, 156, 168, 255))
d.ellipse((204, 148, 214, 158), fill=(255, 232, 160, 255))
img.save(sys.argv[1])
PY

cat > "$APPDIR/usr/share/applications/gts-desktop.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Grand Truck Simulator Desktop
Comment=Key remapping, graphics profiles and asset tools for GTS
Exec=gts-desktop
Icon=gts-desktop
Categories=Game;Utility;
Terminal=false
EOF
cp "$APPDIR/usr/share/applications/gts-desktop.desktop" "$APPDIR/"
ln -sf usr/share/icons/hicolor/256x256/apps/gts-desktop.png "$APPDIR/gts-desktop.png"
ln -sf usr/share/icons/hicolor/256x256/apps/gts-desktop.png "$APPDIR/.DirIcon"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
# Game data lives next to the AppRun; keep the toolkit rooted there.
export GTS_ROOT="$HERE"
exec "$HERE/usr/bin/gts-desktop" "$@"
EOF
chmod +x "$APPDIR/AppRun"

TOOL="$CACHE/appimagetool-x86_64.AppImage"
if [ ! -x "$TOOL" ]; then
  echo "[*] baixando appimagetool"
  curl -L --fail -o "$TOOL" \
    https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
  chmod +x "$TOOL"
fi

echo "[*] empacotando AppImage"
ARCH=x86_64 "$TOOL" --appimage-extract-and-run "$APPDIR" \
  "$REL/GTS-Port-$VER-x86_64.AppImage" 2>/dev/null || \
ARCH=x86_64 "$TOOL" "$APPDIR" "$REL/GTS-Port-$VER-x86_64.AppImage"

echo "[OK] $REL/GTS-Port-$VER-x86_64.AppImage"

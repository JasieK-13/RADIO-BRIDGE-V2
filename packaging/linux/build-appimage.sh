#!/usr/bin/env sh
# Build an AppImage around the one-file binary:
#   docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
#     sh /src/packaging/linux/build-appimage.sh
set -eu
cd /src

apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl ca-certificates file >/dev/null

APPDIR=/tmp/rb-appdir
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin"
install -m 755 dist/lan/radio-bridge "$APPDIR/usr/bin/radio-bridge"
cp dist/pkg/radio-bridge.png "$APPDIR/radio-bridge.png"

cat > "$APPDIR/radio-bridge.desktop" <<'EOF'
[Desktop Entry]
Type=Application
Name=Radio Bridge V2
Comment=Local radio gateway simulation (RF disabled)
Exec=radio-bridge --open-browser
Icon=radio-bridge
Terminal=true
Categories=Network;HamRadio;
EOF

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/radio-bridge" "$@"
EOF
chmod +x "$APPDIR/AppRun"

curl -fsSL -o /tmp/appimagetool.AppImage \
  https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage
chmod +x /tmp/appimagetool.AppImage

ARCH=x86_64 APPIMAGE_EXTRACT_AND_RUN=1 /tmp/appimagetool.AppImage --no-appstream \
  "$APPDIR" "dist/lan/radio-bridge-0.1.0-x86_64.AppImage"
chmod +x "dist/lan/radio-bridge-0.1.0-x86_64.AppImage"
ls -l "dist/lan/radio-bridge-0.1.0-x86_64.AppImage"

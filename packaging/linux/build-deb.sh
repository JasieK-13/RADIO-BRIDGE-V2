#!/usr/bin/env sh
# Build the .deb installer inside an Ubuntu 22.04 container:
#   docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
#     sh /src/packaging/linux/build-deb.sh
set -eu
cd /src
VERSION=0.1.0
BUILD=/tmp/rb-deb
rm -rf "$BUILD"
mkdir -p "$BUILD/DEBIAN" "$BUILD/usr/bin" \
         "$BUILD/usr/share/applications" "$BUILD/usr/share/doc/radio-bridge"

install -m 755 dist/lan/radio-bridge "$BUILD/usr/bin/radio-bridge"

cat > "$BUILD/DEBIAN/control" <<EOF
Package: radio-bridge
Version: ${VERSION}
Section: net
Priority: optional
Architecture: amd64
Depends: libc6 (>= 2.35)
Maintainer: Radio Bridge V2 contributors
Description: Local radio gateway simulation (LAN trial build)
 V0.1 simulation with authenticated peer control links for private LAN
 trials. RF output is disabled and no audio path exists yet.
EOF

cat > "$BUILD/usr/share/applications/radio-bridge.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Radio Bridge V2
Comment=Local radio gateway simulation (RF disabled)
Exec=radio-bridge --open-browser
Terminal=true
Categories=Network;HamRadio;
EOF

cat > "$BUILD/usr/share/applications/radio-bridge-lan.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=Radio Bridge V2 (LAN trial)
Comment=Start with peer control on port 8766 for a private LAN trial
Exec=radio-bridge --open-browser --net-port 8766 --net-bind 0.0.0.0
Terminal=true
Categories=Network;HamRadio;
EOF

if [ -f dist/pkg/radio-bridge-linux-x86_64/README.txt ]; then
  cp dist/pkg/radio-bridge-linux-x86_64/README.txt "$BUILD/usr/share/doc/radio-bridge/README.txt"
fi

dpkg-deb --build --root-owner-group "$BUILD" "dist/lan/radio-bridge_${VERSION}_amd64.deb"
ls -l "dist/lan/radio-bridge_${VERSION}_amd64.deb"

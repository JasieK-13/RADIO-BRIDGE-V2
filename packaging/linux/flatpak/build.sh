#!/bin/sh
# Builds the Flatpak bundle for Radio Bridge V2.
#
# Host requirements (once):
#   flatpak remote-add --if-not-exists flathub https://flathub.org/repo/flathub.flatpakrepo
#   flatpak install flathub org.freedesktop.Platform//24.08 org.freedesktop.Sdk//24.08
#   flatpak install flathub org.flatpak.Builder
#
# Run from the repository root:
#   sh packaging/linux/flatpak/build.sh
#
# Output: dist/radio-bridge-0.1.0-x86_64.flatpak
set -eu

ROOT=$(cd "$(dirname "$0")/../../.." && pwd)
cd "$ROOT"

flatpak run --command=flatpak-builder org.flatpak.Builder \
  --force-clean --repo=/tmp/rb-flatpak-repo \
  /tmp/rb-flatpak-build packaging/linux/flatpak/org.radiobridge.V2.yml

flatpak build-bundle /tmp/rb-flatpak-repo \
  dist/radio-bridge-0.1.0-x86_64.flatpak org.radiobridge.V2

ls -l dist/radio-bridge-0.1.0-x86_64.flatpak

#!/usr/bin/env sh
# Build a self-contained Linux x86_64 binary of Radio Bridge V2.
#
# Built and tested on Ubuntu 22.04 (glibc 2.35). The resulting binary runs on
# that or newer; it is not compatible with older glibc distributions.
#
# Usage: sh packaging/linux/build.sh
set -eu
cd "$(dirname "$0")/../.."

VENV=${VENV:-/tmp/rb-build-venv}
echo "[1/4] Creating build venv at $VENV…"
rm -rf "$VENV"
python3 -m venv "$VENV"
. "$VENV/bin/activate"

echo "[2/4] Installing dependencies…"
python -m pip install --upgrade pip
python -m pip install pyinstaller .

echo "[3/4] Building with PyInstaller…"
pyinstaller --clean --noconfirm --onefile --name radio-bridge \
  --collect-submodules uvicorn \
  --collect-submodules radio_bridge \
  --collect-data radio_bridge \
  --workpath /tmp/rb-build \
  --distpath dist \
  packaging/entry.py

echo "[4/4] Done."
ls -l dist/radio-bridge

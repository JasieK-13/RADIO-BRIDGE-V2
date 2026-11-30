#!/usr/bin/env sh
# Runs INSIDE an Ubuntu 22.04 container to produce dist/radio-bridge.
# Host command:
#   docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
#     sh /src/packaging/linux/build-container.sh
set -eu
apt-get update -qq
apt-get install -y -qq software-properties-common curl >/dev/null
add-apt-repository -y ppa:deadsnakes/ppa >/dev/null
apt-get install -y -qq python3.12 python3.12-venv python3.12-dev >/dev/null

python3.12 -m venv /tmp/venv
. /tmp/venv/bin/activate
python -m pip install -q --upgrade pip
python -m pip install -q pyinstaller .

pyinstaller --clean --noconfirm --onefile --name radio-bridge \
  --collect-submodules uvicorn \
  --collect-submodules radio_bridge \
  --collect-data radio_bridge \
  --workpath /tmp/rb-build \
  --distpath /src/dist \
  packaging/entry.py
chmod +x /src/dist/radio-bridge

# Smoke test inside the same base image.
/src/dist/radio-bridge --port 8795 --net-port 8796 >/tmp/rb.out 2>&1 &
PID=$!
sleep 6
curl -fsS http://127.0.0.1:8795/api/v1/status | head -c 240; echo
kill "$PID" 2>/dev/null || true
wait "$PID" 2>/dev/null || true
ls -l /src/dist/radio-bridge

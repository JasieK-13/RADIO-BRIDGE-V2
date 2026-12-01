#!/usr/bin/env sh
# Runs INSIDE an Ubuntu 22.04 container to produce dist/radio-bridge.
#
# Host command (watch live in another terminal: docker logs -f rb-linux-build):
#   docker run --rm --name rb-linux-build -v "D:/documents/DMR-BRIGE:/src" -w /src \
#     ubuntu:22.04 sh /src/packaging/linux/build-container.sh
set -eu
# Never prompt: apt/debconf must be fully unattended (tzdata is the classic trap).
export DEBIAN_FRONTEND=noninteractive
export DEBCONF_NONINTERACTIVE_SEEN=true
export TZ=UTC

echo "[1/5] Installing build tooling (Python 3.12 via deadsnakes)…"
apt-get update
apt-get install -y software-properties-common curl gnupg ca-certificates
# Fetch the deadsnakes signing key directly from a keyserver: the Launchpad
# API used by add-apt-repository intermittently returns HTTP 500.
for attempt in 1 2 3; do
  if curl -fsSL "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0xF23C5A6CF475977595C89F51BA6932366A755776" \
       -o /tmp/deadsnakes.asc && grep -q "BEGIN PGP PUBLIC KEY BLOCK" /tmp/deadsnakes.asc; then
    break
  fi
  echo "keyserver attempt ${attempt} failed; retrying…"
  sleep 5
done
grep -q "BEGIN PGP PUBLIC KEY BLOCK" /tmp/deadsnakes.asc
install -d -m 0755 /etc/apt/keyrings
cp /tmp/deadsnakes.asc /etc/apt/keyrings/deadsnakes.asc
echo "deb [signed-by=/etc/apt/keyrings/deadsnakes.asc] https://ppa.launchpadcontent.net/deadsnakes/ppa/ubuntu jammy main" \
  > /etc/apt/sources.list.d/deadsnakes.list
apt-get update
apt-get install -y python3.12 python3.12-venv python3.12-dev binutils

echo "[2/5] Creating venv and installing Python dependencies…"
python3.12 -m venv /tmp/venv
. /tmp/venv/bin/activate
python -m pip install --upgrade pip
python -m pip install pyinstaller .

echo "[3/5] Building the one-file binary with PyInstaller…"
pyinstaller --clean --noconfirm --onefile --name radio-bridge \
  --collect-submodules uvicorn \
  --collect-submodules radio_bridge \
  --collect-data radio_bridge \
  --workpath /tmp/rb-build \
  --distpath /src/dist \
  packaging/entry.py

echo "[4/5] Smoke test (status endpoint)…"
/src/dist/radio-bridge --port 8795 --net-port 8796 >/tmp/rb.out 2>&1 &
PID=$!
STATUS=""
for attempt in $(seq 1 30); do
  if STATUS=$(curl -fsS http://127.0.0.1:8795/api/v1/status 2>/dev/null); then
    break
  fi
  if ! kill -0 "$PID" 2>/dev/null; then
    echo "binary exited during startup:"; cat /tmp/rb.out; exit 1
  fi
  sleep 1
done
if [ -z "$STATUS" ]; then
  echo "status endpoint did not answer within 30s:"; cat /tmp/rb.out
  kill "$PID" 2>/dev/null || true
  exit 1
fi
printf '%s\n' "$STATUS" | head -c 240; echo
kill "$PID" 2>/dev/null || true
wait "$PID" 2>/dev/null || true

echo "[5/5] Done."
ls -l /src/dist/radio-bridge

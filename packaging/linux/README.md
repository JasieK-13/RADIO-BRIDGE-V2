# Linux binary build

Self-contained Linux x86_64 binary for LAN trials and demos.

## Environment

- Built on **Ubuntu 22.04** (glibc 2.35) with **Python 3.12** from the
  deadsnakes PPA, inside a throwaway Docker container. The script sets
  `DEBIAN_FRONTEND=noninteractive`/`TZ=UTC` (no tzdata prompts) and installs
  `binutils` (PyInstaller needs `objdump` on Linux).
- The resulting `dist/radio-bridge` runs on Ubuntu 22.04 / Debian 12 / any
  distribution with glibc ≥ 2.35. It is not compatible with older glibc.
- No build artefacts, venvs or secrets are committed; `dist/` is gitignored.

## Build

```sh
docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
  sh /src/packaging/linux/build-container.sh
```

`packaging/linux/build.sh` is the same procedure for a native Ubuntu 22.04
host with Python 3.12 available.

A Debian installer (.deb) can be produced from a built binary with
`packaging/linux/build-deb.sh` (runs in Ubuntu 22.04):

```sh
docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
  sh /src/packaging/linux/build-deb.sh
```

The installer adds `/usr/bin/radio-bridge` plus two application-menu entries
("Radio Bridge V2" for UI-only, "Radio Bridge V2 (LAN trial)" with the peer
listener on port 8766); data and keys are still created per user at runtime.

## AppImage

```sh
docker run --rm -v "D:/documents/DMR-BRIGE:/src" -w /src ubuntu:22.04 \
  sh /src/packaging/linux/build-appimage.sh
```

Produces `dist/lan/radio-bridge-0.1.0-x86_64.AppImage` (one portable file,
icon + desktop entry from `packaging/linux/radio-bridge.png`). Smoke-tested in
a container with `APPIMAGE_EXTRACT_AND_RUN=1`. Some distributions need
`libfuse2`; without it run with `--appimage-extract-and-run`.

The script installs dependencies, builds with PyInstaller (`--onefile`),
runs a local smoke test (`--port 8795 --net-port 8796`, status endpoint) and
leaves the binary at `dist/radio-bridge`.

## Run (LAN trial)

```sh
chmod +x radio-bridge
RADIO_BRIDGE_DATA_DIR=~/rb-data ./radio-bridge --port 8765 --net-port 8766 --net-bind 0.0.0.0
```

See [../../docs/LAN-TRIAL.md](../../docs/LAN-TRIAL.md) for the full two-device
runbook (firewall, peer setup, expected results, troubleshooting).

## Notes

- Identity keys and TLS certificates are generated at runtime in the data
  directory; the binary contains no secrets and no station data.
- RF output remains disabled; this build has no audio media path.
- Public bind addresses are refused; only loopback and private LAN are
  accepted (`--net-bind`).

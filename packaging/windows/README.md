# Windows client build

Produces `dist/radio-bridge-windows.exe`, a one-file console build of the same
app (Python 3.12+ embedded by PyInstaller; no separate Python install needed).

```powershell
.\packaging\windows\build.ps1
```

Run it as a client that performs a STUN lookup:

```powershell
.\radio-bridge-windows.exe --port 8765 --net-port 8766 --net-bind 0.0.0.0
```

STUN runs on startup whenever `--net-port` is given; add `--no-stun` to skip it,
or `--stun-host`/`--stun-port` to use another server. `--wan-direct` is only
needed when this machine should also open a UPnP mapping.

Notes:

- PyInstaller is pinned to 6.22.3, the version used by the Linux container build.
- The exe is unsigned; Windows SmartScreen may warn on first run.
- RF output remains disabled in every build.

## Firewall

Inbound rules are needed for other machines to reach this one:

```powershell
# elevated PowerShell
.\packaging\windows\allow-firewall.ps1
# or, for a machine whose networks are classified Public:
.\packaging\windows\allow-firewall.ps1 -Profile Any
# remove them again:
.\packaging\windows\allow-firewall.ps1 -Remove
```

The script recreates `Radio Bridge*` rules for TCP control 8766, UDP discovery
8767 and the optional download page on TCP 5544. If the app lives somewhere
else, pass `-ExePath C:\path\radio-bridge-windows.exe` to also allow the
program itself.


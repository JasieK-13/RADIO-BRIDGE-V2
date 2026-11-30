# Builds the one-file Windows client (dist/radio-bridge-windows.exe).
#
# Run from the repository root in a normal PowerShell window:
#   .\packaging\windows\build.ps1
#
# PyInstaller is pinned to the same version the Linux build uses. The client
# performs a STUN lookup at startup whenever --net-port is given (skip with
# --no-stun); it does not need --wan-direct unless it should also map a port.
$ErrorActionPreference = "Stop"

python -m pip install --quiet "pyinstaller==6.22.3"

python -m PyInstaller --clean --noconfirm --onefile --name radio-bridge-windows `
  --collect-submodules uvicorn `
  --collect-submodules radio_bridge `
  --collect-data radio_bridge `
  --workpath build\win `
  --distpath dist `
  packaging\entry.py

Get-Item dist\radio-bridge-windows.exe |
  Select-Object Name, Length, LastWriteTime |
  Format-List

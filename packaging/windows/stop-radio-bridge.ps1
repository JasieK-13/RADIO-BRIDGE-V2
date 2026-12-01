# Stops Radio Bridge on this PC: asks the local API for a graceful shutdown,
# then force-stops anything left. Run from a normal PowerShell.
#
#   .\packaging\windows\stop-radio-bridge.ps1
#   .\packaging\windows\stop-radio-bridge.ps1 -Port 8795
param(
  [int]$Port = 8765
)

$headers = @{ "x-radio-bridge" = "local-ui" }
try {
  Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:$Port/api/v1/shutdown" `
    -Headers $headers -TimeoutSec 4 | Out-Null
  Write-Host "Requested graceful shutdown on port $Port (removes the UPnP mapping)."
  Start-Sleep -Seconds 5
} catch {
  Write-Host "No local API answered on port $Port; force-stopping the processes."
}

$stopped = 0
Get-Process radio-bridge-windows -ErrorAction SilentlyContinue | ForEach-Object {
  Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue
  Write-Host "stopped $($_.Id) $($_.ProcessName)"
  $stopped++
}
Get-CimInstance Win32_Process |
  Where-Object { $_.CommandLine -like "*-m radio_bridge*" -and $_.Name -like "python*" } |
  ForEach-Object {
    Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue
    Write-Host "stopped $($_.ProcessId) python -m radio_bridge"
    $stopped++
  }

Start-Sleep -Seconds 1
$listeners = Get-NetTCPConnection -LocalPort 8765, 8766 -State Listen -ErrorAction SilentlyContinue
if ($listeners) {
  Write-Host "WARNING: still listening:"
  $listeners | Format-Table LocalAddress, LocalPort
} else {
  Write-Host "Stopped ($stopped process(es)); ports 8765/8766 are closed."
}
Write-Host "If a public mapping was left behind it expires within an hour; restart the app and use Settings > Shut down station next time."

# Creates (or removes) the inbound Windows Firewall rules the app needs.
#
# Run in an elevated PowerShell (Run as Administrator):
#   .\packaging\windows\allow-firewall.ps1
#   .\packaging\windows\allow-firewall.ps1 -ControlPort 8766 -Profile Any
#   .\packaging\windows\allow-firewall.ps1 -Remove
#
# Defaults match the documented trial ports: TCP control 8766, UDP discovery
# 8767 and the optional LAN download page on TCP 5544. The rule set is
# recreated each run, so it is safe to run repeatedly.
[CmdletBinding()]
param(
  [int]$ControlPort = 8766,
  [int]$DiscoveryPort = 8767,
  [int]$DownloadPort = 5544,
  [string]$ExePath = "",
  [ValidateSet("Private", "Domain", "Public", "Any")]
  [string]$Profile = "Private",
  [switch]$Remove
)

$identity = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($identity)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
  throw "Run this script from an elevated PowerShell (Run as Administrator)."
}

function Remove-RadioBridgeRules {
  Get-NetFirewallRule -ErrorAction SilentlyContinue |
    Where-Object { $_.DisplayName -like "Radio Bridge*" } |
    ForEach-Object {
      Write-Host "removing old rule: $($_.DisplayName)"
      Remove-NetFirewallRule -Name $_.Name
    }
}

Remove-RadioBridgeRules
if ($Remove) {
  Write-Host "Radio Bridge firewall rules removed."
  return
}

$profileArg = if ($Profile -eq "Any") { "Any" } else { $Profile }

New-NetFirewallRule -DisplayName "Radio Bridge control $ControlPort" `
  -Direction Inbound -Action Allow -Protocol TCP -LocalPort $ControlPort `
  -Profile $profileArg | Out-Null

New-NetFirewallRule -DisplayName "Radio Bridge discovery $DiscoveryPort" `
  -Direction Inbound -Action Allow -Protocol UDP -LocalPort $DiscoveryPort `
  -Profile $profileArg | Out-Null

if ($DownloadPort -gt 0) {
  New-NetFirewallRule -DisplayName "Radio Bridge download $DownloadPort" `
    -Direction Inbound -Action Allow -Protocol TCP -LocalPort $DownloadPort `
    -Profile $profileArg | Out-Null
}

if ($ExePath) {
  if (-not (Test-Path $ExePath)) { throw "Executable not found: $ExePath" }
  New-NetFirewallRule -DisplayName "Radio Bridge app" `
    -Direction Inbound -Action Allow -Program (Resolve-Path $ExePath) `
    -Profile $profileArg | Out-Null
}

Get-NetFirewallRule | Where-Object { $_.DisplayName -like "Radio Bridge*" } |
  ForEach-Object {
    $ports = $_ | Get-NetFirewallPortFilter
    $program = $_ | Get-NetFirewallApplicationFilter
    "{0} | {1} | {2}/{3} | {4}" -f $_.DisplayName, $_.Profile,
      $ports.Protocol, $ports.LocalPort, $program.Program
  }

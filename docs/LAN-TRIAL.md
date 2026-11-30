# LAN trial runbook — two devices (Windows + Linux)

Date: 2026-11-30. Scope: NET-0/1 authenticated control link over a private LAN,
plus the temporary test text messaging (CR-20261130-peer-text-smoke).
**No audio, no WAN, no RF.** Public addresses remain refused.

## Preconditions

- Both devices on the same private LAN (e.g. 192.168.1.0/24).
- The control port (default example 8766/TCP) reachable between them.
- Separate data directories per instance; never point two gateways at one
  SQLite directory.
- CR-20261130-lan-binding applies: `--net-bind` accepts loopback, private
  LAN addresses, or explicit `0.0.0.0`; public addresses are rejected.

## Start the Windows instance

```powershell
$env:RADIO_BRIDGE_DATA_DIR = "$env:LOCALAPPDATA\RadioBridgeV2"
.venv\Scripts\python.exe -m radio_bridge --port 8765 --net-port 8766 --net-bind 192.168.1.45
```

Allow the control port on the Private firewall profile (admin PowerShell):

```powershell
New-NetFirewallRule -DisplayName "Radio Bridge control 8766" `
  -Direction Inbound -Protocol TCP -LocalPort 8766 -Action Allow -Profile Private
```

Remove it after the trial if not needed:
`Remove-NetFirewallRule -DisplayName "Radio Bridge control 8766"`.

## Start the Linux instance

```sh
mkdir -p ~/rb-data
RADIO_BRIDGE_DATA_DIR=~/rb-data ./radio-bridge --port 8765 --net-port 8766 --net-bind 0.0.0.0
```

`0.0.0.0` listens on all interfaces; alternatively pass the device's LAN IP.
Open the port from the Windows host only (ufw example):

```sh
sudo ufw allow from 192.168.1.45 to any port 8766 proto tcp
```

## Configure the peers

1. On each device open **Server / Peers**.
2. Add a peer with the other device's LAN address and control port:
   - Windows → name `LINUX`, host `<linux-lan-ip>`, port 8766.
   - Linux → name `WINDOWS`, host `192.168.1.45`, port 8766.
3. Fingerprints are learned on first connect (TOFU) and shown as
   *unverified*. Exchange and compare them out of band (Copy fingerprint),
   then press **Verify fingerprint** on both sides.

## Expected results

- Peer status `connected` on both sides within a few seconds.
- Peers are **auto-added and challenged** as soon as an announcement is
  received (UDP 8767 broadcast when bound to a LAN address); no click needed.
  Auto-added peers are marked `(auto)` and stay `unverified` until the
  operator confirms the fingerprint. Allow UDP 8767 in both firewalls.
- Remote station ID equals the other instance's station ID.
- Latency updates roughly every 5 s; disconnecting one side marks the other
  `offline` (event log: `NETWORK · Peer link lost`), and restarting reconnects
  automatically (exponential backoff, 2 s → 60 s).
- Test text messages arrive in the other side's Inbox; sending while the peer
  is offline is refused (HTTP 400) — nothing is queued silently.
- WAN capabilities stay listed as disabled.

## Troubleshooting

| Symptom | Check |
|---|---|
| `connecting` → `offline`, timeouts | Firewall on either host, wrong LAN IP, `--net-bind` not the reachable address, port not listening (`netstat -ano | findstr 8766` / `ss -ltnp`) |
| `refused`, fingerprint mismatch | Wrong pin from an earlier trial; remove the peer, re-add, or paste the correct 64-hex fingerprint |
| `version_mismatch` | Different builds; use the same binary/commit on both sides |
| `peer_disabled` | The other side disabled the peer entry |
| Bind error at startup | `--net-bind` was a public address (refused) or is not assigned to an interface |

## Safety notes

- Private LAN only. No UPnP, router changes, discovery, relay or public bind.
- RF TX stays disabled throughout; no audio path exists in this milestone.
- Logs contain no message content beyond the local test inbox/outbox records.
- Record exact results (OS versions, addresses, latencies, failures) in
  `docs/JOURNAL.md` under the LAN trial entry.

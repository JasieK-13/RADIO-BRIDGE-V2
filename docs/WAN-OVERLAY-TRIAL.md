# WAN overlay trial — Tailscale or WireGuard

Date: 2026-11-30. Scope: NET-0/1 authenticated control link + temporary test text
messages over a **private overlay**. No audio, no RF, no public ports.

This is the approved WAN stepping stone (CR-20261130-overlay-addresses): the
overlay provides addressability; Radio Bridge still does its own TLS pinning
and challenge-response. No NAT traversal, rendezvous or relay is involved.

## Preconditions

- Both devices on the same private overlay:
  - **Tailscale**: both logged into the same tailnet; IPv4 `100.x` addresses
    (`tailscale ip -4`), or the tailnet's IPv6 ULA.
  - **WireGuard**: both on the same tunnel, typically `10.x` addresses.
- Build with overlay support (2026-11-30 stable-UI build or newer).
- No public bind/port forwarding needed; if the overlay works, the link does.

## Run

```sh
mkdir -p ~/rb-data
RADIO_BRIDGE_DATA_DIR=~/rb-data ./radio-bridge \
  --open-browser --port 8765 --net-port 8766 --net-bind 0.0.0.0
```

- `0.0.0.0` listens on all interfaces (including the overlay).
- Tailscale/Windows: the Windows Firewall rule for TCP 8766 is normally enough
  when the Tailscale interface is in the Private profile; if inbound is
  blocked, add the rule for the interface or set the tailnet profile to
  Private. `tailscale ping <peer>` verifies the overlay itself.

## Configure peers (manual)

LAN discovery is broadcast-only and does **not** cross the overlay, so add the
peer explicitly on each side:

- Server / Peers → Add peer:
  - Name: the other station (e.g. `HOME`)
  - Host: the other device's **overlay IP** (`100.x.y.z` or `10.x.y.z`)
  - Port: `8766`
  - Fingerprint: optional (TOFU pins it on first successful handshake)

The announced/derived fingerprint is pinned; `verified` stays false until you
press **Verify fingerprint**.

## Expected results

- Peer `connected` over the overlay; latency measured by heartbeat.
- Test text messages both directions (Messages → Peer message).
- Reconnect after an overlay interruption (backoff 2 s → 60 s).
- No RF, no audio; WAN capabilities stay listed as disabled.

## Troubleshooting

| Symptom | Check |
|---|---|
| `timeout` | Overlay connectivity (`tailscale ping` / `wg show`), peer IP, firewall on the overlay interface |
| `refused / fingerprint mismatch` | Wrong peer, or an old pin after reinstalling; remove and re-add |
| `version_mismatch` | Different builds; use the same artifact both sides |
| Discovery shows nothing | Expected over WAN; discovery is LAN-only — add peers manually |

## Limits

- Control link + test text only. Media (NET-2) is gated on the PCM contract.
- Public binds/peers and port forwarding are still refused; NAT traversal,
  rendezvous and relay carry remain design-only pending the WAN review.

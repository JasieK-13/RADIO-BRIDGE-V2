# CR-20261130-lan-discovery — automatic peer discovery on the private LAN

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)**.

Affected master IDs: N00/N01 (trial convenience), not N02/G04.

## Original decision
Peer configuration was explicit: the operator adds name/host/port per peer.
Discovery/advertising was designed but deliberately disabled pending review
(NETWORKING-PLAN §6b, §17).

## Reason
Owner requested automatic discovery to remove manual IP entry during LAN
trials.

## Scope
- When networking is enabled, the node listens for discovery datagrams on
  **UDP 8767** (all interfaces) and, when its bind address is a private LAN
  address (`--net-bind`), broadcasts an announcement every 5 s to
  `255.255.255.255:8767`.
- Announcement content: station id, station name, control port, SHA-256 TLS
  fingerprint, protocol version, app tag — the same public values already
  shown in the UI. No keys, no locations, no traffic.
- Received announcements appear in **Server / Peers → Discovered on LAN**
  with an **Add peer** button. The operator still adds the peer explicitly;
  the announced fingerprint is used as the pin and TLS verifies it. There is
  **no auto-connect and no auto-trust**.
- Entries expire after 20 s without a fresh announcement; the list is bounded
  by station id.
- Loopback-only instances do not broadcast (no LAN presence); they can still
  be tested by sending a datagram to 127.0.0.1:8767.

## Security notes
- LAN only: broadcast does not cross routers; no WAN component.
- Announcements are unauthenticated (any LAN device can claim a name), but
  the TLS certificate must match the announced fingerprint for the peer to
  connect, so a spoof cannot complete a link.
- Rate/size limits: 1200-byte packets, schema validation, expiry; malformed
  or mismatched-protocol announcements are ignored.
- Firewall: requires inbound **UDP 8767** on each device (documented in the
  runbook and the Windows helper script). No router changes.

## Tests
- Encode/parse round-trip; malformed JSON, wrong app tag, bad port,
  bad fingerprint, protocol mismatch rejected.
- Dedupe by station id, TTL expiry, bounded snapshot.
- Two-process: a crafted announcement sent to a running instance appears in
  its snapshot; its own station id is ignored.
- Full regression.

## Rollback
Remove the discovery module/transport and the UI block; peer configuration
and the control link are unaffected. No persisted discovery data exists.

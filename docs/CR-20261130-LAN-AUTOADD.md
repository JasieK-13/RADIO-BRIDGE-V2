# CR-20261130-lan-autoadd — automatic add and challenge for discovered LAN peers

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)**.
Amends: CR-20261130-lan-discovery (which required an explicit Add click).

## Original decision
Discovered peers were listed with an **Add peer** button; no auto-connect or
auto-trust (CR-20261130-lan-discovery).

## Reason
Owner wants zero-click operation: a discovered peer should be added and
challenged automatically.

## Scope
- On receiving a valid LAN announcement (same protocol version, valid schema)
  from a station that is not already configured (matched by station id,
  fingerprint or host:port), the node **auto-adds** it as a peer:
  name = announced name, host = announcement source address, port = announced
  control port, fingerprint = announced fingerprint (pinned), `verified:false`.
- The link manager then dials and runs the normal TLS + challenge-response
  handshake automatically — "challenged", not trusted blindly.
- LAN only: this path exists only for discovery announcements, which are only
  received on the private LAN. No WAN/public address can arrive this way
  (public bind/peer validation is unchanged).
- Bounds: the existing 20-peer cap applies; duplicates are skipped; a peer
  removed by the operator is not re-added automatically during the same run
  (in-memory suppression per station id).
- Fingerprint pinning means a spoofed announcement can at worst cause a failed
  connection (the TLS certificate must match the announced pin); it cannot
  impersonate another station.
- `verified` stays false until the operator presses Verify fingerprint; auto-add
  does not assert identity trust.

## Tests
- Discovery integration test updated: a valid announcement creates a peer
  automatically (offline until reachable), while the node's own announcement is
  ignored; duplicate announcements do not create duplicates.
- Full regression; LAN two-device behaviour recorded in the journal.

## Rollback
Delete `_maybe_auto_add` and the call in `on_discovery_packet`; discovery then
falls back to the explicit Add flow of CR-20261130-lan-discovery. No schema or
persistence migration is required.

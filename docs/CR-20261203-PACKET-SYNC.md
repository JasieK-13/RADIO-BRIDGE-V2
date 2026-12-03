# CR-20261203-packet-sync — pin-conflict refusal and durable presence

Date: 2026-12-03. Status: **in progress** (owner request, issue #23).

Affected master IDs: **N01** (stable identities, authenticated transport),
**N02** (heartbeat, offline status, reconnect).

## Scope of this slice

1. **Refuse pinned-fingerprint conflicts on inbound links (N01).**
   The outbound path already refuses a certificate that does not match the
   configured pin (`fingerprint_mismatch`). Inbound had no equivalent: a peer
   whose station id or address matched an existing pin, but presenting a
   different certificate, was adopted as a *new* unverified peer (silent
   re-pin at the same place). Now it is refused with `pin_conflict`, the
   existing peer is marked `blocked`, and a `NETWORK` event is raised.

2. **Durable presence timestamps (N02).**
   - `since` is recorded (UTC ISO) when a link is established.
   - `last_seen_at` is recorded when the link closes.
   - Both are persisted in the peer record and surfaced in `/api/v1/status`,
     so after a restart the operator sees when each peer was last connected
     instead of a blank row.

## Deliberately not in this slice

- Opt-in sharing of peer lists / location (needs the consent model reviewed
  before code; tracked in #23).
- Presence gossip between stations (advertisement currently lists reachable
  stations, not per-peer presence).
- UI changes; the extra fields are additive.

## Behaviour

| Situation | Before | Now |
|---|---|---|
| Inbound, same station id, different pin | adopted as a new unverified peer | refused (`pin_conflict`), pin owner marked `blocked`, event logged |
| Inbound, unpinned peer, same address | TOFU adopt | unchanged (TOFU) |
| Peer connects | `status=connected` | also `since` set and persisted |
| Peer disconnects | `status=offline` | also `last_seen_at` set and persisted |
| Restart | offline peers show no timestamps | `since` / `last_seen_at` restored from the store |

## Tests

`tests/test_packet_sync.py`: pin conflict matrix (same station, different
station, matching pin, unpinned, disabled, address fallback without an id) and
the presence-field persistence round-trip. Full suite: **101 passed** on
Windows, Python 3.14.10.

One pre-existing test (`test_peer_text_message_roundtrip`) failed once in a
full run and passed on re-run and in the suite afterwards — timing-dependent,
not touched by this change; recorded here rather than hidden.

## Rollback

Revert the commit. Older code ignores the extra `since` / `last_seen_at` peer
fields, so no data migration is needed.

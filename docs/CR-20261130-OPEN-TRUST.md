# CR-20261130-open-trust - open public peers and TOFU inbound peers

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)**. Branch:
`feature/network-net1`. Not merged.

Affected master IDs: N00/N01 trial transport only.

## Owner request
"make it so our versions don't have the artificial limitation you set them for
easier testing and make it so we still connect to unknown fingerprint, just flag
them as unknown/untrusted".

## What changes
1. **Public peer hosts are allowed by default.** The "needs the WAN security
   review" refusal is removed from the normal path. `--allow-public-peers` is
   kept as an accepted no-op so existing command lines do not break. The gate
   code remains reachable through `allow_public_peers=False`
   (`create_app(..., allow_public_peers=False)` or
   `gateway.allow_public_peers = False`) for tests and for any future build that
   wants it back.
2. **Inbound peers with no pinned fingerprint are adopted instead of refused.**
   The client still has to complete the TLS handshake and the challenge-response
   signature, so the key is proven before anything is pinned (TOFU, not blind
   trust). The new record is:
   - `verified: false` - shown as **unverified** in Server / Peers;
   - `inbound_only: true` - the app never dials that address back, so an
     inbound contact cannot turn into a scan or a retry loop;
   - `remote_id` set to the announced station id, `auto: true`.
   A `NETWORK` event records the adoption. The 20-peer cap is unchanged; a new
   unknown peer beyond it is refused with `peer_limit`.

## Why
Two-device testing across LAN, overlay and WAN kept failing on first contact:
the dialing side needed a flag to type a public address, and the receiving side
refused every fingerprint it had not been told about in advance. For a
development build the friction outweighed the assurance it bought, and the
operator can already see and remove peers.

## Security impact
- An unauthenticated party who can reach the peer control port can now complete
  a handshake, appear in the peer list as **unverified**, and exchange text
  frames. Previously the connection was refused unless the fingerprint was
  already configured.
- No RF, no remote commands, no media, no relay. Capabilities are unchanged
  (`control_v1`); the message path is still the temporary text smoke feature.
- Framing limits, validation, sequence dedup, rate limiting, heartbeat and the
  duplicate-link rule are unchanged.
- The peer list is capped at 20; adopted peers cannot cause outbound traffic.
- The UI must keep showing the verified/unverified state; nothing is ever
  marked verified automatically.

## Residual risk and guidance
- Treat text from an unverified peer as untrusted and confirm fingerprints out
  of band before relying on it.
- Remove unknown rows after testing; removal also suppresses LAN auto-add for
  the rest of the run.
- The listener is still TLS-pinned on our side and never binds a public address
  directly; exposure depends on the operator's router mapping (`--wan-direct`).

## Tests
- Public peer accepted by default through the action API and the gateway.
- `allow_public_peers=False` still refuses with a message naming the flag.
- Two in-process managers: the dialer has a peer record, the listener has none;
  the listener adopts the connection, pins the dialer's proven fingerprint,
  marks it unverified and inbound-only, and does not dial it back.
- Full suite: 88 passed on Windows 11 / Python 3.14.10.

## Rollback
Set `gateway.allow_public_peers = False` and restore the `unknown_peer` refusal
in `LinkManager._handle_inbound` (single guard); delete adopted peer rows. No
schema or protocol change, so no migration is needed.

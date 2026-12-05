# Architecture and planned structure (2026-12-03)

This is the working structural picture for the current trial. It records what
exists, what is planned, and where the pieces live. Older proposals are
superseded where they conflict; see [HANDOVER](HANDOVER.md) and
[MASTER-PLAN](MASTER-PLAN.md).

## Local native gateway branch

The [armed gateway change record](CR-20261205-ARMED-GATEWAY.md) describes the
local A01/A02 and G04 work. A station can explicitly arm audio capture with
software squelch or IP playback for one verified direct peer. A device worker
handles PCM, resampling and bounded handoff. The existing voice broker owns
the exclusive session on the server loop. The Audio tab writes validated
device selections to the existing settings store. Arming is kept in memory
and expires on shutdown or fault. Physical RF output stays disabled.

## Stations

| Role | Where | Notes |
|---|---|---|
| Real station | operator PC (Windows) | runs from source or the packaged exe |
| Real station | second PC | same build, own data directory |
| VPS hub | Oracle Always Free, `universal-box` | public control port and STUN |
| Optional VPS | Oracle Always Free | second path for relay tests |

Each station has its own data directory (`RADIO_BRIDGE_DATA_DIR`) and therefore
its own TLS identity, peer pins and settings. Ports are per station; the control
port auto-selects the next free port when the configured one is busy.

## Identity and trust

- Per-instance RSA key + self-signed certificate, generated on first start.
- The SHA-256 of the DER certificate is the pin operators exchange.
- Outbound links refuse a certificate that does not match the pin.
- Inbound links that present a different certificate for a pinned station id are
  refused (`pin_conflict`); the peer is marked `blocked` and an event is logged.
- Unverified peers are adopted on first contact (TOFU) and shown as unverified;
  they cannot receive shared locations.

## Presence

- Peer records persist `since` (link established) and `last_seen_at` (link
  dropped), so a restart does not erase when each peer was last reachable.
- Runtime `last_seen` (seconds) comes from traffic while connected.
- Statuses: `connected`, `connecting`, `offline`, `disabled`, `refused`, `blocked`.

## Sharing (issue #23)

- **Location**: opt-in master switch plus an explicit per-peer tick, both off by
  default. Shared position is coarsened
  to a grid of `shareAccuracyM` (default 10 km), sent as a `LOCATION` frame,
  accepted only from verified peers, per-peer revocable, expires after 900 s.
  The map draws a shaded area with no point marker.
- **Peer list**: the `STATIONS` advertisement tells connected peers which stations a
  hub can reach (id + name, no addresses). Off by default, only for verified
  peers, per-peer revocable with `set_peer_share_peers`; a change re-advertises
  immediately.
- **Not yet implemented**: multi-hop sharing through a relay, per-field consent,
  and a UI that lists exactly what each peer can see.

## End-to-end relay encryption (issue #24)

- Sealing core exists on `feature/e2e-relay`: RSA-OAEP + AES-256-GCM envelope,
  sender certificate inside, signature over `to|from|key|nonce|body`, receiver
  checks the pinned fingerprint before decrypting.
- Missing before this can be used through a hub: certificate distribution for
  third-party stations, a `sealed` field on `MSG`, relay opt-out flags in the
  handshake, and voice framing. The trust decision about advertised certificates
  is the blocker.

## Deployment tooling

- `universal-box` is a **separate repository** (not in Radio Bridge): cloud-init,
  OCI provisioning, the SSH hardening guard and the optional MeshCentral agent.
- The box clones `develop` and runs the app as a systemd service; the dashboard
  stays on loopback and is reached through an SSH tunnel.
- RF output remains disabled everywhere; no transmission path exists.

## Boundaries

- Frontend is plain HTML/CSS/JS and provider-driven; it has no radio-engine imports.
- Core networking lives in `src/radio_bridge/net/`; protocol frames are pure
  functions with validation and unit tests.
- Operational docs and test evidence stay in this repository; personal or
  infrastructure secrets stay out (`dist/`, `box.toml`, `~/.oci`, `~/.ssh`).

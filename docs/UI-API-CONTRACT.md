# UI adapter contract (draft)

The UI consumes a provider with asynchronous getState(), subscribe(listener) returning unsubscribe, and dispatch(action, payload). Simulation provider is the only implementation in the current prototype. Future provider translates requests into versioned API calls and WebSocket updates. No radio engine imports in frontend.

State snapshot: station {id,name}, mode ("simulation" or "live"), receiver {state,backend}, transmitter {state,enabled}, network {state,peers}, events [{id,kind,time,text}], settings {stationName, autoLocation {enabled, interval_minutes}}, messages [{from,text,time}], positions [{radio,latitude,longitude,time}], stations [{id,name,latitude?,longitude?,source,accuracy_m?,updated_at?}], links [{from,to,distance_km,bearing_deg,path}]. The station list is user-managed and starts empty; no coordinates are seeded or committed to the repository — positions persist only in the local SQLite runtime directory. Actions: add_station, remove_station, set_station_position, set_auto_location (device location is opt-in via browser permission).

Proposed HTTP: GET /api/v1/status, GET /api/v1/events, GET /api/v1/settings, PATCH /api/v1/settings, WS /api/v1/updates. Server-side validation, revisioning, authorization and safety checks required. Live PTT and RF configuration intentionally not part of this UI sprint. Simulation actions must never be routed to hardware. Future live mode separate explicit configuration and authorization. Exact live event schema subject to decoder verification.

UI receives immutable snapshots; backend owns truth. Browser reload or closing must not change radio state. No GPS/voice recording by default; no sensitive payloads in generic logs.

## 2026-11-30 — Messaging and toolbar refinement
Owner wants minimal demo labels, visible Tools / Messages / Commands / Settings and station message composition. Prominent toolbar and inbox/outbox with local mock compose now implemented; compact simulation status and illustrative-map label remain for clarity. IP text, FM spoken announcements and actual DMR SMS are separate transports; only the first two are intended for the existing analogue-output architecture, subject to implementation and RF authorization. Actual send controls disabled; no live delivery. See [messaging design](MESSAGING-DESIGN.md).
Mock state now includes outbox [{id,to,text,time,status}], with compose_message action saving only local test drafts. Live messaging endpoint and acknowledgment contract deferred until core network implementation.

## V0.1.0 implementation — 2026-11-30
Foundation code committed on develop: Python 3.11+ package, FastAPI local-only API, SQLite settings/station ID/synthetic history and test drafts, simulated RX/fault state, rotating application log, Windows/Linux setup and launch scripts, HTTP provider with polling/reconnect, initial automated tests and CI matrix. Approved UI retained. Use setup/start scripts rather than a static HTTP server. Actual API GET /api/v1/status and POST /api/v1/actions; one-second polling for now, WebSocket later. See [installation and acceptance tests](FOUNDATION-TEST.md). Tests written but no execution result confirmed from GitHub yet. Owner PC and actual browser testing pending. RF output disabled, no actual network messages, decoder or mapping backend. Main unchanged.

## 2026-12-03 — Network state, presence and location sharing

Status block additions (GET `/api/v1/status`):

- `settings.locationSharing` (bool), `settings.shareAccuracyM` (metres, default **10000**).
- `network.shared_stations` — locations shared by peers:
  `{id, name, latitude, longitude, accuracy_m, source:"shared", updated_at}`.
  Entries expire after **900 s** without a refresh and are ignored from unverified peers.
- `network.peers[]` additions: `share_location` (bool, per peer, default false — explicit opt-in),
  `share_peers` (bool, per peer, default false, verified peers only),
  `since` (ISO when the link came up), `last_seen_at` (ISO when it dropped),
  `last_seen` (seconds since last traffic while connected).
- `link` (`direct`/null) and `hops` (0 for a direct link); relayed stations appear
  under `network.via` with `link: "relayed"`, `hops: 1`.
- Peer `status` values now include `refused` (pin/version/identity) and `blocked`
  (pinned fingerprint changed on an inbound link).

Actions (POST `/api/v1/actions`):

| Action | Payload | Effect |
|---|---|---|
| `set_location_sharing` | `{enabled: bool}` | Master switch; off by default |
| `set_share_accuracy` | `{metres: 10..100000}` | Coarsening radius for shared positions |
| `set_peer_share_location` | `{peer_id, enabled: bool}` | Per-peer revoke/grant of location |
| `set_peer_share_peers` | `{peer_id, enabled: bool}` | Per-peer revoke/grant of the peer-list advertisement |
| `set_station_position` | `{station_id, latitude, longitude, source, accuracy_m?}` | Also republishes when sharing is on |

Peer link frames: existing `HELLO/CHALLENGE/AUTH/HELLO_ACK/PING/PONG/MSG/STATIONS/UDP_INFO/VOICE/ERROR`,
plus:

```json
{"type":"LOCATION","seq":7,"session":"…","station_id":"LOCAL-xxxxxxxx","name":"universal-box",
 "latitude":51.47,"longitude":-0.14,"accuracy_m":10000}
```

Validation: latitude ±90, longitude ±180, `accuracy_m` 0–100000 (numbers only, no booleans),
printable station id/name within the protocol limits. A link may only claim **its own**
remote station id. Locations are accepted only from **verified** peers.

Planned frame (issue #24, not implemented): `SEALED` envelope, `{to, from, key, nonce, body, cert, sig}`
— RSA-OAEP + AES-256-GCM, forwarded by `to` without decryption.

Privacy model: the shared point is snapped to a grid of `shareAccuracyM` (longitude scaled by
cos(latitude)); the map draws a shaded area, never a point marker; sending is opt-in, verified-only,
per-peer revocable, and stops when the switch is off.

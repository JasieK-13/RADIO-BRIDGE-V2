# Changelog

## 2026-11-30 — NET-0/1 early local control connectivity (feature/network-net1, not merged)
- New `net/` package behind CR-20261130-network-first: per-instance runtime TLS identity (`cryptography` 50.0.2, owner-approved 2026-11-30), loopback-only listener disabled unless `--net-port` is given, fingerprint pinning with TOFU, SSH-style challenge-response client authentication (RSA-PSS over a fresh server nonce), bounded JSON protocol (4-byte big-endian framing, 64 KiB maximum, schema validation, sequence dedup, 40 messages/10 s inbound rate limit, 64-message drop-oldest queue), 5 s heartbeat with OFFLINE after 3 missed intervals, and exponential reconnect (2 s → 60 s, jittered).
- Peer management actions (`add_peer`/`remove_peer`/`set_peer_enabled`/`verify_peer`) persisted in SQLite with loopback-only host validation; live peer status (connected/connecting/offline/refused, latency, last seen, remote station id) in the snapshot, the Station network panel, Settings → Network peers, and a NETWORK event filter. RF remains disabled; no media, NAT, discovery, relay or remote commands.
- Locally: 73 tests passed (59 existing + 14 new — protocol bounds, pinning/signature tamper, peer validation, two-process connect/reconnect, version/fingerprint refusal, garbage and oversized input). Windows/Python 3.14.10; `node --check` not run locally (Node unavailable; CI covers all four JS files).
- **Temporary test messaging** (CR-20261130-peer-text-smoke, owner-requested): text-only `MSG` frames over the authenticated link, connected peers only, inbox/outbox records with an explicit "test; no receipt" status, no retries or offline queueing. Not D02 — D02 remains unchecked. Tests extended (schema limits, A→B/B→A round-trip, offline refusal).
- **UI**: dedicated **Server / Peers** tab (server state and control port, local TLS fingerprint with copy, peer list with verify/enable/remove, add-peer form, and a clear note listing planned-but-unimplemented network settings); the Station network panel links to it; Settings now shows station identity and network summary alongside the existing name/position/device-location settings.
- **Fix**: the one-second dashboard re-render no longer resets the caret to the start of a focused text field — text and selection (including the peer-message box) are preserved across renders.
- **Private LAN trial support** (CR-20261130-lan-binding, owner-requested): `--net-bind ADDR` (default `127.0.0.1`) accepts loopback, private LAN and explicit `0.0.0.0`; public addresses are refused. Peer hosts likewise accept loopback/private LAN. The UI shows the bind address. No UPnP/NAT traversal/discovery/relay.
- **WAN scaffolding** (CR-20261130-wan-scaffold, owner-requested): the snapshot and Server / Peers tab describe the planned WAN capabilities (public binding, NAT traversal, discovery, relay, data saver, IP family) as **disabled**; no WAN code path exists and nothing can be switched on.
- **LAN auto-discovery** (CR-20261130-lan-discovery, owner-requested): when the peer listener is bound to a private LAN address, instances announce on UDP 8767 and appear in **Server / Peers → Discovered on LAN**; the announced TLS fingerprint becomes the pin and TLS verifies it. Entries expire after 20 s. Requires inbound UDP 8767 in each firewall.
- **Auto-add and challenge** (CR-20261130-lan-autoadd, owner-requested): discovered LAN peers are added automatically with the announced fingerprint pinned, then the normal TLS + challenge-response handshake runs without an operator click. `verified` remains false until the operator confirms; remove a peer to suppress re-adding it for the session. LAN-only; the 20-peer cap applies.

## 0.1.0 — in development
- Approved classic map-first UI, simulation provider and persistent backend provider.
- Python FastAPI loopback API, SQLite simulation storage, safe simulated receiver state, Windows/Linux launchers, test suite and CI workflow.
- No real RF, decoder, networking, mapping calculations or message delivery.
- Verification pending; not a stable release.

## 2026-11-30 — Map M1: live synthetic map (feature branch, not merged)
- Station list is now fully user-managed (owner request): no seeded sample data anywhere; Settings gains add/remove station with name + coordinates; links and message recipients derive from configured stations; compose validates against the station list. Nothing location-related is committed to the repository — positions exist only in the local SQLite runtime directory (gitignored), generated/edited at runtime. CR-20261130-user-stations.
- Added `mapping/geodesy.py` (stdlib-only haversine distance, initial bearing, great-circle interpolation) with 15 unit tests.
- Backend: persisted station positions in SQLite, validated `set_station_position` action, `stations`/`links` (distance, bearing, path) in the status snapshot; 13 new map API tests.
- Opt-in device location: "Use device location" button requests browser geolocation and stores source "device" with accuracy (metres) and updated-at; validated backend-side (6 more tests). CR-20261130-device-location.
- Automatic location probing: persisted `auto_location` setting (default off, 1–60 min interval), validated `set_auto_location` action, timer-driven probes that skip unchanged fixes and disable on permission denial (8 more tests).
- Frontend: `map.js` replaces the static schematic with a Leaflet/OpenStreetMap basemap, geodesic link paths, GPS markers/trail, layer toggles and an offline SVG fallback. Loaded from unpkg CDN with SRI; no vendored files. CR-20261130-leaflet-cdn. Position editor moved to the Settings panel (owner request).
- Locally: full suite 58 passed on Windows/Python 3.14.10. `node --check` not run locally (Node unavailable on this machine); browser permission prompt and real-device acceptance pending. RF unaffected.

## 2026-11-30 — Local tests and receiver preparation
8 Python tests passed in Linux using hash-verified backend/test source. Added read-only executable discovery, direct-child process supervisor and local diagnostics API. No decoder installed/started or hardware accessed. Full browser, installer, Windows and CI verification pending. See [receiver preparation](docs/RECEIVER-PREPARATION.md). No change to approved UI or feature roadmap.

## 2026-11-30 — Normalized receive pipeline
Added typed synthetic events, initial decoder adapter, mock source and receiver state reducer integrated with gateway storage. Seven isolated Linux tests passed against hash-verified event/mock/reducer modules; full updated repository suite and PC tests pending. No real decoder or PCM/RF yet. See [receive pipeline](docs/RECEIVE-PIPELINE.md). Next: synthetic PCM and bounded audio buffering. All approved features retained.

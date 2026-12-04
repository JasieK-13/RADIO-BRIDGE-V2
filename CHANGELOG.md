# Changelog

## Live Operational Network Map — independent phases, proposed

- Plots verified direct peers with authorised, coarse shared areas in Leaflet and the offline SVG. Direct links and stored geographic references have separate styles and layer controls.
- Adds live station details and a movable Network Monitor with station search, filters and bounded local connection and IP text activity. Existing RX, TX and inferred shapes use consistent, labelled demonstration distances.
- Reserves drawing space in narrow SVG layouts, separates direct and reference strokes, hides shared locations until their current-link origin is clear, and uses recorded message labels in the Network Monitor.
- Reuses rendered layers while their geometry and appearance stay the same. See the [approved scope](docs/CR-20261204-LIVE-NETWORK-MAP.md) for verification and remaining networking work.

## 2026-12-03 — Verified-only, per-peer location sharing with expiry (#23)
- `LOCATION` frames are sent only to **verified** peers and accepted only from them; each peer must be explicitly ticked (`set_peer_share_location`, default off).
- Shared locations expire after 900 s without a refresh.
- Coarsening default is 10 km (variable 10–100000 m); the map draws a shaded area with no point marker.
- Inbound pin conflicts are refused (`pin_conflict`) and peer presence (`since`, `last_seen_at`) persists across restarts (rebased packet-sync slice).
- API/status additions documented in `docs/UI-API-CONTRACT.md`; station/role structure in `docs/ARCH-STRUCTURE.md`.
- Tests: location policy, expiry, pin conflicts and presence covered by unit tests; full suite run below.

## 2026-12-03 — Packet sync: pin-conflict refusal and durable presence (#23)
- Inbound links presenting a different certificate for a peer with a pinned station id are refused (`pin_conflict`) instead of being adopted as a new peer; the existing peer is marked `blocked` and an event is logged. The outbound path already refused a pin mismatch.
- Peer records now persist `since` (link established) and `last_seen_at` (link closed), and `/api/v1/status` exposes them, so presence survives a restart.
- Opt-in sharing of peer lists/location is separate; this slice is identities and presence only.
- Tests: 101 passed, including the new `tests/test_packet_sync.py`.

## 2026-12-01 — Password gate for the download page (CR-20261201-download-password)
- Port 5544 is now served by `packaging/lan-download-server.py` on the host instead of the `rb-download` container: Docker's published ports rewrite the client address to the bridge gateway, so the LAN/WAN distinction would be lost inside a container.
- HTTP Basic is required only for clients outside loopback/LAN/link-local/Tailscale; the trusted ranges can be replaced with `--trusted-cidr`, and `--no-auth` turns the gate off. The password comes from `--password` or `RADIO_BRIDGE_DOWNLOAD_PASSWORD`, otherwise one is generated per run and printed.
- The app-side dashboard gate trialled earlier was reverted at the owner's request; the dashboard stays loopback-only and `--web-host`/`--web-password` do not exist.
- `packaging/linux/build-container.sh` smoke test now polls the status endpoint for up to 30 s instead of a fixed 6 s sleep; the fixed sleep failed once when startup took longer in the container.
- Tests: app suite **106 passed** (Windows, Python 3.14.10). Download server: no credentials → 401 with a Basic challenge, correct password → 200, wrong password → 401, trusted loopback → 200; live service on 5544 answered 200 from both `127.0.0.1` and `192.168.1.45`.
- Owner approved exposing port 5544 **with** the password gate; the page was closed briefly while that was clarified and is now mapped again (24 h lease). Builds and the generated page stay under `dist/`, which is git-ignored.
- Limits: cleartext Basic over HTTP, one shared password, no lockout. The UPnP mapping still publishes port 5544.

## 2026-12-01 — Networking on by default (owner request)
- Defaults are now the previously recommended command line: `--net-port 8766`, `--net-bind 0.0.0.0`, UPnP mapping attempted, STUN lookup, and the UDP path probe. `--no-net`, `--no-upnp`, `--no-stun` and `--no-udp-path` opt out; `--wan-direct` remains as a forced alias.
- Launching the app is enough to appear on the LAN, be reachable when the router allows it, and probe a direct UDP path.
- Test fixture now passes explicit loopback/no-UPnP/no-UDP flags so tests stay isolated. 94 passed.

## 2026-11-30 — UDP hole-punch probe (concept, feature/network-net1)
- New `--udp-path`: binds a UDP socket, STUN-discovers its public endpoint on that socket, exchanges endpoint + one-time token in a `UDP_INFO` frame over the authenticated TCP link, and probes both ways. Only datagrams carrying the published token are accepted; only probe/reply traffic is exchanged.
- Status per peer: `udp {state, rtt_ms, addr}`; `NETWORK` event when a path opens. No private data, no control frames, no media.
- This is a proof of concept for NAT traversal; the real transport still needs the `aioice` + DTLS change record and owner approval.
- Tests: 94 passed, including two endpoints opening a path on loopback and wrong-token rejection.

## 2026-11-30 — Multi-hop relay with loop guard (feature/network-net1, not merged)
- Relaying is not hub-only: any station forwards a message addressed to a station it has a link to, up to 3 hops (`MAX_RELAY_HOPS`). Each station remembers recently relayed message ids, so a frame cannot loop when links form a ring.
- Protocol validation accepts hop counts up to the limit; `hops` still starts at 0 on the origin.
- Tests: 92 passed, including hop-limit validation at the boundary.

## 2026-11-30 — Reachable-by-default stations (feature/network-net1, not merged)
- UPnP mapping is attempted by default when the listener binds a LAN address; `--no-upnp` opts out, `--wan-direct` forces it. Reachable stations publish their endpoint, the hub advertises it, and peers auto-dial them, so direct links form without router configuration on the other side.
- Failure is non-fatal: without an IGD the station stays dial-only and the hub relay carries its messages.
- Security note: a non-loopback listener is now exposed on the LAN router by default; operators who do not want that must pass `--no-upnp`.

## 2026-11-30 — Protocol v2: hub relay and station advertisement (CR-20261130-relay-advertise, feature/network-net1, not merged)
- New `STATIONS` frame: a hub advertises the other stations it can reach, sent whenever a link is established or lost (max 20 entries).
- `MSG` gained optional `to`, `hops`, `origin` and `origin_name`; a hub forwards one hop to the addressed station and refuses to forward again, so relay cannot loop. The receiver records the true origin and marks the transport `peer relay (test)`.
- Protocol version is now **2**. Older clients (v1) are refused with `version_mismatch` rather than closing on an unknown frame.
- UI: the peer message selector lists connected peers plus `(via hub)` stations and sends the addressed frame through the hub link.
- Not end-to-end encrypted: the hub sees relayed text. One hop only, no store-and-forward, no offline queue, no arbitrary forwarding.
- STUN: coturn remains the self-hosted server and UDP 3478 is mapped through UPnP again (2 h lease); the app still performs its own lookup at startup.
- Tests: **92 passed** (Windows 11, Python 3.14.10), including an in-process hub + two stations where B relays `to=C` and C receives it with B as the origin.
- Clients must be rebuilt for v2; otherwise they will be refused by a v2 host.

## 2026-11-30 — STUN on every networked client + Windows client build (feature/network-net1, not merged)
- STUN now runs automatically whenever `--net-port` is given, in a background task, and no longer requires `--wan-direct`. `--no-stun` disables it; `--stun-host`/`--stun-port` select the server. `--wan-direct` is now only the UPnP mapping switch.
- The result still appears in Server / Peers (hidden until the lookup finishes, so the UI is not delayed) and in the log.
- New `packaging/windows/build.ps1` (PyInstaller 6.22.3, same flags as the Linux container build) produces `dist/radio-bridge-windows.exe`. Smoke test: 26.2 MB exe, startup with `--net-port` reported `Full Cone` and the public UDP endpoint.
- Tests: **90 passed** locally (Windows 11, Python 3.14.10); new coverage asserts the startup lookup runs with the default server and that it is skipped when STUN is disabled.
- Artefacts: rebuilt Linux AppImage/deb/tarball and the Windows exe are published on the LAN download page with checksums in the journal.

## 2026-11-30 — Open peer trust for development builds (CR-20261130-open-trust, feature/network-net1, not merged)
- Public peer hosts are allowed by default: the "WAN security review" refusal is gone from the normal path and `--allow-public-peers` is a no-op kept for compatibility. The gate stays reachable via `allow_public_peers=False` for tests or a future build.
- Inbound connections with no pinned fingerprint are no longer refused. After the TLS handshake and challenge-response signature prove the key, the peer is adopted (TOFU), pinned, marked **unverified** and `inbound_only` so it is never dialled back; a `NETWORK` event records it. The 20-peer cap still applies (`peer_limit` beyond it).
- UI: the peers tab no longer claims public peers need a flag; the stale "WAN capabilities (disabled) / no WAN code runs" block is replaced with an accurate list of what exists (UPnP, STUN, public peers) and what does not (relay, ICE, directory server).
- Security note: an unverified peer can now exchange text frames without prior configuration. No RF, commands, media or relay; verification stays manual and is displayed per peer. See the change record for residual risk and rollback.
- Tests: **88 passed** locally (Windows 11, Python 3.14.10), including an in-process pair where the listener has no record of the dialer.
- Owner also asked to close UPnP while this work runs: the trial instance was stopped and the mappings for TCP 8766, UDP/TCP 3478 and UDP 49160-49170 were deleted (verified `NoSuchEntryInArray`), so nothing is exposed.

## 2026-11-30 — STUN server selection and RFC 5389 fallback (feature/network-net1, not merged)
- `--stun-host` / `--stun-port` choose the STUN server used by `--wan-direct`; the default remains `stun.l.google.com:19302`. The chosen server is reported in `network.stun.server`.
- pystun3 (RFC 3489) cannot classify NAT behaviour against coturn, which ignores its change-request probes and drops requests without the RFC 5389 magic cookie. A minimal RFC 5389 binding request now supplies the external IP/port in that case, labelled `Unknown (binding only; server does not answer RFC 3489 tests)`. No new dependency; NAT-type labels still come only from pystun3.
- Verified against the local coturn instance: pystun reported "Blocked", the fallback returned a mapped endpoint. Note that a LAN client sees the Docker bridge address (`172.17.0.1`) because the published port SNATs the source; an internet client sees its real public endpoint.
- Tests: **86 passed** locally (Windows 11, Python 3.14.10). New: configured host/port reached pystun, a synthetic RFC 5389 server is parsed correctly, and the fallback replaces a "Blocked" result.
- Artefacts rebuilt after this change: AppImage `69c2c265e36c58c7018234c86b880449ef40f3b38bc78e2d6da6f53f5085c01f` (25.9 MB), .deb `f7baea2f5410883dc565e0f075d548a9c7bd993e0d4a81e755ecffcfa0d83924`, tarball `28195a85040fbe27752043a4eeacb260c1551a76acd0aa6ae33ce91dd0ee62b8`, binary `a9a3a535f2cd076d9ce40c1975732beff1403845a28ce4f53a96255150eab675`. The frozen binary lists `--stun-host`, `--stun-port` and `--allow-public-peers`; the LAN download page was regenerated.

## 2026-11-30 — `--allow-public-peers`: client-side WAN opt-in (feature/network-net1, not merged)
- The dialing side previously had to pass `--wan-direct`, which also asked its own router for a port mapping and ran a STUN lookup — unnecessary when only dialing out. New `--allow-public-peers` flag permits public peer hosts without mapping or STUN; `--wan-direct` still implies it, so existing command lines behave the same.
- The refusal message for a public host now names both flags instead of only mentioning a security review, and the Server / Peers hint text matches.
- Tests: **83 passed** locally (Windows 11, Python 3.14.10). New coverage: `create_app(..., allow_public_peers=True)` accepts a public peer over the action API, the default still returns 400, and the error text names `--allow-public-peers`.
- Nothing else changes: no public binding, no relay, no ICE; the listener and the security review boundary are untouched.
- Artefacts rebuilt from this commit: AppImage `e730f0f0fef56a19559d7b4c5bb15915852f5df9f8c00a934a886a20c62b1217`, .deb `771a7e727eee203da8df89da3624c172520e4bb0c08846ecd7d5f68f5ca1718e`, tarball `d247e3c22a90a2c4434bdd45d2551ee87a57a31ad2067b47a3420ab6f447c02b`, binary `81beaccb7e01e25697d0d95db07fc7912ac88167ab07cf77f90740deae069ec9`; the frozen binary lists the new flag.

## 2026-11-30 — UPnP WAN-direct fix and live router verification (feature/network-net1, not merged)
- Fixed two defects found while exercising `--wan-direct` against a router that does advertise an IGD. `upnpclient` marshals `DT_BOOL` arguments as strings, so `NewEnabled=True` raised `'bool' object has no attribute 'lower'` and the mapping failed silently; the value is now `"1"`. The success log in `LinkManager._start_wan_direct` referenced a non-existent `self.local_ip` and aborted application startup immediately after a successful mapping (which had then been rolled back); it now uses the mapper's local address.
- Verified on the owner's Vodafone PowerHub: the IGD is discovered (`WANIPConnection`), the TCP control port is mapped to this PC, the external endpoint is reported in the snapshot/UI, and lease renewal/removal is active for the running instance. STUN reports Full Cone with a public UDP endpoint.
- This corrects the earlier notes in this file that the router has no IGD and that mapping was untested there: UPnP was disabled in the router's web UI during the first attempt. Once enabled, mapping succeeded on the first try after the marshalling fix.
- The self-hosted coturn service was additionally exposed with one-hour manual UPnP mappings (UDP/TCP 3478 and UDP 49160–49170). Those mappings are not renewed by the application and expire; the TURN exposure warning in `docs/WAN-TURN-SETUP.md` stands.
- Rebuilt artefacts from the same source as the 82-test run: binary `de4627ff69fb99ea4112c7252d9f2fa3a5187bf201926f3f49c288b04d359b9e`, `.deb` `112c1a193ea2915e8f6272874e3b4e5933ab6db9bf7f1c9feb3364a5538b787e`, AppImage `46aacefb20fc0f3deae2f3214a5ff87301da1ad2e0455d8159ed4f082e4560d5`, tarball `0adfe6ac257dd6431c9f47045cc0e103db057a75d8994779465e7995ba1a33eb`. The download page was regenerated with these checksums. These supersede the `e851b35a`/`112ea9da`/`c621811d`/`c4540c62` artefacts.
- Still pending: inbound connection from a second network (the same-LAN hairpin test fails as expected), field behaviour across DHCP/lease renewal, per-peer fingerprint confirmation, and merge review. RF and audio remain untouched.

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
- **Private overlay support** (CR-20261130-overlay-addresses, owner-requested): `100.64.0.0/10` (Tailscale) is accepted alongside loopback/RFC1918 for `--net-bind` and peer hosts; WireGuard `10.x` already worked. This enables a WAN control-link trial over a private overlay with manual peer entry — no NAT traversal, rendezvous, relay or public ports. See `docs/WAN-OVERLAY-TRIAL.md`.
- **WAN direct, opt-in** (CR-20261130-wan-direct-upnp, owner-requested "try WAN traversal"): `--wan-direct` attempts a UPnP IGD mapping of **only the control port** (one-hour lease, renewed, removed on shutdown), allows public peer hosts only while enabled, and runs a STUN lookup for the public UDP endpoint/NAT type. No IGD was found on the current router, so mapping is untested there; STUN reported Full Cone NAT. TURN/ICE media relay remains design-only; UPnP and STUN can be used independently.
- **Self-hosted STUN/TURN (test service)**: coturn 4.x runs in Docker locally (`rb-coturn`) with long-term test credentials, realm `radio.bridge`, public-IP advertisement and relay range 49160–49170; local STUN binding verified. WAN reachability requires manual router forwards (UDP/TCP 3478, UDP 49160–49170) because the router has no UPnP IGD. Not part of the app build; see `docs/WAN-TURN-SETUP.md`. Advertising/directory server remains unimplemented (needs a public host and a change record).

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

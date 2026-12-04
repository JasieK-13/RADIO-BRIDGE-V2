# Project journal

## 2026-11-29 — Initial concept
**User idea:** use a Baofeng DM-32 and internet-linked RX/TX stations to communicate across arbitrary distances wherever local RF and internet permit. Leave a station in a car and walk away with a handheld. Support analogue first, then digital DMR predefined messages triggering analogue responses such as weather, and later maps, range circles and locations.

**Proposed approach:** build the RF-to-PC interface first, then a two-node FM bridge using an existing gateway engine, then add automated services, portable deployment, web UI, DMR and mapping.

**Decisions**
- Analogue voice is the first priority.
- Reuse available computers before buying SBCs.
- Treat all hardware and firmware choices as provisional.
- Keep FM and DMR paths separate until interoperability is tested.
- Fail-safe transmit behavior is an MVP requirement.

**Unresolved**
- Exact DM-32 model / firmware and connector capabilities.
- Appropriate licence and use case (amateur hobby versus licensed private/business communications).
- Number of spare radios, existing interface hardware, budget and target runtime.
- Engine and network topology choice.
- DMR SMS / GPS compatibility and potential firmware risks.

**Next action:** inventory equipment and verify the radio interface documentation, then build a simulated audio link.

## Future entries template
Date / goal / what was tried / results / decisions / blockers / next action.

Keep this journal factual; record measurements and completed tests separately from hypotheses.

## 2026-11-29 — V1 history and revised starting point
Owner reports a working predecessor: SDR RX (FM/DMR), PC DMR SMS parser, Telegram forwarding, predefined commands and recorded FM replies using a separate salvaged USB-powered AUX/VOX transmitter and initial activation beep. CMD only. No live inter-station voice bridge or GUI. The connected GitHub account did not expose the original shared repository. See [V1 baseline](V1-BASELINE.md). Revised decision: reuse SDR RX + separate TX initially; recover original software, then prototype live FM audio over IP with simulated inputs, followed by controlled lawful tests. VOX is temporary, reliable PTT remains a deployment goal.

## 2026-11-29 — Clean rebuild confirmed
Owner confirms RTL-SDR, SDR++ and original equipment still available. V1 source was messy and buggy; use only as optional reference. V1 also received radio GPS reports and forwarded them via Telegram to a separate unreliable mapping program. V2 will persist authorized GPS reports locally and show them directly on its dashboard. Target tidy transmitter enclosure with one upstream USB-A cable for audio/control, and power only if safely within measured port limits. See [clean rebuild plan](V2-CLEAN-REBUILD.md).

## Hybrid voice clarification
Owner confirms original TX was an unidentified inexpensive toy-style analogue radio. V2 should bridge clear DMR voice through decoded PCM and VoIP to remote analogue FM, in either direction, alongside FM-to-FM and existing DMR SMS/GPS services. No DMR RF encoding or encryption required initially. See [hybrid voice design](HYBRID-VOICE.md). TX hardware suitability and authorization remain unverified.

## 2026-11-30 — User-managed stations, no committed data (owner request)
Removed all seeded demo stations (DEMO-02/03) and every hardcoded coordinate from the source tree. The station list starts empty and is managed entirely at runtime: Settings adds/removes stations with name + coordinates, links and message recipients derive from the configured list, and the local station has no position until set (manually or by opt-in device fix). All position data lives only in the local SQLite runtime directory (gitignored) — GitHub stores only code, never any location data. Change record CR-20261130-user-stations. Tests: 58 passed locally (Windows, Python 3.14.10); existing runtime DB migrated to drop the legacy demo entries.

## 2026-11-30 — Map M1 automatic location probing (opt-in)
Added a persisted `auto_location` setting (default off, 1–60 minute interval) with a validated `set_auto_location` action and an "Automatically probe device location" checkbox in the map position editor. The enabling click carries the user gesture for the browser permission prompt; subsequent probes run on a timer, unchanged fixes (under ~15 m) are skipped, and permission denial disables the setting (fail-closed). Status shows probe interval and last device fix. Owner requested the whole position editor (manual entry, device location, auto-probe) move into the Settings panel rather than the map panel; map panel keeps basemap, layer toggles and link readouts. Tests: 57 passed locally (Windows, Python 3.14.10). Real permission-prompt behaviour needs on-device testing. See [mapping design](MAPPING-DESIGN.md).

## 2026-11-30 — Map M1 device location (opt-in)
Added a "Use device location" button to the map position editor: requests browser geolocation (permission prompt is the explicit consent step), applies the fix to the local station with source "device", stored accuracy in metres and an updated-at timestamp. Backend validates source ("manual"/"device") and accuracy (finite, non-negative). Tooltip and form show the applied estimate and its accuracy; device position is labelled as possibly differing from the gateway position and nothing is shared or transmitted. Tests: 49 passed locally (Windows, Python 3.14.10). Real permission-prompt and varied-device behaviour still needs on-device testing. See [mapping design](MAPPING-DESIGN.md).

## 2026-11-30 — Map M1 implemented (synthetic)
Created feature branch from develop: `mapping/geodesy.py` (pure-stdlib haversine distance, initial bearing, great-circle interpolation), backend station positions in SQLite (`set_station_position` action, validated), `stations`/`links` added to the status snapshot, and a new `map.js` replacing the static schematic: Leaflet/OSM basemap with geodesic links, GPS markers/trail, layer toggles and an offline SVG fallback. See [mapping design](MAPPING-DESIGN.md).

## V1 README supplied
Confirmed original decoder was DSD+; FMP24 launcher, event-file parsing, n8n webhooks, inbound ACKs, alias tracking, GPS/TMS/commands and JSONL logs were documented. Revised decoder priority: use existing DSD+ first, keep DSD-FME as alternative. No live audio payload in the event file; capture decoded audio separately. See [technical reference](V1-README-REFERENCE.md).

## 2026-11-30 — Design approved and UI sprint started
Owner approved browser-based UI, replaceable frontend, Windows and Linux compatibility, decoder chosen by tests, £0 initial budget and core-first priorities. While away from PC, review interface first. Created `develop` branch and mock-only responsive dashboard with eight sections, simulated RX/SMS/GPS/fault actions, logs and station rename. Frontend uses a separate provider interface to permit later HTTP/WebSocket adapter or native frontend. No RF output, actual backend or PC testing yet. See [UI design](UI-DESIGN.md) and [API contract](UI-API-CONTRACT.md).

## 2026-11-30 — Classic utility visual direction
Owner prefers a classic Windows-inspired utility, not a futuristic AI dashboard or excessively retro Windows 95 clone. Use a light grey workspace, restrained blue title strip, Tahoma/Segoe UI/Arial typography, square group boxes, lightly beveled buttons, compact horizontal tabs, white event tables, small status LEDs and a conventional status bar. No oversized KPI cards, gradients except subtle native-style button shading, decorative graphics or unnecessary animation. Desktop-first density with mobile-friendly tab scrolling and larger touch targets. Keep CSS/view separate from provider/API; no changes to the radio architecture. The simulation remains RF-disabled. Visual review and browser testing pending.

## 2026-11-30 — Single-page desktop workspace
Owner prefers all day-to-day operations on one PC page without crowding. Replace separate page tabs with a compact always-visible status strip, left column (receiver, transmitter, network), right column (scrollable/filterable event log, recent SMS and GPS reports), and collapsed in-place panels for simulation tools, map/coverage, commands and settings. Mobile stacks the columns without hiding functions. No artificial readings, no active RF output, no live map yet. Keep mock provider/API contract separate; preserve opened panels and filter across state updates. Aim for a common 1366x768 desktop workspace, subject to actual browser testing. Avoid adding a full-size map or spectrum to the main view until useful; optional expandable panels later. Browser/hardware testing pending.

## 2026-11-30 — Map promoted to core feature
Owner wants a permanent map with geodesic network links, automatic opt-in station positions/sharing, separate learning RX/TX coverage, GPS trails and cooperative estimates for participating radios. See [mapping design](MAPPING-DESIGN.md). Map now sits beside radio controls with layer toggles and full-width event log below. Mock geometry only: no true geographic coordinates, measured coverage, positioning or live routing yet. Map/voice are core product features; advanced mapping follows core voice milestones. No additional spending.

## 2026-11-30 — Messaging and toolbar refinement
Owner wants minimal demo labels, visible Tools / Messages / Commands / Settings and station message composition. Prominent toolbar and inbox/outbox with local mock compose now implemented; compact simulation status and illustrative-map label remain for clarity. IP text, FM spoken announcements and actual DMR SMS are separate transports; only the first two are intended for the existing analogue-output architecture, subject to implementation and RF authorization. Actual send controls disabled; no live delivery. See [messaging design](MESSAGING-DESIGN.md).

## 2026-11-30 — UI baseline approved
Owner explicitly approved the final classic Windows-inspired single-page workspace. Freeze the design direction: permanent large map, compact RX/TX/network panels, event log, prominent Tools / Messages / Commands / Settings controls, accessible inbox/outbox and composer, unobtrusive simulation notice when applicable. Preserve adaptive RX/TX coverage, geodesic links, opt-in station positioning/sharing, GPS trails and experimental consent-based cooperative estimates as documented in MAPPING-DESIGN.md; preserve messaging paths in MESSAGING-DESIGN.md. Minor usability fixes allowed; major layout changes require owner review. This is design approval, not acceptance testing of the existing static preview.

Next milestone: V0.1.0 working application foundation: Python package with portable config and runtime paths, local-only HTTP API, backend-owned simulated state, structured logs, SQLite persistence for settings and test events, HTTP provider for existing UI, Windows/Linux launch scripts, and automated tests. Keep physical TX disabled; no decoder downloads or RF hardware needed for this sprint. Validate clean startup, persisted settings, simulation actions, frontend reconnect, safe shutdown, and browser responsiveness before receiver/audio integration. Decoder candidates remain provisional. Main branch stays unchanged until review.

## V0.1.0 implementation — 2026-11-30
Foundation code committed on develop: Python 3.11+ package, FastAPI local-only API, SQLite settings/station ID/synthetic history and test drafts, simulated RX/fault state, rotating application log, Windows/Linux setup and launch scripts, HTTP provider with polling/reconnect, initial automated tests and CI matrix. Approved UI retained. Use setup/start scripts rather than a static HTTP server. Actual API GET /api/v1/status and POST /api/v1/actions; one-second polling for now, WebSocket later. See [installation and acceptance tests](FOUNDATION-TEST.md). Tests written but no execution result confirmed from GitHub yet. Owner PC and actual browser testing pending. RF output disabled, no actual network messages, decoder or mapping backend. Main unchanged.

## 2026-11-30 — Mobile stations and SSTV imaging
Owner requested phone/iPad station operation, SSTV decoding/uploads and configurable camera snapshots/transfers. Preserve all approved map, voice and messaging ideas. Add virtual station role via secure mobile browser first, native physical mobile hosting as later feasibility; add Images toolbar item with expandable gallery and capture settings. SSTV analog PCM decoding/encoding and private IP photo transfer are independent; camera automation opt-in, visible, stoppable, local/private IP by default; RF remains disabled until appropriate equipment and authorization. See [mobile stations](MOBILE-STATIONS.md) and [imaging/SSTV](IMAGING-SSTV.md). Planned only, no implementation or device tests yet. V0.1.0 verification and core voice remain priority. £0 budget.

## 2026-11-30 — Local tests and receiver preparation
8 Python tests passed in Linux using hash-verified backend/test source. Added read-only executable discovery, direct-child process supervisor and local diagnostics API. No decoder installed/started or hardware accessed. Full browser, installer, Windows and CI verification pending. See [receiver preparation](RECEIVER-PREPARATION.md). No change to approved UI or feature roadmap.

## 2026-11-30 — Normalized receive pipeline
Added typed synthetic events, initial decoder adapter, mock source and receiver state reducer integrated with gateway storage. Seven isolated Linux tests passed against hash-verified event/mock/reducer modules; full updated repository suite and PC tests pending. No real decoder or PCM/RF yet. See [receive pipeline](RECEIVE-PIPELINE.md). Next: synthetic PCM and bounded audio buffering. All approved features retained.

## 2026-11-30 — Collaboration onboarding
Owner intends to invite SilvastaTheProot to collaborate with their own AI. Permission check returned none; available connector cannot send invitations; owner must invite via GitHub settings. Added AGENTS.md, CONTRIBUTING.md and docs/HANDOVER.md to develop. Proposed feature branches, PRs to develop, task claiming and review to prevent conflicts. No access change made, no branch protection configured. No code/runtime tests changed.

## 2026-11-30 — Master checklist and change control
Owner requires full plan traceability, deviations logged and approved, explicit acceptance tests and regression checks to avoid another tangled rebuild. Added MASTER-PLAN.md and CHANGE-CONTROL.md on develop; linked in AGENTS/HANDOVER/SHARED-DEVELOPMENT/ROADMAP/README. No runtime changes, tests or merges performed. Branch protection not configured by this session. Map work remains independent.

## 2026-11-30 — Early connectivity change (CR-20261130-network-first)
Owner authorized earlier networking for easier multi-instance tests. See [change record](CR-20261130-NETWORK-FIRST.md). NET-0/1 loopback-first authenticated station control, separate runtime dirs/ports, identities, heartbeat/reconnect may proceed in parallel with A01 PCM and receiver preparation; NET-2 media requires agreed PCM contract, G04 voice gate unchanged. Silvasta networking #3; JasieK/ChatGPT audio #10; coordinate shared files. Map M1 integrated according to current master plan, acceptance pending. feature/network-plan contains proposed design only at initial check; no runtime networking implementation verified. Direct-first P2P/rendezvous, standards-based NAT traversal and relay/overlay options require separate security/technical review before WAN deployment; no router changes, public dashboard, RF or spending. All checklist items and acceptance gates remain. This supersedes previous strict sequential scheduling and old map-branch ownership notes, not the product architecture.

## 2026-11-30 — NET-0/1 early local control connectivity (branch feature/network-net1)
Authorized by CR-20261130-network-first. Implemented loopback-only authenticated peer control: per-instance runtime TLS identity (cryptography 50.0.2, owner-approved), pinned SHA-256 fingerprints with TOFU and operator verification, SSH-style client proof via RSA-PSS challenge-response over a fresh server nonce, bounded JSON protocol (64 KiB frames, schema validation, sequence dedup, rate limit, drop-oldest queue), 5 s heartbeat / OFFLINE after 3 missed, exponential reconnect, peer actions and live UI status. Networking stays disabled unless `--net-port` is passed and binds 127.0.0.1 only; no NAT, discovery, relay, media or remote commands; RF untouched.

Tests: **73 passed** locally (Windows 11, Python 3.14.10, `.venv`; 59 pre-existing + 14 new). New coverage: protocol framing/limits, identity persistence and signature tamper, peer action validation, two-process connect with TOFU pinning and latency, hard-kill offline + restart reconnect, wrong-fingerprint and protocol-version refusals, TLS garbage and oversized-frame rejection. Node unavailable on this machine, so `node --check` is left to CI. The verification note `docs/NETWORKING-VERIFICATION.md` (local) findings were reviewed and addressed: heartbeat timing aligned to the document, TOFU/pinning wording reconciled, UI wired, tests added, `cryptography` recorded. The CR's repository facts were snapshot-only and remain valid as of its session. Not merged; acceptance pending.

Implementation notes for review: stdlib `ssl` cannot verify self-signed client certs against an empty trust store (TOFU excludes a shared CA), so the server identity is pinned at TLS and the client proves its identity with the nonce signature; server-side `CERT_OPTIONAL` was tested and rejected for that reason. Duplicate simultaneous dials are resolved deterministically (keep the link initiated by the lexicographically smaller station id).

**Temporary test messaging (owner request, CR-20261130-peer-text-smoke):** text-only `MSG` frames over the authenticated link to connected peers, stored in the local inbox; outbox labelled "Queued to peer link (test; no receipt)". No acks, retries, offline queueing or D02 UX. Removable; D02 stays unchecked.

**Private LAN trial + WAN scaffolding (owner request):** `--net-bind ADDR` accepts loopback, private LAN or explicit `0.0.0.0` for two-device trials (CR-20261130-lan-binding); public addresses remain refused. WAN capabilities are described in the snapshot/UI as disabled with no active code path (CR-20261130-wan-scaffold). UI: Server / Peers tab for connection management; Settings holds station identity/network summary; caret-preserving re-renders. LAN results to be recorded when the two-device trial runs.

**Linux LAN build (2026-11-30):** PyInstaller one-file binary built in an Ubuntu 22.04 container (Python 3.12 via deadsnakes; glibc 2.35; `binutils` for `objdump`; apt noninteractive with `TZ=UTC`; deadsnakes key fetched from a keyserver). Final LAN + WAN-direct build (adds `upnpclient`/`pystun3`): `dist/radio-bridge`, 26,447,408 bytes, SHA-256 `e851b35a4b782396f17d3947d0245fd842d0845356a5b1fc3f120eba5aca708d`; download page at `http://192.168.1.45:5544/`. Frozen-binary check with `--wan-direct`: UPnP reports no IGD on the test network; STUN returns Full Cone with a public UDP endpoint. Windows Firewall inbound for 5544/TCP, 8766/TCP and 8767/UDP needs admin rules (profile Private). Installer packaging: `.deb` SHA-256 `112ea9dafc1404701ecd7c25906b3f4f44dddb3f69de6dd2efa1064a9ce37987`; AppImage SHA-256 `c621811d65d0d91eca0c64c091649796528c18ff9ae42a978f4634335101aa0e`; tarball SHA-256 `c4540c62cfaf6b9db7b2a3592783c835053f5b9597890232af0f136938b704a0`. Local suite: 82 passed (Windows/Python 3.14.10).

**LAN auto-discovery (owner request, CR-20261130-lan-discovery):** UDP discovery on port 8767. Announcements carry station id, name, control port, TLS fingerprint and protocol version every 5 s when the bind address is a private LAN address (loopback binds do not broadcast). Received entries appear in Server / Peers → Discovered on LAN with an Add peer button; the announced fingerprint is pinned and verified by TLS, with no auto-connect. Entries expire after 20 s; malformed/oversized/mismatched-protocol packets are ignored. Windows firewall now needs inbound UDP 8767 (rule prepared; UAC approval requested 2026-11-30). Tests and rebuilt artefacts to be recorded after the next build.

**Auto-add + overlay support (owner requests):** discovered LAN peers are now auto-added and challenged (CR-20261130-lan-autoadd), with DHCP/port follow, `(auto)` labelling and per-session removal suppression. `100.64.0.0/10` (Tailscale) is accepted for binds and peers (CR-20261130-overlay-addresses), enabling a WAN control-link trial over a private overlay with manual peer entry (`docs/WAN-OVERLAY-TRIAL.md`); WireGuard `10.x` already worked. No NAT traversal/rendezvous/relay/public ports.

## 2026-11-30 — WAN direct verified: UPnP mapping on the Vodafone PowerHub (branch feature/network-net1)
Two defects were found and fixed while exercising `--wan-direct` on the owner's network. First, `upnpclient` marshals `DT_BOOL` arguments by calling `.lower()`, so `NewEnabled=True` raised `'bool' object has no attribute 'lower'`; the SOAP call failed and the status only reported a generic error. The value is now the string `"1"`. Second, the success log in `LinkManager._start_wan_direct` referenced a non-existent `self.local_ip`, so a successful mapping raised `AttributeError` inside the FastAPI lifespan, removed the mapping and aborted startup. It now logs the mapper's local address.

Evidence after the fixes, single Windows instance (`--net-bind 0.0.0.0 --net-port 8766 --wan-direct`, UI on loopback port 8795):
- IGD discovery returned `Vodafone PowerHub Router` with `WANIPConnection`; the mapping is `TCP 8766 -> <lan-ip>:8766` with `mapped=true` and `gateway=Vodafone PowerHub Router`.
- Snapshot: `wan_direct {"enabled":true,"mapped":true,"external_ip":"<public-ip>","port":8766,"error":null}` and `stun {"enabled":true,"external_ip":"<public-ip>","external_port":<port>,"nat_type":"Full Cone"}`.
- A hairpin connection to the external endpoint from the same LAN fails, which is normal for this router; inbound verification therefore has to come from another network.
- Manual one-hour UPnP mappings were added for the coturn test service (UDP/TCP 3478, UDP 49160–49170). They are not renewed by the application and expire on their own; the exposure warning in `docs/WAN-TURN-SETUP.md` applies while they exist.

Tests: **82 passed** locally (Windows 11, Python 3.14.10, `.venv`) after the fixes; no new tests were needed because the fake-IGD unit tests already covered the mapping paths and the defect was in argument marshalling. Rebuilt artefacts from the same source: binary `de4627ff69fb99ea4112c7252d9f2fa3a5187bf201926f3f49c288b04d359b9e`, `.deb` `112c1a193ea2915e8f6272874e3b4e5933ab6db9bf7f1c9feb3364a5538b787e`, AppImage `46aacefb20fc0f3deae2f3214a5ff87301da1ad2e0455d8159ed4f082e4560d5` (25.9 MB), tarball `0adfe6ac257dd6431c9f47045cc0e103db057a75d8994779465e7995ba1a33eb`. These supersede the earlier `e851b35a`/`112ea9da`/`c621811d`/`c4540c62` set; the LAN download page was regenerated.

Not merged and not accepted: the public endpoint, DHCP re-addressing, lease renewal on a long run, inbound reachability from a mobile/travel-router network and per-peer fingerprint confirmation are still unverified, and the TCP control link still has no ICE/DTLS or application relay, so one side must be reachable. No RF, audio or public binding changed.

**Client-side WAN opt-in (owner request 2026-11-30, follow-up to CR-20261130-wan-direct-upnp):** the laptop could only add the public peer address when it also ran `--wan-direct`, which made it try to map its own control port. Added `--allow-public-peers` for the dialing side: public peer hosts are accepted without UPnP or STUN, while `--wan-direct` continues to imply it. The rejection text now names both flags (`Public/WAN peer hosts are refused unless the app is started with --wan-direct ... or --allow-public-peers`), and the Server / Peers hint was updated to match.

Tests: 83 passed (Windows 11, Python 3.14.10). The new test drives `create_app(..., allow_public_peers=True)` through the action API to add `203.0.113.50:8766`, and asserts the default configuration still refuses it with a message naming the flag. No public bind, relay or ICE was added; RF/audio untouched. Rebuilt artefacts: AppImage `e730f0f0fef56a19559d7b4c5bb15915852f5df9f8c00a934a886a20c62b1217` (25.9 MB), .deb `771a7e727eee203da8df89da3624c172520e4bb0c08846ecd7d5f68f5ca1718e`, tarball `d247e3c22a90a2c4434bdd45d2551ee87a57a31ad2067b47a3420ab6f447c02b`, one-file binary `81beaccb7e01e25697d0d95db07fc7912ac88167ab07cf77f90740deae069ec9` (26,448,440 bytes). The frozen Linux binary accepts `--allow-public-peers` (checked via `--help` in the build container); the LAN download page was regenerated.

**STUN server selection + RFC 5389 fallback (owner question "how do i trigger stun", 2026-11-30):** `--stun-host`/`--stun-port` now select the server for the `--wan-direct` lookup (default unchanged: Google 19302), and the snapshot reports `network.stun.server`. Investigating our own coturn showed pystun3 sends RFC 3489 requests without the magic cookie; coturn drops those and answers only RFC 5389, so the app reported `Blocked` for a healthy server. Added a small stdlib RFC 5389 binding helper used only when pystun returns no mapped address; the result is labelled `Unknown (binding only; server does not answer RFC 3489 tests)` and NAT-type classification stays with pystun3. Verified live against 192.168.1.45:3478 (fallback returned a mapped endpoint) and against Google as before.

Tests: 86 passed (Windows 11, Python 3.14.10), including a synthetic RFC 5389 server. coturn was restarted with `--rfc5780` while investigating; it still cannot answer the change-request tests because only one IP address exists, so the fallback is the supported path. Artefacts rebuilt: AppImage `69c2c265e36c58c7018234c86b880449ef40f3b38bc78e2d6da6f53f5085c01f`, .deb `f7baea2f5410883dc565e0f075d548a9c7bd993e0d4a81e755ecffcfa0d83924`, tarball `28195a85040fbe27752043a4eeacb260c1551a76acd0aa6ae33ce91dd0ee62b8`, binary `a9a3a535f2cd076d9ce40c1975732beff1403845a28ce4f53a96255150eab675` (26,450,952 bytes); the frozen binary lists the new flags and the download page carries these checksums.

## 2026-11-30 — Open peer trust and UPnP closed (branch feature/network-net1)
Owner request: development builds should not carry the artificial WAN gate, and inbound peers with an unknown fingerprint should connect but be flagged untrusted. See [CR-20261130-open-trust](CR-20261130-OPEN-TRUST.md).

Public peer hosts are now allowed by default; `--allow-public-peers` remains as an accepted no-op so old command lines keep working, and the gate can still be closed in code (`allow_public_peers=False`). Inbound connections with no pinned record are adopted only after the challenge signature proves key possession (TOFU), then stored as `verified: false`, `inbound_only: true`, with the announced station id; a NETWORK event is written and the peer list shows "unverified". Adopted peers are never dialled back, so an inbound contact cannot become a scan or retry loop. The 20-peer cap and the `peer_limit` refusal still apply. The peers tab text was corrected: public peers are allowed, and the stale "no WAN code runs" block now lists what exists (UPnP mapping, STUN, public peers) and what does not (relay, ICE, directory server).

Security impact recorded in the CR: an unknown party who can reach the port can now hold a text-only control link and appears as unverified. No RF, remote commands, media or relay; fingerprint verification remains manual and visible. Rollback is a single guard plus row cleanup.

Owner also asked to close UPnP while this work runs: the 8795/8802 instances were stopped and the mappings for TCP 8766, UDP/TCP 3478 and UDP 49160–49170 were deleted through the IGD; a second delete pass returned `NoSuchEntryInArray`, so no port mappings remain.

Tests: 88 passed (Windows 11, Python 3.14.10). New coverage: public peer accepted by default via the API and gateway, the gate still closable with an explicit message, and an in-process dialer/listener pair where the listener adopts the unknown peer as unverified and inbound-only.

**STUN for clients + Windows build (owner request 2026-11-30):** the lookup no longer depends on `--wan-direct`; any instance started with `--net-port` runs it in the background (`--no-stun` to skip, `--stun-host`/`--stun-port` to choose the server), and `--wan-direct` now only controls the UPnP mapping. The UI row appears once the result is in, so startup is not delayed.

Built a one-file Windows client with PyInstaller 6.22.3 (`packaging/windows/build.ps1`, same flags as the Linux build): `dist/radio-bridge-windows.exe`, 26,227,147 bytes. Smoke test with `--net-port 8797` reported `Full Cone` and the public UDP endpoint, so a client "experiences STUN" without any other flag.

Tests: 90 passed (Windows 11, Python 3.14.10). New tests assert the background lookup uses the configured server and that disabling it performs no lookup.

**Client builds published (2026-11-30):** all builds perform the STUN lookup at startup when `--net-port` is given.
- Windows exe: `radio-bridge-windows.exe` (26,229,329 bytes), SHA-256 `c5b0d7667e8e7a7f8e7b309c01408b2a1337fcba719e9c4d1890e331e104643e`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,204,088 bytes), SHA-256 `3eacde69c563f5c66229fa363bde415ee07007c60251ae2d2de35f60a639adf0`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,076,256 bytes), SHA-256 `538c3164b1d527de66448741bccb7d855cdabd423236d13ab91732a761bb4454`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,236,143 bytes), SHA-256 `53d759c0cffd2709c11d515128905cb3d575fe3f7509c1c9fdfc1b26aba67744`
- Linux one-file binary: `radio-bridge` (26,450,816 bytes), SHA-256 `8d8d0d5523a63459150a9915afc54337a32060ee8cd2b202be53343a6f7a794b`
Download page: `http://192.168.1.45:5544/` (LAN only). The Windows exe was smoke-tested with `--net-port 8797` and reported `Full Cone`; the Linux artefacts were rebuilt from the same commit.

**Relay + advertise (owner request 2026-11-30):** both devices were connected to this PC but not to each other, and STUN alone cannot fix that behind NAT. Added protocol v2 with a `STATIONS` advertisement (a hub tells each peer which other stations it can reach) and an addressed `MSG` (`to`, `hops`, `origin`, `origin_name`) that a hub forwards exactly one hop. The receiver stores the original sender and transport `peer relay (test)`, so a relayed line is never mistaken for a direct one. The peer message picker now lists `(via hub)` targets. Version mismatch refuses old clients explicitly instead of dropping them on an unknown frame.

Limits recorded in the CR: text only, one hop, max 20 stations, hub can read relayed text (not E2EE), no store-and-forward or offline queue.

Also refreshed the coturn STUN exposure: UDP 3478 mapped through UPnP again with a two-hour lease; the app keeps doing its own lookup at startup.

Tests: 92 passed (Windows 11, Python 3.14.10), including a hub with two stations where the relayed message arrives with the correct origin. Both clients need rebuilding for protocol v2.

**Protocol v2 client builds published (2026-11-30):** relay/advertise build; old v1 clients are refused with `version_mismatch` by the v2 hub.
- Windows exe: `radio-bridge-windows.exe` (26,239,710 bytes), SHA-256 `7f5e6034602e5e892ad31703bf590c457f2fbd9711ebc69b9dd491ee81a33e03`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,220,472 bytes), SHA-256 `e1e180985dcbd4ab9f1b107c1e0acae28fb7b12d01be9972be1ab7784713bcc5`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,087,500 bytes), SHA-256 `a1d07f8efa33328b89682817a086b4f12e5f7774978c8bf66371456797164269`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,247,169 bytes), SHA-256 `1cc39d44b7b90026cbb608ebf17b0cd9f182e0b055374e35e70f2e3c519a518e`
- Linux one-file binary: `radio-bridge` (26,462,784 bytes), SHA-256 `d338bdf18c8a42095fb6987ff1fae4911c17bfe8db75be631ae682b15cc25326`
Download page regenerated at `http://192.168.1.45:5544/`; the PC hub was restarted on v2 with a fresh UPnP mapping and a clean log.

**Observed-address client builds published (2026-11-30):** adds "Seen by hub" to Server / Peers and `seen <addr>` per peer on the hub; protocol stays v2.
- Windows exe: `radio-bridge-windows.exe` (26,241,424 bytes), SHA-256 `cdca6c774d26020ab55be2f2043592e9ee342cfb27fcd72d6fc1395c86545c4b`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,220,472 bytes), SHA-256 `b2f9b32625850fdfc3a35a1938d6458364791d6356ae505c79ed402cd165f0d5`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,089,938 bytes), SHA-256 `6ae73e78e45f1172f1202b4144b1067393a57526e0d1f81136b5d0f824895e08`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,249,813 bytes), SHA-256 `55ffa87127387a81d83ab6781a6bb88a4125e590e37f90fdffff6c4a020d49ba`
- Linux one-file binary: `radio-bridge` (26,464,264 bytes), SHA-256 `701291daf9c9a1d44c80866722cac16ceea772c2f8b4041b1b9540cbcdc8c00f`
Live check: a local client dialled the hub and reported `observed {ip: 127.0.0.1, port: 18301}`; the hub listed the connection as `seen=127.0.0.1:18301`. The real BASE-01 client was observed at `148.252.145.55:28033`. Download page regenerated.

**Theme-baseline client builds (2026-11-30):** rebuilt after merging main (`2f55b54`, theme/layout) into `feature/network-net1`.
- Windows exe: `radio-bridge-windows.exe` (26,243,339 bytes), SHA-256 `cfbacff8e1fc6daefd0b178afb46f9dbc6388d4823aeb7b934b5f66b8ceb399c`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,224,568 bytes), SHA-256 `da98b58e8a0a11554abe8fc40aa13e95ea47d12620bb1ad637804c2663dd6c0c`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,095,044 bytes), SHA-256 `ac7a8234c2f6731b32f167dc82b23c903a1f6e2703fd175197fdae394172513e`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,254,443 bytes), SHA-256 `5a6ed4ee9e7a50cdc7c0c9c3a253745c4826b6b304ccb1fd5027475743a81c04`
- Linux one-file binary: `radio-bridge` (26,468,704 bytes), SHA-256 `0713b3d43e5e34852e5be8655de2edc66551f60b122e8578e38a22f00cd1f696`
Checksums on the LAN page regenerated. Protocol remains v2; relay, advertisement, observed address and direct-endpoint publishing are included.

**Reachable stations by default (owner request 2026-11-30):** the hub should be the fallback for stations that cannot be reached, while reachable stations link directly. UPnP mapping is now attempted by default on a LAN bind (`--no-upnp` to opt out, `--wan-direct` to force). Mapped stations publish their endpoint, the hub advertises it and peers auto-dial, so the mesh forms without router changes on the receiving side. A failed mapping leaves the station dial-only and the relay still works.

**Multi-hop relay (owner request 2026-11-30):** "make sure the network is intact and can relay others regardless of whether the hub is online". Relaying already lived in every station, not just the hub; it was limited to one hop. It now forwards up to 3 hops with a per-station seen-id guard against loops, so a message can cross A-B-C-D when the direct links exist, with or without the original hub. Stations with no path simply drop the frame and record a NETWORK event; nothing is queued for later.

**Multi-hop / reachable-by-default client builds (2026-11-30):** rebuilt from `33c2400` (develop).
- Windows exe: `radio-bridge-windows.exe` (26,246,043 bytes), SHA-256 `766533ec27f0f465ce818ec01890de38569ccb3b66b7acda9279e7c34a646023`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,224,568 bytes), SHA-256 `b2ba9e8afc4ce85a3ee0fb1efa1c64b9d4df0eb0b5498a3e38aa139244ea2874`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,093,320 bytes), SHA-256 `49f2f26d4e6ab24d7ed62521e6d823a26706d9e26a685baa60e1a47ea6f0120a`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,253,387 bytes), SHA-256 `55e0830d171a9a25c9dbfd0babb60e679f3e869ac03dd6648c8018b75648fe57`
- Linux one-file binary: `radio-bridge` (26,468,376 bytes), SHA-256 `8e71507e6fe8330fb31ed7cfe55469f7c3099f8c52a884a6c1aa80db4da48425`
Hub restarted from source at the same commit (UPnP mapping recreated, Full Cone). Download page regenerated.

**UDP hole-punch concept (owner request 2026-11-30):** `--udp-path` binds a UDP socket, learns its public endpoint with STUN on that socket, swaps endpoint + token over the authenticated link and probes both directions. Only datagrams carrying the token published over TLS are accepted, so scanners and stale endpoints are ignored; only probes/replies flow. Status `udp {state, rtt_ms, addr}` and a NETWORK event on open. This proves traversal on real networks without touching the control channel; DTLS/ICE remains a separate, dependency-gated change.

**UDP hole-punch concept builds (2026-11-30):** `--udp-path` probe, rebuilt from `4f514ff`.
- Windows exe: `radio-bridge-windows.exe` (26,252,224 bytes), SHA-256 `934e2942f207cf28d0257e2e75f63ff807d8f9b6cc4727d6317bdedfe78926db`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,228,664 bytes), SHA-256 `7b7b8da451fa5a9dd4a47cac827d0a1013a3a1457d075d9c755df3e90baa70ee`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,102,380 bytes), SHA-256 `7509048a0c4f5b10a02728c72c60d9ca09127f102ad037d1f759bc9dad91df10`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,261,738 bytes), SHA-256 `66b5f1cb222ef00d210c59b847986f3c91181971d2bbd9a45a8d81b7902cb2e9`
- Linux one-file binary: `radio-bridge` (26,476,728 bytes), SHA-256 `1a71b71323247d055bd6a739d35f6388c83118d01c62d63f450dfe8e68716cfe`
Run every station with `--udp-path`; Server / Peers shows `udp {state, rtt_ms, addr}` per peer. Probes only; the control link stays on TCP.

**Rebuild 2026-12-01 (c611db0):** fresh Windows and Linux builds, no source change since the UDP hole-punch concept.
- Windows exe: `radio-bridge-windows.exe` (26,255,079 bytes), SHA-256 `2aa3639a611f9fa232c420726703a8056522d82d259a8d21ffb0dbc149ca273f`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,232,760 bytes), SHA-256 `3508757c012bc90aff71dacfee2201b02c50ac403115f524c38083bcd439f27f`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,102,610 bytes), SHA-256 `57f46f9ab8a4242204cc1c39248eb4579180a828f2abcec2fe63831cc5b9ef4d`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,262,233 bytes), SHA-256 `bd16f8e644de34f4012fe0eb5874773bbedc137af710ffb71bfac8b617eee643`
- Linux one-file binary: `radio-bridge` (26,477,224 bytes), SHA-256 `2fb7a67ee83e2a9d9639a79b4324dbb025b64d6bb1b54a53cab320c270cee4ec`
Docker Desktop had to be started for the Linux container build. Page regenerated.

**Networking defaults (owner request 2026-12-01):** "make the commands burned into default". The app now starts with the control port 8766 bound to 0.0.0.0, attempts a UPnP mapping, runs the STUN lookup and the UDP path probe without any flags. Opt-outs: `--no-net`, `--no-upnp`, `--no-stun`, `--no-udp-path`. Tests run the spawned instances with explicit loopback and opt-outs so they do not touch the host network.

**Testing builds 2026-12-01 (681c2e1):** networking, UPnP, STUN and the UDP path probe are on by default. The download page now carries a TESTING BUILDS / NOT FOR PRODUCTION disclaimer.
- Windows exe: `radio-bridge-windows.exe` (26,255,091 bytes), SHA-256 `9273ce5442d032c19015ea93304ab8284ca104d717d3080e7d47096c4e0b9b74`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,228,664 bytes), SHA-256 `53b31941b6794210c03020ea4ff6127272150dd4eec444f13cdaaa125f29afba`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,102,846 bytes), SHA-256 `b9db2c7dcaa8046fa538329dcc5d6de5c3a704c6a1bc914713858739e2e65e5e`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,262,246 bytes), SHA-256 `c0c5950c674f4959d9f753e6b9ff97152e3e1b5a85925ae32cc94782a4221a8b`
- Linux one-file binary: `radio-bridge` (26,477,080 bytes), SHA-256 `2d06b13778d78ab4b85ed62ae44b61ae1db0812bb95e09c85edb6189088bc014`
Not a release: RF disabled, protocol may change without migration, no warranty.

**UDP-path STUN fix builds (2026-12-01, 4686989):** the UDP path resolved its STUN host before sending, so the probe now actually starts. The hub's own lookup was always fine.
- Windows exe: `radio-bridge-windows.exe` (26,253,681 bytes), SHA-256 `d1161f6ebd578d19d047def2a1b343c27c23c4521dca3b450d6efa889eb6f4c4`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,228,664 bytes), SHA-256 `be246aa7d038ac7df4f804fda2baf157beda3c396999e057ab02a27a858fc309`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,102,728 bytes), SHA-256 `a66e71ca820c3bd5b02ac7e72e0e80a3f5a53a6095fe26d141e660351a86eee7`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,262,062 bytes), SHA-256 `a4807ff9959f1d9b6709815b85a050bd3bbf18801723be65608177356ca45e65`
- Linux one-file binary: `radio-bridge` (26,476,704 bytes), SHA-256 `49d9ad8b9a452d9739e3831f25764c63e79029ec04e26741dc6b200b43d5bd79`
All stations need this build for a path to open: each one must publish its own endpoint. Probe only; the control link stays on TCP.

**Shutdown-endpoint builds (2026-12-01, d807893):** Windows and Linux builds including the local shutdown endpoint (`POST /api/v1/shutdown`), the SIGBREAK handler and `stop-radio-bridge.ps1`.
- Windows exe: `radio-bridge-windows.exe` (26,256,151 bytes), SHA-256 `57c429a3792b9cf042e3014e0d44eaa8d84c7ccb29ed3162df47c18727c5e3e5`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,232,760 bytes), SHA-256 `b536b14641ba9f53da69b1351396d7044737f7e10e2472749a23c4b73b37c13b`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,103,942 bytes), SHA-256 `fd7e4e262870c1bf5db81ecab51f1cba6927b85ea445f7556cc022dfd8808b30`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,263,549 bytes), SHA-256 `c0db08c50249e3fd44b2fe6979cc2a35ab672bac1799e6c07b919b8481321241`
- Linux one-file binary: `radio-bridge` (26,478,432 bytes), SHA-256 `b6b295ea92b5ddf3600364a806de4e89941278d12b5f3bb31e96649296651e1d`
Testing builds only; not for production.

**Voice-branch rebuild with chat UI (2026-12-01, feature/basic-voice 11a00c9 + 05eca53):** rebuilt after the contributor's message-centre, quick-chat, event-log and map commits. App suite 106 passed (Windows, Python 3.14.10); `node --check` clean on app.js/chat.js/voice.js/floating-windows.js/event-view.js/ui-settings.js; node suites 15, 17 and 6 assertions passed. Download page served by `packaging/lan-download-server.py` with HTTP Basic for clients beyond loopback/LAN (password supplied through the environment, not committed). Owner approved exposing port 5544 with the password gate; the UPnP mapping is 24 h and the `rb-download` container stays stopped.
- Windows exe: `radio-bridge-windows.exe` (26,794,096 bytes), SHA-256 `06370ed61500d961be654804c517f8d160f4d502370fa82e1b43e206f67d1816`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,552,248 bytes), SHA-256 `7dccc2bf655d243d4ad88aa2367ad90e4efa408057b61fb52ac52e1c338ea402`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,425,064 bytes), SHA-256 `579632d4bc27f244b501c812422ac3bb62343d238f6e4fe52041bba3fe640e56`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,584,406 bytes), SHA-256 `110b9448d81cd2e330afb816fcb65dca049e40fc1c0f3778d68cafe062011f1f`
- Linux one-file binary: `radio-bridge` (26,802,136 bytes), SHA-256 `cdbbbe075aa3ed13ba33c194966bf90a3c90caa411876ac23d3856e15fc02ced`
- Verified: Windows and Linux binaries serve the new `event-view.js` page; tarball extracts, `sha256sum -c` passes and the binary runs; AppImage and .deb answer `--help`; page 200 on 127.0.0.1 and 192.168.1.45; auth matrix (401 without, 200 with, 401 wrong, 200 trusted) on a test port. Not verified: a real WAN request (no hairpin NAT on the router) and the acoustic voice path. Testing builds only; not for production.



**Testing build v0.1.0-testing.20261203 (2026-12-03, develop 8241f0c, page commit bb27015):** pre-release published at https://github.com/JasieK-13/RADIO-BRIDGE-V2/releases/tag/v0.1.0-testing.20261203. It includes packet sync (#23): durable presence with `since`/`last_seen_at`/`link`/`hops`, pin-conflict refusal, verified-only explicit per-peer location and peer-list sharing, 10 km default coarsening, 900 s expiry, and control-port auto-selection.
- Windows exe: `radio-bridge-windows.exe` (26,814,652 bytes), SHA-256 `645e98cf5df093e63c10776d52033cf657a029d970d6c9a7575d2765973d75f5`
- Linux AppImage: `radio-bridge-0.1.0-x86_64.AppImage` (27,572,728 bytes), SHA-256 `613785a3613f3520aa896a3fe113e5a915934c1621e856edca64cc4b3950ed07`
- Linux .deb: `radio-bridge_0.1.0_amd64.deb` (26,447,860 bytes), SHA-256 `3697d85d7cbfce696b67fa54d32265f44a4ca69d7852e7d6062bda3a7811380a`
- Linux tarball: `radio-bridge-linux-x86_64.tar.gz` (26,607,982 bytes), SHA-256 `d8a2e553e54b728277c2cd80112dd0ee2c1c8d0588dfc5465b0d1522b1931ac8`
- Linux one-file binary: `radio-bridge` (26,824,760 bytes), SHA-256 `ea16b17f4896af701483d16155d1b45000721dac386de4d33772e26ee4208c9f`
- Verified: the Linux binary was built in an Ubuntu 22.04 container (glibc 2.35, Python 3.12) and passed its status-endpoint smoke test; the .deb data.tar contains that exact binary size; the AppImage is a valid ELF with a squashfs payload; the tarball's `radio-bridge.sha256` matches. Live deployment: box at `bb27015`, home and box both ticked for per-peer location, home shows `universal-box +/-10000.0m link=direct hops=0`, box shows `SILVA-STATION +/-20000.0m`. Not verified: launching the AppImage/.deb on a real Linux desktop, a real WAN transfer (no hairpin), and the acoustic voice path. Testing builds only; not for production. Issue #23 closed.

## 2026-12-04 — Develop integration and branch maintenance

- Revisions reviewed include `develop` at `7c4626f415a5739257e15b6b91db87245ec0ae3c` and `main` at `2f55b54`. PR #21's merge commit `c804ba1` is in `develop`. Packet sync from closed issue #23 is integrated from `6060812` onward. The older `0e5cd5b` implementation survives in the archive. Draft PCM PR #18 remains open and utility-window draft PR #22 was closed unmerged with six unique commits. Issue #24 relay encryption is in progress.
- Ran the full `python -m pytest` suite from an isolated Windows checkout (Python 3.11.1, pytest 9.0.2), with per-instance data directories, loopback stations, temporary ports and external STUN and UPnP disabled for subprocess stations. First run had 129 passes and one failure, `test_peer_text_message_roundtrip`. Station B timed out waiting for connected state after reporting `SSL: APPLICATION_DATA_AFTER_CLOSE_NOTIFY`. Duplicate connection registration preceded the error, so simultaneous TLS shutdown and status handling warrant further investigation. A targeted text and bidirectional voice rerun passed both tests. A second full run passed all 130 tests in 65 seconds, including pinning, presence, consent, expiry, reconnect and three-station relay. Both full runs reported a Starlette/AnyIO `BlockingPortal` deprecation warning.
- With Node 24.13.0, `node --check` passed on all 18 tracked JavaScript files. `node --test tests/*.cjs` passed five of six test files, including 79 chat/notification and 126 map-activity assertions. `test_ui_settings.cjs` still expects an 82% map splitter cap. The intentional range extension in `11a00c9` sets it to 90%. The existing Actions workflow omits that file. These maintenance changes leave runtime code and tests intact.
- GitHub Actions Windows and Ubuntu jobs were both queued for the verified branch head and prerelease build at the audit. The most recent completed `develop` run at the audit passed on both platforms at `2d7fbc9`. [Develop run 159](https://github.com/JasieK-13/RADIO-BRIDGE-V2/actions/runs/47233745970) · [Release run 157](https://github.com/JasieK-13/RADIO-BRIDGE-V2/actions/runs/47232210390) · [Successful run 125](https://github.com/JasieK-13/RADIO-BRIDGE-V2/actions/runs/46620356681)
- Release `v0.1.0-testing.20261203` points to `8241f0c`, an ancestor of the reviewed head. Independently downloaded and hashed the Windows EXE and the Linux AppImage, DEB, tarball and raw binary. All SHA-256 values matched both the release notes and GitHub's asset digests. Packages were verified as downloaded files. [Testing prerelease](https://github.com/JasieK-13/RADIO-BRIDGE-V2/releases/tag/v0.1.0-testing.20261203)
- Published exact-tip tags `archive/feature-basic-voice-2026-12-04` at `49e7f8e`, `archive/feature-packet-sync-2026-12-04` at `0e5cd5b`, and `archive/feature-network-plan-2026-12-04` at `097ea10`. Removed the first two remote branches after confirming that their work was integrated or superseded. Kept the network-plan branch for collaborator review of its unique design, including rendezvous and relay failover proposals. Kept `feature/audio-pcm` for SDR reuse and `feature/e2e-relay` for issue #24. No code merges were needed.
- The planned map and SDR work is in the [handover](HANDOVER.md#next-development-stage). Previously received locations can remain visible until expiry after consent is withdrawn. Relayed text and voice remain hop-by-hop TLS pending issue #24. Acoustic voice, physical SDR/RF, and end-device browser acceptance remain open.

## 2026-12-04 — Follow-up verification

- **Map splitter (F02/F04/M01).** The owner-approved change at `11a00c9` and both UI code paths set the saved maximum to 90%, subject to layout space. The separate test and CI change at `c464d08` checks the clamp and the saved value after reload. Node 24.13.0 passed syntax checks for all 18 tracked JavaScript files and all six JavaScript test files, including 16 UI settings assertions. [Approval record](CR-20261201-CHAT-DASHBOARD.md#map-resizing-follow-up) · [PR #26](https://github.com/JasieK-13/RADIO-BRIDGE-V2/pull/26)
- **TLS duplicate-link status race (N01/N02/D02).** On the same runtime code as `7c4626f`, a full isolated Windows run had 129 passes and one failure. This time `test_two_instances_connect_with_authenticated_status` timed out after station B reported `APPLICATION_DATA_AFTER_CLOSE_NOTIFY`. The text and voice cases passed in that run. A second full run passed all 130 tests in 67.68 seconds (Python 3.11.1, pytest 9.0.2). Ten focused text roundtrips with lifecycle tracing also passed and showed duplicate link replacement without the OpenSSL error. A controlled replay with the real link manager confirmed the stale status update. After the preferred inbound link replaces the outbound link, `on_link_closed` ignores the replaced link. A late outbound receive exception can still reach `_dial_failed`, which reports the peer offline even though the inbound link stays open. The failed snapshots showed `link=direct` and `status=offline` together. Heartbeats update latency and last-seen time without restoring the connection status. A follow-up fix should preserve failure handling for the current connection and test the late-error case explicitly. Runtime networking stays as-is pending a scoped review.
- **Historical CI failures.** Ubuntu Foundation run 123 failed in the two-station text test and run 121 failed in the reconnect test. Both recorded the TLS close-notify error, and both Windows jobs were cancelled. These failures predate the maintenance PRs. [Run 123](https://github.com/JasieK-13/RADIO-BRIDGE-V2/actions/runs/46617296435) · [Run 121](https://github.com/JasieK-13/RADIO-BRIDGE-V2/actions/runs/46612992668)
- **Closed utility-window PR #22 (F02/F04).** Its six commits are absent by hash, but `13510a6` imported the four implementation and test files verbatim and carried over the change record. `develop` still includes the toolbar toggle, tab and scroll persistence, focus restoration, and dark fingerprint styling. Later commits adjusted geometry and replaced the original message tabs with the current Message Centre. The existing utility-window test passes 17 assertions and includes the original checks. There is no independent change to recover from this PR. [PR #22](https://github.com/JasieK-13/RADIO-BRIDGE-V2/pull/22)
- **Live checkout and branch ownership.** The existing process is healthy on `develop` at `7c4626f`. The saved verified peer still reports offline. Keep `feature/network-plan` until SilvastaTheProot confirms it can be removed. The archive tag already records its exact tip.

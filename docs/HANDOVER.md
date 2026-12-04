# Project handover — current baseline

Updated 2026-12-04. Read [AGENTS.md](../AGENTS.md) for collaboration rules. `develop` is the shared development and integration baseline. `main` is reserved for stable releases and owner-approved snapshots. Use existing equipment within the initial £0 budget.

## Product
Radio Bridge V2 is a clean rebuild of V1, a modular Windows/Linux internet-linked radio gateway and geographical network monitor. Main path: own clear DMR voice from DM-32 -> RTL-SDR -> decoder -> PCM -> private IP voice -> remote gateway -> suitable analogue FM TX -> handheld on analogue receive channel; reverse path similarly. FM receive desirable. DMR TX encoding is not needed initially. V1 used DSD+/FMP24 event logs, Telegram/n8n, GPS and predefined spoken FM replies; V1 code optional reference only. Existing toy analogue TX suitability unknown. One full RF node available initially; simulate second node. No physical RF TX yet.

## Architecture and approved decisions
Python package src/radio_bridge; FastAPI loopback; SQLite; static browser HTML/CSS/JS, separate provider; Windows/Linux launch scripts. DSD-neo candidate first, DSD-FME/DSD+ alternatives after tests; no engine chosen definitively. GStreamer RTP/Opus candidate for gateway voice; WebRTC candidate for mobile browsers, Tailscale/private overlay candidate. No paid hosting. Keep audio separate from reliable metadata/control. Half duplex, bounded buffers, drop stale audio, safe fault/reconnect, no auto TX. See ADR-001-NATIVE-INTEGRATION.md and HYBRID-VOICE.md. Older analogue-first or Mumble-first notes are superseded by latest ADR.

The owner-approved UI is a classic Windows utility with a light grey default, blue title strip, single desktop page, permanent map, compact RX/TX/network controls, log, message summary, and expandable toolbar panels. It adapts to mobile screens. Keep mock labels visible and unobtrusive. The current map draws geodesic links and coarse locations from consenting peers. Separate RX/TX estimates, terrain and observation overlays, consented GPS trails, and experimental cooperative estimates with uncertainty remain planned. RSSI alone cannot establish a precise position. Station types include fixed, vehicle, portable and IP-only virtual. Secure browser virtual stations come before research into hosting on mobile devices. Messaging includes IP text, with DMR RX SMS and analogue TTS planned. DMR TX needs capable hardware. Planned imaging includes a separate analogue PCM path for SSTV, a private gallery, IP images, and opt-in camera capture and scheduling. Automatic RF requires review.

## Integrated development baseline

- `develop` at `7c4626f` includes PR #21 and issue #23. The PC push-to-talk prototype and peer text use existing TLS peer links. Message Centre and Quick Chat support configurable notifications, draggable popups and custom window colours. Map message activity shows four marker flashes and smooth directional pulses, with bursts coalesced independently in each direction.
- The networking layer persists station identity, peer fingerprint pins and presence timestamps. It refuses conflicting pins. Peer-list and location sharing require a verified direct peer and explicit per-peer consent. Locations are coarsened to a 10 km grid by default and expire after 900 seconds. See the [UI API contract](UI-API-CONTRACT.md) and [packet-sync change record](CR-20261203-PACKET-SYNC.md).
- The Leaflet map has an offline schematic fallback and supports operator-managed and synthetic stations. The dashboard API stays on loopback. Receiver fixtures are synthetic and RF output is disabled. Hop-by-hop TLS permits relays to read forwarded content until issue #24 is integrated.
- Two simultaneous TLS connections can leave a working peer connection displayed as offline when the discarded outbound link reports a late shutdown error. See the [follow-up verification](JOURNAL.md#2026-12-04--follow-up-verification) for the evidence.
- Testing prerelease `v0.1.0-testing.20261203` was built from `8241f0c`. See the [journal](JOURNAL.md) for this maintenance run and the release verification.

## Next development stage

These items are planned. Review the existing acceptance gates before starting work.

- Live synchronised map with automatic station and connection visualisation, shared manual and test stations, and clearly labelled RX/TX coverage estimates and inferred areas.
- Periodic location refresh and immediate withdrawal of previously shared locations when consent is revoked.
- Analogue SDR receiver integration, with review of reusable bounded PCM and capture components on `feature/audio-pcm` (issue #10 and draft PR #18).
- SilvastaTheProot continues issue #24 on `feature/e2e-relay` and networking development. Coordinate changes to shared networking, state and UI contracts through the [shared development plan](SHARED-DEVELOPMENT.md).

## Read by topic
- UI-DESIGN.md / UI-API-CONTRACT.md / MESSAGING-DESIGN.md
- FOUNDATION-TEST.md / RECEIVER-PREPARATION.md / RECEIVE-PIPELINE.md
- MAPPING-DESIGN.md / MOBILE-STATIONS.md / IMAGING-SSTV.md
- ADR-001-NATIVE-INTEGRATION.md / HYBRID-VOICE.md / LOW-COST-PLAN.md / SAFETY-AND-TESTING.md
- JOURNAL.md and CHANGELOG.md (historical progress). ROADMAP.md includes older proposals; use this handover for latest ordering.

All new work must preserve owner-approved direction and identify untested behavior. No purchases required at present.

## Canonical plan and change control
Read [MASTER-PLAN.md](MASTER-PLAN.md) for scope and acceptance gates and [CHANGE-CONTROL.md](CHANGE-CONTROL.md) for deviations and handoffs. The [early connectivity change record](CR-20261130-NETWORK-FIRST.md) preserves the original NET-0/1 sequencing decision. Refresh branch and issue status before work.

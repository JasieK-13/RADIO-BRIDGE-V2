# Project handover — current baseline

Updated 2026-11-30. This document is the starting point for a new human or AI contributor. Read AGENTS.md for collaboration rules. Develop is current; main is older. User wants £0 initially; use existing equipment.

## Product
Radio Bridge V2 is a clean rebuild of V1, a modular Windows/Linux internet-linked radio gateway and geographical network monitor. Main path: own clear DMR voice from DM-32 -> RTL-SDR -> decoder -> PCM -> private IP voice -> remote gateway -> suitable analogue FM TX -> handheld on analogue receive channel; reverse path similarly. FM receive desirable. DMR TX encoding is not needed initially. V1 used DSD+/FMP24 event logs, Telegram/n8n, GPS and predefined spoken FM replies; V1 code optional reference only. Existing toy analogue TX suitability unknown. One full RF node available initially; simulate second node. No physical RF TX yet.

## Architecture and approved decisions
Python package src/radio_bridge; FastAPI loopback; SQLite; static browser HTML/CSS/JS, separate provider; Windows/Linux launch scripts. DSD-neo candidate first, DSD-FME/DSD+ alternatives after tests; no engine chosen definitively. GStreamer RTP/Opus candidate for gateway voice; WebRTC candidate for mobile browsers, Tailscale/private overlay candidate. No paid hosting. Keep audio separate from reliable metadata/control. Half duplex, bounded buffers, drop stale audio, safe fault/reconnect, no auto TX. See ADR-001-NATIVE-INTEGRATION.md and HYBRID-VOICE.md. Older analogue-first or Mumble-first notes are superseded by latest ADR.

UI locked by owner: classic Windows utility, light grey, blue title strip, one desktop page, permanent map, compact RX/TX/network, log and message summary, prominent toolbar and expandable panels. Mobile responsive. Keep mock labels unobtrusive but clear. Map shows geodesic links (not actual IP routes), separate RX/TX estimates, observations, terrain, consented GPS trails and experimental cooperative coarse estimates with uncertainty. No claims of precise location from RSSI. Fixed, vehicle, portable and IP-only virtual stations; iPad/phone virtual station first via secure browser, physical Android/iPad host feasibility later. Messages: IP text, DMR RX SMS, future analogue TTS; DMR TX needs capable hardware. SSTV separate analogue PCM path, private gallery and IP images, opt-in camera capture/schedule, no automatic RF until reviewed.

## Current code (not stable release)
- pyproject.toml, setup/start.bat and .sh, src/radio_bridge/__main__.py
- core/paths.py, state.py; storage/database.py: persistent station name/id, bounded synthetic records/outbox, simulated RX/fault.
- web/server.py: GET /api/v1/status, POST /api/v1/actions, GET /api/v1/diagnostics. Localhost only, no remote auth. No live mode.
- web/static: index.html, style.css, app.js, map-preview.js (fictional geometry), provider.js (file preview), http-provider.js (polling/reconnect). No real map, voice, peer delivery or camera.
- decoders/discovery.py: PATH discovery only; core/supervisor.py: direct child process lifecycle, not wired to decoder.
- decoders/events.py, adapter.py, mock.py, core/receive.py: normalized synthetic receive events, validation, fault transitions, integrated into gateway state. Adapter currently synchronous mock-oriented; real streaming adapter later.
- tests/test_foundation.py, test_receiver_preparation.py, test_receive_events.py. CI foundation.yml written.
- Verification record: 8 historical Linux backend/preparation tests passed against reconstructed hash-verified sources; 7 isolated receive cases passed later. Full updated repository regression suite, Windows, browser, actual decoder/hardware and CI not yet confirmed. Do not add counts together or call current build fully verified.

## Current work order
1. Finish foundation regression and browser/Windows acceptance (issue #9).
2. Bounded PCM frame contract, synthetic WAV read, buffering/local playback proof; no actual radio. Decoder adapter compatibility only when owner has PC and verified fixtures.
3. Two simulated stations, voice arbitration and private transport proof.
4. Authorized suitable TX interface only after #1 hardware/licence verification. Then real tests.
5. Messaging/GPS/basic map, mobile virtual stations, SSTV/imaging, adaptive coverage and terrain, services, reliability/package. Independent modules can be developed concurrently with review; do not block core voice on advanced features.

Suggested split (not assigned until contributor agrees): one contributor handles receiver/audio, other handles foundation tests, UI diagnostics, map geometry or image fixture research on separate branches. Avoid concurrent modifications of state.py or app.js without coordination. No major feature work directly on main.

## Read by topic
- UI-DESIGN.md / UI-API-CONTRACT.md / MESSAGING-DESIGN.md
- FOUNDATION-TEST.md / RECEIVER-PREPARATION.md / RECEIVE-PIPELINE.md
- MAPPING-DESIGN.md / MOBILE-STATIONS.md / IMAGING-SSTV.md
- ADR-001-NATIVE-INTEGRATION.md / HYBRID-VOICE.md / LOW-COST-PLAN.md / SAFETY-AND-TESTING.md
- JOURNAL.md and CHANGELOG.md (historical progress). ROADMAP.md includes older proposals; use this handover for latest ordering.

All new work must preserve owner-approved direction and identify untested behavior. No purchases required at present.

## Active collaboration coordination — 2026-11-30
Read [shared development plan](SHARED-DEVELOPMENT.md) at the start of every session. SilvastaTheProot write access confirmed; his feature/map-m1-leaflet branch contains M1 work, not yet merged. Branch reports 49 Windows Python tests passed; independently unverified here. Our next work is issue #10 on separate feature/audio-pcm branch, avoiding shared UI/state files during M1. Dark mode approved as optional classic theme; LoRa text/GPS and experimental voice feasibility, plus optional CPU-only private test VM, recorded as proposals. Do not merge until owner review and full integration checks. Use issue/PR notes to avoid conflicting journal edits; update canonical docs after merge. This supersedes earlier proposed task split.

## Canonical plan and change control
Read [MASTER-PLAN.md](MASTER-PLAN.md) for every feature and acceptance gate, and [CHANGE-CONTROL.md](CHANGE-CONTROL.md) for deviations, quality checks and handoffs. These supersede historical phase ordering. At initial recheck map branch was six ahead/three behind develop; no open PR. No merge or new runtime code in this session. Refresh status before work.

## 2026-11-30 — Early connectivity change (CR-20261130-network-first)
Owner authorized earlier networking for easier multi-instance tests. See [change record](CR-20261130-NETWORK-FIRST.md). NET-0/1 loopback-first authenticated station control, separate runtime dirs/ports, identities, heartbeat/reconnect may proceed in parallel with A01 PCM and receiver preparation; NET-2 media requires agreed PCM contract, G04 voice gate unchanged. Silvasta networking #3; JasieK/ChatGPT audio #10; coordinate shared files. Map M1 integrated according to current master plan, acceptance pending. feature/network-plan contains proposed design only at initial check; no runtime networking implementation verified. Direct-first P2P/rendezvous, standards-based NAT traversal and relay/overlay options require separate security/technical review before WAN deployment; no router changes, public dashboard, RF or spending. All checklist items and acceptance gates remain. This supersedes previous strict sequential scheduling and old map-branch ownership notes, not the product architecture.

# Master plan and acceptance checklist — Radio Bridge V2

Baseline 2026-11-30. This is the canonical delivery checklist and approved product direction; older roadmap ordering is historical. Read AGENTS.md, HANDOVER.md, SHARED-DEVELOPMENT.md and CHANGE-CONTROL.md before work. Feature design documents retain detailed requirements. Owner approves material changes. This plan is not a claim that all features work.

## Status rules
Unchecked = pending, in progress, branch-only or verification outstanding. A checked implementation subtask means only that code exists in develop, not that its milestone is accepted. A milestone may be ticked only after its acceptance gate passes on integrated code, evidence is linked, and owner review is recorded. Track status as planned / in progress / branch implemented / integrated / verified / accepted / blocked / deferred. Never delete an unmet requirement or tick it just to report progress. Deferred or superseded items require a change record and owner decision. All tests must name exact commit, platform, command, result and limitations. No invented percentages or test results.

## Non-negotiable baseline
- [x] B0 Design approved: clean modular rebuild, one launcher, Windows/Linux, replaceable browser UI, classic single-page map-first workspace, £0 initially; use existing equipment, no compulsory paid service.
- [x] B1 Core signal path agreed: authorized clear DM-32 DMR RX via RTL-SDR and decoder -> PCM -> private IP voice -> suitable analogue FM TX -> handheld analogue RX; reverse with equivalent gateways. FM RX also desired. Digital TX is optional later, not a prerequisite.
- [x] B2 Feature directions documented: map, messaging, mobile, camera/SSTV, services and LoRa feasibility. Keep RF disabled until appropriate equipment, authorization and fail-safe checks. No protected/unrelated traffic or nonconsenting location collection.
- [ ] B3 Verify exact radios, firmware, SDR, existing tools, interface/power/antenna and applicable UK requirements (#1). No purchase or transmission before review.

## V0.1 — Foundation (P0; #9, #11)
- [x] F01 Python package, SQLite, station identity/settings, bounded synthetic history, local API and launch scripts in develop.
- [x] F02 Approved classic UI prototype, permanent schematic map, visible toolbar, message centre, local test drafts, HTTP provider and polling/reconnect in develop.
- [x] F03 Read-only executable discovery, direct-child process supervisor, diagnostic API, normalized mock events and state reducer in develop.
- [ ] F04 Full integrated regression on current commit; Windows and Linux installation/start, JS checks and actual browser acceptance, including persistence, simulated faults, inbox/outbox, reconnect and shutdown. Prior partial Linux test results are historical; collaborator reports 49 Windows tests on separate map branch, not integrated.
- [ ] F05 Read-only diagnostics UI, portable dependency paths, actionable startup errors; verify clean install and documented upgrade/rollback. 
- [ ] G01 Foundation accepted by owner, evidence in issue/PR and handover.

## V0.2 — Receiver (P0; #1, #7)
- [ ] R01 Decoder candidate compatibility proof with authorized clear fixtures: DSD-neo first, DSD-FME/DSD+ fallbacks. Check versions/licenses, Windows/Linux availability, real API/audio and event timing.
- [ ] R02 Single-owner SDR, receiver adapter lifecycle, normalized event/ID/slot/call metadata and optional signal metrics only where available; safe reset/disconnect.
- [ ] R03 Intelligible clear DMR PCM and analogue FM receive path verified locally; no DMR encoding required. SMS/GPS capability measured, not assumed.
- [ ] G02 Receiver accepted using authorized fixtures and owner hardware, no RF TX.

## V0.3 — Audio (P0; #10)
- [ ] A01 PCM frame contract, bounded buffering, synthetic WAV and format validation, no stale audio replay. Work on feature/audio-pcm; avoid shared map/UI/state edits.
- [ ] A02 Local playback and routing with separate analogue pre-speech SSTV path, microphone/PTT logical interface and audio fault behavior. No actual RF.
- A01/A02 local gateway slice follows [CR-20261204-native-audio-devices](CR-20261204-NATIVE-AUDIO-DEVICES.md). Platform/device selection, mixed formats and half-duplex operation require evidence before acceptance.
- [ ] G03 Fixture audio intelligible; buffer limits, latency, malformed input, reset and recovery tested.

## V0.4 — Internet communication (P0; #3)
- [ ] N00 Early NET-0/1 local control connectivity proof (CR-20261130-network-first): two isolated instances, authenticated peer identity/capabilities, heartbeat, reconnect and bounded protocol tests; may run in parallel with A01/R01. No WAN or physical TX. N01/N02/G04 still required.
  - Branch note (2026-11-30): implementation on `feature/network-net1`, unmerged; 14 new tests + 59 regression passed locally (Windows/Python 3.14.10). Acceptance, CI cross-platform results and owner review pending. N00 remains unchecked.
- [ ] N01 Two simulated nodes, stable station identities and capabilities; authenticated peer transport and explicit routing. Private overlay candidate Tailscale; GStreamer RTP/Opus candidate for voice, reliable separate metadata/control. Prove choice before committing.
- [ ] N02 Half-duplex arbitration, no feedback loops, queue/expiry/deduplication, heartbeat, offline status, reconnect; no automatic PTT resumption. Measure latency and packet loss.
- [ ] G04 Bidirectional audio between two computers/virtual nodes, no physical TX, outage/failure tests.

## V0.5 — Physical output (P0; #1, #2, #3)
- [ ] T01 Verify lawful operating permissions, suitable TX equipment and safe interface; existing salvaged TX not presumed suitable. Evaluate single USB audio/power/PTT only after electrical/RF checks.
- [ ] T02 Fail-safe explicit PTT, timeout, fault/disconnect shutdown, busy-channel handling and authorized test setup.
- [ ] G05 End-to-end authorized clear DMR -> IP -> FM conversation both directions with two suitable gateways. No unattended deployment until separate approval. No hardware expenditure without owner approval.

## V0.6 — Digital data, messaging and core map (P1; #6, #7, #8)
- [ ] D01 DMR SMS, radio aliases, commands, IDs and consented GPS reports from verified decoder; validation, timestamps, dedupe, expiry, private retention/deletion.
- [ ] D02 IP message delivery, sender/recipient/inbox/outbox/reply/search, explicit transport and delivery acknowledgments. Optional FM TTS only after TX gate; DMR SMS TX optional hardware-dependent future.
  - Branch note (2026-11-30): temporary test-only text messaging over the NET-0/1 link on `feature/network-net1` (CR-20261130-peer-text-smoke) — no receipts, retries, store-and-forward or full UX. **D02 itself remains unchecked and unimplemented.**
- [ ] M01 Real Leaflet/OSM basemap, zoom/pan, user-managed station positions (no seeded sample data — CR-20261130-user-stations), geodesic lines/distance/bearing, toggles, offline fallback. Integrated to develop 2026-11-30 from feature/map-m1-leaflet (owner-instructed merge); 59 Python tests passing locally on Windows/Python 3.14.10; node --check and full browser/device acceptance still pending — not verified/accepted. Spherical approximation labelled; device location opt-in (CR-20261130-device-location); Leaflet via unpkg CDN with SRI + offline fallback (CR-20261130-leaflet-cdn); fake test stations clearly labelled FAKE. No actual peer network yet.
- [ ] M02 Authenticated station location sharing, opt-in automatic device/GNSS/manual/paired-phone source, accuracy/age and fixed/mobile/virtual identity; stale/unknown states, real active link overlay separate from demo links.
- [ ] M03 Authorized GPS markers and chronological trails, optional route planning distinct from actual path, gaps/duplicates handled, export/delete.
- [ ] G06 Core map and messages integrated, validated and owner accepted. M01 can merge earlier after standalone regression.

## V0.7 — Mobile/vehicle stations (P1; #5, #12)
- [ ] U01 Secure role-scoped remote dashboard, separate authentication/authorization, HTTPS, no public exposure of current loopback API.
- [ ] U02 Phone/iPad/Android virtual endpoint identity, WebRTC candidate for mic/speaker, logical PTT, messaging, location and camera permission; responsive/PWA optional. Lock/background/disconnect behavior verified.
- [ ] U03 Fixed, mobile/vehicle, portable, virtual station profiles; consented paired GPS, changing coverage, offline local processing and bounded data queues. Vehicle power/heat/security and stationary/passenger controls.
- [ ] U04 Android physical USB SDR gateway feasibility; iPadOS physical hosting feasibility separately. No guarantee or mandatory purchase.
- [ ] G07 Mobile foreground and secure access acceptance, fail-safe disconnect; independent RF gateway deployment subject to hardware/authorization.

## V0.8 — Imaging (P1; #13)
- [ ] I01 Private gallery, manual uploads, validation/limits, image metadata and optional map association, IP transfer and notifications; metadata stripped by default.
- [ ] I02 SSTV automatic detect/decode from authorized analogue PCM or synthetic WAV fixtures; Robot/Martin/Scottie/PD candidates; progress/incomplete frames and independent reference checks.
- [ ] I03 SSTV encode/local WAV proof; manual RF output only after T gate and review. Never assume voice vocoder preserves SSTV.
- [ ] I04 Explicit own-camera selection, visible preview/manual snapshot and opt-in configurable intervals/duration/count/storage/recipient; start/stop and offline behavior. Local/private IP default; mobile foreground limitations. Optional timelapse and authorized image requests.
- [ ] I05 Optional authenticated upload adapters (Telegram/n8n) and reviewed RF scheduling feasibility, off by default.
- [ ] G08 Imaging fixtures, gallery, consent, scheduling and voice-priority regression pass.

## V0.9 — Advanced mapping, services and optional extensions (P1/P2)
- [ ] M04 Separate RX/TX predicted versus observed coverage circles, parameter/antenna/frequency/config aware, directional calibration against consented GPS-tagged observations; TX evidence requires receiver reports, no inference of failure from silence.
- [ ] M05 Terrain/elevation, Earth curvature, line of sight and directional propagation estimates with uncertainty; compare against observed evidence.
- [ ] M06 Experimental cooperative coarse location estimates for consenting participating radios only, uncertainty and insufficient-data output; no precise RSSI-only claim or ordinary internet timing as TDOA. Feasibility outcome may be negative, record it.
- [ ] S01 Command registry, !test/!status/!weather, optional time/battery/connectivity, TTS and safe queue; optional Telegram/n8n, no required cloud service (#4).
- [ ] E01 Optional classic dark/light/system theme, contrast and saved preference (#15); retain locked UI, separate PR.
- [ ] E02 Optional LoRa adapter feasibility (#14): text/GPS/status and distinct mesh identities, consent, dedupe/expiry, protocol compatibility and UK SRD limits; voice research only, no automatic third-party forwarding. Not core dependency.
- [ ] E03 Optional private CPU-only VM for synthetic tests; availability/permissions not confirmed, no direct public exposure; no GPU or paid server required.
- [ ] G09 Validate each chosen extension independently. Optional or infeasible features may be deferred only by documented owner decision.

## V1.0 — Release
- [ ] Q01 Installer/packaging for Windows/Linux, dependency/license inventory, reproducible setup, migration/backups/rollback, diagnostics and troubleshooting.
- [ ] Q02 Integrated unit/API/browser/system tests, disconnect/failure/latency/buffer/storage/privacy and authorization review. No open release-blocking regressions; documented limitations and supported hardware.
- [ ] Q03 Owner acceptance on actual equipment and supported platforms; review long-run reliability and vehicle safety before unattended operation.
- [ ] G10 Owner approves stable release, tag exact tested commit and promote develop to main. Optional features not required if explicitly deferred; never claim unsupported features.

## Parallel work and checkpoints
Silvasta currently owns map M1; dark theme and LoRa proposed. JasieK/ChatGPT reserves A01 #10. Shared integration and acceptance on owner return; no merge yet. See SHARED-DEVELOPMENT.md for exact workflow. Before starting, refresh branch/PR status. Separate feature branches, one scoped task, early draft PR, review before merge, full regression after merge. Never sacrifice core voice for side features. If a later feature discovers a dependency, log a proposed change and coordinate; do not silently rewrite the plan. See CHANGE-CONTROL.md.

## 2026-11-30 — Early connectivity change (CR-20261130-network-first)
Owner authorized earlier networking for easier multi-instance tests. See [change record](CR-20261130-NETWORK-FIRST.md). NET-0/1 loopback-first authenticated station control, separate runtime dirs/ports, identities, heartbeat/reconnect may proceed in parallel with A01 PCM and receiver preparation; NET-2 media requires agreed PCM contract, G04 voice gate unchanged. Silvasta networking #3; JasieK/ChatGPT audio #10; coordinate shared files. Map M1 integrated according to current master plan, acceptance pending. feature/network-plan contains proposed design only at initial check; no runtime networking implementation verified. Direct-first P2P/rendezvous, standards-based NAT traversal and relay/overlay options require separate security/technical review before WAN deployment; no router changes, public dashboard, RF or spending. All checklist items and acceptance gates remain. This supersedes previous strict sequential scheduling and old map-branch ownership notes, not the product architecture.

## 2026-11-30 — Owner-approved working baseline and branch policy
Owner approved the improved viewport layout after visual testing and requested main as the protected working project snapshot. CR-20261130-viewport-dialogs: 59 Windows tests passed on earlier commit 8362660; owner visually approved UI through 0c28b33; no backend changes in that UI branch. Main may now contain an explicitly owner-approved development baseline, NOT a V1.0 release or claim of complete acceptance. Keep main usable: no direct experimental writes, no force pushes. New work on feature/fix branches from current develop; PR into develop after review/regression; main only updated to a reviewed working snapshot with owner approval. Both AI contributors must coordinate shared UI files; networking branch remains separate. Full post-UI regression and remaining acceptance gates still pending. Branch protection is a policy, not enforced by this connector. Marker visibility improvement is separate follow-up branch, not included in this baseline.

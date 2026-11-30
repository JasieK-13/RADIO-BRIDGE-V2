
## Working with multiple contributors and AI agents
**Start with [AGENTS.md](AGENTS.md) and [current project handover](docs/HANDOVER.md).** See [CONTRIBUTING.md](CONTRIBUTING.md) for feature branches and PRs into develop. The handover supersedes older architecture/roadmap proposals where they conflict. Main is not the active development branch.

# RADIO BRIDGE V2

> Portable, internet-linked two-way radio gateways with automated information services, digital messaging and coverage mapping.

**Status:** 🟡 Planning / concept — 29 November 2026. No hardware or software has been validated yet.

## The idea

Use a handheld Baofeng DM-32 (analogue FM and DMR) to speak to another radio via two internet-connected stations. A station can be at home, in a car or portable. Operators can walk away from their station and communicate as long as the local RF link, power and internet connection remain available. The handheld itself does not need internet.

```mermaid
flowchart LR
 A[Handheld A] <-->|Local RF| B[Gateway radio A]
 B <-->|Audio + PTT| C[PC or Pi A]
 C <-->|Internet| D[PC or Pi B]
 D <-->|Audio + PTT| E[Gateway radio B]
 E <-->|Local RF| F[Handheld B]
```

## Priorities

| Priority | Goal |
| --- | --- |
| P0 | Analogue FM, two-way voice between two stations |
| P0 | Reliable receive detection, computer-controlled PTT and safe failover |
| P1 | Portable vehicle station with mobile internet and independent power |
| P1 | Automated voice services: weather, time, status and link checks |
| P2 | DMR text commands and replies; digital voice and IDs |
| P2 | Browser-based station dashboard and remote controls |
| P3 | GPS reports, estimated radio coverage, terrain-aware maps and multiple nodes |

## Where to find everything

- [Roadmap and acceptance criteria](docs/ROADMAP.md)
- [Hardware and architecture](docs/ARCHITECTURE.md)
- [Commands, digital messaging and dashboard ideas](docs/FEATURES.md)
- [Project journal and open decisions](docs/JOURNAL.md)
- [Safety, licensing and test plan](docs/SAFETY-AND-TESTING.md)
- [GitHub Issues](../../issues) — actionable backlog and future ideas

## First milestone

Use an existing computer and the DM-32 (or a spare FM transceiver) to demonstrate receive audio, controlled transmit audio and PTT with a suitable isolated interface. Begin with simulated audio and lawful bench tests; do not deploy an unattended RF gateway until licensing and fail-safe behavior are verified.

**Scope:** Hobby/experimental radio communications, not a guaranteed emergency service. Analogue first. DMR and mapping are extensions, not prerequisites. Do not assume PMR446 or an amateur licence automatically authorises every intended deployment.

## V1 baseline (newly documented)
The owner previously built a working SDR RX + separate AUX/VOX TX bridge, decoding DMR SMS, forwarding messages to Telegram and triggering prerecorded FM responses. See [V1 baseline and migration strategy](docs/V1-BASELINE.md). Start by recovering/reusing V1 and adding live FM internet audio; the single-transceiver interface remains an alternative, not a prerequisite. V1 functionality is owner-reported and has not yet been reproduced in V2.

## Current design decision — clean V2 rebuild
V1 is reference material only, not a dependency. Retain the existing RTL-SDR/SDR++ and inspect the salvaged transmitter for a single-USB audio/control/power conversion. Build a new modular app with native GPS storage/map, not a Telegram-dependent map. See [clean rebuild plan](docs/V2-CLEAN-REBUILD.md), which supersedes earlier reuse-source recommendations.

## Hybrid voice gateway
The intended V2 voice path is clear DMR or FM reception via RTL-SDR → decoded audio → VoIP → remote analogue FM transmitter. No DMR TX encoder required initially. See [hybrid voice design](docs/HYBRID-VOICE.md).

## Current engineering plan
See [Optimised architecture and development gates](docs/OPTIMISED-PLAN.md) for the current proposed baseline. This refines earlier notes: simulation first, reuse existing SDR, proven IP audio stack, separate DMR decoder, suitable FM transmitter with controlled PTT, and native local data storage. No RF hardware or performance targets have been validated yet.

## Budget-first constraint
Start with existing equipment and free software; no purchases until required. Preserve DMR/FM receive → decoded voice over IP → analogue FM output. See [budget-first plan](docs/LOW-COST-PLAN.md).

## Original bridge technical reference
The owner supplied V1 README: DSD+ event-file parser with n8n hooks, GPS/TMS, aliases and JSONL. See [V1 technical reference](docs/V1-README-REFERENCE.md). Test existing DSD+ first; live decoded audio is a separate path from metadata. V2 remains a clean rebuild.

## Latest implementation decision (2026-11-30)
[ADR-001: Native decoder and media integration](docs/ADR-001-NATIVE-INTEGRATION.md) is the current proposed engineering direction: direct RTL-SDR via DSD-neo, local audio/telemetry adapters, RTP/Opus media, clean Python orchestration. DSD+/VB-CABLE/Mumble remain fallback diagnostics, not normal dependencies. £0 software proof first.

## V0.1.0 — dashboard design preview
Owner approved browser-first UI, swappable frontend, Windows/Linux portability, core-first development and £0 initial budget. The `develop` branch now contains a static simulation dashboard in `src/radio_bridge/web/static/`. Open `index.html` in a browser, or serve that folder locally with `python -m http.server 8765 --bind 127.0.0.1`. See [UI design](docs/UI-DESIGN.md) and [draft API contract](docs/UI-API-CONTRACT.md). No real hardware, network or backend is connected. Main remains unchanged pending review.

## 2026-11-30 — Map promoted to core feature
Owner wants a permanent map with geodesic network links, automatic opt-in station positions/sharing, separate learning RX/TX coverage, GPS trails and cooperative estimates for participating radios. See [mapping design](docs/MAPPING-DESIGN.md). Map now sits beside radio controls with layer toggles and full-width event log below. Mock geometry only: no true geographic coordinates, measured coverage, positioning or live routing yet. Map/voice are core product features; advanced mapping follows core voice milestones. No additional spending.

## 2026-11-30 — Messaging and toolbar refinement
Owner wants minimal demo labels, visible Tools / Messages / Commands / Settings and station message composition. Prominent toolbar and inbox/outbox with local mock compose now implemented; compact simulation status and illustrative-map label remain for clarity. IP text, FM spoken announcements and actual DMR SMS are separate transports; only the first two are intended for the existing analogue-output architecture, subject to implementation and RF authorization. Actual send controls disabled; no live delivery. See [messaging design](docs/MESSAGING-DESIGN.md).

## 2026-11-30 — UI baseline approved
Owner explicitly approved the final classic Windows-inspired single-page workspace. Freeze the design direction: permanent large map, compact RX/TX/network panels, event log, prominent Tools / Messages / Commands / Settings controls, accessible inbox/outbox and composer, unobtrusive simulation notice when applicable. Preserve adaptive RX/TX coverage, geodesic links, opt-in station positioning/sharing, GPS trails and experimental consent-based cooperative estimates as documented in MAPPING-DESIGN.md; preserve messaging paths in MESSAGING-DESIGN.md. Minor usability fixes allowed; major layout changes require owner review. This is design approval, not acceptance testing of the existing static preview.

Next milestone: V0.1.0 working application foundation: Python package with portable config and runtime paths, local-only HTTP API, backend-owned simulated state, structured logs, SQLite persistence for settings and test events, HTTP provider for existing UI, Windows/Linux launch scripts, and automated tests. Keep physical TX disabled; no decoder downloads or RF hardware needed for this sprint. Validate clean startup, persisted settings, simulation actions, frontend reconnect, safe shutdown, and browser responsiveness before receiver/audio integration. Decoder candidates remain provisional. Main branch stays unchanged until review.

## V0.1.0 implementation — 2026-11-30
Foundation code committed on develop: Python 3.11+ package, FastAPI local-only API, SQLite settings/station ID/synthetic history and test drafts, simulated RX/fault state, rotating application log, Windows/Linux setup and launch scripts, HTTP provider with polling/reconnect, initial automated tests and CI matrix. Approved UI retained. Use setup/start scripts rather than a static HTTP server. Actual API GET /api/v1/status and POST /api/v1/actions; one-second polling for now, WebSocket later. See [installation and acceptance tests](docs/FOUNDATION-TEST.md). Tests written but no execution result confirmed from GitHub yet. Owner PC and actual browser testing pending. RF output disabled, no actual network messages, decoder or mapping backend. Main unchanged.

## 2026-11-30 — Map M1: live synthetic map
The static schematic is replaced by a real Leaflet/OpenStreetMap basemap on a feature branch (PR pending): manually entered station positions persisted in SQLite, geodesic links with distance/bearing computed by `mapping/geodesy.py`, GPS markers/trail and an offline SVG fallback. All coordinates are clearly labelled synthetic sample data; RX/TX rings remain illustrative until coverage modelling (M4+). See [mapping design](docs/MAPPING-DESIGN.md).

## 2026-11-30 — Mobile stations and SSTV imaging
Owner requested phone/iPad station operation, SSTV decoding/uploads and configurable camera snapshots/transfers. Preserve all approved map, voice and messaging ideas. Add virtual station role via secure mobile browser first, native physical mobile hosting as later feasibility; add Images toolbar item with expandable gallery and capture settings. SSTV analog PCM decoding/encoding and private IP photo transfer are independent; camera automation opt-in, visible, stoppable, local/private IP by default; RF remains disabled until appropriate equipment and authorization. See [mobile stations](docs/MOBILE-STATIONS.md) and [imaging/SSTV](docs/IMAGING-SSTV.md). Planned only, no implementation or device tests yet. V0.1.0 verification and core voice remain priority. £0 budget.

## 2026-11-30 — Local tests and receiver preparation
8 Python tests passed in Linux using hash-verified backend/test source. Added read-only executable discovery, direct-child process supervisor and local diagnostics API. No decoder installed/started or hardware accessed. Full browser, installer, Windows and CI verification pending. See [receiver preparation](docs/RECEIVER-PREPARATION.md). No change to approved UI or feature roadmap.

## 2026-11-30 — Normalized receive pipeline
Added typed synthetic events, initial decoder adapter, mock source and receiver state reducer integrated with gateway storage. Seven isolated Linux tests passed against hash-verified event/mock/reducer modules; full updated repository suite and PC tests pending. No real decoder or PCM/RF yet. See [receive pipeline](docs/RECEIVE-PIPELINE.md). Next: synthetic PCM and bounded audio buffering. All approved features retained.

## Master plan and quality control
[Master plan and acceptance checklist](docs/MASTER-PLAN.md) is the canonical scope/progress source. [Change control and definition of done](docs/CHANGE-CONTROL.md) is mandatory for contributors. [Shared development](docs/SHARED-DEVELOPMENT.md) coordinates branch ownership. Follow AGENTS.md; never silently deviate or mark unverified features accepted.

# Browser dashboard — design review and implementation notes

Date: 2026-11-30. Owner approved modular clean rebuild, browser UI initially, Windows/Linux portability, decoder selected by compatibility tests, core communication before feature expansion, £0 initial spending. While away from the PC, owner wants to review and refine the interface.

## Design direction
- Responsive classic utility: single desktop workspace, light grey panels, compact controls; always visible simulation and TX safety status.
- Overview: receiver/transmitter/network states, recent activity, quick simulation controls.
- Radio: hardware/decoder status and eventual configuration.
- Network: peer health and future voice routing.
- Messages: DMR SMS and command inbox.
- Map: reported GPS and separate estimated coverage (later; no invented real map).
- Commands: configurable automated responses (later).
- Logs: diagnostic history and clear local status.
- Settings: station identity, station position (manual/device/auto-probe) and future adapter selection.

## Architecture
Static HTML/CSS/JS frontend, separate data-provider adapter. Prototype uses in-memory mock provider; future HTTP/WebSocket provider implements the same contract. No dependencies on decoder, OS or hardware in view code. Backend core independent of browser. Future native desktop UI can use the same API. Localhost-only backend by default; remote authenticated access later. No RF controls active in prototype.

## Review
Check layout on narrow phone and desktop; verify labels and navigation; simulate RX, SMS, GPS and faults; ensure mock data is explicitly labelled and resets on reload. Settings changes are mock only. Maps and radio/VoIP hardware integration remain unimplemented. No actual GPS, credentials or private radio data in fixtures.

## Development order
1. UI prototype and API contract on develop branch.
2. Core configuration/state/logging, launcher and tests when PC available.
3. Decoder compatibility test (DSD-neo primary candidate; alternatives if necessary), audio, network, RF TX after authorization.
4. Data and services, mapping, deployment. Keep main stable until reviewed.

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

## 2026-11-30 — Mobile stations and SSTV imaging
Owner requested phone/iPad station operation, SSTV decoding/uploads and configurable camera snapshots/transfers. Preserve all approved map, voice and messaging ideas. Add virtual station role via secure mobile browser first, native physical mobile hosting as later feasibility; add Images toolbar item with expandable gallery and capture settings. SSTV analog PCM decoding/encoding and private IP photo transfer are independent; camera automation opt-in, visible, stoppable, local/private IP by default; RF remains disabled until appropriate equipment and authorization. See [mobile stations](MOBILE-STATIONS.md) and [imaging/SSTV](IMAGING-SSTV.md). Planned only, no implementation or device tests yet. V0.1.0 verification and core voice remain priority. £0 budget.

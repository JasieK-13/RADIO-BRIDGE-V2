# Browser dashboard — design review and implementation notes

Date: 2026-11-30. Owner approved modular clean rebuild, browser UI initially, Windows/Linux portability, decoder selected by compatibility tests, core communication before feature expansion, £0 initial spending. While away from the PC, owner wants to review and refine the interface.

## Design direction
- Responsive dark control centre: desktop sidebar, mobile-friendly navigation; always visible station, simulation and TX safety status.
- Overview: receiver/transmitter/network states, recent activity, quick simulation controls.
- Radio: hardware/decoder status and eventual configuration.
- Network: peer health and future voice routing.
- Messages: DMR SMS and command inbox.
- Map: reported GPS and separate estimated coverage (later; no invented real map).
- Commands: configurable automated responses (later).
- Logs: diagnostic history and clear local status.
- Settings: station identity and future adapter selection.

## Architecture
Static HTML/CSS/JS frontend, separate data-provider adapter. Prototype uses in-memory mock provider; future HTTP/WebSocket provider implements the same contract. No dependencies on decoder, OS or hardware in view code. Backend core independent of browser. Future native desktop UI can use the same API. Localhost-only backend by default; remote authenticated access later. No RF controls active in prototype.

## Review
Check layout on narrow phone and desktop; verify labels and navigation; simulate RX, SMS, GPS and faults; ensure mock data is explicitly labelled and resets on reload. Settings changes are mock only. Maps and radio/VoIP hardware integration remain unimplemented. No actual GPS, credentials or private radio data in fixtures.

## Development order
1. UI prototype and API contract on develop branch.
2. Core configuration/state/logging, launcher and tests when PC available.
3. Decoder compatibility test (DSD-neo primary candidate; alternatives if necessary), audio, network, RF TX after authorization.
4. Data and services, mapping, deployment. Keep main stable until reviewed.

# Development roadmap

All checkboxes are open as of 29 November 2026. Complete each milestone before adding complexity.

| Phase | Deliverable | Priority |
|---|---|---|
| 0 | Regulatory and hardware research | P0 |
| 1 | One radio connected to a PC | P0 |
| 2 | Two-way analogue voice over IP | P0 |
| 3 | Automated radio information | P1 |
| 4 | Portable vehicle gateway | P1 |
| 5 | Web control console | P2 |
| 6 | DMR voice, commands and GPS | P2 |
| 7 | Coverage maps and multi-node networking | P3 |

## 0 — Preparation
- [ ] Confirm intended use and applicable UK licence/conditions for both operators and sites.
- [ ] Identify exact DM-32 variant, firmware, accessory pinout, audio levels and PTT method.
- [ ] Inventory existing computers, radios and cables; select an inexpensive test interface.

## 1 — Local interface
- [ ] Capture intelligible receive audio on PC.
- [ ] Test transmit audio and PTT with an appropriate isolated interface on a dummy load or lawful test setup.
- [ ] Evaluate carrier detection versus audio squelch detection.
- [ ] Confirm PTT releases on application exit, cable disconnection and fault.

## 2 — Internet bridge
- [ ] Simulate two nodes on computers without RF.
- [ ] Compare SvxLink and AllStarLink; select engine after proof of concept.
- [ ] Implement half-duplex channel arbitration, remote audio and PTT.
- [ ] Test with two authorized radio stations, including busy channel, connection loss, duplicate packets, latency and recovery.
- [ ] Demonstrate conversation both directions with walk-away handheld use.

## 3 — Automated services
- [ ] Verify handheld DTMF support and decode test tones.
- [ ] Implement command registry, local weather API and text-to-speech.
- [ ] Implement time, status, connectivity and battery replies (if telemetry exists).
- [ ] Queue announcements; avoid transmitting on busy channels.

## 4 — Mobile operation
- [ ] Add SBC or mini PC, mobile internet, suitable antenna, regulated fused power.
- [ ] Measure power draw, runtime, temperature and cellular connectivity.
- [ ] Validate restart recovery, outage behavior and safe unattended operation before deployment.

## 5 — Console
- [ ] Live station list, activity, alerts, connectivity and logs.
- [ ] Authenticated operator controls and browser PTT.
- [ ] Manual map pins and optional gateway GPS; no public location sharing by default.

## 6 — DMR
- [ ] Evaluate compatible DMR modem/hotspot, firmware and message formats.
- [ ] Receive predefined DMR SMS and route to the command engine.
- [ ] Return analogue speech to a configured FM channel; evaluate DMR text/voice reply.
- [ ] Test mode switching and separate radio architecture.
- [ ] Validate radio IDs and opt-in GPS reporting.

## 7 — Mapping and expansion
- [ ] Render estimated range circles with uncertainty.
- [ ] Add terrain-aware RF prediction and field measurements.
- [ ] Extend to multiple gateways with loop prevention and channel routing.
- [ ] Document deployment, upgrades and troubleshooting.

## MVP definition
Two licensed test operators communicate intelligibly in both directions through two simplex internet gateways. Neither handheld requires internet; PTT fails safe and transmissions stop when the connection fails. No DMR, GPS, mobile hardware or polished UI required for MVP.

## V1 migration adjustment
See [V1 baseline](V1-BASELINE.md). Phase 1 may use the proven SDR receive + separate analogue transmit design instead of a combined transceiver interface. First recover V1 code, reproduce authorized test messages and expose live FM PCM/audio plus receive activity. Phase 2 then adds network transport and channel arbitration; DMR SMS/Telegram/prerecorded responses can be retained as existing functionality once verified. No V2 acceptance criteria are marked complete until retested.

## Clean rebuild — revised immediate tasks
- [ ] Create new modular application skeleton, simulated RX/TX, event models, local database and basic dashboard.
- [ ] Integrate SDR++ live FM audio, then simulated two-node transport.
- [ ] Inspect salvaged transmitter and design single-USB audio/PTT interface with verified power budget.
- [ ] Add DMR SMS and GPS decoder adapters and native map/log storage.
V1 source recovery is optional, not a blocker. See [clean rebuild plan](V2-CLEAN-REBUILD.md).

## Hybrid voice acceptance
In addition to analogue-to-analogue, V2 core includes clear DMR voice decoding to audio, transport over IP, and remote FM output. First verify prerecorded authorized DMR voice fixture → PC audio → remote PC speakers. DMR RF encoding is optional future work. See [hybrid voice design](HYBRID-VOICE.md).

## 2026-11-30 — Mobile stations and SSTV imaging
Owner requested phone/iPad station operation, SSTV decoding/uploads and configurable camera snapshots/transfers. Preserve all approved map, voice and messaging ideas. Add virtual station role via secure mobile browser first, native physical mobile hosting as later feasibility; add Images toolbar item with expandable gallery and capture settings. SSTV analog PCM decoding/encoding and private IP photo transfer are independent; camera automation opt-in, visible, stoppable, local/private IP by default; RF remains disabled until appropriate equipment and authorization. See [mobile stations](MOBILE-STATIONS.md) and [imaging/SSTV](IMAGING-SSTV.md). Planned only, no implementation or device tests yet. V0.1.0 verification and core voice remain priority. £0 budget.

## Current canonical roadmap — 2026-11-30
The [MASTER-PLAN.md](MASTER-PLAN.md) supersedes the older order above and tracks all approved V2 features, pending acceptance and optional extensions. Preserve this historical roadmap; do not follow conflicting early technology proposals. Follow [CHANGE-CONTROL.md](CHANGE-CONTROL.md) before deviations.

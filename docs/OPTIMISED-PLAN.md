# V2 architecture decision — optimized implementation plan

Date: 2026-11-29. Status: proposed engineering baseline; no compatibility or performance tests completed. This refines the clean rebuild and hybrid voice plans.

## Goals
- Low cost using existing RTL-SDR, Windows PC and DM-32; no dependency on V1 code.
- One coherent application, independently testable modules and replaceable hardware/decoder adapters.
- FM-to-FM live voice first; clear DMR-to-FM live voice is also a core target, not DMR RF encoding.
- Local SMS/GPS/command data persisted before optional Telegram notifications.
- Identical software for fixed and vehicle stations, eventually Linux/SBC; no manual orchestration of multiple windows.

## Hardware decision
Prototype on the existing RTL-SDR and PC speakers/headphones with simulated TX. Unknown salvaged toy transmitter is not an approved gateway device; assess only after model, band, emissions, supply, duty cycle and applicable licence are established. Long-term prefer RTL-SDR plus a suitable authorized analogue transceiver with external audio, PTT and regulated power. A single FM/DMR radio is simpler physically but does not necessarily expose decoded SMS/GPS or raw DMR data to the PC. A digital hotspot adds DMR TX/networking but is unnecessary for FM output. USB audio and PTT can share one PC USB cable through a hub/interface; RF transmitter supply must be independently rated and isolated if USB budget insufficient.

## Software decisions (provisional until test)
- Receiver: SDR++ network/audio sink first; headless direct RTL-SDR later if justified. One hardware owner per dongle; multiple VFOs only inside captured bandwidth if supported. For DMR, use suitable unfiltered discriminator input, not ordinary filtered speaker audio.
- Decoder: evaluate DSD-FME for clear DMR audio and structured SMS/GPS extraction; verify exact DM-32 formats, licensing, Windows support and restart behavior. Keep separate adapter and supervised subprocess. Never decode protected or unrelated traffic.
- Audio: one common mono PCM format internally; resample as required. FM and clear DMR voice become the same audio event stream; text/GPS separate structured events.
- Network: first prove two computers with an existing Mumble/Opus server/client and speakers (audio-only proof, not final automated gateway). Evaluate headless adapter viability; if inadequate, use an established RTP/Opus stack such as GStreamer or SvxLink where appropriate. Do not write a custom codec or raw internet UDP protocol. Authenticated private IP connections, central coordination, one active talker per logical channel, reject stale/duplicate streams, heartbeat, bounded queues, fail-closed TX and no audio loop. Separate media path from reliable control/data path. No public RF or control endpoints by default.
- UI: Python/FastAPI, browser UI, WebSockets for status, SQLite local event store. Dashboard is a client, not the radio engine. Start engine headless; UI disconnection cannot leave TX active. Mock adapters default, TX disabled by default.
- Mapping: reported GPS, local SQLite, last-seen/stale indicator, opt-in location history/retention; no claim of continuous positioning. Coverage prediction separate. Telegram optional output only.
- DM-32 mode: analogue voice default for MVP; separate DMR data/voice and analogue receive channel as needed. Manufacturer documents dual watch but mixed-mode claims vary by hardware/firmware; test whether digital TX + analogue RX works reliably before making it default. No requirement to flash firmware.

## Development gates
1. Clean app skeleton, config, event bus, SQLite, simulated RX/TX, dashboard with status and test events. No real RF TX. Automated tests for malformed/duplicate GPS, events, PTT state/timeouts.
2. Two-computer voice proof on existing IP media stack, speakers only; measure latency, packet loss/reconnect and floor control.
3. RTL-SDR/SDR++ FM audio adapter; authorized signal/fixture; verify squelch and audio start/end.
4. Clear DMR speech fixture -> decoder -> same PCM -> remote speaker. Validate SMS and GPS separately using own/authorized fixtures.
5. Assess USB audio/PTT hardware, supply, licensing, RF isolation and fail-safes. Only then test authorized FM TX; no unidentified toy radio deployment.
6. Weather/TTS and commands, native mapping, Telegram optional, multi-node central coordination.
7. Portable node with measured power, thermals, cellular outage recovery and appropriate RF authorizations.

Proposed targets (not measurements): conversational audio latency under 500 ms when practical; measure end-to-end before selecting buffer sizes. No stuck PTT or stale playback after disconnect. Local GPS logging works offline. Settings persist, reconnect automatically with TX disabled until safe fresh state.

## References
- SDR++ user guide: https://www.sdrpp.org/manual.pdf
- DSD-FME examples: https://github.com/lwvmobile/dsd-fme/blob/audio_work/examples/Example_Usage.md
- Mumble voice protocol: https://github.com/mumble-voip/mumble/blob/master/docs/dev/network-protocol/voice_data.md
- GStreamer RTP: https://gstreamer.freedesktop.org/documentation/additional/rtp.html
- SvxLink/SvxReflector: https://www.svxlink.org/doc/man/man1/svxreflector.1.html
- Digirig audio/PTT: https://digirig.net/getting-started-with-digirig-mobile/
- Ofcom: https://www.ofcom.org.uk/spectrum/radio-equipment/amateur-radio-info

Regulatory authorization for both sites and use case remains a blocker for RF deployment, not for simulation. Do not assume PMR446 or low power automatically permits internet linking.

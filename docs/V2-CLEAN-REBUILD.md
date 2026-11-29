# V2 clean rebuild — design decision

Date: 2026-11-29. Owner clarified that V1 was unfinished and buggy; V2 should be a clean implementation, not a fork or dependency on V1. Old source may be consulted selectively as a reference.

## Confirmed equipment and history
- RTL-SDR USB dongle and SDR++ were used for reception; owner still has equipment, including modified transmitter.
- V1 decoded DMR SMS and automatically transmitted radio GPS coordinates, forwarded events to Telegram, and used a separate mapping program that posted maps back. GPS forwarding worked inconsistently and the main application did not persist positions.
- V1 used a separate AUX microphone connection and USB power for a salvaged transmitter. Exact TX model, power circuit, voltage/current and PTT contacts are still unknown.

## Hardware: one USB-A connection for TX
Goal: a tidy enclosed USB transmitter, with USB audio output, optional USB serial/GPIO PTT, isolated/level-matched microphone audio and regulated power. A USB hub can expose audio and PTT devices over a single upstream USB connection. Keep RTL-SDR as a separate USB receive device initially.
- Standard USB 2.0 and USB 3.x data ports provide nominal 5 V at up to 500 mA and 900 mA respectively after appropriate enumeration; actual port and device limits apply. Do not assume enough power for TX.
- Inspect the existing radio and USB modification; determine required voltage, peak TX current, and duty cycle before connecting power. If power exceeds port capability, use an appropriately rated external regulated supply / powered hub while retaining one upstream PC USB data cable. Prevent backfeed and protect supply.
- Do not connect raw USB data wires to analogue audio or battery terminals. Use a USB audio codec, suitable isolation/attenuation and fail-safe PTT switching.
- Retain VOX only as a provisional compatibility mode. Default TX disabled, hardware release and watchdog required for deployment. No live RF tests until authorization and bench safety are confirmed.
- Reference: https://digirig.net/getting-started-with-digirig-mobile/ ; https://www.usb.org/sites/default/files/D1T1-2%20-%20USB%20Type-C%20System%20Overview.pdf

## Software: independent modules
Use a new Python project, with a browser UI served locally, typed event models, SQLite, and replaceable receiver/transmitter/network adapters. Windows first (provisional), later Linux/SBC.
1. Mock receiver and transmitter; event bus, local SQLite, dashboard.
2. SDR++ audio output (network sink or audio device) as initial FM input; validate format and receive activity. Evaluate standalone RTL-SDR backend later.
3. Live FM audio between simulated nodes; half-duplex arbitration and fail-safe state handling.
4. USB audio transmitter adapter, optional VOX and then controlled PTT.
5. DMR SMS/GPS decoder adapter. Candidate DSD-FME, exact GPS packet format and decoder compatibility unverified.
6. Command services (weather/TTS, status) and optional Telegram sink.
7. First-party map and GPS persistence, coverage estimates, mobile deployment.

## GPS and mapping requirements
Process only authorized project traffic from consenting operators. A received coordinate report is a radio's reported location, not a triangulated position.
- Normalize radio ID, timestamp (received and source if available), latitude/longitude, decoder source and validation status. Optional accuracy only if actually provided.
- Validate coordinate ranges, handle malformed/duplicate/out-of-order reports, preserve last valid fix, mark stale reports and show age.
- Store positions locally in SQLite before notifying Telegram; separate data collection from UI and external notification. Use a retention policy, explicit opt-in and limited access; no automatic public sharing.
- Dashboard shows last known position and history, not an inferred live fix. Show coverage predictions separately.
- Test with synthetic GPS reports and known fixtures, including duplicate, invalid and stale inputs. Verify actual DM-32 GPS transmission format later.

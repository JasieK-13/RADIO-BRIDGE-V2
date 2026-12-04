# ADR — Native decoder and media integration

Status: proposed, 2026-11-30. Supersedes the earlier preferred DSD+/VB-CABLE/Mumble chain, while retaining it as a fallback. Budget £0 for software proof.

## Decision
Keep the user's hybrid RF path: clear DMR or FM input -> RTL-SDR -> decoded speech -> IP -> remote FM output. Do not encode DMR RF. Build one application with supervised, replaceable native decoder/media processes, not a new RF decoder or VoIP codec.
- Primary candidate: DSD-neo, which documents direct RTL-SDR, FM/DMR reception, decoded network audio and desktop NDJSON control/telemetry. Validate actual released Windows build and the DM-32 voice/SMS/GPS formats; API completeness and timing not yet tested.
- Fallback: DSD-FME with direct RTL/UDP output; DSD+ event parser with dedicated audio capture only if required for interoperability. SDR++ remains an independent troubleshooting tool, not required during normal operation.
- Integrate decoder via loopback PCM socket and local telemetry adapter; one process owns the dongle. Confirm PCM rates, channel/slot handling and active call indications from fixtures; no assumption of simultaneous reception on different frequencies.
- Media: GStreamer RTP/Opus over private authenticated network (LAN first, optional Tailscale later). Use established jitter buffer and codec. Separate reliable control/events, explicit call lifecycle, bounded queues and stale-packet rejection. Compare uncompressed PCM on LAN only for debugging. Mumble optional quick diagnostic, not production dependency.
- Python app orchestrates services, SQLite, UI, health and tests. Audio decoding and media processing stay in native engines. Keep decoder API loopback only. Optional webhook/Telegram isolated; no credentials in repo.
- TX sink defaults to speakers/mock, RF disabled. Existing AUX/VOX hardware is only a possible authorized bench prototype, after checking suitability and power. No hardware purchase before software proof. Proper fail-safe PTT required for unattended deployment; verify authorization at both sites. No public stream or unauthorized traffic. GPS opt-in, no recording by default.

## Permanent native gateway audio principles

Use replaceable device providers and discover the host API, endpoints and formats on each platform. Devices are never identified by fixed indices, vendor names or receiver software. Persist explicit user selections in station settings, using stable identifiers where a backend provides them and otherwise an unambiguous exact host API and device name. An absent, ambiguous or incompatible endpoint requires user action. Browser PC voice retains its own device preferences and shares the same exclusive broker lease.

Device rates and channel layouts are negotiated independently of the 16 kHz mono IP voice boundary. Use stateful reconstruction and anti-alias filtering, bounded queues and local timestamps. Device callbacks and DSP run independently of the broker loop. Native forwarding requires an explicit manual session. Stop on faults and lease loss; keep RF and unattended forwarding behind their separate approval gates. See [change record](CR-20261204-NATIVE-AUDIO-DEVICES.md).

## First coding sprint
1. Minimal clean Python repo skeleton, typed event contracts, mocked audio and RX/TX state, test fixtures, minimal status UI or CLI, dependency detection.
2. Test DSD-neo directly with existing RTL-SDR / authorized clear fixtures; verify intelligible voice, text and GPS, API event timing and direct PCM output. If needed, adapt to DSD-FME/DSD+ without rewriting core.
3. Integrate local PCM to speaker, then prove RTP/Opus between two local app instances, later two PCs. Test start/end, silence, packet loss, crash, reconnect and loop prevention. RF disabled.
4. Add native GPS/SMS storage, commands and GUI incrementally, then evaluate physical FM output.

## References
- https://github.com/arancormonk/dsd-neo
- https://github.com/arancormonk/dsd-neo/blob/main/docs/cli.md
- https://github.com/lwvmobile/dsd-fme/blob/audio_work/examples/Example_Usage.md
- https://gstreamer.freedesktop.org/documentation/additional/rtp.html
- https://gstreamer.freedesktop.org/documentation/installing/on-windows.html

All choices provisional until the proof passes; no tests or code have been completed by this ADR.

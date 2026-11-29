# Budget-first implementation decision

Date: 2026-11-29. Owner prioritizes existing equipment, zero initial spending and only essential minor purchases. This refines the optimized plan without changing the hybrid architecture.

## Fixed architecture
DM-32 clear DMR voice TX -> RTL-SDR -> decoder/vocoder -> normalized audio -> real-time IP transport -> remote audio sink -> suitable authorized analogue FM transmitter -> DM-32 FM RX. Mirror for reverse direction. Also support FM input; DMR SMS/GPS remain separate data events. No DMR RF encoder required. No protected or unrelated traffic.

## Budget
Reuse existing Windows PC(s), RTL-SDR, SDR++, headphones/speakers, cables and existing Wi-Fi. Use free software. Do not purchase a Pi, MMDVM, custom PCB, router or hosting before proving the core. Unknown toy TX is not approved for RF use; inspect its power and regulatory suitability. Only buy a suitable interface or authorized transmitter if needed. One SDR and one TX radio do not constitute two complete RF stations; borrow/reuse second-site equipment if possible.

## Transport decision
- First prove audio between existing PCs using free self-hosted Mumble/Opus, or two local simulated nodes when only one PC is available. Use LAN first.
- Evaluate established radio-specific USRP (PCM + key state) or RTP/Opus for integrated headless media. Avoid implementing a codec or telephone/SIP infrastructure. Raw PCM is acceptable for local test harness; do not expose unprotected UDP on the public internet.
- For distant sites, consider a personal private overlay such as Tailscale (free personal plan subject to terms), with access control; existing PC can host coordination. NAT relay may add latency; no uptime guarantee. Do not require paid hosting.
- Keep audio, call activity/half-duplex control, GPS/SMS and optional notifications separate. No actual RF output in prototype; TX disabled by default.
- DSD-FME documents decoded voice/analog UDP output. Validate actual DM-32 clear voice and data formats from authorized fixtures before integration.
- Evaluate decoded 8 kHz mono audio as a baseline, resample for media stack as required. Measure delay; do not buffer an entire message for live voice.

## First deliverable
New minimal Python app (Windows first), receiver/decoder adapter, simulated inputs, common PCM audio sink, event log and minimal status UI. Prioritize a complete end-to-end audio path over elaborate dashboard. Then add SMS/GPS persistence, commands and map. No purchase necessary for software stages. Both physical stations require lawful equipment and authorization before on-air tests.

## References
https://www.mumble.info/downloads/
https://www.rfc-editor.org/info/rfc6716/
https://github.com/lwvmobile/dsd-fme/blob/audio_work/examples/cygwin_bat/complete_usage_options.txt
https://tailscale.com/docs/account/manage-plans/free-plans-discounts
https://radiofoundry.org/docs/spec/usb-audio (USRP comparison; firmware functionality not assumed)

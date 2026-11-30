# Start here — milestone 1: decoded voice to remote speakers

Date: 2026-11-30. Budget £0. No tests completed yet. Windows-first, existing equipment, no RF transmitter output. Goal: prove clear DMR voice decode and independent real-time network audio, before implementing the full application.

## 1. Inventory
- [ ] Find existing DSDPlus.exe, FMP24.exe and launch scripts; record versions and whether already configured.
- [ ] Locate SDR++ and RTL-SDR dongle; do not open two applications that compete for the same dongle.
- [ ] Check whether VB-CABLE is already installed; download only from https://vb-audio.com/Cable/ if needed.
- [ ] Obtain Mumble client and server if needed from https://www.mumble.info/downloads/.
- [ ] Keep salvaged RF transmitter physically disconnected.

## 2. Local voice
- [ ] Open existing decoder setup and inspect startup device list and settings.
- [ ] Use an authorized clear DMR test recording or an appropriately authorized own-radio bench signal. Verify decoded speech on ordinary PC speakers first. Do not use third-party or protected traffic.
- [ ] If failure, save sanitized startup/error output and note versions; do not change multiple settings at once.
- [ ] Inspect sanitized DSD+ event lines separately for future metadata parser.

## 3. Virtual audio
- [ ] Install VB-CABLE if absent. Restore ordinary Windows default speakers/microphone after installation if changed.
- [ ] Select CABLE Input as DSD+ playback target, using the decoder version's device settings or documented output selector (-o where supported). Device numbers vary; do not assume a fixed number.
- [ ] Select CABLE Output as recording source in the receiving software. Use Windows Sound settings input meter or a test recorder to confirm audio.
- [ ] Do not send normal desktop audio into the cable.
- [ ] If SDR++ already uses the same virtual cable for raw demodulated input to DSD+, use a separate virtual audio path or existing FMP24 TCP input, never route DSD+ audio back into its own input.

## 4. Network proof
- [ ] Start Mumble server on an existing PC and two clients, first on same private LAN. Use headphones and unique user names. Restrict server to local trusted devices; no public port forwarding.
- [ ] First test ordinary PC microphone or synthetic audio with manual push-to-talk.
- [ ] Set sending client's input to CABLE Output; receiving client's output to speakers/headphones. Keep manual PTT for this test, not RF keying. Avoid processing that suppresses radio speech if possible.
- [ ] Verify intelligible authorized test speech remotely, note clipping, delay, interruptions and feedback.
- [ ] If no second PC, use local capture/playback first. Later test through a private overlay such as Tailscale.
- [ ] No RF output in this milestone.

## 5. Report results
Record software versions, selected devices (names), test source, local decode pass/fail, virtual capture pass/fail, remote playback pass/fail, estimated/measured delay and errors. Do not commit recordings or personal radio identifiers/GPS data without permission.

Next: implement the clean V2 app around validated audio and event adapters; not dependent on old source. Mumble is a proof-of-concept transport, not yet the final integration decision.

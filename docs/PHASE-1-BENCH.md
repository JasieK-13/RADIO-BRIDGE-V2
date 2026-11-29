# Phase 1 — DM-32 to PC: bench setup

Date: 2026-11-29. Status: research started; no physical tests yet.

## Confirmed from documentation (assuming DM-32UV)
- Manufacturer describes a Kenwood-style two-pin USB serial programming cable: https://www.baofengradio.com/blogs/news/programming-the-baofeng-dm-32uv-part-one-preparations
- The radio's accessory socket supports a speaker/microphone; USB-C is identified as a charging port. Do not assume USB audio.
- Candidate hardware: Digirig Mobile with K1 audio/PTT cable (https://digirig.net/product/baofeng-cables/ and https://digirig.net/getting-started-with-digirig-mobile/). Exact model compatibility and electrical levels still need verification. A DIY isolated USB audio/PTT interface is an alternative.

## Step A — inventory before purchases
- [ ] Confirm exact label/model/firmware and photograph radio accessory socket and cables.
- [ ] Count available radios, computers, speaker mics/earpieces, USB audio adapters and electronics tools.
- [ ] Confirm intended operating authorization and budget. Receive/audio-only tests do not require intentional RF transmission.

## Step B — free PC audio baseline
1. Disconnect the radio from any PC audio or programming cable.
2. On Windows open Settings > System > Sound, select the ordinary PC microphone and verify the input meter moves when speaking.
3. Open Sound Recorder, record 10 seconds of speech, play back with PC speakers/headphones. Record whether it is intelligible.
4. Optional: record an internally generated radio menu beep acoustically with the ordinary microphone; no RF transmission needed.

## Step C — next hardware test (pending inventory)
Select a verified isolated audio interface. Start receive-only, check audio level/clipping and confirm no accidental keying. Then controlled TX/PTT testing only on an appropriate authorized bench setup, with suitable dummy load where applicable. Test release on faults.

## Test record
| Test | Result |
|---|---|
| Exact radio model | Pending |
| Cable inventory | Pending |
| PC audio baseline | Not run |
| Wired RX audio | Not run |
| TX audio/PTT | Not run |

No wiring pinout or purchases have been approved yet. Keep stock firmware for initial tests. Ofcom guidance: https://www.ofcom.org.uk/spectrum/radio-equipment/amateur-radio-info .

## Revised starting point — V1 reuse
This document's single-transceiver interface is now an alternative, not a mandatory first purchase. See [V1 baseline](V1-BASELINE.md). The priority is to recover the existing SDR receiver/decoder and VOX audio playback paths, then test live FM audio transport between two simulated nodes. Inventory SDR, salvaged TX radio and original source. Inspect power safety before reusing the transmitter. Test only own/authorized signals and avoid transmitting until appropriate authorization and fail-safes are established.

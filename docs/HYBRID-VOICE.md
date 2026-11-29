# Hybrid DMR-to-FM voice gateway

Date: 2026-11-29. Owner clarification: gateway TX is an unidentified inexpensive toy-style analogue radio, modified previously for AUX audio, VOX and USB power. DMR RF transmission and encryption are not required for the initial build. V1 owner-reported demonstration was SMS/command to FM recorded response; live DMR speech to FM over internet is a V2 target, not an existing verified feature.

## Target voice paths
```mermaid
flowchart LR
 A[Handheld A: clear DMR voice] --> B[RTL-SDR A]
 B --> C[DMR voice decoder / AMBE+2 vocoder]
 C --> D[PCM audio and call events]
 D --> E[Low-latency IP audio]
 E --> F[Station B audio output]
 F --> G[Analogue transmitter B]
 G --> H[Handheld B: FM receive]
```
Reverse direction mirrors this architecture. Also support analogue FM reception to analogue FM transmission. DMR encoding and RF encryption are out of scope for MVP; do not decode protected or unrelated traffic. Only authorized participating radios and test signals. Handheld must be listening on the appropriate analogue channel for replies; mixed-mode/channel behavior must be verified rather than assumed.

## Common event and media paths
- FM demodulator -> PCM audio, RX start/end.
- Clear DMR decoder/vocoder -> PCM audio, call start/end, optional radio ID.
- DMR text/location decoder -> structured message or GPS event, not voice.
- Audio router -> local audio sink or authorized remote node; no automatic RF output in initial mock tests.
- Remote node -> bounded jitter buffer, audio level control, TX state machine -> FM audio interface.
- Commands -> prerecorded response or TTS -> same audio router. GPS -> SQLite -> map and optional Telegram.
- One RTL-SDR is initially tuned to one channel; do not promise simultaneous independent DMR/FM receive. Verify channel selection or mixed-mode detection; a second receiver may be required later.
- Half-duplex floor control, receiver gating, loop prevention, timeout, and PTT release on fault. Start with speakers/headphones and synthetic inputs, no RF.

## Decoder candidates
DSD-FME: https://github.com/lwvmobile/dsd-fme/blob/audio_work/examples/Example_Usage.md
DSD-neo: https://github.com/arancormonk/dsd-neo
Both are candidates for testing clear DMR voice decoding. DSD-neo also documents text/location support where sent. Validate DM-32 interoperability, Windows audio interfaces, vocoder dependency/licence and GPS format; do not assume every decoder supports this radio's SMS/GPS. Avoid vendoring dependencies until licensing reviewed.

## Hardware constraints
Unidentified toy transmitter is not approved for deployment. Verify exact band, power, emissions, electrical supply and applicable authorization; UK PMR446 is hand-portable, not base station or repeater use (Ofcom IR 2030). An authorized suitable transmitter may be required. No RF tests until confirmed. USB audio/control can be consolidated independently of transmitter RF choice; power depends on measured requirements.

## Acceptance sequence
1. Decode a permitted recorded clear DMR voice fixture to intelligible PC audio.
2. Simulate two nodes and send that audio over IP to remote speakers; measure latency and stop behavior.
3. Demonstrate same route with FM fixture; ensure command and GPS events do not enter voice stream.
4. Validate loss of network, busy channel, duplicate events and no loop.
5. Test authorized live RF only with suitable equipment and fail-safe TX.

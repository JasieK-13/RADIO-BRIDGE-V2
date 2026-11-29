# V1 — Working proof of concept

Recorded 29 November 2026 from the project owner's account. Original code has not yet been inspected or imported. The previous shared repository was not visible through the connected GitHub account.

## What V1 did
- SDR connected to PC served as RX: received analogue FM and decoded DMR SMS.
- A separate salvaged transmitter had its microphone input connected to PC AUX audio, with VOX triggering transmission.
- A longer initial beep woke VOX before the prerecorded response played.
- The salvaged TX radio had been modified to run from USB because its original battery connections were damaged. Electrical design and current condition are unknown; do not assume this is a suitable permanent power supply.
- Software ran in CMD, with no graphical interface.
- Received SMS was parsed: normal messages could be forwarded/logged to Telegram; predefined commands such as `!test` triggered prerecorded analogue audio responses.

```mermaid
flowchart TD
 A[Handheld DMR SMS] --> B[SDR receiver]
 B --> C[PC DMR decoder]
 C --> D[Message and command parser]
 D --> E[Telegram forwarding / log]
 D --> F[Prerecorded response]
 F --> G[PC AUX audio and VOX lead-in]
 G --> H[Separate analogue TX radio]
 H --> I[Handheld receives FM response]
```

## V2 strategy
Preserve the proven separation of SDR RX and radio TX as the initial architecture. Add live FM audio streaming as the primary new feature, rather than requiring a new bidirectional radio interface first.

- Recover V1 source and identify SDR hardware, decoder, language, command parser, audio playback and Telegram integration.
- Reproduce the original workflow from authorized own/test messages or saved fixtures; redact credentials and personal identifiers before importing anything.
- Expose decoded FM audio and receive activity to a new transport layer; first test with simulated streams on two PCs.
- Add bidirectional internet audio with half-duplex arbitration, loop/echo suppression, disconnect handling and bounded TX time.
- SDR may hear the local transmitter; suspend or gate receive forwarding during TX and evaluate interference/desensitization.
- Keep VOX/prerecorded responses as a temporary compatibility option, but use controlled PTT and fail-safe TX for a reliable deployment.
- Keep DMR SMS processing and the Telegram integration optional, separate from the FM voice path; add TTS and dashboard later.
- RF deployment and any forwarding of messages require appropriate authorization. Only process/log traffic intended for this project and agreed by operators. Avoid credentials or personal data in logs.

## Open questions
- Is the original repository still accessible by URL or through a local copy?
- Exact SDR model and decoder software (DSD/DSD-FME or another tool)?
- Exact TX radio, power circuit and present condition?
- Are the SDR, transmitter and source still available?
- Did V1 FM reception produce audio that the software could access, or was it only heard through a separate SDR application?
- Is the existing code Windows-only?

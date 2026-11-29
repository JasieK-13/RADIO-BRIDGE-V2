# Hardware and architecture

## System layout
Handheld A ↔ RF ↔ gateway transceiver A ↔ isolated audio/PTT interface ↔ computer A ↔ internet ↔ computer B ↔ interface ↔ gateway radio B ↔ RF ↔ handheld B.

Each gateway is a simplex, half-duplex access point initially, not a simultaneous transmit/receive repeater. A separate handheld and gateway radio are needed per active RF site. Local frequencies and operating conditions must be lawfully selected.

## Components and planning estimates (per gateway)
| Component | Role | Estimated cost |
|---|---|---:|
| Spare analogue radio | Local RF TX/RX | £20–35 |
| Isolated USB radio interface | RX/TX audio, PTT, optional COS/COR | £15–40 |
| Existing PC or SBC | Gateway engine | £0–65 |
| Cables / power adapters | Safe connections | £10+ |
| Optional LTE router | Mobile internet | £0–50 |
| Optional vehicle antenna | Local coverage | £15–30 |
| Optional independent supply | Vehicle operation | £20–40 |
| Future DMR modem | Digital data and voice | £35–80 |

Budget estimates only, not quotes. Basic prototype roughly £45–85 per gateway reusing a computer, excluding handhelds. Two sites, mobile hardware, SIMs, licences and hosting add costs. Do not order until compatibility is verified.

## Interface requirements
- RX audio to computer; TX audio to radio microphone input.
- Electronically controlled PTT that defaults to released.
- Prefer carrier/squelch detection (COS/COR); investigate whether the DM-32 exposes it. Audio-based detection is a prototype fallback.
- Check exact accessory connector wiring, audio levels, grounding and isolation against verified documentation; never assume all two-pin cables are identical.
- A programming cable is not necessarily an audio or digital modem interface.

## Software candidates
| Component | Candidate |
|---|---|
| FM gateway engine | [SvxLink](https://www.svxlink.org/) (provisional preference), [AllStarLink](https://allstarlink.org/) |
| Digital modem / networking | MMDVMHost, [HBNet](https://github.com/kf7eel/hbnet) |
| DM-32 firmware research | [RadioFoundry](https://radiofoundry.org/) — compatibility and recovery unverified |
| Automation | Python, weather API, Piper or another local TTS engine |
| Dashboard | FastAPI, WebSockets, Leaflet, OpenStreetMap, SQLite |

Start with two nodes; later introduce a central router/server for multiple stations, with authenticated control, heartbeat, bounded audio queues and loop prevention. Keep secrets out of source control. Internet security does not imply RF privacy.

## Design questions
- Windows development vs Linux/SBC runtime?
- Hardware COS or software detection?
- Which gateway radio supports sustained operation and external PTT?
- Direct link vs server rendezvous; how to handle mobile carrier NAT?
- Separate FM and DMR radios or validated single-device integration?
- How much latency and battery runtime is acceptable?

## Alternative initial gateway — V1 architecture (preferred for reuse)
SDR → PC FM demodulation/DMR decoder → application; PC audio output → separate analogue TX radio. The original used VOX with a lead-in beep. V2 adds an internet audio path and reliable receive activity events. Keep RX and TX mutually gated for simplex operation, avoid local RF feedback/desensitization, and migrate to fail-safe controlled PTT for deployment. See [V1 baseline](V1-BASELINE.md). No new audio interface purchase is required until equipment inventory and old code review.

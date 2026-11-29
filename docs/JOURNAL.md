# Project journal

## 2026-11-29 — Initial concept
**User idea:** use a Baofeng DM-32 and internet-linked RX/TX stations to communicate across arbitrary distances wherever local RF and internet permit. Leave a station in a car and walk away with a handheld. Support analogue first, then digital DMR predefined messages triggering analogue responses such as weather, and later maps, range circles and locations.

**Proposed approach:** build the RF-to-PC interface first, then a two-node FM bridge using an existing gateway engine, then add automated services, portable deployment, web UI, DMR and mapping.

**Decisions**
- Analogue voice is the first priority.
- Reuse available computers before buying SBCs.
- Treat all hardware and firmware choices as provisional.
- Keep FM and DMR paths separate until interoperability is tested.
- Fail-safe transmit behavior is an MVP requirement.

**Unresolved**
- Exact DM-32 model / firmware and connector capabilities.
- Appropriate licence and use case (amateur hobby versus licensed private/business communications).
- Number of spare radios, existing interface hardware, budget and target runtime.
- Engine and network topology choice.
- DMR SMS / GPS compatibility and potential firmware risks.

**Next action:** inventory equipment and verify the radio interface documentation, then build a simulated audio link.

## Future entries template
Date / goal / what was tried / results / decisions / blockers / next action.

Keep this journal factual; record measurements and completed tests separately from hypotheses.

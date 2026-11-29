# Safety, licensing and validation

## UK regulatory checks
- Consult current [Ofcom amateur radio licensing](https://www.ofcom.org.uk/spectrum/radio-equipment/amateur-radio) and [RSGB](https://rsgb.org/) guidance for permitted frequencies, power, identification, unattended/remote operation, internet linking and any coordination or authorisation requirements.
- The applicability of low-power gateway provisions to this exact setup is unverified. Do not assume licence class, power or an internet link alone authorises it.
- Amateur radio is for permitted non-commercial activity, not confidential private operational communications. Investigate appropriate business radio licensing if the intended use is private/business operations.
- Do not assume a programmable DM-32 is licence-exempt PMR446 equipment. Verify both sites' rules, including foreign jurisdictions if applicable.
- No live RF operation until authorization and test conditions are confirmed.

## Reliability and electrical safety
- Hardware/software fail-safe PTT release; watchdog and maximum transmit timer.
- Busy-channel lockout; no relay loops, stale queued speech or unintended repeated keying.
- On internet loss, no stuck PTT; require fresh valid state on reconnect.
- Appropriate isolation, levels, regulated/fused supply, antenna match and radio duty-cycle monitoring.
- No unattended vehicle deployment until thermal, power and regulatory checks pass. Never rely on this network as the sole emergency communications method.

## Validation sequence
1. Simulated WAV/audio test (no RF).
2. Bench test with suitable dummy load and/or authorised controlled test configuration.
3. Two-way speech, intelligibility, clipping and measured end-to-end latency.
4. Contention test, busy channel, application crash, reboot, cable disconnect, internet outage, reconnect.
5. Command tests: valid, malformed, duplicated, unavailable weather service and busy channel.
6. Battery runtime and temperature measurements before mobile operation.
7. DMR message interoperability tests with agreed IDs; verify mode/channel behavior.
8. Coverage field checks with consenting operators; compare predictions to measurements.

Record date, hardware/firmware, setup, expected and observed results, pass/fail and corrective actions. No test has been completed yet.

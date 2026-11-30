# V1 README — technical reference and lessons

Source: original DMR Bridge README supplied by project owner, 29 November 2026. This is a summary of the supplied documentation, not an independent audit of the source or test results. V2 remains a clean rebuild.

## Original design
RTL-SDR (FMP24 on Windows, SDR++ also used per owner) -> DSD+ -> live event file -> Python event parser -> optional n8n webhook.
Inbound local HTTP hook accepted confirmations and webhook acknowledgements. This was a metadata/event bridge, not a live voice media transport. The owner also described a separate AUX/VOX FM reply mechanism.

## V1 features worth retaining conceptually
- Python 3.8+, standard-library-only parser; configurable paths, station name/ID and filters.
- Live event file tailing, skip history option, poll interval, local JSONL log.
- Structured voice activity (talkgroup, radio ID, duration), text, GPS, command, system, alias, RX/TX, debug and unknown events.
- Radio aliases learned from group calls; previous aliases preserved.
- GPS: decimal coordinates and DMS/mixed format, hemisphere signs, speed in km/h, GPS/BDS/GPS+BDS mode. Example pattern: Lat:<decimal>NLong:<decimal>W. Use synthetic coordinates in fixtures rather than real personal location.
- Commands beginning with !; optional automation through n8n, optional inbound API-key hook.
- SHA-256 event-ID cache for duplicate prevention (120s configurable); source-based webhook echo guard.
- Configurable FMP24/DSDPlus process launcher on Windows; console commands and synthetic test events.
- V1 documentation describes cross-platform Python parser; DSD+/FMP24 tooling itself is Windows-oriented. MIT license applies to V1 bridge as described, not automatically to third-party decoder binaries.

## V2 proposed changes
1. Use existing DSD+ installation and FMP24 first if available. No need to buy a decoder. SDR++ remains an alternative. Test with authorized clear own/test traffic or fixtures only.
2. Separate media path (decoded speaker/PCM audio) from metadata path (event file). Voice activity lines are not live speech, and may only be written at call end; measure timing before using them for TX gating.
3. Windows audio capture: dedicated output device plus VB-CABLE (donationware) or WASAPI loopback on a dedicated device if available. Do not forward system notification sounds. No RF output during first tests.
4. Alternative decoder adapter: DSD-FME if DSD+ audio/event integration is inadequate or Linux deployment requires it. Do not couple core code to one decoder.
5. Event file tailer should handle partial lines, file rotation/truncation, encodings, restart and deduplication without losing legitimate repeated messages.
6. New SQLite store for events, radios, alias history and authorized GPS positions. Persist before sending optional notifications. GPS validation, timestamps, stale indicator, consent and retention. Unknown events local by default, not forwarded automatically.
7. Separate bounded asynchronous webhook delivery from media path. Optional n8n/Telegram. No default shared secret; keep hooks local unless intentionally secured. No secrets or personal data in debug logs.
8. Audio: one logical talker, bounded buffers, disconnect release and no loop; establish local playback then two-computer audio proof. No reliance on webhook acknowledgements for real-time voice.
9. Clean implementation using fixtures; review V1 source only if useful, retain attribution and MIT notices if copying original code with permission/under license. Do not vendor DSD+ executables without permission.

## First milestones
- Verify whether DSD+ and FMP24 are still installed and note versions.
- Decode an authorized clear DMR voice recording to PC speakers, and inspect a sanitized event log sample.
- Capture decoded audio independently of the event file; prove it plays on a second PC using existing IP audio software.
- Develop event parser tests from sanitized sample lines (voice, TMS, GPS, alias and unknown).
- Keep RF TX disabled until hardware, licensing and fail-safe checks are complete.

References: https://www.dsdplus.com/ ; https://vb-audio.com/Cable/ ; https://www.satsignal.eu/Radio/Using-DSD%2B.html

# CR-20261204-native-audio-devices

Owner approved local implementation on 2026-12-04 under A01, A02, G03, and G04 preparation. Earlier bench adapters required equal rates and numeric indices. The recorded owner bench case validated 48 kHz stereo signed 16-bit capture and playback, audible synthetic and captured audio, peak 32332 and RMS 9803.42, and no capture overflow. Nominally successful 16 kHz calls did not prove audibility. Device identity must therefore survive ordinary enumeration changes without selecting a different endpoint.

## Permanent design principles

- Native gateway audio is independent of receiver applications, cable software, radio vendors, and platform-specific device names. Providers discover available hosts, endpoints and formats at runtime. Linux and Windows use the same engine contracts with optional replaceable device backends.
- Store explicit input/output preferences in the existing station settings store. Browser PC voice keeps its separate browser-local device preferences and existing voice controls. Native settings default to unconfigured and idle. Resolve stable backend identifiers when provided, otherwise require an exact unambiguous host API and device-name match. A numeric index is transient. Missing, renamed, disconnected, duplicate or incompatible devices fail closed and require operator selection. Refresh and validation must expose actionable errors without choosing substitutes.
- Independently negotiate input and output formats. The initial qualified engine modes are sample-validated 16 or 48 kHz signed 16-bit PCM, one or two device channels. Use stateful anti-aliasing and reconstruction filtering at 48/16 kHz, reset filter history at discontinuities and keep the wire contract unchanged.
- One explicit manual send or listen session holds the existing native broker lease. Device callbacks and workers never invoke the broker. Bound queues, discard stale PCM, use silence for an empty playback queue, and release ownership on stop, timeout, fault or disconnect. Do not persist peer routes, active sessions or captured PCM. No automatic forwarding or RF.
- The optional backend is sounddevice/PortAudio. Keep no hardware dependency in the base application. Use simulated endpoints and isolated pinned peers for automated coverage. The approved manual proof is a time-limited two-station speaker test after a local device check, with RF equipment disconnected.

Keep core audio independent of station transport and use existing loopback action protection. Roll back by reverting the feature commits. The new optional station setting is inert on prior versions. No acceptance gate is closed by simulated verification.

## Local verification

Develop was fetched and verified at 7cebce3. Local merge 9f378e9 preserves the earlier feature commits, with no diff from develop for the CI workflow and auto-port test. The streaming engine uses a 127-tap 6.5 kHz low-pass at the 48 kHz boundary, with 3:1 decimation and polyphase interpolation. The test verifies exact counts, passband, greater than 40 dB alias rejection at the tested 11 kHz tone, and history reset on session change.

The final isolated Windows Python 3.11.1 suite passed 181 tests in 106.88 seconds. Both browser-free production TLS cases passed with 48 kHz stereo synthetic capture and different playback rates, including contention, disconnect and cleanup. Browser TLS compatibility passed. Five existing JavaScript test files, syntax checks, and the headless native controls refresh/save/listen/stop scenario passed. The existing Starlette/AnyIO deprecation warning was the only full-suite warning. Linux host APIs were simulated, and this milestone has not been exercised on real devices. No publishing, hosted Actions or hardware testing took place.

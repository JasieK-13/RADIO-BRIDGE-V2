# Receiver preparation and local verification — 2026-11-30

## Verified
Linux container with installed FastAPI 0.128.2, Uvicorn 0.48.0, pytest 9.0.2 and HTTPX 0.28.1. The three existing foundation tests passed; five new receiver preparation tests passed (8 total). Python source/test files were reconstructed from GitHub and checked against Git blob hashes; final server and receiver test hashes match the committed versions. The HTML fixture served for the HTTP root test was reconstructed, not a verified full frontend checkout. No full browser/launcher/Windows test or CI pass claimed.

## Added
- decoders/discovery.py: read-only PATH scan for candidate DSD-neo, DSD-FME, DSD+, RTL-SDR utilities and GStreamer executable names. Presence is not compatibility; non-PATH installs remain undetected. None found in this test environment.
- core/supervisor.py: explicit absolute executable path, no shell, start/status/stop, duplicate-start rejection and exit code reporting. Tested only with benign Python child processes. Not connected to hardware, UI or automatic startup. Direct child only; process trees, logs, executable provenance and decoder-specific arguments require later validation.
- GET /api/v1/diagnostics: local read-only status and candidate availability; no absolute paths returned, no execution or installation. Existing origin/host restrictions apply. RF remains disabled.
- Tests verify discovery, child lifecycle and API. No decoder protocol/PCM implemented.

## Next
1. Verify installation and real browser interface on owner's PC; confirm Windows and Linux CI.
2. Inventory existing decoder versions and USB SDR; discover local installed tools, manually locate non-PATH installations.
3. Verify candidate decoder documentation and authorized synthetic/recorded clear fixtures; implement normalized decoder event and PCM adapter against measured capabilities.
4. Local audio playback before network or physical transmission. No purchases or RF transmit tests until equipment/authorization verified.

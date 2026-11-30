# Changelog

## 0.1.0 — in development
- Approved classic map-first UI, simulation provider and persistent backend provider.
- Python FastAPI loopback API, SQLite simulation storage, safe simulated receiver state, Windows/Linux launchers, test suite and CI workflow.
- No real RF, decoder, networking, mapping calculations or message delivery.
- Verification pending; not a stable release.

## 2026-11-30 — Local tests and receiver preparation
8 Python tests passed in Linux using hash-verified backend/test source. Added read-only executable discovery, direct-child process supervisor and local diagnostics API. No decoder installed/started or hardware accessed. Full browser, installer, Windows and CI verification pending. See [receiver preparation](docs/RECEIVER-PREPARATION.md). No change to approved UI or feature roadmap.

## 2026-11-30 — Normalized receive pipeline
Added typed synthetic events, initial decoder adapter, mock source and receiver state reducer integrated with gateway storage. Seven isolated Linux tests passed against hash-verified event/mock/reducer modules; full updated repository suite and PC tests pending. No real decoder or PCM/RF yet. See [receive pipeline](docs/RECEIVE-PIPELINE.md). Next: synthetic PCM and bounded audio buffering. All approved features retained.

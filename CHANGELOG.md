# Changelog

## 0.1.0 — in development
- Approved classic map-first UI, simulation provider and persistent backend provider.
- Python FastAPI loopback API, SQLite simulation storage, safe simulated receiver state, Windows/Linux launchers, test suite and CI workflow.
- No real RF, decoder, networking, mapping calculations or message delivery.
- Verification pending; not a stable release.

## 2026-11-30 — Map M1: live synthetic map (feature branch, not merged)
- Station list is now fully user-managed (owner request): no seeded sample data anywhere; Settings gains add/remove station with name + coordinates; links and message recipients derive from configured stations; compose validates against the station list. Nothing location-related is committed to the repository — positions exist only in the local SQLite runtime directory (gitignored), generated/edited at runtime. CR-20261130-user-stations.
- Added `mapping/geodesy.py` (stdlib-only haversine distance, initial bearing, great-circle interpolation) with 15 unit tests.
- Backend: persisted station positions in SQLite, validated `set_station_position` action, `stations`/`links` (distance, bearing, path) in the status snapshot; 13 new map API tests.
- Opt-in device location: "Use device location" button requests browser geolocation and stores source "device" with accuracy (metres) and updated-at; validated backend-side (6 more tests). CR-20261130-device-location.
- Automatic location probing: persisted `auto_location` setting (default off, 1–60 min interval), validated `set_auto_location` action, timer-driven probes that skip unchanged fixes and disable on permission denial (8 more tests).
- Frontend: `map.js` replaces the static schematic with a Leaflet/OpenStreetMap basemap, geodesic link paths, GPS markers/trail, layer toggles and an offline SVG fallback. Loaded from unpkg CDN with SRI; no vendored files. CR-20261130-leaflet-cdn. Position editor moved to the Settings panel (owner request).
- Locally: full suite 58 passed on Windows/Python 3.14.10. `node --check` not run locally (Node unavailable on this machine); browser permission prompt and real-device acceptance pending. RF unaffected.

## 2026-11-30 — Local tests and receiver preparation
8 Python tests passed in Linux using hash-verified backend/test source. Added read-only executable discovery, direct-child process supervisor and local diagnostics API. No decoder installed/started or hardware accessed. Full browser, installer, Windows and CI verification pending. See [receiver preparation](docs/RECEIVER-PREPARATION.md). No change to approved UI or feature roadmap.

## 2026-11-30 — Normalized receive pipeline
Added typed synthetic events, initial decoder adapter, mock source and receiver state reducer integrated with gateway storage. Seven isolated Linux tests passed against hash-verified event/mock/reducer modules; full updated repository suite and PC tests pending. No real decoder or PCM/RF yet. See [receive pipeline](docs/RECEIVE-PIPELINE.md). Next: synthetic PCM and bounded audio buffering. All approved features retained.

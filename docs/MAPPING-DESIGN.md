# Network map — core product feature

Date: 2026-11-30. Owner requests a permanent map showing stations, live communication links, separate RX/TX estimates that learn from own transmissions, consent-based location sharing, GPS history/trails, and cooperative multi-station location estimation. Keep classic single-page UI. Mapping UI is a priority alongside voice; core voice implementation still precedes advanced estimation.

## Change records (per CHANGE-CONTROL.md)

### CR-20261130-user-stations — status: approved (owner request 2026-11-30)
- **Master IDs:** M01 (sample positions removed), D02 (compose recipients follow the station list). Branch feature/map-m1-leaflet, PR pending.
- **Original plan:** M01 seeds clearly-fictional sample station positions (DEMO-02/DEMO-03) so the map has something to show; compose targets those demo stations.
- **Proposed deviation:** Seed nothing. The station list starts empty and is entirely user-managed: Settings gains add/remove station with name + coordinates; the local station has no position until set; links and message recipients derive from configured stations. No coordinates of any kind are committed to the repository — all position data exists only in the local SQLite runtime directory (gitignored) and is generated/edited at runtime.
- **Why and evidence:** Owner requested removal of mock data and runtime-only generation ("GitHub never stores any of the data").
- **Alternatives:** Keep seeded samples (rejected by owner); store positions in source defaults (rejected — violates the requirement).
- **Impact:** Removes the `DEMO-*` station concept from backend actions and UI; `add_station`/`remove_station` actions added; compose validates against configured stations; `provider.js` standalone preview updated to match. No RF, no external transmission.
- **Tests/acceptance/rollback:** 58 tests passing locally (Windows, Python 3.14.10), including empty-start, add/remove/validation, links-require-local-position, compose-requires-station, persistence. Rollback: revert to the previous seeded model (git history).
- **Owner decision and date:** approved by owner request, 2026-11-30.
- **Implementation commit:** on branch feature/map-m1-leaflet (user-managed stations commit).
- **Remaining gaps:** browser acceptance of add/remove flows; master checklist updated after merge.

### CR-20261130-device-location — status: approved (owner request 2026-11-30)
- **Master IDs:** M01 (branch), M02 (partial, pulled forward). Issue #8, branch feature/map-m1-leaflet, PR pending.
- **Original plan:** M01 = basemap + manual/sample positions + geodesic links + toggles + offline fallback. Device location was M02 ("opt-in automatic device/GNSS/manual/paired-phone source") after authenticated peer sharing.
- **Proposed deviation:** Implement the local-station portion of M02 inside the M1 branch: one-click "Use device location" and an opt-in "Automatically probe device location" setting (persisted, default off, 1–60 min, fail-closed on permission denial). No peer sharing, authentication or remote visibility.
- **Why and evidence:** Owner requested device-based estimated location during M1 review. Browser geolocation is the only available sensor; the gateway has no GNSS hardware yet. Local-only storage keeps it within the existing privacy boundary.
- **Alternatives:** Wait for M02 (blocks owner request); manual entry only (owner found it insufficient); gateway GNSS (no hardware, £0 budget).
- **Impact:** Backend: new `auto_location` setting + validated `set_auto_location` action, `accuracy_m`/`updated_at` on station entries. UI: checkbox/interval controls in the map panel. No shared contract break beyond the documented settings/station schema extension in UI-API-CONTRACT. No RF, no external transmission. Partial overlap with the other contributor avoided (no core/state.py edits beyond the position action already in M1).
- **Tests/acceptance/rollback:** 8 new backend tests (validation, persistence, API) + browser verification with stubbed geolocation (grant and deny paths). Rollback: remove the action and controls; setting defaults off and is inert.
- **Owner decision and date:** approved by owner request, 2026-11-30 (position editor moved to Settings panel).
- **Implementation commit:** 9c611a2, 25f0c85 (branch).
- **Remaining gaps:** real permission prompt and varied-device behaviour untested; M02 sharing/auth still open.

### CR-20261130-leaflet-cdn — status: proposed
- **Master IDs:** M01. Issue #8, branch feature/map-m1-leaflet, PR pending.
- **Original plan:** MAPPING-DESIGN prescribes Leaflet + OpenStreetMap for M1 but does not specify delivery mechanism.
- **Proposed deviation:** Load Leaflet 1.9.4 CSS/JS at runtime from the standard unpkg CDN with SRI integrity attributes and a built-in offline SVG fallback, instead of vendoring the library into the repository.
- **Why and evidence:** Avoids committing third-party files; SRI pins exact content; the fallback keeps the dashboard usable offline; tile-provider policy respected (normal browser tile requests only, attribution shown).
- **Alternatives:** Vendor Leaflet files (larger repo, license/update burden); self-written renderer (rejected — don't reinvent).
- **Impact:** Internet required for the basemap; offline mode uses the schematic fallback. No backend change.
- **Tests/acceptance/rollback:** Browser-verified tiles render and fallback engages when Leaflet is absent; node --check pending (no Node locally). Rollback: revert index.html script tags and restore the static schematic.
- **Owner decision and date:** pending.
- **Implementation commit:** 5b3a0c2 (branch).
- **Remaining gaps:** CDN availability over time is not guaranteed; vendoring remains an option if owner prefers.

## M1 status — 2026-11-30 (master ID M01: branch implemented — not verified/accepted)
Status: branch implemented on feature/map-m1-leaflet (merged to develop per owner instruction 2026-11-30; verification/acceptance pending). Requirement ID M01 from MASTER-PLAN.md. Deviations recorded: CR-20261130-user-stations (no seeded sample data; user-managed station list; nothing location-related committed to the repository), CR-20261130-device-location (partial M02), CR-20261130-leaflet-cdn.
M1 scope implemented: real Leaflet/OpenStreetMap basemap with offline SVG fallback; user-managed stations (add/remove, name + coordinates) persisted only in the local SQLite runtime directory; geodesic links with distance/bearing from the stdlib-only `mapping/geodesy.py` (spherical approximation, labelled); GPS report markers/trail from the simulation tools; layer toggles; position editor (manual entry, "Use device location", opt-in auto-probe) in the Settings panel. No seeded coordinates exist anywhere in the source tree. Next: M2 authenticated peer location sharing.

## Map layers and semantics
- Station markers: fixed/manual or opt-in device location, source, accuracy, last updated, stationary/mobile. Station sends its own coordinates to authenticated peers, never infer exact location from IP. Browser geolocation requires permission/secure context and represents browser device, not necessarily remote gateway; use gateway-local GNSS/OS position, manually configured coordinates, or deliberately paired phone. IP geolocation is coarse optional fallback only and may be wrong with VPN/mobile. No auto collection until opted in.
- IP links: connected peer topology, traffic direction, active call state and latency. Geodesic WGS84 surface distance and bearing are visual geographic references, not actual internet routing nor RF propagation. Use Leaflet + GeographicLib or Leaflet.Geodesic. Distinguish IP from RF paths.
- RX/TX coverage: separate initial model assumptions (frequency, antenna heights, gains, power, receiver sensitivity, terrain/clutter). Start with clearly labelled approximate radius only if parameters known; unknown means no ring. Terrain-aware prediction later (ITU-R P.1812 candidate; effective Earth radius, terrain profile, Fresnel clearance), directional polygons and uncertainty. Observed reception samples are not coverage guarantees.
- Calibration: use only own/consenting participating radios and opt-in GPS-tagged reception observations. Store positive reception and explicit failed controlled checks separately; no signal is not automatically failure. RX observed distances do not prove TX coverage; TX needs receiver acknowledgment or controlled return reports. Group by station/configuration/radio and direction; moving gateway position timestamp matched to observation. No automatic expansion/contraction after single signal, no claim to infer distance from raw SDR level alone. Keep predicted and measured layers distinct.
- GPS: validate format, coordinates, timestamp, source and radio authorization. Latest position marker with age and accuracy (unknown if absent), optional trail, retention, pause/delete/export. Late/duplicate reports not treated as new movement; break trails across long gaps; recorded trail is not a road route. Route planning separate optional future feature. Only trusted stations/consenting own radios; never collect unrelated traffic.
- Cooperative estimates: research only, disabled until calibrated with own/consenting participating radios. With one receiver no unique position; two generally ambiguous; three or more suitably separated stations receiving same authorized transmission may support rough range-based multilateration if measurements are comparable. Signal strength varies with antenna, transmit power, receiver gain, multipath, terrain and shadowing; report uncertainty/insufficient data, not precise coordinates. No localization from internet packet timing; TDOA requires precise timing/synchronization not established by existing ordinary RTL-SDR setup. GPS reports are preferred ground truth, distinguish estimated vs reported. Do not attempt tracking unregistered/third-party radios.

## Implementation boundaries
mapping/positions.py, geodesy.py, coverage.py, observations.py, estimation.py; UI mapping adapter separate from radio core. Proposed schema: station_locations (source/accuracy/time), radio_positions, reception_observations (consented source, station location/time/config and direction), coverage_model_versions; estimates derived and labeled with method, confidence, age and evidence. Backend publishes versioned map snapshots and incremental events. Persist opt-in only, authenticated peer sharing per layer, expiration and offline status. No external map requests containing coordinates unless user enables provider; tile providers see requested map area. Use Leaflet with attribution, respect tile service usage policy; no bulk offline tile download from public OSM service.

## Milestones
M0 permanent schematic mock with toggles, no actual coordinates/estimates/telemetry; map-preview.js in static frontend.
M1 real basemap, manually entered station locations, geodesic links, distance/bearing and simulation fixtures.
M2 authenticated peer location sharing, explicit device permission, last-seen and active IP link state.
M3 authorized radio GPS plotting, opt-in trails and retention.
M4 separate modeled RX/TX and observed reception layer; field calibration only after lawful equipment/permissions.
M5 terrain profiles and directional predictions.
M6 cooperative coarse localization feasibility research using consented fixtures, validation and uncertainty; no guarantee current hardware supports it.
No new spending; no actual map backend or live positioning implemented yet.

References:
https://blog.cyclemap.link/Leaflet.Geodesic/api/index.html
https://developer.mozilla.org/en-US/docs/Web/API/Geolocation_API
https://support.maxmind.com/knowledge-base/articles/maxmind-geolocation-accuracy
https://www.itu.int/rec/R-REC-P.1812/en
https://onlinelibrary.wiley.com/doi/10.1155/2017/2569645
https://leafletjs.com/examples/quick-start/

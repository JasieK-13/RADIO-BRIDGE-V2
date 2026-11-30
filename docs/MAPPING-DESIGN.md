# Network map — core product feature

Date: 2026-11-30. Owner requests a permanent map showing stations, live communication links, separate RX/TX estimates that learn from own transmissions, consent-based location sharing, GPS history/trails, and cooperative multi-station location estimation. Keep classic single-page UI. Mapping UI is a priority alongside voice; core voice implementation still precedes advanced estimation.

## M1 status — 2026-11-30 (implemented on develop via feature branch)
M1 is implemented with synthetic data only: real Leaflet/OpenStreetMap basemap, manually entered station positions persisted in SQLite, geodesic links with distance/bearing computed by a new `mapping/geodesy.py` module, GPS report markers/trail from existing synthetic records, and layer toggles. Opt-in device location is also supported: a "Use device location" button requests browser geolocation (the browser permission prompt is the consent step), stores the fix with source "device", its reported accuracy in metres and an updated-at timestamp, and labels it clearly — a browser/device position may differ from the gateway position and is never shared or transmitted. A local schematic SVG fallback renders when Leaflet or the tile service is unavailable (offline). Leaflet is loaded from the standard unpkg CDN with SRI integrity attributes; no files are vendored and no coordinates leave the station except the map area requested by the tile server. Positions default to clearly fictional sample coordinates; the `set_station_position` action accepts only the local or demo stations and validates ranges. RX/TX rings and the uncertainty area remain illustrative demo circles, not computed coverage (M4+). Map data travels inside the existing status snapshot (`stations`, `links` keys) so the provider contract is unchanged. Next: M2 authenticated peer location sharing.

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

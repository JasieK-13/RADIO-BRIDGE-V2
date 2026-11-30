# Map appearance and modeless windows — owner request 2026-11-30

Requirements F02/M01; extends CR-20261130-viewport-dialogs. Owner requests user-configurable station points, connections, RX/TX and other map layers, and draggable independent utility windows which stay open until explicitly closed. Changes limited to frontend on feature/station-markers (PR #17). Main working snapshot f8ff81c6 remains unchanged.

## Implementation
- map-appearance.js: validated versioned browser localStorage preferences, independent local/configured/test point colour/size/shape/outline/opacity, label visibility/style, link/GPS trail colour/width/dash/opacity, RX/TX/inferred-area stroke/fill/opacity, GPS point style; immediate preview and map update; reset one/all. Values clamped, colours restricted to hex, no arbitrary CSS input. Preferences per browser origin, not synced or stored in gateway database. Storage failure falls back to session-only.
- map.js applies styles to Leaflet and offline schematic; station identity suffixes retained; labels toggle permanent visibility (hover details remain); static stored-position link appearance no longer implies RX activity. No radius/coordinate/routing or actual radio setting changes. Existing example rings are not measured coverage.
- floating-windows.js: modeless independent Tools/Messages/Commands/Settings, draggable title bar (pointer and keyboard arrow keys), raise on click/focus, one window per section, explicit X closure, no modal overlay, clamped to viewport, internal scrolling. Open windows survive state refresh; active input edits defer replacement. Window placement is session-only.
- app.js, index.html, style.css connect modules. No backend, schema, dependency, hardware or network changes. Coordinate with networking branch (shared app.js).

## Verification
Four JS modules syntax parsed; 12 isolated preference/formatting/reset/validation checks and 7 mocked window lifecycle/drag/clamp checks passed in JS runtime. Mock tests are not actual browser or full regression; real visual, pointer/touch and persistence testing pending. Earlier 59 Python tests apply to baseline before these changes. No merge or main changes.

## Acceptance
Open multiple windows, drag each, click map through uncovered area, resize viewport, close one without closing others; verify keyboard movement and explicit X, Settings form edits and backend polling. Select each appearance group, change colours, shapes, widths and opacity, confirm both map and preview, close/reopen, refresh browser, reset one/all, check offline schematic and small windows. Check layer visibility and distinction between local/test/configured stations. Run full Python regression and JS checks; review before merge. Roll back by returning to main.

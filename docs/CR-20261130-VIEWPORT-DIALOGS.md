# CR-20261130-viewport-dialogs — Owner UI acceptance feedback

Owner approved change 2026-11-30: dashboard should fill the browser window, resize to available space, and avoid whole-page scrolling; remove repeated Tools/Messages/Commands/Settings controls and open in-app windows for each. Original layout used in-page expandable sections. Requirements F02/F04/G01, M01. Reason: first owner PC test showed excessive scrolling and duplicate controls. Preserve classic styling, permanent map, radio controls, event log, message/GPS summaries, station management, and RF disabled. No dependencies, hardware, storage/API, protocol or cost changes. Small viewports may require internal scroll, not a guarantee of every control fitting simultaneously.

## Evidence before change
Owner supplied CMD output at commit 8362660: Windows, Python 3.11.1, pytest 9.0.2, 59 passed, 1 dependency deprecation warning in 2.60s. Application installed and launched; map OK, overall UI OK except requested layout changes. Not evidence for new branch or every browser acceptance item. Issue #9 records exact result.

## Implementation
feature/viewport-dialogs modifies index.html, app.js, style.css and map.js only. Native modal dialog with close button and Escape, one toolbar, internal panel scroll, viewport flex/grid, Leaflet resize observer, preserve station form drafts and update selected coordinates. Keep existing provider/backend. No merge performed. feature/network-net1 also edits app.js: coordinate with #3, preserve its real peer state when integrating; do not take either whole file blindly.

## Acceptance and rollback
Test browser sizes 1920x1080, 1366x768, 1024x768, mobile portrait, very short windows and browser zoom. Verify no document scroll, map pan/zoom/resizing, accessible overflow and dialog open/close/Escape/focus return, form submission and draft retention, event/filter, simulated RX/SMS/GPS/fault, persistence/reconnect. Ensure no fake links imply actual network. Run full pytest and JS syntax checks, report exact commit/platform. Owner review before merge into develop; rerun regression after merge. Rollback by reverting scoped UI PR; no database migration. Hardware preparation continues separately. Browser acceptance and full regression on this branch pending.

## Owner screenshot follow-up
Owner tested the viewport branch and reported clipped map/event/messages/GPS headings and wrapped ISO timestamps. Removed negative heading margins inside overflow containers, allocated more space to activity panels, kept small-window overflow within the workspace, and displayed compact UTC timestamps with original values on hover. No changes to backend data or networking. JavaScript parsed successfully; four isolated timestamp formatting checks passed. Actual browser sizing and regression on the revised branch remain pending. Owner can pull the branch without editing CSS. PR #16 remains unmerged.

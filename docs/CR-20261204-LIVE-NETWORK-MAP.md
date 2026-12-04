# CR-20261204-live-network-map — local operational view

Owner approved Phases 1 and 2 on 2026-12-04. Development starts from `7c4626f` on `feature/live-network-map` for review into `develop`. Requirements are M01, partial M02, N01, N02, D02 and F02. Coverage demonstrations leave M04–M06 and the G06 acceptance gate open.

The existing map shows stored positions and illustrative links. Add a local operational view from the existing status snapshot. Project verified direct peers using their persistent network station IDs. Draw their shared positions as uncertainty areas, give connection lines distinct provenance, and keep station details and map controls stable through polling. Add a movable Network Monitor for local connection state changes and genuine queued and received IP text activity. Use the existing 30 km RX, 15 km TX and 7 km inferred demonstration values in both renderers. Preserve manual/test features, existing dashboard and chat behavior, voice controls, settings, and message animation timing.

Keep the runtime API and existing provider calls compatible. The frontend exposes its connection freshness through optional browser-provider callbacks. Continue to use operator verification, existing position consent, and the local dashboard trust boundary. The monitor uses verified peer state transitions, existing local link diagnostics, and queued or received IP text metadata. Its activity list retains up to 100 observations for five minutes in browser memory. Local appearance and filter preferences are separate from authorisation.

Silvasta coordination is required before any change to remote topology, activity sharing, location refresh/withdrawal, voice observation, or relay path metadata. Issue #27 can produce contradictory direct-link status. Display that as uncertain without changing backend presence. Scope excludes RF calculations, propagation, triangulation, hardware, routing, fingerprint verification, encryption and voice transport.

Verify the projection and both renderers using synthetic fixtures, then run full Python and JavaScript regression in an isolated checkout. Keep the running station on `develop`. Roll back by reverting the reviewed feature work. Browser-local map filter preferences can remain inert in earlier builds.

## Verification

- Windows Python 3.11.1, pytest 9.0.2. First run had 129 passes and an intermittent sender-label mismatch in `test_peer_text_message_roundtrip` (`BASE-01` versus `Alpha`). The repeat passed all 130. Both used isolated test station data and loopback ports with subprocess UPnP and external STUN disabled.
- Node 24.13.0 parsed all 21 JavaScript source and test files. Six of seven test files passed, including the new map projection and geometry cases and all existing chat and map animation assertions. The original settings test on `develop` still expects 82% for the splitter. PR #26 tracks the separate 90% test correction.
- Headless Edge with synthetic responses exercised Leaflet 1.9.4, SVG without Leaflet, and fallback on complete tile failure. The checks covered missing locations, duplicate display names, disconnected and reconnected peers, two simultaneous pulses, details focus across polling, window movement and resizing, and saved controls. Both renderers retained unchanged marker and area nodes across 30 separate snapshot frames.
- Publication and CI do not establish independent review, Linux desktop acceptance, or network-wide visibility. The [TLS race](https://github.com/JasieK-13/RADIO-BRIDGE-V2/issues/27) remains a separate issue.

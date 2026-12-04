# CR-20261204-live-network-map — local operational view

Owner approved Phases 1 and 2 on 2026-12-04. Development starts from `7c4626f` on `feature/live-network-map` for review into `develop`. Requirements are M01, partial M02, N01, N02, D02 and F02. Coverage demonstrations leave M04–M06 and the G06 acceptance gate open.

The existing map shows stored positions and illustrative links. Add a local operational view from the existing status snapshot. Project verified direct peers using their persistent network station IDs. Draw their shared positions as uncertainty areas, give connection lines distinct provenance, and keep station details and map controls stable through polling. Add a movable Network Monitor for local connection state changes and genuine queued and received IP text activity. Use the existing 30 km RX, 15 km TX and 7 km inferred demonstration values in both renderers. Preserve manual/test features, existing dashboard and chat behavior, voice controls, settings, and message animation timing.

Keep the provider and runtime API unchanged. The frontend can expose its own connection freshness without a backend field. Continue to use operator verification, existing position consent, and the local dashboard trust boundary. The map and monitor do not send telemetry, add recording, change peer configuration, or invent delivery receipts. Local appearance/filter preferences are separate from authorisation.

Silvasta coordination is required before any change to remote topology, activity sharing, location refresh/withdrawal, voice observation, or relay path metadata. Issue #27 can produce contradictory direct-link status. Display that as uncertain without changing backend presence. Scope excludes RF calculations, propagation, triangulation, hardware, routing, fingerprint verification, encryption and voice transport.

Verify the projection and both renderers using synthetic fixtures, then run full Python and JavaScript regression in an isolated checkout. Keep the running station on `develop`. Roll back by reverting the reviewed feature work. Browser-local map filter preferences can remain inert in earlier builds.

# Shared development plan — 2026-11-30

## Active work and evidence
Owner JasieK-13 and collaborator SilvastaTheProot (write access confirmed). Both may use their own AI. GitHub is shared project memory; chats and unpushed work are not visible to the other AI.
- Silvasta: feature/map-m1-leaflet, 6 commits ahead and 0 behind develop at initial check before this coordination commit, 16 changed files, no open PR. M1 Leaflet/OSM basemap, spherical great-circle calculations, manual/sample positions, browser location request, map fixtures/tests and offline schematic fallback. Branch changelog reports 49 Python tests passed on Windows/Python 3.14.10; not independently reproduced here; JS checks and device permission acceptance still pending. Real basemap is not live peer telemetry. Screenshots show street-level zoom; no proof of real network or RF. Dark mode requested/approved as next UI enhancement, not verified implemented. His proposed LoRa support is an optional side project, not core voice replacement.
- JasieK / ChatGPT: reserve issue #10 PCM and audio buffering, use new feature/audio-pcm branch from latest develop when starting implementation. Keep work in audio/ and tests; avoid core/state.py, app.js, style.css, map files and shared docs while M1 active unless coordination necessary. No audio implementation started in this coordination session.
- #9/#11 foundation regression shared; owner PC acceptance when home. #12 mobile and #13 SSTV research available after task claim. Do not auto-assign someone else's account. Use issue comments before starting.
- Shared file overlap: map branch modifies core/state.py, app.js, index.html, style.css, workflow, README, CONTRIBUTING, CHANGELOG, JOURNAL and mapping docs. Review both sides, preserve receiver pipeline and safety. Map branch's geodesy is spherical approximation, not full WGS84 ellipsoid. Real device location must be opt-in; review tile-provider consent, local-only position, demo labels, deletion/reset, and no remote forwarding before approval.

## Working agreement
1. At session start fetch latest develop, read AGENTS.md, HANDOVER.md, this file and open issues/PRs. Compare active branches and check issue comments. No assumption another AI's changes are merged.
2. Claim one issue with branch, scope, expected shared files; tell other contributor before modifying common contracts. New ideas become issues, not silent architectural changes.
3. Work on feature branches; push small commits with test evidence. Use branch-specific notes or PR body instead of competing edits to shared journal/changelog while work is ongoing. Do not force push, merge own PR, change main, or access credentials.
4. Open draft PR targeting develop early; include issue, scope, contract changes, test commands/results, screenshots with synthetic data, limitations and outstanding tests.
5. When owner home: review map PR diff, sync develop into feature branch, resolve conflicts explicitly; run full Python tests and JS syntax checks; launch actual app, verify settings persistence, RX/SMS/GPS simulation, message draft, map pan/zoom, offline fallback, opt-in location denied/allowed and reset; check disabled RF. Review privacy/OSM attribution/usage, no remote control exposure. Test dark theme if included; separate PR preferable. Merge approved work into develop only; pull latest on both sides, rerun tests on merged head. Owner controls stable main promotion.
6. At session end update issue/PR with branch/head, completed items, test evidence, outstanding problems, next task. Update canonical HANDOVER/JOURNAL after merge. No fabricated test results.
7. Any unsafe or scope-changing integration (live TX, real radio collection, remote API, new paid tools) needs separate owner review and applicable authorization.

## New ideas from collaborator conversation
- Optional LoRa integration (Meshtastic, likely MeshCore; confirm intended project name). Text/GPS/status first, use transport-specific adapters and normalized data events; separate mesh node identity from RF gateway identity. Explicit trusted participants, no automatic relaying of third-party mesh traffic, deduplicate and expire, keep local/IP/mesh delivery labels distinct. Voice research only: constrained throughput, protocol/codec compatibility and UK SRD limits, not assume live VoIP over LoRa. Synthetic fixtures first; no device purchase or live TX. References https://meshtastic.org/docs/overview/mesh-algo/ and https://www.ofcom.org.uk/spectrum/radio-equipment/short-range-devices .
- Optional dark mode: retain locked classic layout and default light theme; use CSS variables, theme selector Light/Dark/System, persistence and readable contrast; no redesign. Coordinate map tile theme separately.
- Optional friend's CPU-only VM for a private development/testing node. No GPU required for current API/tests. Start modest (2–4 vCPU, 4–8 GB RAM as proposal, not benchmark); separate runtime data, synthetic fixtures only, no credentials/personal GPS, no RF hardware assumed. Use trusted private network/SSH or controlled remote desktop; keep localhost API private (SSH tunnel if appropriate); do not expose directly on public internet. Availability and access not confirmed; friend controls VM; optional not mandatory.
- Product remains radio-focused situational-awareness/network dashboard, not an ATAK clone or tactical system. Preserve agreed voice, map, mobile, messaging, SSTV and camera priorities.

## Next checkpoints
A: map M1 PR and full regression; optional dark mode separately.
B: PCM module PR with synthetic audio and bounded buffers; merge after tests.
C: owner PC test, decoder inventory and authorized fixture compatibility.
D: local audio proof, two simulated stations, then real private IP voice after validation.
E: mobile, messaging, real map peer updates, SSTV and other independent tasks. LoRa optional side project behind adapter; core DMR receive -> IP voice -> analogue FM output unchanged.

## Mandatory shared tracking
The [master checklist](MASTER-PLAN.md) is the canonical scope and delivery record. Both contributors must follow [change control](CHANGE-CONTROL.md), link requirement IDs, record deviations and material approvals, keep branch-only/integrated/verified/accepted separate, and rerun regressions after merging. Do not silently skip or remove requirements. Update the checklist on evidence, not estimates. Old roadmap notes are historical.

# Shared development plan

## Active work and evidence
Owner JasieK-13 and collaborator SilvastaTheProot (write access confirmed). Both may use their own AI. GitHub is shared project memory; chats and unpushed work are not visible to the other AI.
- As of 2026-12-04, `develop` is the shared integration baseline. Map M1, dark mode, PC voice and chat (PR #21), and packet sync (issue #23) are integrated. See the [handover](HANDOVER.md) for verification and acceptance gaps.
- SilvastaTheProot continues issue #24 on `feature/e2e-relay` and networking development. His historical network design is preserved at `archive/feature-network-plan-2026-12-04`.
- Issue #10 and draft PR #18 track separate PCM and audio experiments on `feature/audio-pcm`. Preserve that work for reuse during analogue SDR integration.
- Coordinate changes to shared state, protocol and UI files through the relevant issue/PR. Device location remains opt-in. Review consent, tile-provider behavior and synthetic station labels when touching map or location code.

## Working agreement
1. At session start fetch latest develop, read AGENTS.md, HANDOVER.md, this file and open issues/PRs. Compare active branches and check issue comments. No assumption another AI's changes are merged.
2. Claim one issue with branch, scope, expected shared files; tell other contributor before modifying common contracts. New ideas become issues, not silent architectural changes.
3. Work on feature branches; push small commits with test evidence. Use branch-specific notes or PR body instead of competing edits to shared journal/changelog while work is ongoing. Do not force push, merge own PR, change main, or access credentials.
4. Open draft PR targeting develop early; include issue, scope, contract changes, test commands/results, screenshots with synthetic data, limitations and outstanding tests.
5. Before integration, sync with `develop` and resolve conflicts explicitly. Run the full Python and JavaScript checks plus browser, privacy and RF-disabled acceptance checks relevant to the change. Merge approved work into `develop` after review and rerun regression on the merged head. The owner controls stable `main` promotion.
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

## 2026-11-30 — Early connectivity change (CR-20261130-network-first)
Owner authorized earlier networking for easier multi-instance tests. See [change record](CR-20261130-NETWORK-FIRST.md). NET-0/1 loopback-first authenticated station control, separate runtime dirs/ports, identities, heartbeat/reconnect may proceed in parallel with A01 PCM and receiver preparation; NET-2 media requires agreed PCM contract, G04 voice gate unchanged. Silvasta networking #3; JasieK/ChatGPT audio #10; coordinate shared files. Map M1 integrated according to current master plan, acceptance pending. feature/network-plan contains proposed design only at initial check; no runtime networking implementation verified. Direct-first P2P/rendezvous, standards-based NAT traversal and relay/overlay options require separate security/technical review before WAN deployment; no router changes, public dashboard, RF or spending. All checklist items and acceptance gates remain. This supersedes previous strict sequential scheduling and old map-branch ownership notes, not the product architecture.

## 2026-11-30 — Owner-approved working baseline and branch policy
Owner approved the improved viewport layout after visual testing and requested main as the protected working project snapshot. CR-20261130-viewport-dialogs: 59 Windows tests passed on earlier commit 8362660; owner visually approved UI through 0c28b33; no backend changes in that UI branch. Main may now contain an explicitly owner-approved development baseline, NOT a V1.0 release or claim of complete acceptance. Keep main usable: no direct experimental writes, no force pushes. New work on feature/fix branches from current develop; PR into develop after review/regression; main only updated to a reviewed working snapshot with owner approval. Both AI contributors must coordinate shared UI files; networking branch remains separate. Full post-UI regression and remaining acceptance gates still pending. Branch protection is a policy, not enforced by this connector. Marker visibility improvement is separate follow-up branch, not included in this baseline.

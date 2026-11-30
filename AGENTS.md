# Radio Bridge V2 — instructions for all contributors and coding agents

Read this file and [project handover](docs/HANDOVER.md) before modifying code. Repository owner: JasieK-13. SilvastaTheProot is an intended collaborator; GitHub access must be granted by the owner. Do not assume access or use another person's credentials.

## Workflow
- Actual development is on develop. Main is the stable/reference branch and is not current. Create feature/<short-name> or fix/<short-name> from latest develop; submit PRs targeting develop. Do not force push, merge your own PR, or change main without owner approval. These are workflow conventions, not enforced branch protection.
- Check open issues and PRs before starting. Comment which task you are taking; use small scoped commits. Coordinate edits to shared core/UI contracts. Avoid overwriting concurrent edits; refresh before commit.
- Read the relevant ADR and design docs; latest approved decisions in HANDOVER.md supersede obsolete early notes. Preserve older journal entries as history.
- Keep approved classic Windows-style single-page UI, permanent large map, compact RX/TX/network controls, prominent Tools/Messages/Commands/Settings and planned Images controls. Do not redesign without owner review.
- Python 3.11+ (3.12 preferred), Windows/Linux, browser frontend plain HTML/CSS/JS, FastAPI, SQLite. Keep frontend/provider independent of core; use specialized existing tools behind adapters, not reinvent decoder/codec. No new paid services/hardware or unreviewed dependency downloads.
- Run tests and report exact results/environment and untested paths. Never claim tests ran if they didn't. Use synthetic fixtures. Do not commit secrets, personal locations, real radio traffic, private images, runtime DBs or proprietary decoder binaries.
- RF output is disabled at present. Do not enable real TX, unattended transmission, live decoder ingest, external remote control or location collection without explicit review, appropriate equipment, permission and safety tests. Use own/consenting radios only, no protected/encrypted or unrelated traffic. No blind replay or auto PTT after reconnect. Current loopback API is not an authenticated remote access solution.
- Update docs/JOURNAL.md, CHANGELOG.md and relevant issue/PR with changes, test evidence, limitations and next steps. Avoid speculative completion percentages.

## Build
Windows: setup.bat then start.bat; .venv\\Scripts\\python.exe -m pytest.
Linux: sh setup.sh then sh start.sh; .venv/bin/python -m pytest.
Python package install: python -m pip install -e ".[test]".
Browser at http://127.0.0.1:8765. Use separate temporary RADIO_BRIDGE_DATA_DIR for tests. Do not expose port externally.
Run node --check on changed JS. Current CI workflow targets Windows and Linux; confirm actual results rather than assuming green.

## Start here
See docs/HANDOVER.md for exact current status, module locations, latest priorities and ownership boundaries. Start with a task not already claimed. Ask owner before architectural changes or purchases.

## Active collaboration coordination — 2026-11-30
Read [shared development plan](docs/SHARED-DEVELOPMENT.md) at the start of every session. SilvastaTheProot write access confirmed; his feature/map-m1-leaflet branch contains M1 work, not yet merged. Branch reports 49 Windows Python tests passed; independently unverified here. Our next work is issue #10 on separate feature/audio-pcm branch, avoiding shared UI/state files during M1. Dark mode approved as optional classic theme; LoRa text/GPS and experimental voice feasibility, plus optional CPU-only private test VM, recorded as proposals. Do not merge until owner review and full integration checks. Use issue/PR notes to avoid conflicting journal edits; update canonical docs after merge. This supersedes earlier proposed task split.

## Mandatory plan control and completion rules
Before coding read [MASTER-PLAN.md](docs/MASTER-PLAN.md) and [CHANGE-CONTROL.md](docs/CHANGE-CONTROL.md). The master checklist is canonical for delivery scope/order/status. Cite requirement IDs in every issue/PR; branch-only code is not completed. Any deviation from the approved plan must be logged with original decision, reason, impact, tests, rollback and approval before implementation; material changes need owner approval. Minor bug fixes within scope may proceed with PR notes. Preserve old decisions and blocked/deferred requirements. No silent architecture changes, scope deletion, self-merge or ticking off unverified work. Follow quality gates and full post-merge regression. These are contributor rules, not automatic GitHub enforcement.

## 2026-11-30 — Early connectivity change (CR-20261130-network-first)
Owner authorized earlier networking for easier multi-instance tests. See [change record](docs/CR-20261130-NETWORK-FIRST.md). NET-0/1 loopback-first authenticated station control, separate runtime dirs/ports, identities, heartbeat/reconnect may proceed in parallel with A01 PCM and receiver preparation; NET-2 media requires agreed PCM contract, G04 voice gate unchanged. Silvasta networking #3; JasieK/ChatGPT audio #10; coordinate shared files. Map M1 integrated according to current master plan, acceptance pending. feature/network-plan contains proposed design only at initial check; no runtime networking implementation verified. Direct-first P2P/rendezvous, standards-based NAT traversal and relay/overlay options require separate security/technical review before WAN deployment; no router changes, public dashboard, RF or spending. All checklist items and acceptance gates remain. This supersedes previous strict sequential scheduling and old map-branch ownership notes, not the product architecture.

## 2026-11-30 — Owner-approved working baseline and branch policy
Owner approved the improved viewport layout after visual testing and requested main as the protected working project snapshot. CR-20261130-viewport-dialogs: 59 Windows tests passed on earlier commit 8362660; owner visually approved UI through 0c28b33; no backend changes in that UI branch. Main may now contain an explicitly owner-approved development baseline, NOT a V1.0 release or claim of complete acceptance. Keep main usable: no direct experimental writes, no force pushes. New work on feature/fix branches from current develop; PR into develop after review/regression; main only updated to a reviewed working snapshot with owner approval. Both AI contributors must coordinate shared UI files; networking branch remains separate. Full post-UI regression and remaining acceptance gates still pending. Branch protection is a policy, not enforced by this connector. Marker visibility improvement is separate follow-up branch, not included in this baseline.

# CR-20261130-wan-scaffold — WAN surface present but inert

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)** — scaffolding only.

Affected master IDs: N01, N02 (future work; no completion claimed).

## Original decision
WAN features (public binding, NAT traversal, discovery, relay, data saver,
IPv4/IPv6 selection) remain unimplemented pending the separate WAN
security/technical review (NETWORKING-PLAN.md §17).

## Reason
Owner asked for all necessary WAN pieces to be present in the code and UI but
disabled/not used, so the surface exists before the review without changing
runtime behaviour.

## What was added
- `net/wan.py`: a single source of truth describing the planned WAN
  capabilities, each with status `blocked`/`planned` and the reason.
- Snapshot: `network.wan = {enabled: false, status, features[]}` in both the
  disabled and live views.
- Server / Peers tab: a disabled checklist rendering that description, with
  the statement that no WAN code path is active.

## What was NOT added (and must not be inferred)
- No public bind acceptance, no NAT/UPnP/PCP/ICE code, no discovery client or
  server, no relay carry, no data-saver enforcement, no address-family
  switching.
- No persisted WAN settings that could be flipped at runtime; no hidden
  actions. `validate_bind_address` still refuses public addresses.
- No new dependencies, network calls or router interaction.

## Tests
- `test_wan_scaffold_is_inert`: summary is disabled with only blocked/planned
  features; snapshot carries the same in the disabled view.
- Existing full regression (no behaviour change).

## Rollback
Delete `net/wan.py`, the snapshot key and the UI block. No runtime behaviour
depends on any of it.

## Enablement path
Each feature needs its own change record after the WAN review (vetted
NAT/ICE evaluation, relay trust-boundary decision, consent model for discovery,
data-saver limits tied to NET-2 media). This record enables nothing.

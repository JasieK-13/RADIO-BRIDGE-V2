# CR-20261130-peer-text-smoke — temporary peer text messaging

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)** — temporary test
facility on `feature/network-net1`.

Affected master IDs: **D02** (messaging — explicitly **not** completed), **N00**
(test facility only).

## Original decision
Message delivery is D02; NET-0/1 is control-only (CR-20261130-network-first).

## Reason
The owner wants a rudimentary two-way text exchange between two authenticated
instances during the multi-instance trials, to exercise the peer link end-to-end
before audio exists.

## Scope (deliberately minimal)
- Text only, 1–500 characters, sent over an **already-established authenticated
  peer link**; recipients are connected peers only.
- New bounded `MSG` frame in the existing JSON protocol (schema-validated,
  sequence-deduped, rate-limited, queued like every other control message).
- Inbound messages are stored in the local inbox (`messages`) with sender label,
  remote station id and `transport: "peer (test)"`.
- Outbound messages are recorded in the local outbox with status
  `Queued to peer link (test; no receipt)`.
- **No** delivery receipts/acks, retries, store-and-forward, offline queueing,
  attachments, SMS/FM/DMR delivery, or new crypto. No new dependencies.
- Message text is not shared beyond the addressed peer; no location, audio or
  content logging beyond the existing local synthetic records.

## Impact
`net/protocol.py` (MSG schema), `net/link.py` (dispatch), `net/manager.py`
(send/receive plumbing), `core/state.py` (`send_peer_message` action),
`web/static/app.js` (test form in the Messages panel, connected peers only).
RF/TX, audio, map data and the WAN design are untouched.

## Tests
- Schema limits: empty and overlong bodies, malformed `msg_id`.
- Two-process: A→B and B→A delivery into the inbox; queued status recorded;
  offline peer refused with HTTP 400; full regression (all existing tests).
- `node --check` via CI (Node unavailable locally).

## Rollback
Remove the `MSG` branch, the action, the test form and this record's UI note;
identity, heartbeat, peer management and the transport are unaffected.

## Not D02 acceptance
No delivery guarantees, receipts, retry or full messaging UX. D02 stays
unchecked; this facility must be removed or superseded when D02 is implemented.

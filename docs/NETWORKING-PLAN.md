# Networking stack plan — V0.4 Internet communication

Date: 2026-11-30. Status: **proposed design — nothing implemented, no code on this branch.**
Branch: feature/network-plan. Issue: #3. Master IDs: N01, N02, G04 (V0.4). Depends on V0.3 audio (A01/A02, issue #10, owned by the other contributor — interfaces only, no duplication).

## Purpose

Connect two Radio Bridge V2 gateways over private internet links so decoded voice, call state and later text/GPS events flow between stations. This plan defines the stack, the protocols, the module boundaries, the fail-safe rules and the staged acceptance path. It follows ADR-001-NATIVE-INTEGRATION and the MASTER-PLAN V0.4 requirements; nothing here changes the canonical plan. Any deviation discovered during implementation must be logged per CHANGE-CONTROL.md before code.

## Requirement trace

| Master ID | Requirement | Where this plan covers it |
|---|---|---|
| N01 | Two simulated nodes, stable station identities + capabilities; authenticated peer transport; explicit routing | Identity + capabilities (§2), transport (§3), control plane (§4) |
| N01 | Prove transport choice before committing | NET-2 media proof with measurements (§9) |
| N02 | Half-duplex arbitration, no feedback loops, queue/expiry/dedup, heartbeat, offline status, reconnect; **no automatic PTT resumption** | Floor control (§5), reliability (§6) |
| G04 | Bidirectional audio between two computers/virtual nodes, no physical TX, outage/failure tests | NET-4 end-to-end gate (§9) |
| ADR-001 | GStreamer RTP/Opus media; separate reliable control/events; explicit call lifecycle; bounded queues; stale-packet rejection; LAN first, Tailscale later | §3, §4, §5, §6 |
| AGENTS | RF disabled; fail-closed TX; no blind replay or auto PTT after reconnect; loopback API stays local-only; no secrets committed | §7, §8 |

## 1. Design principles

- **Real-time media, reliable control.** Audio is RTP/Opus UDP with a jitter buffer — late packets are dropped, never replayed late. Control/events are reliable, ordered, bounded JSON messages. Never mix the two.
- **Explicit configuration, no autodiscovery.** Peers are configured by the operator (host:port + link secret). A node talks only to configured peers.
- **Fail-closed.** Any disconnect, timeout, duplicate or unknown message resets call state to IDLE. Reconnect never resumes PTT automatically — a fresh, explicit floor request is required.
- **£0.** GStreamer (free), Python stdlib sockets/TLS, Tailscale personal plan only as an optional overlay candidate (subject to its terms, no paid tier).
- **No custom codec or raw public UDP.** Opus via established GStreamer elements; all traffic inside a private LAN or private overlay; nothing exposed publicly.
- **Runtime-generated secrets only.** Link secrets and certificates are generated at runtime into the local data directory (gitignored). The repository contains no credentials of any kind.

## 2. Station identity and capabilities (N01)

Each node already has a persistent runtime identity (`LOCAL-xxxxxx`, SQLite). Extend the snapshot with:

- `capabilities`: list such as `["voice_tx", "voice_rx", "messages", "gps_rx"]` (honest — TX stays a capability flag only until V0.5 authorizes physical output).
- `protocol_version`: integer, checked at HELLO; mismatch → link refused with a clear status.
- Peer entries: `{id, name, address, port, status, last_seen, capabilities}` shown in the existing Network panel (replacing the static "Offline" row) and editable in Settings via the same add/remove pattern as stations (M01 precedent).

Implementation: `src/radio_bridge/net/identity.py` (validation, capability model).

## 3. Transport (N01)

- **LAN first:** direct sockets — TCP for control, UDP for RTP media.
- **WAN later:** same code over Tailscale overlay addresses. No protocol change; the overlay only replaces addressing. Tailscale remains a *candidate* until the two-PC milestone; if it proves unsuitable the deviation is logged and alternatives (WireGuard directly, self-hosted rendezvous) are recorded.
- **Two simulated nodes on one PC:** two app instances with separate `RADIO_BRIDGE_DATA_DIR` values and different ports, over `127.0.0.1` — this is the primary N01 test harness and needs no network hardware.

Implementation: `net/transport.py` (TCP JSON stream with 4-byte length framing; UDP send/recv wrappers), no threads per peer — single-threaded async or selector loop per node.

## 4. Control plane (N01)

Reliable, ordered, bounded JSON messages over TCP.

- **Authentication:** TLS with runtime-generated self-signed certificates, pinned by fingerprint exchange recorded in peer config (manual verification step for the operator, like SSH). Alternative considered: shared-secret HMAC framing. Decision deferred to implementation spike NET-1 — whichever is chosen, secrets live only in the local data dir. (This is a minor implementation choice within N01, not a scope change.)
- **Message types:** `HELLO` / `HELLO_ACK` (identity, caps, protocol version), `PING` / `PONG`, `CALL_OFFER` / `CALL_ANSWER` / `CALL_BYE` (floor), `MSG` (station-to-station text — reserved, implemented with D02), `GPS` (reserved, M03), `ERROR`.
- **Bounds:** max message size 64 KiB; incoming queue bounded (drop-oldest for non-critical types); sequence numbers for dedup/ordering.
- **Framing:** 4-byte big-endian length + UTF-8 JSON. Single implementation used by both nodes — no asymmetry.

Implementation: `net/protocol.py` (message schema + validation, mirrors `decoders/events.py` style).

## 5. Media plane (ADR-001, N01/N02)

GStreamer RTP/Opus between app instances.

- **TX pipeline:** appsrc (PCM frames from the audio pipeline — see §8) → audioconvert → opusenc → rtpopuspay → udpsink (peer).
- **RX pipeline:** udpsrc → rtpjitterbuffer → rtpopusdepay → opusdec → audioconvert → appsink (PCM frames to the local audio sink).
- **Parameters (proposed, measured before commit):** Opus mono, 48 kHz input, 20 ms frames, 16–24 kbps (speech-grade; radio audio is narrowband), jitter buffer 60–120 ms, GStreamer's existing elements only — no custom codec work.
- **Stale-packet rejection:** rtpjitterbuffer drops late packets; the appsink also drops frames older than the buffer window (bounded, real-time).
- **No RF in V0.4:** media endpoints are speakers/headphones, synthetic PCM and files only. Physical TX wiring is V0.5 (T01/T02) and out of scope here.

Implementation: `net/media.py` (GStreamer adapter behind a small interface so it can be mocked; the app never talks GStreamer directly).

## 6. Floor control — half-duplex arbitration (N02)

Explicit call lifecycle, one logical talker per channel:

```
IDLE --CALL_OFFER--> OFFERED --CALL_ANSWER--> ACTIVE --CALL_BYE--> IDLE
                     | (timeout 10 s) --> IDLE          | (any error/disconnect) --> IDLE
```

- **Floor request:** local RX start (from the receive pipeline, when audio flows) requests the floor automatically; browser PTT is a future manual override (mobile/virtual stations).
- **Contention:** first offer wins on a tie (compare offer timestamps/ids); losing node queues one pending offer and notifies the UI — no busy-loop re-offering.
- **Loop prevention:** every audio packet/control message carries `session_id` (per-call random) + `origin` node id; messages with `origin == self` or an unknown `session_id` are dropped. v1 links are point-to-point, so no relaying exists; the tags future-proof multi-hop.
- **Dedup:** RTP sequence numbers and control sequence numbers; duplicates dropped silently.
- **Fail-closed:** call state resets to IDLE on any error, timeout or disconnect. No automatic re-keying, no blind replay of queued voice.

Implementation: `net/floor.py` (state machine + pure reducer, unit-testable like `core/receive.py`).

## 7. Link health and reconnect (N02)

- Heartbeat `PING` every 5 s; peer marked OFFLINE after 3 misses (~15 s); UI shows last-seen age.
- Reconnect: exponential backoff (2 s → 60 s cap) with jitter; on reconnect both sides re-HELLO and reset floor state.
- **No automatic PTT resumption ever** — after any reconnect the floor is IDLE until a fresh explicit request succeeds.
- Peer status and link state exposed in the existing status snapshot (`network.peers` becomes live), so the UI contract stays familiar.

Implementation: `net/link.py` (per-peer state: CONNECTING / ONLINE / OFFLINE / REJECTED).

## 8. Interface to the audio pipeline (V0.3, other contributor — do not duplicate)

The audio contributor owns A01/A02 (PCM frame contract, synthetic WAV, local playback). This plan consumes those interfaces only:

- **`AudioSource` protocol** — emits `(frame_bytes, seq, timestamp)` PCM frames. The network TX pipeline subscribes.
- **`AudioSink` protocol** — accepts decoded PCM frames. The network RX pipeline feeds it.
- **`NetworkProvider` protocol** — the audio pipeline does *not* import networking; the gateway wires source → network → sink. Both sides can be developed and tested independently with mocks.
- Shared-file coordination: `net/` files are new; the only shared surface is `core/state.py` (peer list in snapshot) — coordinate before editing it, exactly as the map work did.

## 9. Staged implementation and gates (all synthetic, RF disabled)

| Stage | Scope | Exit evidence |
|---|---|---|
| **NET-1** | Link manager: peer settings + runtime secrets, TCP JSON protocol, HELLO/CAPS/PING, heartbeat, reconnect, peer status in snapshot/UI. Two instances, one PC. | Unit tests (protocol validation, framing, dedup) + two-process tests (handshake, caps exchange, timeout → OFFLINE, backoff, re-HELLO). |
| **NET-2** | Media transport proof: GStreamer RTP/Opus between two local instances with synthetic PCM (A01 fixture). | Measured latency/jitter/loss on loopback; stale-packet rejection test; silence handling; start/stop without leaks. |
| **NET-3** | Floor control: offer/answer/bye, contention, mid-call disconnect → both sides IDLE, no auto-PTT. | State-machine unit tests + two-process contention/failure tests. |
| **NET-4 (G04)** | End-to-end gate: two computers (or two VMs), synthetic voice both directions, outage/failover, UI shows live peers. | Bidirectional audio proven, measurements recorded (latency, loss, recovery time), no physical TX. |

Each stage: small scoped commits on a feature branch from develop, tests with exact commands/platform/results, changelog/journal entries, PR targeting develop, full regression before and after merge. Tailscale overlay evaluation happens between NET-2 and NET-4 only if the two-PC test needs WAN; LAN proof comes first (ADR-001).

## 10. UI impact (minor, within locked design)

- Network panel: live peer rows (name, status LED, latency, last-seen) instead of the static "Offline" row.
- Settings: "Peers" add/remove form mirroring the station editor (M01 pattern), including fingerprint acceptance step.
- No new pages, no redesign; RF/TX safety indicators unchanged.

## 11. Security and privacy checklist

- No public endpoints; control and media stay inside LAN/private overlay.
- Link authentication (TLS pinned or HMAC) on the control channel; media flows only between authenticated peers after HELLO.
- Secrets generated at runtime in the local data dir; `.gitignore` already excludes the runtime directory; nothing secret is committed.
- Logs never contain secrets, audio content or personal data; peer addresses are operator-configured.
- Decoded traffic remains own/authorized-only (existing project rule).

## 12. Change records

None proposed. This plan follows ADR-001 and MASTER-PLAN N01/N02/G04 without deviation. If the NET-1 spike shows TLS pinning is not workable on the target machines, a CR for the control-channel auth mechanism will be opened before committing to an alternative.

## 13. Open decisions for the owner

1. Control-channel auth: TLS with pinned fingerprints vs HMAC shared secret (recommend TLS pinning; decided in NET-1 spike).
2. Floor default: automatic on RX start (gateway mode) — proposed default; browser PTT remains a later manual override.
3. Peer configuration UX: address + fingerprint acceptance in Settings (proposed above).
4. Whether to test Tailscale now or only when WAN is needed (recommend: only when WAN needed, per ADR).

## 14. Next steps

1. Owner reviews this plan; implementation claim on issue #3 with a new `feature/network-net1` branch once V0.3 A01 (PCM contract) lands, to avoid duplicated interface work.
2. No code on this branch beyond this document.

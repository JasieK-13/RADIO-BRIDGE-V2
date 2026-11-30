# Networking stack plan — V0.4 Internet communication

Date: 2026-11-30 (amended 2026-11-30 per owner request — see §14 change records).
Status: **proposed design — nothing implemented, no code on this branch.**
Branch: feature/network-plan. Issue: #3. Master IDs: N01, N02, G04 (V0.4). Depends on V0.3 audio (A01/A02, issue #10, owned by the other contributor — interfaces only, no duplication).

## Purpose

Connect Radio Bridge V2 gateways **directly to each other (P2P)** over private, TLS-encrypted links so decoded voice, call state and later text/GPS events flow between stations. Nodes may exchange peer contact details with consent, traverse home NATs with UPnP where available, and fall back to relay or overlay paths where NAT traversal is impossible (mobile/CGNAT). All firewalling is default-deny. This plan defines the stack, protocols, module boundaries, fail-safe rules and staged acceptance path. It follows ADR-001 and MASTER-PLAN V0.4; the P2P/UPnP/peer-exchange direction is an owner-approved amendment recorded in §14.

## Requirement trace

| Master ID | Requirement | Where this plan covers it |
|---|---|---|
| N01 | Two simulated nodes, stable station identities + capabilities; authenticated peer transport; explicit routing | Identity + capabilities (§2), transport (§3), control plane (§4) |
| N01 | Prove transport choice before committing | NET-2 media proof with measurements (§11) |
| N02 | Half-duplex arbitration, no feedback loops, queue/expiry/dedup, heartbeat, offline status, reconnect; **no automatic PTT resumption** | Floor control (§7), link health (§8) |
| G04 | Bidirectional audio between two computers/virtual nodes, no physical TX, outage/failure tests | NET-4 end-to-end gate (§11) |
| ADR-001 | GStreamer RTP/Opus media; separate reliable control/events; explicit call lifecycle; bounded queues; stale-packet rejection; LAN first, Tailscale later | §3, §4, §5, §6, §7 |
| AGENTS | RF disabled; fail-closed TX; no blind replay or auto PTT after reconnect; loopback API stays local-only; no secrets committed | §9, §13 |

## 1. Design principles

- **Peer-to-peer by default.** Gateways connect directly; no central server is required for operation. A relay or overlay is used only when a direct path is impossible.
- **Real-time media, reliable control.** Audio is RTP/Opus UDP with a jitter buffer — late packets are dropped, never replayed. Control/events are reliable, ordered, bounded JSON over TLS. Never mixed.
- **TLS everywhere.** Control channel is TLS with runtime-generated certificates pinned by fingerprint. Media is SRTP keyed from the control session (§5). No plaintext traffic between nodes.
- **Consent-based discovery.** Peers are operator-configured. Peer exchange (sharing peer contact details) happens only for peers explicitly marked shareable — never automatic, never for third parties.
- **Fail-closed.** Any disconnect, timeout, duplicate or unknown message resets call state to IDLE. Reconnect never resumes PTT automatically — a fresh explicit floor request is required.
- **£0.** GStreamer, Python stdlib TLS/sockets, free NAT tools (miniupnpc/natpmp candidates — decided in NET-1 spike), Tailscale personal plan only as an optional overlay fallback (subject to its terms).
- **No custom codec or raw public UDP.** Opus via established GStreamer elements; SRTP via GStreamer's srtp elements; all endpoints private or relayed with consent.
- **Runtime-generated secrets only.** Link secrets, certificates and keys are generated at runtime in the local data directory (gitignored). The repository contains no credentials.

## 2. Station identity and capabilities (N01)

Each node has a persistent runtime identity (`LOCAL-xxxxxx`, SQLite). Extend the snapshot with:

- `capabilities`: `["voice_tx", "voice_rx", "messages", "gps_rx", "relay", "port_forward"]` — honest flags; `voice_tx` stays a capability only until V0.5 authorizes physical output.
- `protocol_version`: checked at HELLO; mismatch → link refused with a clear status.
- Peer entries: `{id, name, address, port, fingerprint, status, last_seen, capabilities, shareable, via_relay}` in the existing Network panel and editable in Settings (same add/remove pattern as stations — M01 precedent).

Implementation: `src/radio_bridge/net/identity.py`.

## 3. Transport — P2P with NAT traversal (N01)

### 3.1 Topology
Point-to-point links between configured peers. A node may also act as a **relay** (explicit capability, operator-consented) for peers that cannot connect directly. No mesh forwarding of voice in v1 — relaying is hop-by-hop with the relay terminating and re-originating the control/floor session.

### 3.2 Reachability ladder (per link, tried in order)
1. **Direct / public or LAN** — connect straight to the peer's configured address.
2. **UPnP IGD** — if the node's own inbound port is closed, request a port mapping (dynamic port, lease renewal, clean removal on shutdown). Optional per node: some networks disable UPnP deliberately; it is an operator toggle, off until needed. Candidate: miniupnpc bindings (free; license check before vendoring).
3. **NAT-PMP / PCP** — cleaner alternative to UPnP where the gateway supports it; tried automatically after UPnP fails (same opt-in toggle). Candidate: natpmp bindings.
4. **Manual port forward** — operator configures the router; status shows whether the port is reachable (self-check via the peer's answer or a reachability probe through the relay).
5. **Relay fallback** — a configured reachable peer with `relay` capability carries this node's control + media. Explicitly consented; latency penalty measured and shown.
6. **Overlay fallback** — Tailscale (or direct WireGuard) as last resort for CGNAT/mobile sites; same app code, different addressing. Evaluated only when WAN testing requires it (ADR-001).

### 3.3 CGNAT reality
Mobile (cellular) connections are typically behind carrier-grade NAT: no UPnP, no NAT-PMP, no inbound ports at all. For vehicle stations, relay or overlay is not optional — the plan treats relay/overlay as first-class, not afterthoughts.

### 3.4 Implementation notes
- TCP control + UDP media, single-threaded selector loop per node.
- Port mapping lifecycle: acquire → renew (before expiry) → release on shutdown/crash best-effort.
- Reachability state per peer: DIRECT / UPNP / RELAY / OFFLINE, shown in the UI.
- Two simulated nodes on one PC (separate data dirs, ports) remain the primary test harness.

Implementation: `net/transport.py`, `net/nat.py` (mapping + status).

## 4. Control plane — TLS (N01)

- Reliable, ordered, bounded JSON over TLS (runtime self-signed certs, fingerprints pinned in peer config; operator verifies on add — SSH-style).
- **Message types:** `HELLO`/`HELLO_ACK` (identity, caps, protocol version, port-mapping info), `PING`/`PONG`, `PEX_OFFER`/`PEX_ACK` (§6), `CALL_OFFER`/`CALL_ANSWER`/`CALL_BYE` (floor), `MSG` (D02), `GPS` (M03), `ERROR`.
- Bounds: max 64 KiB; bounded queues (drop-oldest for non-critical); per-message sequence numbers for dedup/ordering.
- 4-byte big-endian length + UTF-8 JSON framing.

Implementation: `net/protocol.py`.

## 5. Media plane — RTP/Opus with SRTP (ADR-001)

- **TX:** appsrc (PCM) → audioconvert → opusenc → rtpopuspay → srtpenc → udpsink.
- **RX:** udpsrc → srtpdec → rtpjitterbuffer → rtpopusdepay → opusdec → audioconvert → appsink.
- **Keying:** SRTP master keys are derived from the TLS control session (per-call random keys exchanged inside the encrypted CALL_ANSWER), never sent in the clear, never reused across calls.
- Parameters (proposed, measured before commit): Opus mono 48 kHz input, 20 ms frames, 16–24 kbps, jitter buffer 60–120 ms.
- Stale-packet rejection: rtpjitterbuffer + appsink age check; bounded real-time behaviour only.
- No RF in V0.4 — endpoints are speakers/headphones, synthetic PCM and files.

Implementation: `net/media.py` (adapter + mockable interface).

## 6. Peer exchange — consent-based (owner amendment)

Nodes may share peer contact details so new stations join a group without manual entry everywhere.

- A peer record is shared **only if its `shareable` flag is set** by the operator who added it.
- Shared records contain: id, name, address, port, fingerprint, capabilities. No secrets, no traffic.
- Records are signed by the introducing node and validated on receipt; stale/duplicate records deduped by id + updated_at.
- Received records land in a **pending list** — the operator reviews and accepts/rejects each one (no auto-trust, no auto-connection).
- Rate-limited (max N records per window), bounded storage.
- This is contact discovery only — **no third-party traffic relay without explicit relay consent.**

Implementation: `net/pex.py`.

## 7. Floor control — half-duplex arbitration (N02)

Explicit lifecycle, one logical talker:

```
IDLE --CALL_OFFER--> OFFERED --CALL_ANSWER--> ACTIVE --CALL_BYE--> IDLE
                     | (10 s timeout) --> IDLE     | (any error/disconnect) --> IDLE
```

- Floor request on local RX start; browser PTT is a future manual override.
- Contention: first offer wins (timestamped ids); loser queues one pending offer, UI notified.
- Loop prevention: every packet/message carries `session_id` + `origin`; self-origin and unknown-session traffic dropped. Relay hops re-originate sessions, so tags never leak across hops.
- Fail-closed: IDLE on any error/timeout/disconnect; no automatic re-keying or blind replay.

Implementation: `net/floor.py` (pure reducer, unit-testable).

## 8. Link health and reconnect (N02)

- `PING` every 5 s; OFFLINE after 3 misses (~15 s); UI shows last-seen age and path (direct/upnp/relay).
- Reconnect: exponential backoff (2 s → 60 s, jittered); re-HELLO on reconnect; floor resets to IDLE.
- **No automatic PTT resumption ever.**
- Relay path health shown separately (relay reachability = link health for relayed peers).

Implementation: `net/link.py`.

## 9. Firewall defence (owner amendment)

The node is internet-facing at least on its control port, so:

- **Default-deny inbound:** only the configured control port (TCP/TLS) and media port (UDP/SRTP) are open; media packets are dropped unless a call session exists (anti-amplification).
- **TLS pinning:** unknown fingerprints rejected at handshake; failed handshakes rate-limited; repeated failures → temporary ban (backoff).
- **Message hardening:** strict schema validation, size/rate limits, sequence checks — malformed or out-of-order control frames never touch app state.
- **Connection limits:** max concurrent peer connections; half-open connection timeout.
- **No admin exposure:** the loopback dashboard stays localhost-only; networking never reuses it.
- **UPnP hygiene:** port mappings are narrow (single UDP + single TCP port), leased with renewal, removed on shutdown; UPnP is an opt-in toggle with a visible status (many operators rightly distrust it — NAT-PMP/PCP preferred where available).
- Optional OS-firewall guidance documented for Windows/Linux (rules for the two ports only).

## 10. Interface to the audio pipeline (V0.3, other contributor — do not duplicate)

- **`AudioSource`** — emits `(frame_bytes, seq, timestamp)` PCM frames; network TX subscribes.
- **`AudioSink`** — accepts decoded PCM frames; network RX feeds it.
- **`NetworkProvider`** — audio pipeline never imports networking; gateway wires source → network → sink; both sides testable independently with mocks.
- Shared-file coordination: only `core/state.py` (peer list in snapshot) is shared — coordinate before editing, as with the map work.

## 11. Staged implementation and gates (all synthetic, RF disabled)

| Stage | Scope | Exit evidence |
|---|---|---|
| **NET-1** | Link manager + protocol: peer settings, runtime secrets/certs, TLS handshake + pinning, HELLO/CAPS/PING, heartbeat, reconnect, peer status in snapshot/UI. NAT spike: UPnP/NAT-PMP mapping acquire/renew/release on a test router (or mocked). | Unit tests (protocol, framing, pinning, dedup) + two-process tests (handshake, caps, timeout, backoff, re-HELLO); NAT mapping lifecycle test. |
| **NET-2** | Media transport proof: SRTP/RTP/Opus between two local instances with synthetic PCM (A01 fixture). | Measured latency/jitter/loss; stale-packet rejection; silence handling; clean start/stop. |
| **NET-3** | Floor control: offer/answer/bye, contention, mid-call disconnect → both sides IDLE, no auto-PTT. | State-machine unit tests + two-process contention/failure tests. |
| **NET-4 (G04)** | End-to-end gate: two computers, synthetic voice both directions, outage/failover; relay path and (if warranted) overlay path exercised for the vehicle/CGNAT case. | Bidirectional audio proven; measurements recorded (latency, loss, recovery, relay penalty); no physical TX. |

Each stage: scoped commits, exact test commands/platform/results, changelog/journal entries, PR targeting develop, full regression before/after merge.

## 12. UI impact (minor, within locked design)

- Network panel: live peer rows (name, status LED, path: direct/UPnP/relay, latency, last-seen).
- Settings: Peers add/remove form (address, fingerprint acceptance, shareable toggle, relay toggle), UPnP opt-in with status.
- No redesign; RF/TX safety indicators unchanged.

## 13. Security and privacy checklist

- No public endpoints beyond the two firewalled ports; default-deny everywhere else.
- TLS pinned control channel; SRTP media keyed per call from the control session.
- Secrets/certs generated at runtime in the local data dir; `.gitignore` excludes it; nothing secret committed.
- Peer exchange is opt-in, signed, reviewed, rate-limited; no auto-trust, no third-party traffic relay without consent.
- Logs contain no secrets, audio content or personal data.

## 14. Change records

- **CR-20261130-p2p-nat-pex — status: approved (owner request 2026-11-30).** Amends the original §1/§3 plan: explicit-config-only becomes consent-based P2P with an optional peer-exchange mechanism; adds a NAT-traversal ladder (UPnP/NAT-PMP/manual/relay/overlay), SRTP media, and a firewall-hardening section. Master IDs affected: N01 (transport + discovery), N02 (relay path health). No master-plan scope deletion — relay/overlay were already candidates; the amendment makes their selection conditional and testable. Impact: additional module `net/nat.py`, `net/pex.py`, UI toggles; no RF or budget change. Rollback: the original explicit-config TCP/TLS plan remains fully contained in §3.1/§4 and can be restored by removing the NAT/PEX modules. Implementation: this document; code begins in NET-1 spike.
- No other deviations from ADR-001 or MASTER-PLAN.

## 15. Open decisions for the owner

1. Control-auth mechanism within TLS: self-signed + pinned fingerprints (recommended) vs certificate-authority setup — decided in NET-1 spike.
2. Floor default: automatic on RX start (recommended for gateway mode); browser PTT later.
3. UPnP default: off (recommended — opt-in per node); NAT-PMP/PCP tried first when enabled.
4. Relay policy: which nodes may advertise `relay`, and whether relays log connections (recommend: explicit operator choice per node).
5. Tailscale evaluation timing: only when a real WAN/CGNAT test happens (recommended), or earlier?

## 16. Next steps

1. Owner reviews this amended plan; implementation claim on issue #3 with a new `feature/network-net1` branch once V0.3 A01 (PCM contract) lands, to avoid duplicated interface work.
2. No code on this branch beyond this document.

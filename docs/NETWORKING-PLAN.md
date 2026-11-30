# Networking stack plan — V0.4 Internet communication

Date: 2026-11-30 (amended 2026-11-30 per owner requests — see §15 change records).
Status: **proposed design — nothing implemented, no code on this branch.**
Branch: feature/network-plan. Issue: #3. Master IDs: N01, N02, G04 (V0.4). Depends on V0.3 audio (A01/A02, issue #10, owned by the other contributor — interfaces only, no duplication).

## Purpose

Connect Radio Bridge V2 gateways **directly to each other (P2P)** over private, TLS-encrypted links so decoded voice, call state and later text/GPS events flow between stations. Nodes may advertise themselves on an optional discovery server, exchange peer contact details with consent, traverse home NATs with UPnP where available, and fall back to relay or overlay paths where NAT traversal is impossible (mobile/CGNAT). Relaying others is **double-consent opt-in only**, and data-saving profiles bound what a metered node will accept. All firewalling is default-deny. This plan follows ADR-001 and MASTER-PLAN V0.4; the P2P/UPnP/peer-exchange direction is an owner-approved amendment recorded in §15.

## Requirement trace

| Master ID | Requirement | Where this plan covers it |
|---|---|---|
| N01 | Two simulated nodes, stable station identities + capabilities; authenticated peer transport; explicit routing | Identity + capabilities (§2), transport (§3), control plane (§4) |
| N01 | Prove transport choice before committing | NET-2 media proof with measurements (§12) |
| N02 | Half-duplex arbitration, no feedback loops, queue/expiry/dedup, heartbeat, offline status, reconnect; **no automatic PTT resumption** | Floor control (§8), link health (§9) |
| G04 | Bidirectional audio between two computers/virtual nodes, no physical TX, outage/failure tests | NET-4 end-to-end gate (§12) |
| ADR-001 | GStreamer RTP/Opus media; separate reliable control/events; explicit call lifecycle; bounded queues; stale-packet rejection; LAN first, Tailscale later | §3, §4, §5, §6, §8 |
| AGENTS | RF disabled; fail-closed TX; no blind replay or auto PTT after reconnect; loopback API stays local-only; no secrets committed | §10, §14 |

## 1. Design principles

- **Peer-to-peer by default.** Gateways connect directly; no central server is required for operation. An optional advertising server aids discovery and hole punching; a relay or overlay is used only when a direct path is impossible.
- **Consent everywhere.** Advertising registration, peer exchange, relaying and being relayed are each explicitly opted in. Nothing is shared or carried automatically.
- **Bootstrap is cooperative, default-on; relaying is opt-in, default-off.** Any peer may help two other peers establish a *direct* link (signaling + endpoint observation + probe coordination — zero media carried, opt-out toggle). Carrying another node's media stream is a separate, opt-in relay service. **Media never hops through another node by default.**
- **Data saving is a first-class mode.** Metered/mobile nodes can limit peer counts, disable relay service and discovery traffic, and reduce media bitrate.
- **Real-time media, reliable control.** Audio is RTP/Opus UDP with a jitter buffer — late packets dropped, never replayed. Control/events are reliable, ordered, bounded JSON over TLS.
- **TLS everywhere.** Control channel TLS with runtime certificates pinned by fingerprint; media SRTP keyed from the control session.
- **Fail-closed.** Any disconnect, timeout, duplicate or unknown message resets call state to IDLE. Reconnect never resumes PTT automatically.
- **£0.** GStreamer, Python stdlib TLS/sockets, free NAT tools (miniupnpc/natpmp candidates), self-hosted discovery server, Tailscale personal plan only as optional overlay fallback.
- **No custom codec or raw public UDP.** Opus via GStreamer elements; SRTP via GStreamer srtp elements.
- **Runtime-generated secrets only.** Secrets, certificates and keys are generated at runtime in the local data directory (gitignored).

## 2. Station identity, capabilities and profiles (N01)

Persistent runtime identity (`LOCAL-xxxxxx`, SQLite). Snapshot extension:

- `capabilities`: `["voice_tx", "voice_rx", "messages", "gps_rx", "relay", "bootstrap", "advertise", "port_forward"]` — honest flags; `voice_tx` stays a capability only until V0.5 authorizes physical output. `bootstrap` is present by default (opt-out service); `relay` is absent until the operator enables it (opt-in media carry).
- `protocol_version`: checked at HELLO; mismatch → link refused with a clear status.
- **`profile`**: `"default" | "data_saver" | "mobile"` (§7). Affects limits and defaults; individual limits overridable in Settings.
- Peer entries: `{id, name, address, port, fingerprint, status, last_seen, capabilities, shareable, via_relay}` in the Network panel and Settings (add/remove pattern as in M01).

Implementation: `src/radio_bridge/net/identity.py`.

## 3. Transport — P2P with NAT traversal (N01)

### 3.1 Topology
Point-to-point links between configured peers. A node may act as a **relay** (explicit capability, operator-consented) for peers that cannot connect directly. No mesh forwarding of voice in v1 — relaying is hop-by-hop with the relay terminating and re-originating the control/floor session.

### 3.2 Reachability ladder (per link, tried in order)
1. **Direct / public or LAN** — connect straight to the peer's configured address.
2. **Bootstrap-assisted hole punching** — any mutually connected peer (bootstrap service, default-on) or the advertising server coordinates simultaneous UDP probes to each side's observed public endpoints. The bootstrap peer carries **no media** — it only reports endpoints and coordinates timing. Successful only against full-cone/restricted NAT; outcome reported, never assumed. If no direct path can be established and no one has opted into relay carry, the link reports `DIRECT_UNAVAILABLE` with the reason.
3. **UPnP IGD** — node-side inbound port mapping (dynamic port, lease renewal, clean removal on shutdown). Opt-in toggle, off until needed. Candidate: miniupnpc bindings (free; license check before vendoring).
4. **NAT-PMP / PCP** — cleaner alternative where the gateway supports it; tried automatically when the toggle is on.
5. **Manual port forward** — operator configures the router; reachability self-check shown in UI.
6. **Relay carry (opt-in)** — only if the relay service is enabled on some reachable peer *and* the relayed node explicitly selects it (§8b). Media then flows via that one hop; bootstrap-to-direct upgrade and automatic failback apply as in §8b. **This is the only case where another node carries media — never by default.**
7. **Overlay fallback** — Tailscale (or direct WireGuard) as last resort for CGNAT/mobile sites; same app code, different addressing.

### 3.3 CGNAT reality
Mobile connections are typically behind carrier-grade NAT: no UPnP, no NAT-PMP, no inbound ports. For vehicle stations, relay or overlay is first-class, not an afterthought. Where IPv6 is present this changes — see §3.5.

### 3.4 Implementation notes
- TCP control + UDP media, single-threaded selector loop per node.
- Port mapping lifecycle: acquire → renew (before expiry) → release on shutdown/crash best-effort.
- Reachability state per peer: DIRECT / HOLEPUNCH / UPNP / RELAY / OFFLINE, shown in the UI; during a relay-bootstrap upgrade the state reads RELAY→DIRECT in progress.
- Two simulated nodes on one PC (separate data dirs, ports) remain the primary test harness.

### 3.5 Address families — IPv4/IPv6 control (owner amendment)

Operators can enable/disable each family per node (Settings → Network):

- `"auto"` (default, prefer IPv6), `"ipv4_only"`, `"ipv6_only"`, `"auto_prefer_ipv4"`.
- DNS resolves A/AAAA per the setting; connections try candidate families in preference order with a bounded timeout before the next.
- **IPv6 is the simplest direct path** — no NAT in the way, no ladder needed beyond firewall + TLS. Two v6 peers connect directly, always (firewall permitting).
- IPv4 uses the §3.2 ladder. Mixed families (one v6-only, one v4-only) are not directly connectable — the UI warns and the relay/overlay path is offered.
- The active family per link is shown in the Network panel (e.g. `via IPv6 direct` / `via IPv4 upnp`).
- Data-saver mode may prefer IPv6 to avoid relay costs.

Implementation: `net/transport.py`, `net/nat.py` (mapping, hole-punch probing, status).

## 4. Control plane — TLS (N01)

- Reliable, ordered, bounded JSON over TLS (runtime self-signed certs, fingerprints pinned in peer config; operator verifies on add — SSH-style).
- **Message types:** `HELLO`/`HELLO_ACK`, `PING`/`PONG`, `PEX_OFFER`/`PEX_ACK` (§6), `ADVERTISE`/`LOOKUP` (to discovery server, §6b), `CALL_OFFER`/`CALL_ANSWER`/`CALL_BYE` (§8), `MSG` (D02), `GPS` (M03), `ERROR`.
- Bounds: max 64 KiB; bounded queues (drop-oldest for non-critical); per-message sequence numbers for dedup/ordering.
- 4-byte big-endian length + UTF-8 JSON framing.

Implementation: `net/protocol.py`.

## 5. Media plane — RTP/Opus with SRTP (ADR-001)

- **TX:** appsrc (PCM) → audioconvert → opusenc → rtpopuspay → srtpenc → udpsink.
- **RX:** udpsrc → srtpdec → rtpjitterbuffer → rtpopusdepay → opusdec → audioconvert → appsink.
- **Keying:** SRTP master keys derived from the TLS control session (per-call random keys inside the encrypted CALL_ANSWER), never in the clear, never reused.
- Parameters (proposed, measured before commit): Opus mono 48 kHz input, 20 ms frames, 16–24 kbps default; **data-saver profile uses 12 kbps** and may raise jitter buffer to 120 ms.
- Stale-packet rejection: rtpjitterbuffer + appsink age check; bounded real-time behaviour only.
- No RF in V0.4 — endpoints are speakers/headphones, synthetic PCM and files.

Implementation: `net/media.py` (adapter + mockable interface).

## 6. Peer exchange — consent-based

Nodes may share peer contact details so new stations join a group without manual entry everywhere.

- A peer record is shared **only if its `shareable` flag is set** by the operator who added it.
- Shared records contain: id, name, address, port, fingerprint, capabilities. No secrets, no traffic.
- Records signed by the introducing node, validated on receipt; deduped by id + updated_at.
- Received records land in a **pending list** — operator reviews and accepts/rejects each one (no auto-trust, no auto-connection).
- Rate-limited (max N records per window), bounded storage; **disabled entirely in data-saver mode** (both sending and receiving).
- Contact discovery only — **no third-party traffic relay without explicit relay consent.**

Implementation: `net/pex.py`.

## 6b. Advertising server — optional discovery + hole-punch rendezvous (owner amendment)

An optional, self-hostable directory service so peers can find each other and coordinate hole punching without manual address exchange. P2P remains the default; the server is convenience, not infrastructure.

- **What it stores (registration opt-in):** station id, display name, capabilities, contact info (address/port or relay path), fingerprint, last-seen. **No location unless explicitly consented**, no audio, no message content.
- **Server modes:** runs inside the same Python app (`--directory` mode) on any £0 box with a public address (home PC with public IP or free-tier VM), or an existing node may enable `advertise` + `directory` capabilities.
- **Server never relays media.** It stays rendezvous-only so its bandwidth and liability stay minimal (data-saving friendly). **Bootstrap coordination may also come from any ordinary peer** (default-on bootstrap service) — the directory is only one possible coordinator, not a requirement.
- **Hole-punch coordination:** two NAT'd peers that both registered (or share any mutual peer) request a punch session; the coordinator exchanges their observed public endpoints (UDP echo probes) and both sides send simultaneous packets. Outcome measured and reported; if it fails the ladder falls to UPnP/relay-carry/overlay.
- **Privacy/limits:** registration is per-node opt-in; contacts are encrypted at rest on the server with a key the operator provides; lookup rate-limited; server logs contain no location or content; TLS everywhere between node and server.
- **Trust:** the server only helps peers meet — it is not trusted with keys (fingerprints verified directly between peers), so a compromised directory cannot impersonate stations.

Implementation: `net/directory.py` (server + client mode, shared message schema).

## 7. Data saving and connection limits (owner amendment)

Metered/mobile nodes must be able to bound what the network costs them.

- **Profile presets** (Settings → Network):
  - `default`: normal limits.
  - `data_saver`: max 2 concurrent peers, no relay service, **no bootstrap service**, no advertising registration, no PEX send/receive, Opus 12 kbps, heartbeat every 30 s, no automatic reconnection beyond manual retries, directory lookups disabled.
  - `mobile`: data-saver defaults plus overlay/relay preference for CGNAT.
- **Per-node limits** (individually overridable): max P2P peers, relay service on/off, max relayed peers (default 2), relay allowlist (only these station ids may use me as relay), **bootstrap service on/off (default on)**, advertise on/off, PEX on/off.
- **Call duration guard:** relayed sessions have a duration cap (default 30 min) to bound relay operator cost; renewal explicit.
- Limits are enforced locally and advertised in HELLO so peers see why a connection is refused.

Implementation: `net/limits.py` (profile resolution + enforcement helpers).

## 8. Floor control — half-duplex arbitration (N02)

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

## 8b. Bootstrap and relay — two separate services (owner amendment)

**Bootstrap (default-on, opt-out)** — any peer may help two other peers meet directly:
- The bootstrap peer carries **no media at any time** — it reports each side's observed public endpoint and coordinates simultaneous probe timing (STUN-like assist), that is all.
- Because it is signaling-only, it is cheap and safe to leave enabled on every node; operators may turn it off (Settings → Network → Bootstrap service).
- It works between any two peers that share the bootstrap node as a mutual contact, or via the directory server.

**Relay carry (opt-in, default-off)** — a node may carry another node's ongoing media stream:
- **Relay node consent:** operator enables `relay` capability, sets max relayed peers and an allowlist, sees each relayed session's status and usage, can revoke live.
- **Relayed node consent:** the operator of the stranded node explicitly selects a specific relay peer; being relayed is never automatic.
- **Hop rule:** by default there are **zero media hops** — the only default data path is the direct link between the two stations. Relay carry adds exactly **one hop**, only while enabled by both sides; multi-hop relaying is explicitly out of scope for v1.
- **Bootstrap + upgrade:** when relay carry is active, the call starts on the relay while both peers probe for a direct path in parallel (the relay also acts as bootstrap coordinator). On verified direct reachability the media path switches make-before-break (direct confirmed before the relay leg is dropped; duplicates during handover dropped by session tags + sequence numbers). If direct fails mid-call, media fails back to the relay without dropping the call.
- **Session rules:** relayed control + media are re-originated by the relay (fresh session tags); media remains end-to-end encrypted (SRTP keys are per-call, end-to-end, exchanged inside the TLS control session) — the relay cannot listen in even while carrying the stream.
- **Data saving on relays:** relayed sessions count against the relay node's limits; duration cap applies; relays may refuse with a clear `ERROR` (reason surfaced in UI).

Implementation: `net/bootstrap.py` (assist protocol), `net/relay.py` (carry).

## 9. Link health and reconnect (N02)

- `PING` every 5 s (30 s in data-saver); OFFLINE after 3 misses; UI shows last-seen age and path (direct/holepunch/upnp/relay).
- Reconnect: exponential backoff (2 s → 60 s, jittered); re-HELLO on reconnect; floor resets to IDLE.
- **No automatic PTT resumption ever.**
- Relay path health shown separately (relay reachability = link health for relayed peers).

Implementation: `net/link.py`.

## 10. Firewall defence

The node is internet-facing at least on its control port, so:

- **Default-deny inbound:** only the configured control port (TCP/TLS) and media port (UDP/SRTP) are open; media packets dropped unless a call session exists (anti-amplification).
- **TLS pinning:** unknown fingerprints rejected at handshake; failed handshakes rate-limited; repeated failures → temporary ban (backoff).
- **Message hardening:** strict schema validation, size/rate limits, sequence checks — malformed or out-of-order control frames never touch app state.
- **Connection limits:** max concurrent peer connections (data-saver caps lower); half-open connection timeout.
- **No admin exposure:** the loopback dashboard stays localhost-only; networking never reuses it.
- **UPnP hygiene:** narrow mappings (single UDP + single TCP port), lease renewal, removal on shutdown; opt-in toggle with visible status; NAT-PMP/PCP preferred where available.
- Optional OS-firewall guidance documented for Windows/Linux (rules for the two ports only).

## 11. Interface to the audio pipeline (V0.3, other contributor — do not duplicate)

- **`AudioSource`** — emits `(frame_bytes, seq, timestamp)` PCM frames; network TX subscribes.
- **`AudioSink`** — accepts decoded PCM frames; network RX feeds it.
- **`NetworkProvider`** — audio pipeline never imports networking; gateway wires source → network → sink; both sides testable independently with mocks.
- Shared-file coordination: only `core/state.py` (peer list in snapshot) is shared — coordinate before editing, as with the map work.

## 12. Staged implementation and gates (all synthetic, RF disabled)

| Stage | Scope | Exit evidence |
|---|---|---|
| **NET-1** | Link manager + protocol: peer settings, runtime secrets/certs, TLS handshake + pinning, HELLO/CAPS/PING, heartbeat, reconnect, peer status in snapshot/UI. NAT spike: UPnP/NAT-PMP mapping lifecycle (test router or mock); profile/limit enforcement. | Unit tests (protocol, framing, pinning, dedup, limits) + two-process tests (handshake, caps, timeout, backoff, re-HELLO, data-saver refusals). |
| **NET-2** | Media transport proof: SRTP/RTP/Opus between two local instances with synthetic PCM (A01 fixture); 12 kbps data-saver path. | Measured latency/jitter/loss; stale-packet rejection; silence handling; clean start/stop. |
| **NET-3** | Floor control: offer/answer/bye, contention, mid-call disconnect → both sides IDLE, no auto-PTT. | State-machine unit tests + two-process contention/failure tests. |
| **NET-4 (G04)** | End-to-end gate: two computers, synthetic voice both directions, outage/failover; **bootstrap assist via an ordinary third peer** (signaling-only, then direct), relay-carry path (double-consent flow, limits, duration cap, **bootstrap→direct upgrade and auto-fallback**), and, if warranted, overlay path for the vehicle/CGNAT case. Directory server optional test: register, lookup, hole-punch attempt reporting. | Bidirectional audio proven; measurements recorded (latency, loss, recovery, relay penalty, upgrade time); no physical TX. |

Each stage: scoped commits, exact test commands/platform/results, changelog/journal entries, PR targeting develop, full regression before/after merge.

## 13. UI impact (minor, within locked design)

- Network panel: live peer rows (name, status LED, path: direct/holepunch/UPnP/relay, latency, last-seen).
- Settings → Network: Peers add/remove (address, fingerprint acceptance, shareable toggle), relay toggle + allowlist + max peers, advertise toggle, data-saver profile selector, UPnP opt-in with status, **IPv4/IPv6 family selector**.
- Directory mode: status shown only when enabled; no redesign; RF/TX safety indicators unchanged.

## 14. Security and privacy checklist

- No public endpoints beyond the two firewalled ports; default-deny everywhere else.
- TLS pinned control channel; SRTP media keyed per call end-to-end — relays pass media without decrypting.
- Secrets/certs generated at runtime in the local data dir; `.gitignore` excludes it; nothing secret committed.
- Peer exchange and advertising are opt-in, signed, reviewed, rate-limited; directory server stores no location/content and is not trusted with keys.
- Bootstrap assist carries no media and no keys — only endpoint observation and probe coordination; relay carry is double-consent with limits, allowlists and duration caps; media never hops by default.
- Logs contain no secrets, audio content or personal data.

## 15. Change records

- **CR-20261130-p2p-nat-pex — status: approved (owner request 2026-11-30).** Amends the original §1/§3 plan: explicit-config-only becomes consent-based P2P with optional peer exchange; adds NAT-traversal ladder (hole punch/UPnP/NAT-PMP/manual/relay/overlay), SRTP media, firewall-hardening section. Master IDs affected: N01, N02. Rollback: original explicit-config TCP/TLS plan remains contained in §3.1/§4.
- **CR-20261130-advertising-relay-datasaver — status: approved (owner request 2026-11-30).** Adds the optional advertising/discovery server with hole-punch rendezvous (§6b), data-saving profiles and per-node connection limits (§7), and double-consent relaying with allowlists, caps and duration guards (§8b). Master IDs affected: N01 (discovery), N02 (relayed link health). No master-plan scope deletion; discovery remains optional and P2P remains the default path. Rollback: disable the new toggles — the ladder and relay fallback continue to work as before. Implementation: this document; code begins in NET-1/NET-4 spikes.
- **CR-20261130-relay-upgrade-ipfamily — status: approved (owner request 2026-11-30).** Extends the relay role with bootstrap→direct upgrade and automatic failback (§3.2 step 6, §8b), and adds per-node IPv4/IPv6 family selection with family-preference ordering and UI indication (§3.5). Master IDs affected: N01 (transport selection), N02 (path health during upgrade). Rollback: the upgrade is an additive behaviour on top of plain relay carry — disabling it leaves the previous relay fallback semantics intact; the family selector defaults to the previous behaviour (dual-stack auto). Implementation: this document; upgrade path exercised in NET-4.
- **CR-20261130-bootstrap-any-peer — status: approved (owner request 2026-11-30).** Splits the relay role into two services: **bootstrap** (default-on, opt-out, signaling-only, any peer may assist establishing a direct link — zero media carried) and **relay carry** (opt-in, default-off, one hop maximum, double consent). Default media path is always the direct link; no hops unless both sides explicitly enable relay carry. Master IDs affected: N01 (bootstrap coordination), N02 (link establishment paths). Rollback: disable the bootstrap toggle — coordination then comes only from the directory server, as before. Implementation: this document; `net/bootstrap.py` vs `net/relay.py` separation at implementation time.
- No other deviations from ADR-001 or MASTER-PLAN.

## 16. Open decisions for the owner

1. Control-auth mechanism within TLS: self-signed + pinned fingerprints (recommended) vs CA setup — decided in NET-1 spike.
2. Floor default: automatic on RX start (recommended); browser PTT later.
3. UPnP default: off (recommended); NAT-PMP/PCP tried first when enabled.
4. Relay carry default: off (recommended — double opt-in, one hop max); **bootstrap service default: on** (recommended — signaling-only, opt-out per node); allowlist default empty (only explicitly-added stations may be relayed).
5. Advertising server hosting: which machine runs `--directory` mode (home PC with public IP, free-tier VM, or a node with `directory` capability)?
6. Tailscale evaluation timing: only when a real WAN/CGNAT test happens (recommended), or earlier?
7. Relay upgrade default: bootstrap+upgrade always attempted when relayed (recommended), or opt-in per call?

## 17. Next steps

1. Owner reviews this amended plan; implementation claim on issue #3 with a new `feature/network-net1` branch once V0.3 A01 (PCM contract) lands, to avoid duplicated interface work.
2. No code on this branch beyond this document.

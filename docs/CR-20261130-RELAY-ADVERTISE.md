# CR-20261130-relay-advertise - hub relay and station advertisement

Date: 2026-11-30. Status: **approved (owner request 2026-11-30: "run stun,
relay and advertise")**. Branch: `feature/network-net1`. Not merged.

Affected master IDs: N00/N01 trial transport only.

## Request
Two stations behind NAT (`BASE-011`, `BASE-01`) were both connected to this PC
but not to each other. The owner asked the PC to run STUN, relay messages and
advertise the other stations.

## What changed
1. **Protocol v2** (`PROTOCOL_VERSION = 2`). Adding message types without a
   version bump would make older clients close the link on an unknown frame, so
   the version now matches the new capability. Mixed v1/v2 links are refused
   with `version_mismatch`, which is the existing, tested behaviour.
2. **`STATIONS` frame** - a hub sends each connected peer the list of *other*
   stations it can reach (`[{id, name}]`, max 20). Sent on every link
   established or lost, so the list tracks reality.
3. **Addressed messages** - `MSG` may carry `to` (destination station id),
   `hops` (0 or 1), `origin` and `origin_name`. A hub forwards a message once to
   the matching connected station and refuses to forward again (`hops == 1`),
   so a relay cannot loop.
4. **Relay accounting** - the receiving station stores the message with the
   original sender (`from_id`, `origin_name`) and transport `peer relay (test)`,
   not as if the hub had sent it.
5. **UI** - the peer message selector lists directly connected peers plus
   stations advertised by the hub, labelled `(via hub)`. Selecting one sends the
   address-bearing frame through the connected hub link.

## Why not true peer-to-peer
STUN only reports endpoints; two clients behind NAT still cannot accept inbound
connections without hole punching or a relay. A one-hop text relay through the
already-connected hub works today, needs no router change on either client, and
keeps the trust model: both clients remain pinned to the hub.

## Security and limits
- Text only, 1-500 characters, one hop, at most 20 advertised stations.
- A hub sees the message content; this is a relay, not end-to-end encryption.
  The CR records that explicitly so nobody mistakes it for E2EE.
- A station can only relay to stations the hub advertises and has connected; no
  forwarding to arbitrary addresses, no store-and-forward, no offline queue.
- Rate limits, framing limits, sequence dedup and heartbeat are unchanged.
- Public peers and TOFU adoption from CR-20261130-open-trust still apply.

## Tests
- Protocol: `STATIONS` shape/length, `to`/`hops`/`origin` validation.
- In-process hub + two stations: both connect, the hub advertises each to the
  other, B sends `to=C`, C receives the text with B as the origin and transport
  `peer relay (test)`.
- Full suite: 92 passed (Windows 11, Python 3.14.10).

## Rollback
Set `PROTOCOL_VERSION` back to 1, drop the `STATIONS` handler and the relay
branch in `LinkManager.on_peer_message`; clients then behave exactly as before.
No schema migration is required.

## Follow-up: reachable stations are the default
Owner reasoning: the hub is for stations that cannot be reached; stations that
*can* be reached should form direct links with each other. The UPnP mapping is
therefore attempted by default when the listener binds a LAN address;
`--no-upnp` opts out and keeps a dial-only station. `--wan-direct` remains as a
forced alias. A mapped station publishes its endpoint, the hub advertises it, and
every other station auto-adds and dials it, so the mesh grows without router
configuration on the receiving side. If the mapping fails (no IGD, CGNAT) the
station simply stays a dial-only client and the hub relay carries its traffic.

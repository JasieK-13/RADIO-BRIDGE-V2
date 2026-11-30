# CR-20261130-wan-direct-upnp — opt-in UPnP port mapping for direct WAN

Date: 2026-11-30. Status: **approved (owner request 2026-11-30: "try WAN traversal")**.

Affected master IDs: N00/N01 trial transport only. This is **not** the full WAN
milestone: no ICE/hole punching, no rendezvous server, no relay.

## What it does
- New `--wan-direct` flag (default **off**). When set, at startup the node asks
  the local router (UPnP IGD) to map **only the TCP control port** to this
  machine, using the vetted `upnpclient` library (SSDP + SOAP).
- Reports the external IP/port and mapping state in the snapshot/UI.
- Also runs a **STUN lookup** (pystun3, Google STUN server) while enabled and
  reports the public UDP endpoint and NAT type (e.g. Full Cone). This is
  diagnostic: STUN maps a UDP socket, not the TCP control port, so it does not
  by itself make the control link reachable. TURN/ICE for UDP media is a later
  milestone; no relay server is bundled.
- Renews the one-hour lease every ~25 minutes and removes the mapping on
  shutdown (best effort).
- While enabled, peer hosts may be **public** addresses (the operator is
  explicitly opting into WAN exposure). Without the flag, public peers remain
  refused.

## Risks and mitigations
- **Port exposure:** only the TLS control port is mapped, not the UI; the peer
  transport still requires TLS pinning + challenge-response. Operator opt-in.
- **UPnP is a security-sensitive router feature.** Many routers ship it off,
  and some consider it unsafe. Default off; the UI states when a mapping is
  active; no router settings are changed beyond the single mapping.
- **CGNAT/double NAT:** mapping may succeed on the local router while the ISP
  still blocks inbound. The status reports the external IP; if it is private
  (10/8, 100.64/10, 172.16/12, 192.168/16), the UI warns that direct WAN will
  not be reachable and an overlay is needed.
- **No guarantee:** if no IGD is found, status reports the reason and nothing
  is exposed.
- No media, no relay, no discovery over WAN. Public bind is still refused; the
  listener binds locally and the router maps the port.

## Tests
- Unit tests with a fake IGD service: mapping, external IP, renewal, removal,
  failure statuses.
- Public peer validation only when `--wan-direct` is active.
- Full regression. Real router test is manual and environment-dependent.

## Rollback
Remove the flag/module and the public-peer allowance; default behaviour is
unchanged (LAN/overlay only).

## Live verification (2026-11-30, owner's Vodafone PowerHub)
The first trial reported "no IGD". That was environmental: UPnP was disabled in
the router's web UI. After enabling it, SSDP discovery returned the
`Vodafone PowerHub Router` device with a `WANIPConnection` service, and mapping
worked once two code defects were fixed:

- `upnpclient` marshals `DT_BOOL` arguments by calling `.lower()`, so
  `NewEnabled=True` raised `AttributeError: 'bool' object has no attribute
  'lower'`. The argument is now `NewEnabled="1"`.
- The success log line used a non-existent `LinkManager.local_ip`, which raised
  inside the lifespan startup hook after the mapping had been created; the
  mapping was removed and the app exited. It now logs the mapper's address.

Observed with `--net-bind 0.0.0.0 --net-port 8766 --wan-direct`: `mapped=true`,
external endpoint reported, gateway `Vodafone PowerHub Router`, STUN Full Cone
with a public UDP endpoint, and the mapping renewed by the running instance and
removed on shutdown. A connection to the external endpoint from the same LAN
(carrier hairpin) is refused, as expected for this router, so reachability must
be tested from a different network. Still unverified: inbound from a second
network, behaviour across a WAN address change, and long-run lease renewal.

## Follow-up 2026-11-30: `--allow-public-peers` for the dialing side
Testing from a second network showed the client also had to pass `--wan-direct`
just to type a public peer address, which made it map its own control port for
no reason. A separate `--allow-public-peers` flag now grants the public-peer
allowance alone; `--wan-direct` still implies it, so existing command lines keep
working. The refusal message names both flags. This does not widen the security
boundary: public binding is still refused, only outbound dialling to an
explicitly added public host is permitted, and the TLS pinning + challenge-
response handshake is unchanged.

## Follow-up 2026-11-30: `--stun-host` / `--stun-port` and RFC 5389 fallback
The lookups were hard-wired to `stun.l.google.com:19302`. `--stun-host` and
`--stun-port` now select the server per run (default unchanged) and the chosen
server is reported in the snapshot as `network.stun.server`.

pystun3 speaks RFC 3489 and only produces a NAT-type label when the server
answers its change-request probes. coturn accepts RFC 5389 requests (magic
cookie) and silently drops RFC 3489 ones, so pystun reported "Blocked" against
our own server even though it was healthy. A minimal RFC 5389 binding request
(no new dependency, diagnostic only) now runs when pystun returns no mapped
address: the external IP/port is reported with the label `Unknown (binding
only; server does not answer RFC 3489 tests)`. No NAT-type guessing is added;
pystun3 remains the only source of a NAT type.

## Follow-up 2026-11-30 (2): STUN for every networked client
STUN no longer depends on `--wan-direct`. A client that is started with
`--net-port` performs one lookup in the background (so startup is not delayed)
and reports the result in Server / Peers; `--no-stun` skips it and
`--stun-host`/`--stun-port` choose the server. `--wan-direct` now only controls
the UPnP mapping. This is diagnostic: the lookup does not affect the TCP control
link, and no NAT behaviour is added.

A one-file Windows client build is now produced by
`packaging/windows/build.ps1` (PyInstaller 6.22.3, same flags as the Linux
build). It was smoke-tested: networking on 0.0.0.0:8797 reported
`Full Cone` with the public endpoint at startup.

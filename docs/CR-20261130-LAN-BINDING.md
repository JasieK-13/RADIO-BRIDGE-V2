# CR-20261130-lan-binding — private LAN binding for trials

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)** for LAN trials.

Affected master IDs: **N00** (test facility), **N01** (transport, partial).

## Original decision
NET-0/1 is loopback-only until a binding review (CR-20261130-network-first:
"LAN only after local authentication and binding review").

## Reason
Owner wants to run two devices on the same private LAN (one Windows, one
Linux) to exercise the authenticated peer link across machines before audio
exists.

## Scope — deliberately narrow
- New explicit `--net-bind ADDR` option, default `127.0.0.1` (unchanged
  behaviour when omitted).
- Allowed bind addresses: loopback, RFC1918 private IPv4 (10/8, 172.16/12,
  192.168/16), IPv6 ULA (fc00::/7), link-local, and `0.0.0.0` (all interfaces)
  only when explicitly requested. Public addresses are refused with a clear
  error until the WAN security review.
- Peer host validation likewise accepts loopback and private LAN addresses;
  public/WAN addresses remain refused.
- The local admin UI keeps binding `127.0.0.1`; LAN peers use only the control
  port. No UPnP, NAT traversal, discovery, relay or public exposure.
- Authentication, pinning, protocol bounds, rate limits and heartbeat are
  unchanged; the same TLS-pinned link is used over LAN.
- Operators must open the control port in the host firewall manually; no
  firewall configuration is automated.

## Impact
`net/addresses.py` (new validation), `net/manager.py`, `web/server.py`,
`core/state.py`, `__main__.py`, `web/static/app.js` (bind display), docs.

## Tests
Bind-address validation (loopback/private accepted, public refused, 0.0.0.0
explicit only), peer host validation (private accepted, public refused),
existing two-process tests, full regression. LAN behaviour itself requires
two physical devices — to be recorded separately in the journal with exact
results.

## Rollback
Omit `--net-bind` (or pass `127.0.0.1`): behaviour is exactly the previous
loopback-only milestone. Remove the option and validation to revert fully.

## Not WAN approval
No public listener, no router changes, no discovery/relay. WAN/N01 remains
subject to the separate security review in NETWORKING-PLAN.md §17.

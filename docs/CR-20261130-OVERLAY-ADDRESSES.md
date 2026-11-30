# CR-20261130-overlay-addresses — allow private overlay ranges (Tailscale)

Date: 2026-11-30. Status: **approved (owner request 2026-11-30)**.

Affected master IDs: N00/N01 trial transport only; no WAN traversal claim.

## Original decision
Only loopback and RFC1918 private addresses were accepted for binds and peers
(CR-20261130-lan-binding). Public addresses remain refused pending the WAN
security review.

## Reason
Owner wants to test the control link over WAN using a private overlay instead
of opening public ports. Tailscale assigns IPv4 addresses from
`100.64.0.0/10` (the CGNAT range), which the validator rejected.

## Scope
- `100.64.0.0/10` is now accepted alongside loopback, RFC1918, IPv6 ULA
  (`fc00::/7`) and link-local for `--net-bind` and peer hosts.
- Nothing else changes: no NAT traversal, no rendezvous, no public bind, no
  relay, no port forwarding. Discovery remains LAN-broadcast only, so peers on
  an overlay are added manually.
- Security: an overlay is already encrypted by the overlay; Radio Bridge still
  performs its own TLS pinning and challenge-response. The `100.64/10` range is
  only reachable by devices on the same overlay; a public host cannot claim it.

## Tests
- Bind/peer validation accepts `100.64.0.1` and `100.127.255.254`; rejects
  `100.63.255.255`, `100.128.0.1` and public addresses.
- Full regression.

## Rollback
Remove `_OVERLAY_V4` from `net/addresses.py`; validation returns to the
LAN-only behaviour. No persistence changes.

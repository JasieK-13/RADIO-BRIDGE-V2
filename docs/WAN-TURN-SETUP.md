# Self-hosted STUN/TURN for WAN trials (coturn)

Date: 2026-11-30. Local test service, **not part of the Radio Bridge build**.

## What runs

Docker container `rb-coturn` (vetted coturn image) on this PC:

| Port | Protocol | Purpose |
|---|---|---|
| 3478 | UDP + TCP | STUN / TURN |
| 5349 | TCP | TURN over TLS (not configured yet) |
| 49160–49170 | UDP | relay range (must match `--min-port/--max-port`) |

- Realm `radio.bridge`, long-term credentials enabled, fingerprint enabled.
- `--external-ip=<public-ip>` advertises the router's public address for relay
  candidates; update it when the ISP address changes (STUN lookup).
- The test credential is operator-set and **not committed**; rotate it and keep
  it private.

Run command (replace `<public-ip>` and `<test-password>`):

```sh
docker run -d --name rb-coturn \
  -p 3478:3478/udp -p 3478:3478/tcp \
  -p 49160-49170:49160-49170/udp \
  coturn/coturn -n --lt-cred-mech \
  --user=radio:<test-password> --realm=radio.bridge \
  --fingerprint --external-ip=<public-ip> \
  --min-port=49160 --max-port=49170 --no-multicast-peers
```

## Router port forwarding (required for WAN)

The home router has **no UPnP IGD** (verified: `upnpclient` found no gateway),
so forwarding must be done manually:

| Public port | Protocol | Forward to |
|---|---|---|
| 3478 | UDP | 192.168.1.45:3478 |
| 3478 | TCP | 192.168.1.45:3478 |
| 49160–49170 | UDP | 192.168.1.45:49160–49170 |

Also allow those ports in Windows Firewall (Private profile) for the Docker
backend if inbound is blocked.

## Verify

- Local binding: `turnutils_stunclient 172.17.0.1` inside the container returns
  a reflexive address (verified).
- From outside the LAN: `turnutils_stunclient <public-ip>` should return the
  public address; a TURN allocation test requires a TURN-capable client
  (`turnutils_uclient` or a WebRTC stack).
- If the external IP in the mapping differs from the advertised relay address,
  update `--external-ip`.

## Security

- This is an **open relay path** once forwarded: anyone with the credentials
  can use the relay. Use a strong random password, rotate it, and keep the
  ports closed when not testing.
- No TLS/DTLS listener is configured yet; do not treat this as a production
  TURN service. Add certificates and rate limits before any permanent exposure.
- The Radio Bridge control channel is still TCP/TLS; coturn's STUN/TURN helps
  **UDP media** (NET-2) and ICE, not the current TCP control link. Keep the
  trust boundary explicit: the relay can carry media but must not be treated as
  an authenticated peer.

## Advertising / directory server

Not implemented yet. The planned directory is rendezvous-only (registration,
lookup, hole-punch coordination), stores no media/location, and is optional.
It needs a publicly reachable host (this PC with a forwarded TCP port, or a
free-tier VM) plus a client in the app. This is the next WAN increment after
the control-plane tests; log a change record before implementing.

## Stop

```sh
docker stop rb-coturn
docker rm rb-coturn
```

## Using this server from the app
`--wan-direct --stun-host 84.65.223.123 --stun-port 3478` points the diagnostic
lookup at this coturn instance instead of Google.

coturn accepts RFC 5389 binding requests but ignores the older RFC 3489
change-request probes that pystun3 uses to classify NAT behaviour. Against this
server pystun therefore returns "Blocked" even when nothing is wrong, so the app
falls back to a plain binding and reports the mapped endpoint with the label
`Unknown (binding only; server does not answer RFC 3489 tests)`. A NAT-type
label (Full Cone etc.) still requires a server that answers the RFC 3489 tests,
such as the default Google STUN server.

Quick check without the app:

```sh
python3 -c "import socket,os,struct;tid=os.urandom(12);s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM);s.settimeout(3);s.sendto(b'\x00\x01\x00\x00\x21\x12\xa4\x42'+tid,('<host>',3478));print('reply',len(s.recvfrom(2048)[0]),'bytes')"
```

A 32-40 byte reply means the server answers; no reply means UDP is blocked or
the port mapping has expired. Remember the STUN/TURN mappings added through
UPnP carry one-hour leases and are not renewed automatically.

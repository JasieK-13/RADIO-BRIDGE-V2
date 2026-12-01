# CR-20261201-download-password — password gate for the download page (port 5544)

Date: 2026-12-01. Status: **approved (owner request 2026-12-01)** for the
private test download page. Not a public-service login and not a WAN review.

Affected master IDs: **N01** (access control, partial).

## Original decision

The download page is a static folder served by `python -m http.server` inside
the `rb-download` container, published on TCP 5544 through a UPnP mapping so a
tester can fetch builds. It has no authentication by design: it is a share page
for the private trial.

## Reason

Owner asked for a basic password on **port 5544** (the download page), required
only for connections that arrive from beyond the LAN. The dashboard gate that
was briefly implemented and reverted was not what was wanted.

Owner then approved exposing the page publicly **with** the password gate
(2026-12-01). The mapping was closed while that was clarified and re-created
afterwards with a 24 h lease.

## Scope — deliberately narrow

- New `packaging/lan-download-server.py`: a stdlib `ThreadingHTTPServer` that
  serves `dist/lan` and challenges only clients outside the trusted ranges.
- Trusted by default: `127.0.0.0/8`, `::1/128`, `10.0.0.0/8`, `172.16.0.0/12`,
  `192.168.0.0/16`, `169.254.0.0/16`, `100.64.0.0/10` (Tailscale/overlay, same
  rule as peer links), `fc00::/7`, `fe80::/10`.
- Password from `--password` or `RADIO_BRIDGE_DOWNLOAD_PASSWORD`; if neither is
  set, one is generated per run and printed once. `--no-auth` disables the
  gate. `--trusted-cidr` (repeatable) replaces the default ranges. The live
  trial server takes a fixed password from the environment; the value is not
  committed to the repository.
- The server runs **on the host**, not in Docker: published container ports
  rewrite the client address to the bridge gateway, so every visitor would look
  local and the LAN/WAN distinction would be lost.
- `rb-download` is stopped and its restart policy set to `no` so it cannot take
  port 5544 back after a Docker restart.

## Limits

- Basic auth over plain HTTP: the password is base64-encoded, not encrypted.
  It keeps casual visitors out; it is not a secure login.
- One shared password, no accounts, no lockout or rate limiting.
- The UPnP mapping still publishes TCP 5544 to the internet; the gate is the
  only access control. Removing the mapping is the way to close it.
- Hairpin NAT is unavailable on this router, so the WAN branch was tested on a
  loopback port with a narrowed trusted range, not through the real internet.

## Impact

`packaging/lan-download-server.py` (new), `packaging/lan-download-page.py`
(page text), `packaging/linux/build-container.sh` (smoke test polls instead of a
fixed 6 s sleep, because the previous fixed sleep failed once startup exceeded
it), docs, CHANGELOG.

## Tests

- `tests/test_web_auth.py` does not exist; the app-side gate was reverted.
- Download server, port 5545 with `--trusted-cidr 10.0.0.0/8` (so loopback is
  untrusted): no credentials → **401** with `WWW-Authenticate: Basic
  realm="Radio Bridge downloads"`; correct password → **200** (5823 bytes);
  wrong password → **401**.
- Same script, port 5546 with default ranges: loopback → **200** without a
  password.
- Live service on 5544 with the fixed trial password: `http://127.0.0.1:5544/`
  **200**, `http://192.168.1.45:5544/` **200**, both without a password. A
  second instance on 5547 with loopback untrusted: no credentials → **401**,
  the fixed password → **200**.

## Rollback

Stop the host process, `docker update --restart=unless-stopped rb-download`,
`docker start rb-download`. Port 5544 is public again with no password, exactly
as before. Delete `packaging/lan-download-server.py` to remove the option.

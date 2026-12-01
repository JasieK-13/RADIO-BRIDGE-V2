"""Serve the LAN download page with a password for clients beyond the LAN.

Replaces `python -m http.server` for the download folder:

    python packaging/lan-download-server.py --directory dist/lan --port 5544

The password is read from --password or RADIO_BRIDGE_DOWNLOAD_PASSWORD. If
neither is given one is generated per run and printed once. Clients on
loopback/LAN/link-local/Tailscale addresses are served without a password;
everything else gets an HTTP Basic challenge.

The check runs on the host, not inside a container, because Docker's published
ports rewrite the client address to the bridge gateway: the real address would
be lost and every visitor would look local.

Testing only: Basic auth is cleartext over HTTP. It keeps casual visitors out
of a private test page; it is not a secure login and needs TLS in front of it
before that claim could be made.
"""
import argparse
import base64
import binascii
import hmac
import ipaddress
import os
import secrets
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

DEFAULT_TRUSTED = (
    "127.0.0.0/8",      # loopback (IPv4)
    "::1/128",          # loopback (IPv6)
    "10.0.0.0/8",       # RFC 1918
    "172.16.0.0/12",    # RFC 1918
    "192.168.0.0/16",   # RFC 1918
    "169.254.0.0/16",   # link-local
    "100.64.0.0/10",    # Tailscale / carrier overlay, same rule as peer links
    "fc00::/7",         # IPv6 unique local
    "fe80::/10",        # IPv6 link-local
)

PASSWORD = None
TRUSTED = ()
NO_AUTH = False


def is_trusted(host):
    if NO_AUTH:
        return True
    try:
        address = ipaddress.ip_address(host.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped:
        address = address.ipv4_mapped
    return any(address in network for network in TRUSTED)


def password_ok(header):
    if NO_AUTH:
        return True
    if not header or not PASSWORD:
        return False
    scheme, _, value = header.partition(" ")
    if scheme.lower() != "basic" or not value.strip():
        return False
    try:
        raw = base64.b64decode(value.strip(), validate=True)
        text = raw.decode("utf-8")
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return False
    _, separator, given = text.partition(":")
    if not separator:
        return False
    return hmac.compare_digest(given.encode("utf-8"), PASSWORD.encode("utf-8"))


class Handler(SimpleHTTPRequestHandler):
    server_version = "RadioBridgeDownloads/0.1"
    protocol_version = "HTTP/1.1"

    def _authorised(self):
        if is_trusted(self.client_address[0]):
            return True
        if password_ok(self.headers.get("authorization")):
            return True
        body = b"Password required\n"
        self.send_response(401)
        self.send_header("WWW-Authenticate", 'Basic realm="Radio Bridge downloads", charset="UTF-8"')
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)
        return False

    def do_GET(self):
        if self._authorised():
            super().do_GET()

    def do_HEAD(self):
        if self._authorised():
            super().do_HEAD()

    def log_message(self, fmt, *args):
        sys.stderr.write("%s %s %s\n" % (self.log_date_time_string(),
                                         self.client_address[0], fmt % args))


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--directory", default=os.path.join("dist", "lan"))
    parser.add_argument("--bind", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=5544)
    parser.add_argument("--password", default=None,
                        help="password for clients beyond the LAN "
                             "(default: RADIO_BRIDGE_DOWNLOAD_PASSWORD, or generated)")
    parser.add_argument("--trusted-cidr", action="append", default=None,
                        help="trusted network (repeatable); default is loopback + RFC 1918 "
                             "+ link-local + 100.64/10")
    parser.add_argument("--no-auth", action="store_true", help="serve to everyone without a password")
    args = parser.parse_args()

    global PASSWORD, TRUSTED, NO_AUTH
    NO_AUTH = args.no_auth
    TRUSTED = tuple(ipaddress.ip_network(cidr) for cidr in (args.trusted_cidr or DEFAULT_TRUSTED))
    generated = False
    if not NO_AUTH:
        PASSWORD = (args.password or os.environ.get("RADIO_BRIDGE_DOWNLOAD_PASSWORD") or "").strip() or None
        if PASSWORD is None:
            PASSWORD = secrets.token_urlsafe(9)
            generated = True
        if len(PASSWORD) < 8:
            parser.error("password must be at least 8 characters")

    if not os.path.isdir(args.directory):
        raise SystemExit("not a directory: %s" % args.directory)

    handler = lambda *a, **kw: Handler(*a, directory=args.directory, **kw)
    server = ThreadingHTTPServer((args.bind, args.port), handler)
    server.daemon_threads = True

    print("Serving %s on http://%s:%d/" % (os.path.abspath(args.directory), args.bind, args.port), flush=True)
    if NO_AUTH:
        print("WARNING: --no-auth, every client can download without a password.", flush=True)
    else:
        print("Password required from: everything except %s"
              % ", ".join(str(net) for net in TRUSTED), flush=True)
        if generated:
            print("Download password (generated for this run): %s" % PASSWORD, flush=True)
            print("Set RADIO_BRIDGE_DOWNLOAD_PASSWORD or --password for a fixed value.", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()

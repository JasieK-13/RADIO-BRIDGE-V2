import argparse
import logging
from logging.handlers import RotatingFileHandler
import webbrowser
import uvicorn
from .core.paths import data_dir
from .net.addresses import validate_bind_address
from .web.server import create_app

def main():
    parser = argparse.ArgumentParser(description="Radio Bridge V2 — local simulation")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--net-port", type=int, default=0,
                        help="peer control port; 0 disables networking")
    parser.add_argument("--net-bind", default="127.0.0.1",
                        help="control listener address (loopback or private LAN/overlay only)")
    parser.add_argument("--wan-direct", action="store_true",
                        help="opt in to WAN direct: UPnP port mapping + STUN discovery, and accept public peers")
    parser.add_argument("--allow-public-peers", action="store_true",
                        help="allow dialing public peer hosts without mapping this side (client-side WAN opt-in)")
    parser.add_argument("--stun-host", default=None,
                        help="STUN server used by --wan-direct (default stun.l.google.com)")
    parser.add_argument("--stun-port", type=int, default=0,
                        help="STUN server port used by --wan-direct (default 19302)")
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if not 1024 <= args.port <= 65535:
        parser.error("port must be between 1024 and 65535")
    if args.net_port and not 1024 <= args.net_port <= 65535:
        parser.error("net-port must be between 1024 and 65535 (or 0 to disable)")
    if args.stun_port and not 1 <= args.stun_port <= 65535:
        parser.error("stun-port must be between 1 and 65535")
    try:
        net_bind = validate_bind_address(args.net_bind)
    except ValueError as exc:
        parser.error(str(exc))
    directory = data_dir()
    directory.mkdir(parents=True, exist_ok=True)
    handler = RotatingFileHandler(directory / "application.log", maxBytes=1_000_000, backupCount=3, encoding="utf-8")
    logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()], format="%(asctime)s %(levelname)s %(message)s")
    logging.info("Simulation mode, RF disabled. Data directory: %s", directory)
    if args.net_port:
        logging.info("Peer networking enabled on %s:%s (TLS pinned)", net_bind, args.net_port)
    if args.wan_direct:
        logging.info("WAN direct enabled: UPnP mapping + STUN discovery (opt-in)")
        if args.stun_host:
            logging.info("STUN server: %s:%s", args.stun_host, args.stun_port or 19302)
    elif args.allow_public_peers:
        logging.info("Public peer dialing enabled (client-side WAN opt-in; no mapping)")
    url = f"http://127.0.0.1:{args.port}/"
    print(f"Open {url} — Ctrl+C stops the server.")
    class Server(uvicorn.Server):
        async def startup(self, sockets=None):
            await super().startup(sockets=sockets)
            if self.started and args.open_browser:
                try:
                    webbrowser.open(url)
                except Exception:
                    logging.warning("Browser could not open; use the printed URL.")
    Server(uvicorn.Config(create_app(directory, net_port=args.net_port, net_bind=net_bind, wan_direct=args.wan_direct, allow_public_peers=args.wan_direct or args.allow_public_peers, stun_host=args.stun_host, stun_port=args.stun_port or None), host="127.0.0.1", port=args.port, access_log=False)).run()

if __name__ == "__main__":
    main()

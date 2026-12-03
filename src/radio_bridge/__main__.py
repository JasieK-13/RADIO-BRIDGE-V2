import argparse
import logging
import signal
from logging.handlers import RotatingFileHandler
import webbrowser
import uvicorn
from .core.paths import data_dir
from .net.addresses import validate_bind_address
from .web.server import create_app

def main():
    parser = argparse.ArgumentParser(description="Radio Bridge V2 — local simulation")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--net-port", type=int, default=8766,
                        help="peer control port (default 8766; 0 disables; "
                             "if the port is busy the next free one is used)")
    parser.add_argument("--net-bind", default="0.0.0.0",
                        help="control listener address (default 0.0.0.0)")
    parser.add_argument("--no-net", action="store_true",
                        help="disable peer networking entirely (equivalent to --net-port 0)")
    parser.add_argument("--wan-direct", action="store_true",
                        help="force a UPnP mapping (now attempted by default on a LAN bind)")
    parser.add_argument("--udp-path", dest="udp_path", action="store_true", default=True,
                        help="probe a direct UDP path with connected peers (default on; probes only)")
    parser.add_argument("--no-udp-path", dest="udp_path", action="store_false",
                        help="disable the direct UDP path probe")
    parser.add_argument("--no-upnp", action="store_true",
                        help="do not attempt a UPnP mapping; this station only dials out")
    parser.add_argument("--allow-public-peers", action="store_true",
                        help="no-op in development builds: public peers are always allowed")
    parser.add_argument("--stun-host", default=None,
                        help="STUN server used by the startup lookup (default stun.l.google.com)")
    parser.add_argument("--stun-port", type=int, default=0,
                        help="STUN server port used by the startup lookup (default 19302)")
    parser.add_argument("--no-stun", action="store_true",
                        help="skip the startup STUN lookup (it runs by default when networking is enabled)")
    parser.add_argument("--open-browser", action="store_true")
    args = parser.parse_args()
    if args.no_net:
        args.net_port = 0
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
        logging.info("Peer networking enabled by default on %s:%s (disable with --no-net)",
                     net_bind, args.net_port)
        if not args.no_stun:
            logging.info("STUN lookup on startup: %s:%s",
                         args.stun_host or "stun.l.google.com", args.stun_port or 19302)
    if args.wan_direct or not args.no_upnp:
        logging.info("UPnP mapping attempted (opt out with --no-upnp)")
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
    control = {}

    def request_shutdown():
        server = control.get("server")
        if server is not None:
            server.should_exit = True
            logging.info("Shutdown requested from the UI")

    server = Server(uvicorn.Config(
        create_app(directory, net_port=args.net_port, net_bind=net_bind,
                   udp_path=args.udp_path,
                   wan_direct=args.wan_direct or not args.no_upnp,
                   stun=not args.no_stun, stun_host=args.stun_host,
                   stun_port=args.stun_port or None,
                   shutdown=request_shutdown),
        host="127.0.0.1", port=args.port, access_log=False, ws_max_size=4096, ws_max_queue=8))
    control["server"] = server
    if hasattr(signal, "SIGBREAK"):
        # Closing the console window sends SIGBREAK on Windows; ask uvicorn to
        # stop so the lifespan removes the UPnP mapping.
        signal.signal(signal.SIGBREAK, lambda *_: setattr(server, "should_exit", True))
    server.run()

if __name__ == "__main__":
    main()

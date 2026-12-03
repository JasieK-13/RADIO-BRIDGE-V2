"""Link manager: TLS listener, peer dialing, heartbeat, reconnect and status.

Runs on the asyncio event loop (started from the FastAPI lifespan). Peer
configuration lives in the shared SQLite store; ``reconfigure()`` is safe to
call from the HTTP dispatch thread and wakes the manager via
``loop.call_soon_threadsafe``.

Milestone scope (CR-20261130-network-first): loopback-only binding, network
disabled by default, no NAT/UPnP/bootstrap/relay code, no remote PTT.
"""
import asyncio
import errno
import ipaddress
import logging
import math
import os
import random
import secrets
import socket
import ssl
import threading
import time
import uuid
from datetime import datetime, timezone

from cryptography.hazmat.primitives import serialization

from ..storage.database import Store
from . import discovery
from .addresses import validate_bind_address
from .identity import (
    certificate_pem,
    fingerprint_of_der,
    load_certificate,
    load_or_create,
    sign_payload,
    verify_payload,
)
from .link import (
    BACKOFF_BASE,
    BACKOFF_CAP,
    HANDSHAKE_TIMEOUT,
    Link,
    LinkClosed,
)
from .protocol import (
    MAX_RELAY_HOPS,
    PROTOCOL_VERSION,
    ProtocolError,
    auth_payload,
    decode_frames,
    encode,
    validate,
)
from .wan import summary as wan_summary
from .voice import Voice, CAP
from .udp_path import open_path as open_udp_path
from .wan_direct import (DISABLED_STATUS, RENEW_SECONDS, STUN_DEFAULT_HOST,
                         STUN_DEFAULT_PORT, STUN_DISABLED, WanDirect)

log = logging.getLogger("radio_bridge.net")

# Capabilities advertised by this milestone's control plane. Honest, minimal.
# peer_text is the temporary smoke facility (CR-20261130-peer-text-smoke).
CAPABILITIES = ["control_v1", "peer_text", CAP]

# Auto-add cap for LAN discovery (CR-20261130-lan-autoadd); mirrors state.MAX_PEERS.
MAX_PEERS = 20

# Shared locations expire if the sender stops refreshing them.
SHARED_TTL_SECONDS = 900


def _coarsen_position(latitude, longitude, accuracy_m):
    """Round a position to a grid of about ``accuracy_m`` metres (privacy)."""
    step = max(10.0, float(accuracy_m)) / 111320.0
    latitude = round(latitude / step) * step
    lon_step = step / max(0.05, math.cos(math.radians(latitude)))
    longitude = round(longitude / lon_step) * lon_step
    return (max(-90.0, min(90.0, latitude)),
            max(-180.0, min(180.0, longitude)))


def _port_free(host, port):
    """True when nothing is accepting connections on host:port.

    A bind probe is not reliable on Windows: a socket can bind 127.0.0.1:PORT
    while another holds 0.0.0.0:PORT. A connect probe sees the wildcard
    listener, which is what actually matters for the control port.
    """
    target = "127.0.0.1" if host in ("0.0.0.0", "") else ("::1" if host == "::" else host)
    try:
        with socket.create_connection((target, port), timeout=0.3):
            return False
    except OSError:
        return True


def pinned_conflict(peers, fingerprint, station_id, addr_matches):
    """Return an enabled peer whose pinned fingerprint conflicts with this
    inbound connection, or None.

    A peer conflicts when it has a pin, the presented fingerprint differs, and
    the connection plausibly belongs to it (same remote station id, or same
    address when the peer has no recorded id). Such a link is refused instead
    of silently adopting a new identity at the same place.
    """
    for peer in peers:
        if not peer.get("enabled", True):
            continue
        pinned = peer.get("fingerprint")
        if not pinned or pinned == fingerprint:
            continue
        if peer.get("remote_id"):
            if peer["remote_id"] == station_id:
                return peer
        elif addr_matches(peer):
            return peer
    return None


class LinkManager:
    def __init__(self, directory):
        self.directory = directory
        self.store = Store(directory / "radio_bridge.db")
        self.station_id = ""
        self.station_name = ""
        self.identity = None  # (pem_path, fingerprint_hex)
        self.peers = {}       # peer_id -> config dict from the settings store
        self.links = {}       # peer_id -> established Link
        self.connecting = {}  # peer_id -> dial Task
        self.next_dial = {}   # peer_id -> monotonic time of next attempt
        self.backoff = {}     # peer_id -> seconds until next retry
        self.peer_runtime = {}  # peer_id -> status dict
        self._shared = {}       # station_id -> location shared by a connected peer
        self._loop = None
        self._reconfig_event = None
        self._server = None
        self._tasks = []
        self._pending = set()
        self._port = None
        self._bind = None
        self._listening = False
        self.discovery = discovery.DiscoveryBook()
        self._discovery_transport = None
        self._announce_task = None
        self._auto_added = set()
        self.wan_direct = None
        self._wan_renew_task = None
        self._stun_status = dict(STUN_DISABLED)
        self._stun_server = (STUN_DEFAULT_HOST, STUN_DEFAULT_PORT)
        self._via = {}  # peer_id -> stations advertised by that peer
        self._public = {}  # peer_id -> (ip, port) published in HELLO
        self._relayed = set()  # msg_id seen while relaying (loop guard)
        self._udp = {}  # peer_id -> UdpPath (experimental, probes only)
        self._udp_state = {}  # peer_id -> {state, rtt_ms, addr}
        self._udp_enabled = False
        self._observed = None  # public address the peer/hub sees for us
        self._status_cache = {"state": "Disabled", "port": None,
                              "local_fingerprint": None, "peers": []}
        self._cache_lock = threading.Lock()
        self.voice = Voice(self)

    # -- public API ---------------------------------------------------------

    async def start(self, port, bind="127.0.0.1", wan_direct=False,
                    stun=False, stun_host=None, stun_port=None,
                    udp_path=False):
        """Begin networking. ``port`` <= 0 leaves the manager disabled."""
        self._loop = asyncio.get_running_loop()
        self._reconfig_event = asyncio.Event()
        self._load_config()
        if self.identity is None:
            self.identity = load_or_create(self.directory, self.station_id)
        if not port:
            self._refresh()
            return
        self._port = int(port)
        self._bind = validate_bind_address(bind)
        self._stun_server = (stun_host or STUN_DEFAULT_HOST,
                             int(stun_port or STUN_DEFAULT_PORT))
        self._udp_enabled = bool(udp_path)
        self._server, bound = await self._listen(self._port, self._bind)
        if bound != self._port:
            log.warning("Control port %s was busy; using %s instead",
                        self._port, bound)
            self._port = bound
        self._listening = True
        for peer_id in self.peers:
            self.next_dial.setdefault(peer_id, time.monotonic())
        self._tasks.append(asyncio.create_task(self._heartbeat_loop()))
        self._tasks.append(asyncio.create_task(self._dial_loop()))
        self._tasks.append(asyncio.create_task(self._reconfig_loop()))
        await self._start_discovery()
        if stun:
            # Diagnostic only, in the background so the UI comes up immediately.
            self._tasks.append(asyncio.create_task(self._stun_task()))
        if wan_direct:
            await self._start_wan_direct()
        log.info("Peer networking listening on %s:%s (TLS pinned)",
                 self._bind, self._port)
        self._refresh()

    async def _listen(self, port, bind, attempts=20):
        """Bind the control listener, falling back to the next free port.

        A busy port (another station on the same host, a stale process) moves
        to port+1 and so on, so the station still starts and the UPnP mapping,
        STUN report and status all use the port that was actually bound.
        """
        last_error = None
        for offset in range(attempts):
            candidate = port + offset
            if not _port_free(bind, candidate):
                last_error = OSError("%s:%s is in use" % (bind, candidate))
                continue
            try:
                server = await asyncio.start_server(
                    self._on_client, host=bind, port=candidate,
                    ssl=self._server_ssl_context())
            except OSError as exc:
                last_error = exc
                if exc.errno not in (errno.EADDRINUSE, errno.EACCES):
                    raise
                continue
            sockets = server.sockets or []
            bound = sockets[0].getsockname()[1] if sockets else candidate
            return server, bound
        raise OSError("no free control port in %s..%s: %s" % (
            port, port + attempts - 1, last_error))

    async def stop(self):
        self.voice.detach()
        self._listening = False
        if self._wan_renew_task is not None:
            self._wan_renew_task.cancel()
            self._wan_renew_task = None
        if self.wan_direct is not None:
            await self.wan_direct.stop()
            self.wan_direct = None
        if self._announce_task is not None:
            self._announce_task.cancel()
            self._announce_task = None
        if self._discovery_transport is not None:
            self._discovery_transport.close()
            self._discovery_transport = None
        if self._server is not None:
            self._server.close()
            try:
                await self._server.wait_closed()
            except Exception:  # pragma: no cover
                pass
            self._server = None
        for task in list(self._tasks) + list(self._pending):
            task.cancel()
        for task in list(self._tasks) + list(self._pending):
            try:
                await task
            except (asyncio.CancelledError, Exception):  # pragma: no cover
                pass
        self._tasks.clear()
        self._pending.clear()
        for link in list(self.links.values()):
            link.close("shutdown", "network stopped")
        self.links.clear()
        self.connecting.clear()
        self._refresh()

    def reconfigure(self):
        """Thread-safe poke: reload peer config on the event loop."""
        if self._loop is not None and self._reconfig_event is not None:
            self._loop.call_soon_threadsafe(self._reconfig_event.set)

    # -- LAN discovery (CR-20261130-lan-discovery) -----------------------------

    async def _start_discovery(self):
        # Loopback-bound instances listen only on loopback so they can be
        # tested without seeing real LAN broadcasts; LAN instances listen on
        # all interfaces to receive broadcasts.
        listen_host = "127.0.0.1" if self._loopback_bind() else "0.0.0.0"
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sock.bind((listen_host, discovery.DISCOVERY_PORT))
        except OSError as exc:
            log.warning("LAN discovery unavailable: %s", exc)
            return
        self._discovery_transport, _ = await self._loop.create_datagram_endpoint(
            lambda: _DiscoveryProtocol(self), sock=sock)
        self._announce_task = asyncio.create_task(self._announce_loop())
        log.info("LAN discovery on UDP %s:%s (announce %s), local %s",
                 listen_host, discovery.DISCOVERY_PORT,
                 "off (loopback bind)" if self._loopback_bind() else "on",
                 self.station_id)

    async def _start_wan_direct(self):
        if self._loopback_bind():
            log.warning("WAN direct ignored: bind is loopback")
            return
        self.wan_direct = WanDirect(self._port, self._bind)
        await self.wan_direct.start()
        self._wan_renew_task = asyncio.create_task(self._wan_renew_loop())
        mapped = self.wan_direct.status
        if mapped.get("mapped"):
            log.info("WAN direct: UPnP mapped %s:%s -> %s",
                     mapped.get("external_ip"), self._port,
                     self.wan_direct.local_ip)
        else:
            log.warning("WAN direct unavailable: %s", mapped.get("error"))

    async def _stun_task(self):
        """STUN lookup for clients: runs whenever networking is enabled unless
        --no-stun is given (owner request 2026-11-30). Diagnostic only."""
        result = await asyncio.to_thread(_stun_lookup, *self._stun_server)
        self._stun_status = result
        if result.get("error"):
            log.warning("STUN %s failed: %s", result.get("server"), result["error"])
        else:
            log.info("STUN %s: %s:%s (%s)", result.get("server"),
                     result.get("external_ip"), result.get("external_port"),
                     result.get("nat_type"))
        self._refresh()

    async def _wan_renew_loop(self):
        while True:
            await asyncio.sleep(RENEW_SECONDS)
            if self.wan_direct is not None:
                await self.wan_direct.refresh()

    def _loopback_bind(self):
        try:
            return ipaddress.ip_address(self._bind).is_loopback
        except ValueError:  # pragma: no cover - validated at start
            return True

    async def _announce_loop(self):
        while True:
            try:
                if self._listening and not self._loopback_bind():
                    payload = discovery.announce(self.station_id, self.station_name,
                                                 self._port, self.identity[1],
                                                 PROTOCOL_VERSION)
                    targets = [("255.255.255.255", discovery.DISCOVERY_PORT)]
                    subnet = self._subnet_broadcast()
                    if subnet:
                        targets.append((subnet, discovery.DISCOVERY_PORT))
                    for target in targets:
                        self._discovery_transport.sendto(payload, target)
            except Exception:  # pragma: no cover - network noise
                log.exception("LAN discovery announce failed")
            await asyncio.sleep(discovery.ANNOUNCE_INTERVAL)

    def _subnet_broadcast(self):
        """Best-effort /24 broadcast for the bind address (typical home LANs).

        Global broadcast can leave via the wrong interface on multi-NIC hosts;
        sending to both improves delivery without any scanning.
        """
        try:
            address = ipaddress.ip_address(self._bind)
        except (ValueError, TypeError):
            return None
        if address.version != 4 or address.is_unspecified or address.is_loopback:
            return None
        if not address.is_private:
            return None
        octets = str(address).split(".")
        return ".".join(octets[:3] + ["255"])

    def on_discovery_packet(self, data, addr):
        entry = self.discovery.observe(data, addr[0], PROTOCOL_VERSION)
        if entry is None:
            return
        if entry["station_id"] == self.station_id:
            self.discovery.entries.pop(entry["station_id"], None)
            return
        self._maybe_auto_add(entry)
        self._refresh()

    def _maybe_auto_add(self, entry):
        """Auto-add a discovered LAN peer and let the dial loop challenge it
        (CR-20261130-lan-autoadd). Never for public/WAN, never auto-verified.
        Known station ids follow DHCP address changes; removing a peer
        suppresses re-adding it for this run."""
        station_id = entry["station_id"]
        existing = next((peer for peer in self.peers.values()
                         if peer.get("remote_id") == station_id), None)
        if existing is not None:
            self._auto_added.add(station_id)
            if (existing.get("host") != entry["host"]
                    or int(existing.get("port", 0)) != entry["port"]):
                self._update_peer_endpoint(existing["id"], entry["host"], entry["port"])
            return
        if station_id in self._auto_added:
            return  # removed by the operator; do not resurrect this run
        if any(peer.get("host") == entry["host"]
               and int(peer.get("port", 0)) == entry["port"]
               for peer in self.peers.values()):
            return
        if len(self.peers) >= MAX_PEERS:
            log.warning("LAN discovery auto-add skipped: peer limit reached")
            return
        self._auto_added.add(station_id)
        peer = {"id": "PR-" + uuid.uuid4().hex[:6], "name": entry["name"],
                "host": entry["host"], "port": entry["port"],
                "fingerprint": entry["fingerprint"], "verified": False,
                "enabled": True, "remote_id": station_id, "auto": True}
        with self.store.connect() as db:
            peers = self.store.setting(db, "net_peers", []) or []
            peers.append(peer)
            self.store.set_setting(db, "net_peers", peers)
        self._load_config()
        self.next_dial[peer["id"]] = time.monotonic()
        self._set_status(peer["id"], "offline", detail="auto-added from LAN discovery")
        self._event("NETWORK", "Auto-added discovered peer %s (%s:%s)" % (
            entry["name"], entry["host"], entry["port"]))
        log.info("Auto-added discovered peer %s at %s:%s", entry["name"],
                 entry["host"], entry["port"])

    def _update_peer_endpoint(self, peer_id, host, port):
        with self.store.connect() as db:
            peers = self.store.setting(db, "net_peers", []) or []
            for peer in peers:
                if peer.get("id") == peer_id:
                    peer["host"] = host
                    peer["port"] = port
            self.store.set_setting(db, "net_peers", peers)
        peer = self.peers.get(peer_id)
        if peer is not None:
            peer["host"] = host
            peer["port"] = port
        self.next_dial[peer_id] = 0
        self._event("NETWORK", "Discovered peer endpoint updated: %s:%s" % (host, port))
        log.info("Discovered peer %s moved to %s:%s", peer_id, host, port)

    def status(self):
        with self._cache_lock:
            cache = self._status_cache
            return {"state": cache["state"], "port": cache["port"],
                    "bind": cache.get("bind"),
                    "local_fingerprint": cache["local_fingerprint"],
                    "wan": cache.get("wan") or wan_summary(),
                    "wan_direct": dict(self.wan_direct.status) if self.wan_direct
                    else dict(DISABLED_STATUS),
                    "stun": dict(self._stun_status),
                    "discovered": self.discovery.snapshot(),
                    "via": [dict(v) for v in cache.get("via", [])],
                    "shared_stations": [dict(v) for v in self._shared.values()],
                    "observed": dict(self._observed) if self._observed else None,
                    "peers": [dict(p) for p in cache["peers"]]}

    async def _start_udp_path(self, peer_id):
        if not self._udp_enabled or peer_id in self._udp:
            return
        try:
            path, info = await open_udp_path(
                peer_id, self._stun_server[0], self._stun_server[1],
                self._on_udp_open, self._on_udp_state)
        except Exception:  # pragma: no cover - network dependent
            log.exception("UDP path setup failed for %s", peer_id)
            return
        self._udp[peer_id] = path
        link = self.links.get(peer_id)
        if link is None:
            path.close()
            self._udp.pop(peer_id, None)
            return
        if info.get("ip"):
            link.send({"type": "UDP_INFO", "session": link.session,
                       "ip": info["ip"], "port": info["port"],
                       "token": info["token"]})
        else:
            log.info("UDP path for %s: no public endpoint, waiting", peer_id)

    def on_udp_info(self, link, message):
        path = self._udp.get(link.peer_id)
        if path is None:
            return
        path.connect_to(message["ip"], message["port"], message["token"])

    def _on_udp_open(self, peer_id, addr, rtt):
        self._udp_state[peer_id] = {"state": "open", "rtt_ms": rtt,
                                    "addr": "%s:%s" % (addr[0], addr[1])}
        self._event("NETWORK", "Direct UDP path open with %s (%s:%s, %.1f ms)" % (
            peer_id, addr[0], addr[1], rtt or 0.0))
        self._refresh()

    def _on_udp_state(self, peer_id, state, rtt):
        current = self._udp_state.get(peer_id, {})
        current.update({"state": state, "rtt_ms": rtt})
        self._udp_state[peer_id] = current
        self._refresh()

    def _close_udp_path(self, peer_id):
        path = self._udp.pop(peer_id, None)
        if path is not None:
            path.close()
        self._udp_state.pop(peer_id, None)

    def _relay_message(self, link, destination, message):
        """Forward one hop to a directly connected station (never loops)."""
        hops = int(message.get("hops", 0))
        if hops >= MAX_RELAY_HOPS:
            self._event("NETWORK", "Relay dropped: hop limit reached (%s)" % destination)
            return
        msg_id = message.get("msg_id")
        if msg_id:
            if msg_id in self._relayed:
                return
            self._relayed.add(msg_id)
            if len(self._relayed) > 256:
                self._relayed.pop()
        target = next((candidate for candidate in self.links.values()
                       if candidate.remote_id == destination and candidate is not link),
                      None)
        if target is None:
            self._event("NETWORK", "Relay dropped: %s is not connected here" % destination)
            return
        target.send({"type": "MSG", "session": target.session,
                     "msg_id": message["msg_id"], "body": message["body"],
                     "to": destination, "hops": hops + 1,
                     "origin": link.remote_id or "",
                     "origin_name": link.remote_name or link.remote_id or "?"})
        self._event("NETWORK", "Relayed message from %s to %s" % (
            link.remote_id or "?", destination))

    def on_stations(self, link, stations):
        """Remember reachable stations and queue direct attempts for those with
        a published public endpoint."""
        self._via[link.peer_id] = [dict(entry) for entry in stations
                                   if entry.get("id") and entry.get("id") != self.station_id]
        for entry in stations:
            if not entry.get("public_ip") or not entry.get("public_port"):
                continue
            if entry.get("id") == self.station_id:
                continue
            if any(peer.get("remote_id") == entry["id"] for peer in self.peers.values()):
                continue
            if any(peer.get("host") == entry["public_ip"]
                   and int(peer.get("port") or 0) == entry["public_port"]
                   for peer in self.peers.values()):
                continue
            if len(self.peers) >= MAX_PEERS:
                log.warning("Direct peer skipped: peer limit reached")
                break
            peer = {"id": "PR-" + uuid.uuid4().hex[:6],
                    "name": str(entry.get("name") or entry["id"])[:32],
                    "host": entry["public_ip"], "port": int(entry["public_port"]),
                    "fingerprint": None, "verified": False, "enabled": True,
                    "remote_id": entry["id"], "auto": True, "direct": True}
            with self.store.connect() as db:
                peers = self.store.setting(db, "net_peers", []) or []
                peers.append(peer)
                self.store.set_setting(db, "net_peers", peers)
            self._load_config()
            self.next_dial[peer["id"]] = time.monotonic()
            self._set_status(peer["id"], "offline", detail="direct attempt queued")
            self._event("NETWORK", "Direct endpoint advertised for %s (%s:%s)" % (
                peer["name"], peer["host"], peer["port"]))
        self._refresh()

    def publish_peers(self):
        """Re-send the station advertisement after a consent change."""
        self._advertise()

    def _advertise(self):
        """Tell every link which other stations this hub can reach."""
        entries = {}
        for link in self.links.values():
            if link.remote_id:
                entry = {"id": link.remote_id,
                         "name": link.remote_name or link.remote_id}
                endpoint = self._public.get(link.peer_id)
                if endpoint:
                    entry["public_ip"], entry["public_port"] = endpoint
                entries[link.remote_id] = entry
        for link in self.links.values():
            stations = ([entry for sid, entry in entries.items()
                         if sid != link.remote_id and sid != self.station_id]
                        if self._peer_allows_share_peers(link.peer_id) else [])
            try:
                link.send({"type": "STATIONS", "session": link.session,
                           "stations": stations})
            except Exception:  # pragma: no cover - never kill a link
                log.exception("Station advertisement failed")

    # -- temporary test messaging (CR-20261130-peer-text-smoke) --------------

    def send_peer_message(self, peer_id, body, to=None):
        """Thread-safe queue of a test text MSG on an established link.

        ``to`` names a remote station id; the frame is then relayed one hop by
        the receiving hub (CR-20261130-relay-advertise)."""
        if self._loop is None:
            return
        text = (body or "").strip()[:500]
        if not text:
            return
        self._loop.call_soon_threadsafe(self._queue_message, peer_id, text, to)

    def _queue_message(self, peer_id, body, to=None):
        link = self.links.get(peer_id)
        if link is None:
            log.info("Peer message dropped: %s is not connected", peer_id)
            return
        frame = {"type": "MSG", "session": link.session,
                 "msg_id": uuid.uuid4().hex, "body": body}
        if to:
            frame["to"] = to
            frame["hops"] = 0
        link.send(frame)

    def on_peer_message(self, link, message):
        """Relay an addressed message, or store it in the local inbox."""
        destination = message.get("to")
        if destination and destination != self.station_id:
            self._relay_message(link, destination, message)
            return
        body = (message.get("body") or "").strip()
        if not body:
            return
        peer = self.peers.get(link.peer_id, {})
        sender = (message.get("origin_name") or peer.get("name")
                  or link.remote_name or link.remote_id)
        from_id = message.get("origin") or link.remote_id
        transport = "peer relay (test)" if message.get("origin") else "peer (test)"
        try:
            with self.store.connect() as db:
                self.store.add(db, "messages", {"from": sender, "from_id": from_id,
                                                "text": body[:500], "time": _utc_now(),
                                                "transport": transport})
        except Exception:  # pragma: no cover - never crash the link
            log.exception("Could not store peer message")
        self._event("NETWORK", "Peer message received from %s" % sender)

    # -- configuration ------------------------------------------------------

    def _load_config(self):
        with self.store.connect() as db:
            self.station_id = self.store.setting(db, "station_id", "")
            self.station_name = self.store.setting(db, "station_name", "BASE-01")
            peers = self.store.setting(db, "net_peers", []) or []
        known = set(self.peers)
        self.peers = {p["id"]: p for p in peers if isinstance(p, dict) and p.get("id")}
        for removed in known - set(self.peers):
            self._drop_link(removed)

    def _drop_link(self, peer_id):
        link = self.links.pop(peer_id, None)
        if link is not None:
            link.close("reconfigured", "peer configuration changed")
        task = self.connecting.pop(peer_id, None)
        if task is not None:
            task.cancel()
        self.peer_runtime.pop(peer_id, None)
        self.backoff.pop(peer_id, None)
        self.next_dial.pop(peer_id, None)

    async def _reconfig_loop(self):
        while True:
            await self._reconfig_event.wait()
            self._reconfig_event.clear()
            self._load_config()
            now = time.monotonic()
            for peer_id, peer in self.peers.items():
                if not peer.get("enabled", True):
                    self._drop_link(peer_id)
                    self._set_status(peer_id, "disabled", detail="disabled by operator")
                    continue
                if not self._dialable(peer):
                    if peer_id not in self.links:
                        self._set_status(peer_id, "offline",
                                         detail="inbound only; waiting for the peer")
                    continue
                if peer_id not in self.links and peer_id not in self.connecting:
                    self._set_status(peer_id, "offline", detail="awaiting reconnect")
                    self.next_dial.setdefault(peer_id, now)
            self._refresh()

    # -- TLS ------------------------------------------------------------------

    def _server_ssl_context(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        # Client certificates are not used at the TLS layer: stdlib ssl cannot
        # accept self-signed client certs against an empty trust store, and
        # TOFU excludes a shared CA. Client identity is proven by the HELLO
        # challenge-response signature instead (see identity.py).
        ctx.verify_mode = ssl.CERT_NONE
        ctx.load_cert_chain(self.identity[0])
        return ctx

    def _client_ssl_context(self):
        ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        ctx.minimum_version = ssl.TLSVersion.TLSv1_2
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE  # pinned manually after handshake
        return ctx

    # -- inbound -------------------------------------------------------------

    def _on_client(self, reader, writer):
        log.debug("Inbound control connection from %s", writer.get_extra_info("peername"))
        task = asyncio.create_task(self._handle_inbound(reader, writer))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    def _refuse(self, writer, session, code, reason):
        log.info("Peer connection refused: %s (%s)", code, reason)
        try:
            message = {"type": "ERROR", "seq": 0, "session": session or "",
                       "code": code, "reason": reason}
            writer.write(encode(message))
        except Exception:  # pragma: no cover
            pass
        try:
            writer.close()
        except Exception:  # pragma: no cover
            pass

    async def _read_first(self, reader, expected, allow_error=False):
        """Read until the expected handshake message; return (message, leftover
        bytes) so nothing pipelined after the handshake frame is discarded."""
        buffer = b""
        while True:
            chunk = await reader.read(65536)
            if not chunk:
                raise LinkClosed("eof", "connection closed during handshake")
            buffer += chunk
            messages, buffer = decode_frames(buffer)
            if not messages:
                continue
            message, rest = messages[0], messages[1:]
            problem = validate(message)
            if problem:
                raise LinkClosed("protocol_error", problem)
            if allow_error and message["type"] == "ERROR":
                raise LinkClosed(message["code"], message["reason"])
            if message["type"] != expected:
                raise LinkClosed("protocol_error",
                                 "expected %s, got %s" % (expected, message["type"]))
            return message, b"".join(encode(m) for m in rest) + buffer

    async def _handle_inbound(self, reader, writer):
        addr = writer.get_extra_info("peername") or ("?", 0)
        try:
            hello, leftover = await asyncio.wait_for(
                self._read_first(reader, "HELLO"), HANDSHAKE_TIMEOUT)
            try:
                peer_cert = load_certificate(hello["cert_pem"])
            except ValueError:
                self._refuse(writer, hello["session"], "protocol_error", "invalid certificate")
                return
            fingerprint = fingerprint_of_der(peer_cert.public_bytes(serialization.Encoding.DER))
            peer = self._match_peer(fingerprint, addr)
            if peer is None:
                conflict = self._pin_conflict(fingerprint, hello["station_id"], addr)
                if conflict is not None:
                    self._refuse(writer, hello["session"], "pin_conflict",
                                 "pinned fingerprint does not match")
                    self._set_status(conflict["id"], "blocked",
                                     detail="fingerprint changed; link blocked")
                    self._event("NETWORK", "Blocked %s: pinned fingerprint changed" % (
                        conflict.get("name", "?"),))
                    log.warning("Refused inbound from %s: pinned fingerprint changed for %s",
                                addr[0], conflict.get("name", "?"))
                    return
            if peer is not None:
                if not peer.get("enabled", True):
                    self._refuse(writer, hello["session"], "peer_disabled", "peer is disabled")
                    self._set_status(peer["id"], "disabled", detail="refused: peer disabled")
                    return
                if hello["protocol_version"] != self._protocol_version():
                    self._refuse(writer, hello["session"], "version_mismatch",
                                  "protocol %s vs %s" % (hello["protocol_version"],
                                                         self._protocol_version()))
                    self._set_status(peer["id"], "refused",
                                     detail="version_mismatch: protocol %s vs %s" % (
                                         hello["protocol_version"], self._protocol_version()))
                    return
                if peer.get("remote_id") and peer["remote_id"] != hello["station_id"]:
                    self._refuse(writer, hello["session"], "identity_changed",
                                 "remote station identity changed")
                    self._set_status(peer["id"], "refused",
                                     detail="identity_changed: remote station identity changed")
                    return
            else:
                if hello["protocol_version"] != self._protocol_version():
                    self._refuse(writer, hello["session"], "version_mismatch",
                                 "protocol %s vs %s" % (hello["protocol_version"],
                                                        self._protocol_version()))
                    return
                if len(self.peers) >= MAX_PEERS:
                    self._refuse(writer, hello["session"], "peer_limit",
                                 "peer limit reached")
                    return
            # Client identity proof: signature over a fresh server nonce,
            # bound to this session, station id and our pinned fingerprint.
            nonce = secrets.token_hex(32)
            writer.write(encode({"type": "CHALLENGE", "seq": 0,
                                 "session": hello["session"], "nonce": nonce}))
            await writer.drain()
            auth, leftover_auth = await asyncio.wait_for(
                self._read_first(reader, "AUTH"), HANDSHAKE_TIMEOUT)
            if auth["session"] != hello["session"]:
                self._refuse(writer, hello["session"], "protocol_error",
                             "session mismatch in AUTH")
                return
            payload = auth_payload(hello["session"], nonce, hello["station_id"],
                                   self.identity[1])
            if not verify_payload(peer_cert, payload, auth["signature"]):
                self._refuse(writer, hello["session"], "auth_failed",
                             "challenge signature verification failed")
                self._event("NETWORK", "Inbound refused (%s): authentication failed" % (addr[0],))
                return
            # TOFU pinning happens only after the signature proved key possession.
            if peer is None:
                peer = self._adopt_unknown_peer(hello, addr, fingerprint)
                if peer is None:
                    self._refuse(writer, hello["session"], "peer_limit",
                                 "peer limit reached")
                    return
            elif not peer.get("fingerprint"):
                await self._persist_peer(peer["id"], fingerprint=fingerprint)
                peer = self.peers[peer["id"]]
            if hello.get("public_ip") and hello.get("public_port"):
                self._public[peer["id"]] = (hello["public_ip"], hello["public_port"])
            link = Link(self, peer["id"], reader, writer, inbound=True, remote_addr=addr,
                        remote_fingerprint=fingerprint, remote_id=hello["station_id"],
                        remote_name=hello["name"], remote_version=hello["protocol_version"],
                        remote_caps=hello["caps"])
            link.session = hello["session"]
            link.sent_seq = 1  # CHALLENGE was seq 0
            link.last_rx_seq = auth["seq"]
            link.last_rx = time.monotonic()
            link.pending_buffer = leftover + leftover_auth
            await link.write_now({
                "type": "HELLO_ACK", "session": link.session,
                "station_id": self.station_id, "name": self.station_name,
                "protocol_version": self._protocol_version(), "caps": CAPABILITIES,
                "observed_ip": str(addr[0])[:64], "observed_port": int(addr[1]),
            })
            if not peer.get("remote_id"):
                await self._persist_peer(peer["id"], remote_id=hello["station_id"])
            if self._register_link(peer["id"], link):
                await link.run()
        except LinkClosed as exc:
            self._refuse(writer, None, exc.code, exc.reason)
        except (ProtocolError, ValueError) as exc:
            self._refuse(writer, None, "protocol_error", str(exc))
        except asyncio.TimeoutError:
            self._refuse(writer, None, "protocol_error", "handshake timeout")
        except (ssl.SSLError, OSError, ConnectionError) as exc:
            # TLS handshake failure or abrupt close: not an application error.
            log.info("Inbound connection from %s failed at transport level: %r", addr, exc)
        except Exception:  # pragma: no cover - defensive
            log.exception("Unexpected inbound error from %s", addr)
        finally:
            try:
                writer.close()
            except Exception:  # pragma: no cover
                pass

    def _protocol_version(self):
        return PROTOCOL_VERSION

    def _adopt_unknown_peer(self, hello, addr, fingerprint):
        """Register an inbound peer with no pinned record (owner request).

        The fingerprint is only accepted after the challenge signature proved
        key possession, so this is TOFU, not blind trust. The record is marked
        unverified and inbound-only: we never dial back an address that merely
        connected to us. The operator can verify or remove it in Server / Peers.
        """
        if len(self.peers) >= MAX_PEERS:
            return None
        name = hello.get("name") or hello.get("station_id") or "Unknown"
        peer = {"id": "PR-" + uuid.uuid4().hex[:6],
                "name": str(name)[:32],
                "host": addr[0], "port": int(addr[1]),
                "fingerprint": fingerprint, "verified": False,
                "enabled": True, "remote_id": hello["station_id"],
                "auto": True, "inbound_only": True}
        with self.store.connect() as db:
            peers = self.store.setting(db, "net_peers", []) or []
            peers.append(peer)
            self.store.set_setting(db, "net_peers", peers)
        self._load_config()
        self._event("NETWORK", "Unverified peer connected and pinned: %s (%s) from %s" % (
            peer["name"], hello["station_id"], addr[0]))
        log.info("Adopted unknown inbound peer %s (%s) from %s as unverified",
                 peer["name"], hello["station_id"], addr[0])
        return self.peers.get(peer["id"])

    def public_endpoint(self):
        """Our mapped control endpoint (ip, port) while WAN direct is active."""
        if self.wan_direct is None:
            return None
        status = self.wan_direct.status
        ip = status.get("external_ip")
        if not status.get("mapped") or not ip:
            return None
        try:
            import ipaddress as _ip
            if not _ip.ip_address(ip).is_global:
                return None
        except ValueError:
            return None
        return ip, self._port

    def _dialable(self, peer):
        """Inbound-only peers (adopted on contact) are never dialled back."""
        return peer.get("enabled", True) and not peer.get("inbound_only")

    def _match_peer(self, fingerprint, addr):
        """Match an inbound connection to a configured peer by pinned
        fingerprint, or by TOFU when exactly one loopback peer is unpinned."""
        for peer in self.peers.values():
            if peer.get("fingerprint") == fingerprint:
                return peer
        candidates = [p for p in self.peers.values()
                      if not p.get("fingerprint") and p.get("enabled", True)
                      and self._addr_matches(p, addr)]
        if len(candidates) == 1:
            return candidates[0]
        return None

    def _addr_matches(self, peer, addr):
        try:
            resolved = socket.getaddrinfo(peer.get("host", ""), None, type=socket.SOCK_STREAM)
        except OSError:
            return False
        return any(info[4][0] == addr[0] for info in resolved)

    def _pin_conflict(self, fingerprint, station_id, addr):
        return pinned_conflict(self.peers.values(), fingerprint, station_id,
                               lambda peer: self._addr_matches(peer, addr))

    # -- outbound ------------------------------------------------------------

    async def _dial_loop(self):
        while True:
            now = time.monotonic()
            for peer_id, peer in list(self.peers.items()):
                if not self._dialable(peer):
                    continue
                if peer_id in self.links or peer_id in self.connecting:
                    continue
                if now < self.next_dial.get(peer_id, 0):
                    continue
                self.connecting[peer_id] = asyncio.create_task(self._dial(peer))
                self._set_status(peer_id, "connecting")
            await asyncio.sleep(0.5)

    async def _dial(self, peer):
        peer_id = peer["id"]
        try:
            host, port = peer["host"], int(peer["port"])
            reader, writer = await asyncio.wait_for(
                asyncio.open_connection(host, port, ssl=self._client_ssl_context()),
                HANDSHAKE_TIMEOUT)
            sslobj = writer.get_extra_info("ssl_object")
            cert_der = sslobj.getpeercert(binary_form=True) if sslobj else None
            if not cert_der:
                raise LinkClosed("protocol_error", "peer certificate missing")
            fingerprint = fingerprint_of_der(cert_der)
            pinned = peer.get("fingerprint")
            if pinned and pinned != fingerprint:
                raise LinkClosed("fingerprint_mismatch",
                                 "certificate does not match the configured pin")
            session = uuid.uuid4().hex
            hello = {"type": "HELLO", "seq": 0, "session": session,
                     "station_id": self.station_id, "name": self.station_name,
                     "protocol_version": self._protocol_version(),
                     "caps": CAPABILITIES,
                     "cert_pem": certificate_pem(self.identity[0])}
            endpoint = self.public_endpoint()
            if endpoint:
                hello["public_ip"], hello["public_port"] = endpoint
            writer.write(encode(hello))
            await writer.drain()
            challenge, leftover = await asyncio.wait_for(
                self._read_first(reader, "CHALLENGE", allow_error=True), HANDSHAKE_TIMEOUT)
            if challenge["session"] != session:
                raise LinkClosed("protocol_error", "session mismatch in CHALLENGE")
            signature = sign_payload(self.identity[0], auth_payload(
                session, challenge["nonce"], self.station_id, fingerprint))
            writer.write(encode({"type": "AUTH", "seq": 1, "session": session,
                                 "signature": signature}))
            await writer.drain()
            ack, leftover_ack = await asyncio.wait_for(
                self._read_first(reader, "HELLO_ACK", allow_error=True), HANDSHAKE_TIMEOUT)
            if ack["session"] != session:
                raise LinkClosed("protocol_error", "session mismatch in HELLO_ACK")
            if ack["protocol_version"] != self._protocol_version():
                raise LinkClosed("version_mismatch",
                                 "peer speaks protocol %s" % ack["protocol_version"])
            if ack.get("observed_ip"):
                self._observed = {"ip": ack["observed_ip"],
                                  "port": ack.get("observed_port")}
            if not pinned:
                await self._persist_peer(peer_id, fingerprint=fingerprint)
                peer = self.peers[peer_id]
            if peer.get("remote_id") and peer["remote_id"] != ack["station_id"]:
                raise LinkClosed("identity_changed", "remote station identity changed")
            if not peer.get("remote_id"):
                await self._persist_peer(peer_id, remote_id=ack["station_id"])
            link = Link(self, peer_id, reader, writer, inbound=False,
                        remote_addr=writer.get_extra_info("peername") or ("?", 0),
                        remote_fingerprint=fingerprint, remote_id=ack["station_id"],
                        remote_name=ack["name"], remote_version=ack["protocol_version"],
                        remote_caps=ack["caps"])
            link.session = session
            link.sent_seq = 2  # HELLO and AUTH consumed seq 0 and 1
            link.last_rx_seq = ack["seq"]
            link.last_rx = time.monotonic()
            link.pending_buffer = leftover + leftover_ack
            if self._register_link(peer_id, link):
                await link.run()
        except LinkClosed as exc:
            self._dial_failed(peer, exc.code, exc.reason)
        except asyncio.TimeoutError:
            self._dial_failed(peer, "timeout", "connect or handshake timeout")
        except (ssl.SSLError, OSError, ConnectionError) as exc:
            self._dial_failed(peer, "unreachable", str(exc))
        finally:
            self.connecting.pop(peer_id, None)

    def _dial_failed(self, peer, code, reason):
        """Record a failed dial. Deterministic failures do not auto-retry."""
        terminal = code in ("fingerprint_mismatch", "version_mismatch",
                            "identity_changed", "unknown_peer", "peer_disabled",
                            "auth_failed")
        self._set_status(peer["id"], "refused" if terminal else "offline",
                         detail="%s: %s" % (code, reason))
        self._event("NETWORK", "Peer %s unreachable (%s): %s" % (peer["name"], code, reason))
        if not terminal and peer.get("enabled", True):
            self._schedule_dial(peer["id"])

    def _schedule_dial(self, peer_id):
        current = self.backoff.get(peer_id, BACKOFF_BASE)
        self.backoff[peer_id] = min(BACKOFF_CAP, current * 2)
        jitter = random.uniform(0.0, BACKOFF_BASE)
        self.next_dial[peer_id] = time.monotonic() + self.backoff[peer_id] + jitter

    # -- registration and dedup ----------------------------------------------

    def _register_link(self, peer_id, link):
        existing = self.links.get(peer_id)
        if existing is not None:
            if existing.remote_id != link.remote_id:
                link.close("identity_changed", "different remote identity on new link")
                return None
            # Deterministic tie-break for simultaneous dials: keep the link
            # initiated by the lexicographically smaller station id (both
            # sides apply the same rule).
            def initiator(lnk):
                return lnk.remote_id if lnk.inbound else self.station_id
            lo = min(self.station_id, existing.remote_id)
            keep_new = initiator(link) == lo and initiator(existing) != lo
            if keep_new:
                existing.close("replaced", "duplicate link replaced")
                self.links.pop(peer_id, None)
            else:
                link.close("duplicate_link", "duplicate link")
                return None
        self.links[peer_id] = link
        self.backoff[peer_id] = BACKOFF_BASE
        peer = self.peers.get(peer_id, {})
        self._set_status(peer_id, "connected", remote_id=link.remote_id,
                         remote_name=link.remote_name,
                         remote_version=link.remote_version,
                         observed=("%s:%s" % link.remote_addr) if link.remote_addr else None)
        since = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.peer_runtime.setdefault(peer_id, {})["since"] = since
        self._persist_peer_fields(peer_id, since=since)
        self._event("NETWORK", "Peer link established: %s (%s, protocol %s)" % (
            peer.get("name", "?"), link.remote_id, link.remote_version))
        self._send_location(peer_id)
        self._advertise()
        if self._udp_enabled:
            task = asyncio.create_task(self._start_udp_path(peer_id))
            self._tasks.append(task)
        return link

    def on_location(self, link, message):
        """Store a location shared by a connected peer (opt-in at the sender)."""
        peer = self.peers.get(link.peer_id) or {}
        if not peer.get("verified"):
            return  # unverified stations cannot place themselves on the map
        station_id = message.get("station_id", "")
        if not station_id or station_id != link.remote_id:
            return  # a link may only speak for its own station
        latitude = float(message["latitude"])
        longitude = float(message["longitude"])
        self._shared[station_id] = {
            "id": station_id,
            "name": str(message.get("name") or link.remote_name or station_id)[:32],
            "latitude": latitude,
            "longitude": longitude,
            "accuracy_m": float(message.get("accuracy_m", 0) or 0),
            "source": "shared",
            "updated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        if self._loop is not None:
            self._event("MAP", "Location shared by %s" % (self._shared[station_id]["name"],))
        self._refresh()

    def _share_enabled(self):
        with self.store.connect() as db:
            return bool(self.store.setting(db, "share_location", False))

    def _share_accuracy(self):
        """Coarsening radius for shared positions, in metres (privacy)."""
        with self.store.connect() as db:
            value = self.store.setting(db, "share_location_accuracy_m", 10000)
        try:
            metres = int(value)
        except (TypeError, ValueError):
            return 10000
        return max(10, min(100000, metres))

    def _local_position(self):
        with self.store.connect() as db:
            positions = self.store.setting(db, "station_positions", None) or {}
        return positions.get("local")

    def _peer_allows_share_peers(self, peer_id):
        """Per-peer consent for advertising which stations we can reach.

        Off unless the operator enables it for a verified peer: the list
        reveals who is connected, so it is not sent on trust alone.
        """
        peer = self.peers.get(peer_id) or {}
        return bool(peer.get("verified")) and peer.get("share_peers", False)

    def _peer_allows_share(self, peer_id):
        """Location only goes to verified peers, and each can opt out."""
        peer = self.peers.get(peer_id) or {}
        return bool(peer.get("verified")) and bool(peer.get("share_location", False))

    def _send_location(self, peer_id):
        link = self.links.get(peer_id)
        if link is None or not self._share_enabled() or not self._peer_allows_share(peer_id):
            return
        position = self._local_position()
        if not position:
            return
        accuracy = self._share_accuracy()
        latitude, longitude = _coarsen_position(
            float(position["latitude"]), float(position["longitude"]), accuracy)
        link.send({"type": "LOCATION", "session": link.session,
                   "station_id": self.station_id, "name": self.station_name,
                   "latitude": latitude, "longitude": longitude,
                   "accuracy_m": accuracy})

    def publish_location(self):
        """Send this station's position to every connected peer, if sharing is on."""
        if not self._share_enabled():
            return
        for peer_id in list(self.links):
            self._send_location(peer_id)

    def on_link_closed(self, link):
        """Called from the link's receive loop when it terminates."""
        if self.links.get(link.peer_id) is not link:
            return  # replaced or already dropped
        self.links.pop(link.peer_id, None)
        self._via.pop(link.peer_id, None)
        self._close_udp_path(link.peer_id)
        self._advertise()
        peer = self.peers.get(link.peer_id)
        if not peer or not peer.get("enabled", True):
            self._set_status(link.peer_id, "disabled")
            return
        closed_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.peer_runtime.setdefault(link.peer_id, {})["last_seen_at"] = closed_at
        self._persist_peer_fields(link.peer_id, last_seen_at=closed_at, since=None)
        self._set_status(link.peer_id, "offline",
                         detail=(link.close_reason or "disconnected"))
        self._event("NETWORK", "Peer link lost: %s (%s)" % (
            peer.get("name", "?"), link.close_reason or "disconnected"))
        if self._dialable(peer):
            self._schedule_dial(link.peer_id)

    # -- loops and status ------------------------------------------------------

    async def _heartbeat_loop(self):
        while True:
            now = time.monotonic()
            self.discovery.expire(now)
            for peer_id, link in list(self.links.items()):
                if link.is_stale(now):
                    link.close("heartbeat_timeout",
                               "no traffic for %.0fs" % (now - link.last_rx))
                    self.on_link_closed(link)
                    continue
                link.maybe_ping(now)
                runtime = self.peer_runtime.get(peer_id, {})
                runtime["latency_ms"] = link.latency_ms
                runtime["last_seen"] = max(0.0, round(now - link.last_rx, 1))
            self._refresh()
            await asyncio.sleep(1.0)

    def _set_status(self, peer_id, status, detail=None, remote_id=None,
                    remote_name=None, remote_version=None, observed=None):
        runtime = self.peer_runtime.setdefault(peer_id, {})
        runtime["status"] = status
        runtime["detail"] = detail
        if remote_id is not None:
            runtime["remote_id"] = remote_id
        if remote_name is not None:
            runtime["remote_name"] = remote_name
        if remote_version is not None:
            runtime["remote_version"] = remote_version
        if observed is not None:
            runtime["observed"] = observed
        self._refresh()

    def _expire_shared(self):
        cutoff = time.time() - SHARED_TTL_SECONDS
        for key, entry in list(self._shared.items()):
            try:
                stamp = datetime.fromisoformat(entry["updated_at"]).timestamp()
            except (KeyError, ValueError):
                continue
            if stamp < cutoff:
                self._shared.pop(key, None)

    def _refresh(self):
        self._expire_shared()
        peers = []
        for peer in self.peers.values():
            runtime = self.peer_runtime.get(peer["id"], {})
            enabled = peer.get("enabled", True)
            peers.append({
                "id": peer["id"],
                "name": peer.get("name", "?"),
                "host": peer.get("host", ""),
                "port": peer.get("port"),
                "enabled": enabled,
                "fingerprint": peer.get("fingerprint"),
                "verified": peer.get("verified", False),
                "share_location": peer.get("share_location", False),
                "share_peers": peer.get("share_peers", False),
                "link": "direct" if peer["id"] in self.links else None,
                "hops": 0 if peer["id"] in self.links else None,
                "remote_id": peer.get("remote_id") or runtime.get("remote_id"),
                "auto": peer.get("auto", False),
                "status": runtime.get("status",
                                      "disabled" if not enabled else "offline"),
                "detail": runtime.get("detail"),
                "remote_name": runtime.get("remote_name"),
                "remote_version": runtime.get("remote_version"),
                "latency_ms": runtime.get("latency_ms"),
                "last_seen": runtime.get("last_seen"),
                "since": runtime.get("since") or peer.get("since"),
                "last_seen_at": runtime.get("last_seen_at") or peer.get("last_seen_at"),
                "observed": runtime.get("observed"),
                "udp": self._udp_state.get(peer["id"]),
            })
        with self._cache_lock:
            self._status_cache = {
                "state": "Listening" if self._listening else "Disabled",
                "port": self._port if self._listening else None,
                "bind": self._bind if self._listening else None,
                "local_fingerprint": self.identity[1] if self.identity else None,
                "wan": wan_summary(),
                "peers": peers,
                "via": self._via_view(),
            }

    def _via_view(self):
        """Deduplicated list of stations reachable through connected peers."""
        seen = {}
        for stations in self._via.values():
            for entry in stations:
                seen.setdefault(entry["id"], {"id": entry["id"],
                                              "name": entry.get("name") or entry["id"],
                                              "link": "relayed", "hops": 1})
        return list(seen.values())

    # -- persistence and events ------------------------------------------------

    def _persist_peer_fields(self, peer_id, **fields):
        """Persist presence fields (since / last_seen_at) so a restart keeps them."""
        with self.store.connect() as db:
            peers = self.store.setting(db, "net_peers", []) or []
            for peer in peers:
                if peer.get("id") == peer_id:
                    for key, value in fields.items():
                        peer[key] = value
            self.store.set_setting(db, "net_peers", peers)
        peer = self.peers.get(peer_id)
        if peer is not None:
            peer.update(fields)

    async def _persist_peer(self, peer_id, **updates):
        """Apply TOFU learnings (fingerprint/remote id) to the peer config."""
        def apply():
            with self.store.connect() as db:
                peers = self.store.setting(db, "net_peers", []) or []
                for peer in peers:
                    if peer.get("id") == peer_id:
                        if "fingerprint" in updates and not peer.get("fingerprint"):
                            peer["fingerprint"] = updates["fingerprint"]
                            peer["verified"] = False  # TOFU: operator confirms
                        if "remote_id" in updates and not peer.get("remote_id"):
                            peer["remote_id"] = updates["remote_id"]
                self.store.set_setting(db, "net_peers", peers)
        await asyncio.to_thread(apply)
        # Keep the in-memory config in step with the persisted TOFU values.
        peer = self.peers.get(peer_id)
        if peer is not None:
            if updates.get("fingerprint") and not peer.get("fingerprint"):
                peer["fingerprint"] = updates["fingerprint"]
                peer["verified"] = False
            if updates.get("remote_id") and not peer.get("remote_id"):
                peer["remote_id"] = updates["remote_id"]
        self._refresh()

    def _event(self, kind, text):
        try:
            with self.store.connect() as db:
                self.store.add(db, "events", {"kind": kind, "text": text,
                                              "time": _utc_now()})
        except Exception:  # pragma: no cover - logging must never crash links
            log.exception("Could not write NETWORK event")


def _utc_now():
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _stun_lookup(host=None, port=None):
    """Public UDP endpoint/NAT type via the vetted pystun3 client.

    pystun3 returns ``(nat_type, external_ip, external_port)``. The default is
    Google's STUN server because the library's bundled server often returns no
    external address; ``--stun-host``/``--stun-port`` point it at a
    self-hosted server instead. This only runs with explicit ``--wan-direct``
    opt-in.

    pystun3 speaks RFC 3489 (no magic cookie) and needs change-request tests
    for the NAT-type label. Servers such as coturn ignore those requests, so
    pystun reports "Blocked" even though the server is fine. In that case a
    plain RFC 5389 binding is used: the mapped endpoint is still reported, with
    a "binding only" label instead of a NAT type.
    """
    host = host or STUN_DEFAULT_HOST
    port = int(port or STUN_DEFAULT_PORT)
    result = {**STUN_DISABLED, "enabled": True, "server": "%s:%s" % (host, port)}
    try:
        import stun as pystun
        nat_type, external_ip, external_port = pystun.get_ip_info(
            stun_host=host, stun_port=port, source_port=0)
        result.update({"external_ip": external_ip,
                       "external_port": external_port,
                       "nat_type": nat_type})
    except Exception as exc:  # pragma: no cover - network dependent
        result["error"] = str(exc)
    if not result.get("external_ip"):
        try:
            external_ip, external_port = _stun_binding(host, port)
        except Exception as exc:  # pragma: no cover - network dependent
            result["error"] = result.get("error") or str(exc)
        else:
            result.update({"external_ip": external_ip,
                           "external_port": external_port,
                           "nat_type": "Unknown (binding only; server does not "
                                       "answer RFC 3489 tests)",
                           "error": None})
    return result


def _stun_binding(host, port, timeout=3.0):
    """Plain RFC 5389 binding request, returning (external_ip, external_port).

    Diagnostic fallback only (CR-20261130-wan-direct-upnp); the NAT-type
    probing above stays with pystun3. Raises on timeout or a malformed reply.
    """
    import os
    import struct

    transaction = os.urandom(12)
    request = struct.pack("!HHI", 0x0001, 0, 0x2112A442) + transaction
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.settimeout(timeout)
        sock.sendto(request, (host, port))
        data, _ = sock.recvfrom(2048)
    if (len(data) < 20 or data[0:2] != b"\x01\x01"
            or data[4:8] != b"\x21\x12\xa4\x42" or data[8:20] != transaction):
        raise ValueError("unexpected STUN response")
    length = min(struct.unpack("!H", data[2:4])[0], len(data) - 20)
    offset = 20
    cookie = b"\x21\x12\xa4\x42"
    while offset + 4 <= 20 + length:
        attr_type, attr_len = struct.unpack("!HH", data[offset:offset + 4])
        value = data[offset + 4:offset + 4 + attr_len]
        if attr_type == 0x0020 and len(value) >= 8 and value[1] == 0x01:
            mapped_port = struct.unpack("!H", value[2:4])[0] ^ 0x2112
            address = bytes(b ^ m for b, m in zip(value[4:8], cookie))
            return socket.inet_ntoa(address), mapped_port
        if attr_type == 0x0001 and len(value) >= 8 and value[1] == 0x01:
            return socket.inet_ntoa(value[4:8]), struct.unpack("!H", value[2:4])[0]
        offset += 4 + attr_len + ((4 - attr_len % 4) % 4)
    raise ValueError("no mapped address in STUN response")


class _DiscoveryProtocol(asyncio.DatagramProtocol):
    def __init__(self, manager):
        self.manager = manager

    def datagram_received(self, data, addr):
        try:
            self.manager.on_discovery_packet(data, addr)
        except Exception:  # pragma: no cover - never crash the listener
            log.exception("LAN discovery packet handler failed")

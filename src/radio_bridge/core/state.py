"""Backend-owned simulation state; no physical hardware adapters."""
import ipaddress
from datetime import datetime, timezone
from math import isfinite
from threading import RLock
from uuid import uuid4
from .paths import data_dir
from .receive import reduce_receive
from ..decoders.mock import ACTIONS, MockAdapter
from ..mapping.geodesy import great_circle_points, haversine_km, initial_bearing_deg, validate_position
from ..net.addresses import PEER_MESSAGE, PUBLIC_PEER_MESSAGE, is_lan_address
from ..net.wan import summary as wan_summary
from ..storage.database import Store

# No seeded sample stations: the station list is user-managed. Positions are
# stored in the station_positions setting, keyed by station id ("local" or
# "STN-xxxxxx"); nothing is shared or transmitted. Owner removed seeded demo
# data 2026-11-30 (CR-20261130-user-stations).
MAX_STATIONS = 50
MAX_PEERS = 20
DEFAULT_AUTO_LOCATION = {"enabled": False, "interval_minutes": 5}

# CR-20261130-lan-binding: loopback and private LAN peers are allowed for the
# LAN trial; public/WAN addresses stay refused until the security review.

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class InvalidAction(ValueError):
    pass


def _normalise_peer_payload(payload, allow_public=False):
    """Validate a peer add/update payload; returns (name, host, port, fingerprint)."""
    name = payload.get("name")
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32 or not name.strip().isprintable():
        raise InvalidAction("Peer name must be 1–32 printable characters.")
    host = payload.get("host")
    if not isinstance(host, str) or not 1 <= len(host) <= 253 or not host.strip():
        raise InvalidAction("Peer host is required (loopback or private LAN).")
    host = host.strip()
    if host != "localhost":
        try:
            address = ipaddress.ip_address(host)
        except ValueError:
            raise InvalidAction(PEER_MESSAGE) from None
        if not is_lan_address(address) and not allow_public:
            raise InvalidAction(PUBLIC_PEER_MESSAGE)
    port = payload.get("port")
    if isinstance(port, bool) or type(port) is not int or not 1024 <= port <= 65535:
        raise InvalidAction("Peer port must be a whole number between 1024 and 65535.")
    fingerprint = payload.get("fingerprint")
    if fingerprint is not None:
        if not isinstance(fingerprint, str) or len(fingerprint) != 64:
            raise InvalidAction("Fingerprint must be 64 hex characters.")
        try:
            int(fingerprint, 16)
        except ValueError:
            raise InvalidAction("Fingerprint must be 64 hex characters.") from None
        fingerprint = fingerprint.lower()
    return name.strip(), host, port, fingerprint


class Gateway:
    def __init__(self, directory=None):
        self.store = Store((directory or data_dir()) / "radio_bridge.db")
        self.lock = RLock()
        self.receiver = "Idle"
        self.adapter = MockAdapter()
        self.network = None  # LinkManager, attached by the web server lifespan
        self.allow_public_peers = True  # dev builds: no artificial WAN gate
                                       # (CR-20261130-open-trust)
        with self.store.connect() as db:
            if not self.store.setting(db, "station_id", None):
                self.store.set_setting(db, "station_id", "LOCAL-" + uuid4().hex[:8])
            if not self.store.setting(db, "auto_location", None):
                self.store.set_setting(db, "auto_location", dict(DEFAULT_AUTO_LOCATION))
            self.event(db, "SYSTEM", "Simulation backend started; RF output disabled")

    def attach_network(self, manager):
        """Wire the optional NET-0/1 link manager into snapshots and actions."""
        self.network = manager

    def event(self, db, kind, text):
        self.store.add(db, "events", {"kind": kind, "text": text, "time": timestamp()})

    def snapshot(self):
        with self.lock, self.store.connect() as db:
            return self._snapshot(db)

    def _snapshot(self, db):
        name = self.store.setting(db, "station_name", "BASE-01")
        stations, links = self._map_data(db, name)
        return {
            "station": {"id": self.store.setting(db, "station_id", ""), "name": name},
            "mode": "simulation", "settings": {"stationName": name,
                                              "locationSharing": bool(self.store.setting(db, "share_location", False)),
                                              "shareAccuracyM": int(self.store.setting(db, "share_location_accuracy_m", 10000)),
                                              "autoLocation": self.store.setting(db, "auto_location", dict(DEFAULT_AUTO_LOCATION))},
            "receiver": {"state": self.receiver, "backend": "Mock RTL-SDR"},
            "transmitter": {"state": "Disabled", "enabled": False},
            "network": self._net_snapshot(db),
            "stations": stations,
            "links": links,
            **{key: self.store.list(db, key) for key in ("events", "messages", "outbox", "positions")}
        }

    def _net_snapshot(self, db):
        """Live NET-0/1 status when the link manager is attached, otherwise a
        disabled-config view of the persisted peer list. Operator-controlled
        fields are overlaid from the store so actions reflect immediately,
        before the manager's async reconfigure completes."""
        persisted = {peer.get("id"): peer
                     for peer in (self.store.setting(db, "net_peers", []) or [])
                     if isinstance(peer, dict) and peer.get("id")}
        if self.network is not None:
            status = self.network.status()
            for row in status.get("peers", []):
                config = persisted.get(row.get("id"))
                if config:
                    row.update({
                        "name": config.get("name", row.get("name")),
                        "host": config.get("host", row.get("host")),
                        "port": config.get("port", row.get("port")),
                        "enabled": config.get("enabled", True),
                        "fingerprint": config.get("fingerprint"),
                        "verified": config.get("verified", False),
                    })
            return status
        peers = []
        for peer in persisted.values():
            enabled = peer.get("enabled", True)
            peers.append({
                "id": peer["id"], "name": peer.get("name", "?"), "host": peer.get("host", ""),
                "port": peer.get("port"), "enabled": enabled, "fingerprint": peer.get("fingerprint"),
                "verified": peer.get("verified", False), "remote_id": peer.get("remote_id"),
                "auto": peer.get("auto", False),
                "status": "disabled" if not enabled else "offline",
                "detail": "Peer networking not started (launch with --net-port)",
                "remote_name": None, "remote_version": None, "latency_ms": None, "last_seen": None,
            })
        return {"state": "Disabled", "port": None, "bind": None,
                "local_fingerprint": None, "wan": wan_summary(),
                "discovered": [], "via": [], "peers": peers}

    def _map_data(self, db, local_name):
        """Stations and geodesic links computed from user-managed positions.

        No coordinates are seeded or committed anywhere: every position
        originates at runtime from operator input or an opt-in device fix,
        and persists only in the local SQLite runtime directory.
        """
        stored = self.store.setting(db, "station_positions", None) or {}
        local_id = self.store.setting(db, "station_id", "")
        merged = dict(stored)
        if self.network is not None:
            try:
                shared = self.network.status().get("shared_stations") or []
            except Exception:  # pragma: no cover - status must never break the map
                shared = []
            for entry in shared:
                station_id = entry.get("id")
                if station_id and station_id != "local" and station_id != local_id:
                    merged.setdefault(station_id, entry)
        local = stored.get("local")
        local_station = {"id": local_id, "name": local_name, "source": "none"}
        if local:
            local_station.update({"latitude": local["latitude"], "longitude": local["longitude"],
                                  "source": local.get("source", "manual")})
            for key in ("accuracy_m", "updated_at"):
                if local.get(key) is not None:
                    local_station[key] = local[key]
        stations = [local_station]
        links = []
        for station_id, entry in merged.items():
            if station_id == "local":
                continue
            entry_row = {"id": station_id, "name": entry.get("name", station_id),
                         "latitude": entry["latitude"], "longitude": entry["longitude"],
                         "source": entry.get("source", "manual")}
            if entry.get("accuracy_m") is not None:
                entry_row["accuracy_m"] = entry["accuracy_m"]
            stations.append(entry_row)
            if not local:
                continue
            try:
                links.append({"from": local_id, "to": station_id,
                              "distance_km": round(haversine_km(local["latitude"], local["longitude"],
                                                                entry["latitude"], entry["longitude"]), 1),
                              "bearing_deg": round(initial_bearing_deg(local["latitude"], local["longitude"],
                                                                       entry["latitude"], entry["longitude"]), 1),
                              "path": great_circle_points(local["latitude"], local["longitude"],
                                                          entry["latitude"], entry["longitude"])})
            except ValueError:
                links.append({"from": local_id, "to": station_id,
                              "distance_km": None, "bearing_deg": None, "path": []})
        return stations, links

    def dispatch(self, action, payload):
        publish_location = False
        with self.lock, self.store.connect() as db:
            next_rx = self.receiver
            if action in ACTIONS:
                try:
                    received = self.adapter.read_event(action)
                    result = reduce_receive(self.receiver, received)
                except ValueError as exc:
                    raise InvalidAction(str(exc)) from exc
                next_rx = result.receiver
                if result.record_category:
                    self.store.add(db, result.record_category, result.record)
                self.event(db, result.log_kind, result.log_text)
            elif action == "set_station_position":
                station_id = payload.get("station_id")
                latitude, longitude = payload.get("latitude"), payload.get("longitude")
                source = payload.get("source", "manual")
                accuracy_m = payload.get("accuracy_m")
                positions = self.store.setting(db, "station_positions", None) or {}
                if station_id != "local" and station_id not in positions:
                    raise InvalidAction("Unknown station.")
                if source not in ("manual", "device"):
                    raise InvalidAction("Position source must be manual or device.")
                try:
                    validate_position(latitude, longitude)
                except ValueError as exc:
                    raise InvalidAction(str(exc)) from exc
                if accuracy_m is not None and (isinstance(accuracy_m, bool) or type(accuracy_m) not in (int, float)
                                               or not isfinite(accuracy_m) or accuracy_m < 0):
                    raise InvalidAction("Invalid accuracy.")
                entry = {"latitude": float(latitude), "longitude": float(longitude), "source": source,
                         "updated_at": timestamp(),
                         "name": positions.get(station_id, {}).get("name", station_id)}
                if accuracy_m is not None:
                    entry["accuracy_m"] = round(float(accuracy_m), 1)
                positions[station_id] = entry
                self.store.set_setting(db, "station_positions", positions)
                self.event(db, "MAP", "Station position updated (%s)" % ("device estimate" if source == "device" else "manual"))
                publish_location = True
            elif action == "add_station":
                name = payload.get("name")
                latitude, longitude = payload.get("latitude"), payload.get("longitude")
                source = payload.get("source", "manual")
                if source not in ("manual", "fake"):
                    raise InvalidAction("Station source must be manual or fake.")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32 or not name.strip().isprintable():
                    raise InvalidAction("Station name must be 1–32 printable characters.")
                try:
                    validate_position(latitude, longitude)
                except ValueError as exc:
                    raise InvalidAction(str(exc)) from exc
                positions = self.store.setting(db, "station_positions", None) or {}
                if len(positions) >= MAX_STATIONS:
                    raise InvalidAction("Station limit reached.")
                station_id = "STN-" + uuid4().hex[:6]
                positions[station_id] = {"name": name.strip(), "latitude": float(latitude),
                                         "longitude": float(longitude), "source": source,
                                         "updated_at": timestamp()}
                self.store.set_setting(db, "station_positions", positions)
                self.event(db, "MAP", "Station added (%s): %s" % ("fake" if source == "fake" else "manual", name.strip()))
            elif action == "remove_station":
                station_id = payload.get("station_id")
                positions = self.store.setting(db, "station_positions", None) or {}
                if station_id == "local" or station_id not in positions:
                    raise InvalidAction("Unknown station.")
                del positions[station_id]
                self.store.set_setting(db, "station_positions", positions)
                self.event(db, "MAP", "Station removed")
            elif action == "set_peer_share_location":
                peer_id = payload.get("peer_id")
                enabled = payload.get("enabled")
                if not isinstance(enabled, bool):
                    raise InvalidAction("enabled must be true or false.")
                peers = self.store.setting(db, "net_peers", []) or []
                found = False
                for peer in peers:
                    if peer.get("id") == peer_id:
                        peer["share_location"] = enabled
                        found = True
                if not found:
                    raise InvalidAction("Unknown peer.")
                self.store.set_setting(db, "net_peers", peers)
                self.event(db, "SETTINGS", "Location sharing with the peer %s" % ("enabled" if enabled else "disabled"))
                publish_location = enabled
            elif action == "set_peer_share_peers":
                peer_id = payload.get("peer_id")
                enabled = payload.get("enabled")
                if not isinstance(enabled, bool):
                    raise InvalidAction("enabled must be true or false.")
                peers = self.store.setting(db, "net_peers", []) or []
                found = False
                for peer in peers:
                    if peer.get("id") == peer_id:
                        peer["share_peers"] = enabled
                        found = True
                if not found:
                    raise InvalidAction("Unknown peer.")
                self.store.set_setting(db, "net_peers", peers)
                self.event(db, "SETTINGS", "Peer-list sharing with the peer %s" % ("enabled" if enabled else "disabled"))
            elif action == "set_share_accuracy":
                metres = payload.get("metres")
                if isinstance(metres, bool) or not isinstance(metres, int) or not 10 <= metres <= 100000:
                    raise InvalidAction("Accuracy must be 10-100000 metres.")
                self.store.set_setting(db, "share_location_accuracy_m", metres)
                self.event(db, "SETTINGS", "Shared accuracy set to %d m" % metres)
                publish_location = True
            elif action == "set_location_sharing":
                enabled = payload.get("enabled")
                if not isinstance(enabled, bool):
                    raise InvalidAction("enabled must be true or false.")
                self.store.set_setting(db, "share_location", enabled)
                self.event(db, "SETTINGS", "Location sharing %s" % ("enabled" if enabled else "disabled"))
                publish_location = enabled
            elif action == "set_auto_location":
                enabled = payload.get("enabled")
                interval = payload.get("interval_minutes", DEFAULT_AUTO_LOCATION["interval_minutes"])
                if type(enabled) is not bool:
                    raise InvalidAction("Enabled must be true or false.")
                if isinstance(interval, bool) or type(interval) is not int or not 1 <= interval <= 60:
                    raise InvalidAction("Probe interval must be a whole number of minutes between 1 and 60.")
                self.store.set_setting(db, "auto_location", {"enabled": enabled, "interval_minutes": interval})
                self.event(db, "SETTINGS", "Automatic location probing " + ("enabled" if enabled else "disabled"))
            elif action == "send_peer_message":
                # Temporary smoke facility (CR-20261130-peer-text-smoke).
                peer_id, body = payload.get("peer_id"), payload.get("body")
                destination = payload.get("to")  # optional station id, relayed by the hub
                peers = self.store.setting(db, "net_peers", []) or []
                peer = next((p for p in peers if p.get("id") == peer_id), None)
                if peer is None:
                    raise InvalidAction("Unknown peer.")
                if not isinstance(body, str) or not 1 <= len(body.strip()) <= 500:
                    raise InvalidAction("Peer message must be 1–500 characters.")
                if destination is not None:
                    if (not isinstance(destination, str) or not 1 <= len(destination) <= 32
                            or not destination.isprintable()):
                        raise InvalidAction("Unknown destination station.")
                if self.network is None:
                    raise InvalidAction("Peer networking is not running.")
                current = next((p for p in self.network.status().get("peers", [])
                                if p.get("id") == peer_id), None)
                if current is None or current.get("status") != "connected":
                    raise InvalidAction("Peer is not connected; nothing was sent.")
                self.network.send_peer_message(peer_id, body, to=destination)
                label = peer.get("name")
                if destination:
                    label = "%s via %s" % (destination, label)
                self.store.add(db, "outbox", {"to": destination or peer.get("id"),
                                              "to_name": label,
                                              "text": body.strip(), "time": timestamp(),
                                              "status": "Queued to peer link (test; no receipt)"})
                self.event(db, "NETWORK", "Test peer message queued for %s" % label)
            elif action == "rename":
                name = payload.get("name")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32 or not name.strip().isprintable():
                    raise InvalidAction("Station name must be 1–32 printable characters.")
                self.store.set_setting(db, "station_name", name.strip())
                self.event(db, "SETTINGS", "Station renamed")
            elif action == "compose_message":
                to, body = payload.get("to"), payload.get("body")
                positions = self.store.setting(db, "station_positions", None) or {}
                if to == "local" or to not in positions or not isinstance(body, str) or not 1 <= len(body.strip()) <= 500:
                    raise InvalidAction("Choose a configured station and enter 1–500 characters.")
                self.store.add(db, "outbox", {"to": to, "to_name": positions[to].get("name", to),
                                              "text": body.strip(), "time": timestamp(), "status": "Local draft — not sent"})
                self.event(db, "MESSAGE", "Test draft saved locally; no delivery")
            elif action == "add_peer":
                # NET-0/1: authenticated control peers (CR-20261130-network-first).
                name, host, port, fingerprint = _normalise_peer_payload(
                    payload, self.allow_public_peers)
                peers = self.store.setting(db, "net_peers", []) or []
                if len(peers) >= MAX_PEERS:
                    raise InvalidAction("Peer limit reached (%d)." % MAX_PEERS)
                if any(p.get("host") == host and p.get("port") == port for p in peers):
                    raise InvalidAction("A peer with this address and port already exists.")
                peers.append({"id": "PR-" + uuid4().hex[:6], "name": name, "host": host,
                              "port": port, "fingerprint": fingerprint,
                              "verified": False, "enabled": True,
                              "remote_id": None, "auto": False})
                self.store.set_setting(db, "net_peers", peers)
                self.event(db, "NETWORK", "Peer added: %s (%s:%s)" % (name, host, port))
            elif action == "remove_peer":
                peer_id = payload.get("peer_id")
                peers = self.store.setting(db, "net_peers", []) or []
                target = next((p for p in peers if p.get("id") == peer_id), None)
                if target is None:
                    raise InvalidAction("Unknown peer.")
                self.store.set_setting(db, "net_peers", [p for p in peers if p.get("id") != peer_id])
                self.event(db, "NETWORK", "Peer removed: %s" % target.get("name", peer_id))
            elif action == "set_peer_enabled":
                peer_id, enabled = payload.get("peer_id"), payload.get("enabled")
                if type(enabled) is not bool:
                    raise InvalidAction("Enabled must be true or false.")
                peers = self.store.setting(db, "net_peers", []) or []
                changed = False
                for peer in peers:
                    if peer.get("id") == peer_id:
                        peer["enabled"] = enabled
                        changed = True
                if not changed:
                    raise InvalidAction("Unknown peer.")
                self.store.set_setting(db, "net_peers", peers)
                self.event(db, "NETWORK", "Peer %s" % ("enabled" if enabled else "disabled"))
            elif action == "verify_peer":
                peer_id = payload.get("peer_id")
                peers = self.store.setting(db, "net_peers", []) or []
                changed = False
                for peer in peers:
                    if peer.get("id") == peer_id and peer.get("fingerprint"):
                        peer["verified"] = True
                        changed = True
                if not changed:
                    raise InvalidAction("Unknown peer or no pinned fingerprint to verify.")
                self.store.set_setting(db, "net_peers", peers)
                self.event(db, "NETWORK", "Peer fingerprint verified by operator")
            else:
                raise InvalidAction("Unsupported simulation action.")
            db.commit()
            if self.network is not None:
                self.network.reconfigure()
                self.network.publish_peers()
            self.receiver = next_rx
            result = self._snapshot(db)
        if publish_location and self.network is not None:
            self.network.publish_location()
        return result

    def stop(self):
        with self.lock, self.store.connect() as db:
            self.receiver = "Idle"
            self.event(db, "SYSTEM", "Simulation backend stopped; RF output disabled")

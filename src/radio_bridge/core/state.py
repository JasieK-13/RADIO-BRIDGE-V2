"""Backend-owned simulation state; no physical hardware adapters."""
from datetime import datetime, timezone
from math import isfinite
from threading import RLock
from uuid import uuid4
from .paths import data_dir
from .receive import reduce_receive
from ..decoders.mock import ACTIONS, MockAdapter
from ..mapping.geodesy import great_circle_points, haversine_km, initial_bearing_deg, validate_position
from ..storage.database import Store

# No seeded sample stations: the station list is user-managed. Positions are
# stored in the station_positions setting, keyed by station id ("local" or
# "STN-xxxxxx"); nothing is shared or transmitted. Owner removed seeded demo
# data 2026-11-30 (CR-20261130-user-stations).
MAX_STATIONS = 50
DEFAULT_AUTO_LOCATION = {"enabled": False, "interval_minutes": 5}

def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")

class InvalidAction(ValueError):
    pass

class Gateway:
    def __init__(self, directory=None):
        self.store = Store((directory or data_dir()) / "radio_bridge.db")
        self.lock = RLock()
        self.receiver = "Idle"
        self.adapter = MockAdapter()
        with self.store.connect() as db:
            if not self.store.setting(db, "station_id", None):
                self.store.set_setting(db, "station_id", "LOCAL-" + uuid4().hex[:8])
            if not self.store.setting(db, "auto_location", None):
                self.store.set_setting(db, "auto_location", dict(DEFAULT_AUTO_LOCATION))
            self.event(db, "SYSTEM", "Simulation backend started; RF output disabled")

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
                                              "autoLocation": self.store.setting(db, "auto_location", dict(DEFAULT_AUTO_LOCATION))},
            "receiver": {"state": self.receiver, "backend": "Mock RTL-SDR"},
            "transmitter": {"state": "Disabled", "enabled": False},
            "network": {"state": "Offline", "peers": []},
            "stations": stations,
            "links": links,
            **{key: self.store.list(db, key) for key in ("events", "messages", "outbox", "positions")}
        }

    def _map_data(self, db, local_name):
        """Stations and geodesic links computed from user-managed positions.

        No coordinates are seeded or committed anywhere: every position
        originates at runtime from operator input or an opt-in device fix,
        and persists only in the local SQLite runtime directory.
        """
        stored = self.store.setting(db, "station_positions", None) or {}
        local_id = self.store.setting(db, "station_id", "")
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
        for station_id, entry in stored.items():
            if station_id == "local":
                continue
            stations.append({"id": station_id, "name": entry.get("name", station_id),
                             "latitude": entry["latitude"], "longitude": entry["longitude"],
                             "source": entry.get("source", "manual")})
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
            elif action == "set_auto_location":
                enabled = payload.get("enabled")
                interval = payload.get("interval_minutes", DEFAULT_AUTO_LOCATION["interval_minutes"])
                if type(enabled) is not bool:
                    raise InvalidAction("Enabled must be true or false.")
                if isinstance(interval, bool) or type(interval) is not int or not 1 <= interval <= 60:
                    raise InvalidAction("Probe interval must be a whole number of minutes between 1 and 60.")
                self.store.set_setting(db, "auto_location", {"enabled": enabled, "interval_minutes": interval})
                self.event(db, "SETTINGS", "Automatic location probing " + ("enabled" if enabled else "disabled"))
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
            else:
                raise InvalidAction("Unsupported simulation action.")
            db.commit()
            self.receiver = next_rx
            return self._snapshot(db)

    def stop(self):
        with self.lock, self.store.connect() as db:
            self.receiver = "Idle"
            self.event(db, "SYSTEM", "Simulation backend stopped; RF output disabled")

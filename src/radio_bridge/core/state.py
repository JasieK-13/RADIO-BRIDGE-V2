"""Backend-owned simulation state; no physical hardware adapters."""
from datetime import datetime, timezone
from threading import RLock
from uuid import uuid4
from .paths import data_dir
from .receive import reduce_receive
from ..decoders.mock import ACTIONS, MockAdapter
from ..storage.database import Store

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
            self.event(db, "SYSTEM", "Simulation backend started; RF output disabled")

    def event(self, db, kind, text):
        self.store.add(db, "events", {"kind": kind, "text": text, "time": timestamp()})

    def snapshot(self):
        with self.lock, self.store.connect() as db:
            return self._snapshot(db)

    def _snapshot(self, db):
        name = self.store.setting(db, "station_name", "BASE-01")
        return {
            "station": {"id": self.store.setting(db, "station_id", ""), "name": name},
            "mode": "simulation", "settings": {"stationName": name},
            "receiver": {"state": self.receiver, "backend": "Mock RTL-SDR"},
            "transmitter": {"state": "Disabled", "enabled": False},
            "network": {"state": "Offline", "peers": []},
            **{key: self.store.list(db, key) for key in ("events", "messages", "outbox", "positions")}
        }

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
            elif action == "rename":
                name = payload.get("name")
                if not isinstance(name, str) or not 1 <= len(name.strip()) <= 32 or not name.strip().isprintable():
                    raise InvalidAction("Station name must be 1–32 printable characters.")
                self.store.set_setting(db, "station_name", name.strip())
                self.event(db, "SETTINGS", "Station renamed")
            elif action == "compose_message":
                to, body = payload.get("to"), payload.get("body")
                if to not in ("DEMO-02", "DEMO-03") or not isinstance(body, str) or not 1 <= len(body.strip()) <= 500:
                    raise InvalidAction("Choose a test station and enter 1–500 characters.")
                self.store.add(db, "outbox", {"to": to, "text": body.strip(), "time": timestamp(), "status": "Local draft — not sent"})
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

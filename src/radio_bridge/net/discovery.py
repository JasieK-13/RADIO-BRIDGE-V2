"""LAN peer discovery — private LAN only (CR-20261130-lan-discovery).

Instances announce their station id, name, control port, TLS fingerprint and
protocol version with a UDP broadcast on the local subnet. Receivers list the
announcements in the UI; the operator adds a peer explicitly (no auto-connect,
no auto-trust). Announcements carry nothing secret — the fingerprint is the
same public value shown in the UI.

This module is pure logic (encode/parse/expiry); the UDP transport lives in
LinkManager so discovery exists only while networking is enabled.
"""
import json
import os
import time

DISCOVERY_PORT = int(os.environ.get("RADIO_BRIDGE_DISCOVERY_PORT", "8767"))
ANNOUNCE_INTERVAL = 5.0
PEER_TTL = 20.0
MAX_PACKET_BYTES = 1200
APP_TAG = "radio-bridge-v2"


def announce(station_id, name, port, fingerprint, protocol_version):
    """Build the UDP payload announced by this instance."""
    return json.dumps({
        "app": APP_TAG,
        "station_id": station_id,
        "name": name,
        "port": port,
        "fingerprint": fingerprint,
        "protocol_version": protocol_version,
    }, separators=(",", ":")).encode("utf-8")


class DiscoveryBook:
    """Bounded, expiring list of LAN announcements, keyed by station id."""

    def __init__(self):
        self.entries = {}

    def observe(self, payload, host, protocol_version, now=None):
        """Record a valid announcement; return the entry or None."""
        now = time.monotonic() if now is None else now
        if not isinstance(payload, bytes) or len(payload) > MAX_PACKET_BYTES:
            return None
        try:
            data = json.loads(payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(data, dict) or data.get("app") != APP_TAG:
            return None
        station_id = data.get("station_id")
        name = data.get("name")
        port = data.get("port")
        fingerprint = data.get("fingerprint")
        if not isinstance(station_id, str) or not 1 <= len(station_id) <= 32 \
                or not station_id.isprintable():
            return None
        if not isinstance(name, str) or not 1 <= len(name) <= 32 or not name.isprintable():
            return None
        if isinstance(port, bool) or not isinstance(port, int) or not 1024 <= port <= 65535:
            return None
        if not isinstance(fingerprint, str) or len(fingerprint) != 64:
            return None
        try:
            int(fingerprint, 16)
        except ValueError:
            return None
        if data.get("protocol_version") != protocol_version:
            return None
        entry = {"station_id": station_id, "name": name, "host": host,
                 "port": port, "fingerprint": fingerprint.lower(),
                 "last_seen": now}
        self.entries[station_id] = entry
        return entry

    def expire(self, now=None):
        now = time.monotonic() if now is None else now
        for station_id in [sid for sid, entry in self.entries.items()
                           if now - entry["last_seen"] > PEER_TTL]:
            del self.entries[station_id]

    def snapshot(self, now=None):
        now = time.monotonic() if now is None else now
        return sorted(({"station_id": entry["station_id"], "name": entry["name"],
                        "host": entry["host"], "port": entry["port"],
                        "fingerprint": entry["fingerprint"],
                        "age_s": round(now - entry["last_seen"], 1)}
                       for entry in self.entries.values()),
                      key=lambda entry: entry["station_id"])

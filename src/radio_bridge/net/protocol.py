"""Bounded, versioned JSON control protocol for peer links (NET-0/1).

Pure functions only — no sockets, no state — so framing, validation and
sequence rules are unit-testable in isolation.

Wire format: 4-byte big-endian length prefix + UTF-8 JSON.
"""
import ipaddress
import json
import os
import struct
from .voice import valid_voice

# Protocol version; env override exists only so tests can force a mismatch.
PROTOCOL_VERSION = int(os.environ.get("RADIO_BRIDGE_NET_PROTOCOL", "2"))

MAX_FRAME_BYTES = 65536
MAX_NAME_CHARS = 32
MAX_STATION_ID_CHARS = 32
MAX_CAPS = 8
MAX_CAP_CHARS = 16
MAX_CERT_PEM_CHARS = 8192
MAX_RELAY_HOPS = 3
MAX_STATIONS_ADVERTISED = 20
MAX_MESSAGES_PER_WINDOW = 40
RATE_WINDOW_SECONDS = 10.0
MESSAGE_TYPES = ("HELLO", "CHALLENGE", "AUTH", "HELLO_ACK", "PING", "PONG", "MSG",
                 "STATIONS", "UDP_INFO", "VOICE", "LOCATION", "ERROR")
ERROR_CODES = (
    "unknown_peer",
    "ambiguous_peer",
    "peer_disabled",
    "version_mismatch",
    "identity_changed",
    "fingerprint_mismatch",
    "auth_failed",
    "rate_limit",
    "duplicate_link",
    "protocol_error",
    "internal",
)

_HEADER = struct.Struct(">I")


class ProtocolError(ValueError):
    """Framing or schema violation; the offending link is closed on sight."""


def encode(message):
    if not isinstance(message, dict):
        raise ProtocolError("message must be an object")
    try:
        data = json.dumps(message, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProtocolError("message is not JSON-serializable") from exc
    if len(data) > MAX_FRAME_BYTES:
        raise ProtocolError("message exceeds frame limit")
    return _HEADER.pack(len(data)) + data


def decode_frames(buffer):
    """Parse as many complete frames as fit; return ``(messages, leftover)``."""
    messages = []
    view = buffer
    while len(view) >= _HEADER.size:
        (length,) = _HEADER.unpack(view[:_HEADER.size])
        if length > MAX_FRAME_BYTES:
            raise ProtocolError("oversized frame header")
        if len(view) < _HEADER.size + length:
            break
        payload = view[_HEADER.size:_HEADER.size + length]
        try:
            messages.append(json.loads(payload.decode("utf-8")))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ProtocolError("invalid JSON frame") from exc
        view = view[_HEADER.size + length:]
    return messages, view


# field -> required type (tuple = any of). `seq` and `type` handled first.
_SCHEMA = {
    "HELLO": {"station_id": str, "name": str, "protocol_version": int, "session": str,
              "caps": list, "cert_pem": str},
    "CHALLENGE": {"session": str, "nonce": str},
    "AUTH": {"session": str, "signature": str},
    "HELLO_ACK": {"station_id": str, "name": str, "protocol_version": int, "session": str, "caps": list},
    "PING": {"session": str, "t_ms": (int, float)},
    "PONG": {"session": str, "t_ms": (int, float), "ping_seq": int},
    "MSG": {"session": str, "msg_id": str, "body": str},
    "STATIONS": {"session": str, "stations": list},
    "UDP_INFO": {"session": str, "ip": str, "port": int, "token": str},
    "VOICE": {"session": str, "kind": str, "call": str},
    "LOCATION": {"session": str, "station_id": str, "name": str,
                 "latitude": (int, float), "longitude": (int, float)},    "ERROR": {"session": str, "code": str, "reason": str},
}


def auth_payload(session, nonce, station_id, server_fingerprint):
    """Bytes signed by the dialing station to prove possession of its identity
    key: binds the session, the server's fresh nonce, the claimed station id
    and the pinned server fingerprint (no cross-server replay)."""
    return ("radio-bridge-net1|%s|%s|%s|%s" % (session, nonce, station_id,
                                              server_fingerprint)).encode("utf-8")


def validate(message):
    """Return an error string, or ``None`` when the message is well-formed."""
    if not isinstance(message, dict):
        return "message must be an object"
    mtype = message.get("type")
    if mtype not in _SCHEMA:
        return "unknown message type"
    seq = message.get("seq")
    if not isinstance(seq, int) or seq < 0:
        return "invalid sequence number"
    for field, expected in _SCHEMA[mtype].items():
        value = message.get(field)
        if value is None:
            return "missing field: %s" % field
        if isinstance(expected, tuple):
            ok = isinstance(value, expected)
        else:
            ok = isinstance(value, expected)
        if not ok:
            return "invalid field: %s" % field
    if mtype == "VOICE":
        return valid_voice(message)
    if mtype == "LOCATION":
        latitude, longitude = message["latitude"], message["longitude"]
        if isinstance(latitude, bool) or isinstance(longitude, bool):
            return "invalid position"
        if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
            return "invalid position"
        if not 1 <= len(message["station_id"]) <= MAX_STATION_ID_CHARS \
                or not message["station_id"].isprintable():
            return "invalid station id"
        if not 1 <= len(message["name"]) <= MAX_NAME_CHARS or not message["name"].isprintable():
            return "invalid station name"
        accuracy = message.get("accuracy_m")
        if accuracy is not None:
            if isinstance(accuracy, bool) or not isinstance(accuracy, (int, float)):
                return "invalid accuracy"
            if not 0 <= accuracy <= 100000:
                return "invalid accuracy"
    if mtype in ("HELLO", "HELLO_ACK"):
        if not message["station_id"].isprintable() or not 1 <= len(message["station_id"]) <= MAX_STATION_ID_CHARS:
            return "invalid station id"
        if not 1 <= len(message["name"]) <= MAX_NAME_CHARS or not message["name"].isprintable():
            return "invalid station name"
        caps = message["caps"]
        if len(caps) > MAX_CAPS or not all(
            isinstance(c, str) and 1 <= len(c) <= MAX_CAP_CHARS and c.isprintable() for c in caps
        ):
            return "invalid capabilities"
    if mtype == "HELLO_ACK":
        observed_ip = message.get("observed_ip")
        if observed_ip is not None:
            if (not isinstance(observed_ip, str) or not 1 <= len(observed_ip) <= 64
                    or not observed_ip.isprintable()):
                return "invalid observed address"
        observed_port = message.get("observed_port")
        if observed_port is not None:
            if (isinstance(observed_port, bool) or not isinstance(observed_port, int)
                    or not 0 <= observed_port <= 65535):
                return "invalid observed port"
    if mtype == "HELLO":
        public_ip = message.get("public_ip")
        if public_ip is not None:
            if not isinstance(public_ip, str) or not 7 <= len(public_ip) <= 45:
                return "invalid public address"
            try:
                ipaddress.ip_address(public_ip)
            except ValueError:
                return "invalid public address"
        public_port = message.get("public_port")
        if public_port is not None:
            if (isinstance(public_port, bool) or not isinstance(public_port, int)
                    or not 1024 <= public_port <= 65535):
                return "invalid public port"
        cert_pem = message["cert_pem"]
        if not 1 <= len(cert_pem) <= MAX_CERT_PEM_CHARS or "BEGIN CERTIFICATE" not in cert_pem:
            return "invalid certificate"
    if mtype == "CHALLENGE":
        if len(message["nonce"]) != 64:
            return "invalid nonce"
        try:
            int(message["nonce"], 16)
        except ValueError:
            return "invalid nonce"
    if mtype == "AUTH":
        if len(message["signature"]) not in (512, 1024):  # RSA-2048/4096 hex signature
            return "invalid signature"
        try:
            int(message["signature"], 16)
        except ValueError:
            return "invalid signature"
    if mtype == "MSG":
        # Temporary smoke facility (CR-20261130-peer-text-smoke): text only.
        body = message["body"]
        if not isinstance(body, str) or not 1 <= len(body.strip()) <= 500:
            return "invalid message body"
        if len(message["msg_id"]) != 32:
            return "invalid message id"
        try:
            int(message["msg_id"], 16)
        except ValueError:
            return "invalid message id"
        # One-hop relay through a hub (CR-20261130-relay-advertise).
        to = message.get("to")
        if to is not None:
            if (not isinstance(to, str) or not 1 <= len(to) <= MAX_STATION_ID_CHARS
                    or not to.isprintable()):
                return "invalid destination"
        hops = message.get("hops", 0)
        if isinstance(hops, bool) or not isinstance(hops, int) or not 0 <= hops <= MAX_RELAY_HOPS:
            return "invalid hop count"
        origin = message.get("origin")
        if origin is not None:
            if (not isinstance(origin, str) or not 1 <= len(origin) <= MAX_STATION_ID_CHARS
                    or not origin.isprintable()):
                return "invalid origin"
        origin_name = message.get("origin_name")
        if origin_name is not None:
            if (not isinstance(origin_name, str) or not 1 <= len(origin_name) <= MAX_NAME_CHARS
                    or not origin_name.isprintable()):
                return "invalid origin name"
    if mtype == "UDP_INFO":
        try:
            ipaddress.ip_address(message["ip"])
        except ValueError:
            return "invalid udp address"
        if not 1024 <= message["port"] <= 65535:
            return "invalid udp port"
        token = message["token"]
        if len(token) != 32:
            return "invalid udp token"
        try:
            int(token, 16)
        except ValueError:
            return "invalid udp token"
    if mtype == "STATIONS":
        stations = message["stations"]
        if len(stations) > MAX_STATIONS_ADVERTISED:
            return "too many stations"
        for entry in stations:
            if not isinstance(entry, dict):
                return "invalid station entry"
            public_ip, public_port = entry.get("public_ip"), entry.get("public_port")
            if public_ip is not None or public_port is not None:
                if not isinstance(public_ip, str) or not isinstance(public_port, int):
                    return "invalid station endpoint"
                try:
                    ipaddress.ip_address(public_ip)
                except ValueError:
                    return "invalid station endpoint"
                if not 1024 <= public_port <= 65535:
                    return "invalid station endpoint"
            sid, name = entry.get("id"), entry.get("name")
            if (not isinstance(sid, str) or not 1 <= len(sid) <= MAX_STATION_ID_CHARS
                    or not sid.isprintable()):
                return "invalid station id"
            if (not isinstance(name, str) or not 1 <= len(name) <= MAX_NAME_CHARS
                    or not name.isprintable()):
                return "invalid station name"
    if mtype == "ERROR":
        if message["code"] not in ERROR_CODES:
            return "unknown error code"
        if not isinstance(message["reason"], str) or not 1 <= len(message["reason"]) <= 200:
            return "invalid error reason"
    if mtype in ("PING", "PONG") and message["t_ms"] < 0:
        return "invalid timestamp"
    return None

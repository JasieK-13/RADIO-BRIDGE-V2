"""NET-0/1 tests: protocol bounds, identity, peer actions and two live instances.

Scope per CR-20261130-network-first: loopback-only, no WAN, no media, RF
disabled throughout. Two-process tests use separate RADIO_BRIDGE_DATA_DIR
directories and distinct UI/control ports, as required by the change record.
"""
import asyncio
import json
import os
import socket
import ssl
import struct
import subprocess
import sys
import time
from hashlib import sha256
from pathlib import Path

import httpx
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import serialization

from radio_bridge.core.state import Gateway, InvalidAction
from radio_bridge.net import discovery, protocol
from radio_bridge.net.addresses import validate_bind_address
from radio_bridge.net.identity import (
    certificate_pem,
    fingerprint_of_der,
    load_certificate,
    load_or_create,
    sign_payload,
    verify_payload,
)
from radio_bridge.net.link import Link, LinkClosed

ROOT = Path(__file__).resolve().parents[1]
HEADERS = {"x-radio-bridge": "local-ui"}


# ---------------------------------------------------------------------------
# Protocol unit tests
# ---------------------------------------------------------------------------

def _hello(**overrides):
    message = {"type": "HELLO", "seq": 0, "session": "s1", "station_id": "LOCAL-ABC",
               "name": "HOME", "protocol_version": 1, "caps": ["control_v1"],
               "cert_pem": "-----BEGIN CERTIFICATE-----\nMIIB\n-----END CERTIFICATE-----"}
    message.update(overrides)
    return message


def test_framing_roundtrip_and_leftover():
    first = protocol.encode(_hello())
    second = protocol.encode({"type": "PING", "seq": 1, "session": "s1", "t_ms": 5})
    messages, leftover = protocol.decode_frames(first + second)
    assert [m["type"] for m in messages] == ["HELLO", "PING"]
    assert leftover == b""
    # Truncated frame stays buffered, not lost.
    messages, leftover = protocol.decode_frames(first + second[:5])
    assert [m["type"] for m in messages] == ["HELLO"]
    assert leftover == second[:5]


def test_oversized_and_invalid_frames_rejected():
    with pytest.raises(protocol.ProtocolError):
        protocol.decode_frames(struct.pack(">I", protocol.MAX_FRAME_BYTES + 1))
    with pytest.raises(protocol.ProtocolError):
        protocol.decode_frames(struct.pack(">I", 3) + b"{x}")
    with pytest.raises(protocol.ProtocolError):
        protocol.encode({"type": "PING", "blob": "x" * (protocol.MAX_FRAME_BYTES + 10)})
    with pytest.raises(protocol.ProtocolError):
        protocol.encode(["not", "a", "dict"])


def test_schema_validation():
    assert protocol.validate(_hello()) is None
    assert protocol.validate("nope") == "message must be an object"
    assert protocol.validate(_hello(type="CALL")) == "unknown message type"
    assert protocol.validate(_hello(seq=-1)) == "invalid sequence number"
    assert protocol.validate(_hello(protocol_version="1")) == "invalid field: protocol_version"
    assert protocol.validate(_hello(name="")) == "invalid station name"
    assert protocol.validate(_hello(name="x" * 40)) == "invalid station name"
    assert protocol.validate(_hello(caps=[1, 2])) == "invalid capabilities"
    assert protocol.validate(_hello(caps=["x"] * 9)) == "invalid capabilities"
    assert protocol.validate(_hello(cert_pem="")) == "invalid certificate"
    assert protocol.validate({"type": "CHALLENGE", "seq": 0, "session": "s1",
                              "nonce": "zz"}) == "invalid nonce"
    assert protocol.validate({"type": "CHALLENGE", "seq": 0, "session": "s1",
                              "nonce": "ab" * 32}) is None
    assert protocol.validate({"type": "AUTH", "seq": 1, "session": "s1",
                              "signature": "nothex"}) == "invalid signature"
    assert protocol.validate({"type": "AUTH", "seq": 1, "session": "s1",
                              "signature": "ab" * 256}) is None
    assert protocol.validate({"type": "PING", "seq": 1, "session": "s1"}) == "missing field: t_ms"
    assert protocol.validate({"type": "ERROR", "seq": 1, "session": "", "code": "made_up",
                              "reason": "x"}) == "unknown error code"
    assert protocol.validate({"type": "PONG", "seq": 1, "session": "s1", "t_ms": 5,
                              "ping_seq": 0}) is None
    # Temporary test messaging (CR-20261130-peer-text-smoke).
    assert protocol.validate({"type": "MSG", "seq": 3, "session": "s1",
                              "msg_id": "ab" * 16, "body": "hello"}) is None
    assert protocol.validate({"type": "MSG", "seq": 3, "session": "s1",
                              "msg_id": "ab" * 16, "body": "   "}) == "invalid message body"
    assert protocol.validate({"type": "MSG", "seq": 3, "session": "s1",
                              "msg_id": "ab" * 16, "body": "x" * 501}) == "invalid message body"
    assert protocol.validate({"type": "MSG", "seq": 3, "session": "s1",
                              "msg_id": "zz", "body": "hi"}) == "invalid message id"


# ---------------------------------------------------------------------------
# Link behaviour (heartbeat, dedup, session binding)
# ---------------------------------------------------------------------------

class _StubWriter:
    def __init__(self):
        self.frames = []
        self.closed = False

    def write(self, data):
        self.frames.append(data)

    async def drain(self):
        return None

    def close(self):
        self.closed = True


class _StubManager:
    def __init__(self):
        self.closed_links = []

    def on_link_closed(self, link):
        self.closed_links.append(link)


def _make_link():
    writer = _StubWriter()
    link = Link(_StubManager(), "PR-1", None, writer, inbound=True,
                remote_addr=("127.0.0.1", 50000), remote_fingerprint="f" * 64,
                remote_id="LOCAL-REMOTE", remote_name="REMOTE", remote_version=1,
                remote_caps=["control_v1"])
    link.session = "s1"
    return link, writer


def test_ping_pong_heartbeat_and_dedup():
    async def scenario():
        link, writer = _make_link()
        await link._handle({"type": "PING", "seq": 0, "session": "s1", "t_ms": 1000})
        frames, leftover = protocol.decode_frames(link._queue.get_nowait())
        assert leftover == b""
        pong = frames[0]
        assert pong["type"] == "PONG" and pong["ping_seq"] == 0
        # Duplicate/out-of-order PING is dropped, not answered twice.
        await link._handle({"type": "PING", "seq": 0, "session": "s1", "t_ms": 1000})
        assert link._queue.empty()
        # PONG resolves the outstanding ping and yields latency.
        link._outstanding_ping = (1, 0)
        await link._handle({"type": "PONG", "seq": 1, "session": "s1", "t_ms": 0,
                            "ping_seq": 1})
        assert link.latency_ms is not None and link.latency_ms >= 0
        link.latency_ms = None
        await link._handle({"type": "PONG", "seq": 1, "session": "s1", "t_ms": 0,
                            "ping_seq": 1})
        assert link.latency_ms is None  # duplicate PONG ignored

    asyncio.run(scenario())


def test_link_rejects_session_mismatch_and_handshake_after_connect():
    async def scenario():
        link, _ = _make_link()
        with pytest.raises(LinkClosed):
            await link._handle({"type": "PING", "seq": 0, "session": "other", "t_ms": 1})
        link, _ = _make_link()
        with pytest.raises(LinkClosed):
            await link._handle(_hello(session="s1"))

    asyncio.run(scenario())


def test_heartbeat_timing_rule():
    link, _ = _make_link()
    now = link.last_rx
    link.maybe_ping(now + 4.9)   # too early
    assert link._queue.empty()
    link.maybe_ping(now + 5.1)   # first ping
    assert not link._queue.empty()
    link.maybe_ping(now + 6.0)   # wait a full interval before re-pinging
    link.maybe_ping(now + 10.2)  # second attempt while unanswered
    assert not link.is_stale(now + 14.9)
    assert link.is_stale(now + 15.1)  # 3 missed 5 s heartbeats


# ---------------------------------------------------------------------------
# Identity
# ---------------------------------------------------------------------------

def test_bind_and_lan_address_validation():
    for good in ("127.0.0.1", "192.168.1.45", "10.1.2.3", "172.16.5.5",
                 "100.64.0.1", "100.127.255.254", "0.0.0.0", "::1"):
        assert validate_bind_address(good) == good
    for bad in ("8.8.8.8", "172.32.0.1", "203.0.113.9", "100.63.255.255",
                "100.128.0.1", "example.com", ""):
        with pytest.raises(ValueError):
            validate_bind_address(bad)


def test_discovery_subnet_broadcast(tmp_path):
    from radio_bridge.net.manager import LinkManager
    manager = LinkManager(tmp_path)
    manager._bind = "192.168.1.45"
    assert manager._subnet_broadcast() == "192.168.1.255"
    manager._bind = "10.0.0.9"
    assert manager._subnet_broadcast() == "10.0.0.255"
    manager._bind = "0.0.0.0"
    assert manager._subnet_broadcast() is None
    manager._bind = "127.0.0.1"
    assert manager._subnet_broadcast() is None


def test_identity_is_persistent_and_distinct(tmp_path):
    path_one, fingerprint_one = load_or_create(tmp_path / "one", "LOCAL-AAA")
    path_again, fingerprint_again = load_or_create(tmp_path / "one", "LOCAL-AAA")
    assert path_one == path_again and fingerprint_one == fingerprint_again
    assert len(fingerprint_one) == 64 and int(fingerprint_one, 16) >= 0
    data = path_one.read_bytes()
    assert b"PRIVATE KEY" in data and b"CERTIFICATE" in data
    cert = x509.load_pem_x509_certificate(data)
    der = cert.public_bytes(serialization.Encoding.DER)
    assert sha256(der).hexdigest() == fingerprint_one
    assert fingerprint_of_der(der) == fingerprint_one
    _, fingerprint_two = load_or_create(tmp_path / "two", "LOCAL-BBB")
    assert fingerprint_two != fingerprint_one


def test_discovery_announcement_bounds_and_expiry():
    book = discovery.DiscoveryBook()
    payload = discovery.announce("LOCAL-ABC", "HOME", 8766, "ab" * 32,
                                 protocol.PROTOCOL_VERSION)
    entry = book.observe(payload, "192.168.1.9", protocol.PROTOCOL_VERSION, now=1000.0)
    assert entry["host"] == "192.168.1.9" and entry["port"] == 8766
    assert book.observe(b"not-json", "x", protocol.PROTOCOL_VERSION, now=1001.0) is None
    assert book.observe(payload, "x", protocol.PROTOCOL_VERSION + 1, now=1001.0) is None
    assert book.observe(b"{" + b"x" * discovery.MAX_PACKET_BYTES, "x",
                        protocol.PROTOCOL_VERSION, now=1001.0) is None
    bad = json.dumps({"app": discovery.APP_TAG, "station_id": "LOCAL-X", "name": "X",
                      "port": 80, "fingerprint": "ab" * 32,
                      "protocol_version": protocol.PROTOCOL_VERSION}).encode()
    assert book.observe(bad, "x", protocol.PROTOCOL_VERSION, now=1001.0) is None
    book.observe(payload, "192.168.1.9", protocol.PROTOCOL_VERSION, now=1010.0)
    assert len(book.snapshot(now=1010.0)) == 1  # dedupe by station id
    book.expire(now=1010.0 + discovery.PEER_TTL + 1)
    assert book.snapshot() == []


def test_lan_discovery_auto_adds_and_ignores_self(tmp_path):
    a = Instance(tmp_path / "a", _free_port(), _free_port())
    try:
        a.start()
        snap = a.status()
        station_id = snap["station"]["id"]

        def send(payload):
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                sock.sendto(payload, ("127.0.0.1", a.discovery_port))
            finally:
                sock.close()

        send(discovery.announce("LOCAL-LAN-1", "LINUX-TEST", 9555, "cd" * 32,
                                protocol.PROTOCOL_VERSION))
        auto = wait_status(a, lambda s: any(p.get("name") == "LINUX-TEST"
                                            for p in s["network"]["peers"]),
                           label="auto-added discovered peer")
        peer = next(p for p in auto["network"]["peers"] if p["name"] == "LINUX-TEST")
        assert peer["host"] == "127.0.0.1" and int(peer["port"]) == 9555
        assert peer["fingerprint"] == "cd" * 32 and peer["verified"] is False
        # Duplicate announcements must not create duplicate peers.
        send(discovery.announce("LOCAL-LAN-1", "LINUX-TEST", 9555, "cd" * 32,
                                protocol.PROTOCOL_VERSION))
        time.sleep(1.2)
        assert sum(1 for p in a.status()["network"]["peers"]
                   if p["name"] == "LINUX-TEST") == 1
        # A known station id moving to a new port updates the endpoint.
        send(discovery.announce("LOCAL-LAN-1", "LINUX-TEST", 9556, "cd" * 32,
                                protocol.PROTOCOL_VERSION))
        moved = wait_status(a, lambda s: any(int(p.get("port", 0)) == 9556
                                             for p in s["network"]["peers"]),
                            label="discovered endpoint update")
        moved_peer = next(p for p in moved["network"]["peers"]
                          if p["name"] == "LINUX-TEST")
        assert moved_peer["auto"] is True and moved_peer["verified"] is False
        # Own announcement is ignored entirely.
        send(discovery.announce(station_id, snap["station"]["name"], a.net_port,
                                "ef" * 32, protocol.PROTOCOL_VERSION))
        time.sleep(1.5)
        assert not any(p.get("remote_id") == station_id
                       for p in a.status()["network"]["peers"])
        assert not any(d["station_id"] == station_id
                       for d in a.status()["network"]["discovered"])
    finally:
        a.kill()


def test_wan_scaffold_is_inert():
    from radio_bridge.net.wan import summary
    data = summary()
    assert data["enabled"] is False
    assert data["features"]
    assert all(f["status"] in ("blocked", "planned") for f in data["features"])


class _FakeIgdService:
    def __init__(self):
        self.calls = []

    def GetExternalIPAddress(self):
        return {"NewExternalIPAddress": "203.0.113.7"}

    def AddPortMapping(self, **kwargs):
        self.calls.append(("add", kwargs))

    def DeletePortMapping(self, **kwargs):
        self.calls.append(("delete", kwargs))


class _FakeIgdDevice:
    def __init__(self, service):
        self.friendly_name = "Fake IGD"
        self.services = [service]


def test_wan_direct_mapping_lifecycle(monkeypatch):
    from radio_bridge.net import wan_direct
    service = _FakeIgdService()
    device = _FakeIgdDevice(service)

    def fake_find(self):
        return (device, service), None

    monkeypatch.setattr(wan_direct.WanDirect, "_find_service", fake_find)
    direct = wan_direct.WanDirect(8766, "192.168.1.45")
    status = asyncio.run(direct.start())
    assert status["mapped"] is True
    assert status["external_ip"] == "203.0.113.7"
    assert service.calls[0][0] == "add"
    assert service.calls[0][1]["NewInternalClient"] == "192.168.1.45"
    asyncio.run(direct.refresh())
    assert len([call for call in service.calls if call[0] == "add"]) == 2
    asyncio.run(direct.stop())
    assert service.calls[-1][0] == "delete"


def test_wan_direct_without_gateway(monkeypatch):
    from radio_bridge.net import wan_direct
    monkeypatch.setattr(wan_direct.WanDirect, "_find_service",
                        lambda self: (None, "No UPnP IGD found"))
    direct = wan_direct.WanDirect(8766, "192.168.1.45")
    status = asyncio.run(direct.start())
    assert status["mapped"] is False
    assert "No UPnP IGD" in status["error"]


def test_public_peer_allowed_by_default(tmp_path):
    # CR-20261130-open-trust: development builds do not gate public peers.
    gateway = Gateway(tmp_path)
    snapshot = gateway.dispatch("add_peer", {"name": "Wan", "host": "203.0.113.50",
                                             "port": 8766})
    assert snapshot["network"]["peers"][0]["host"] == "203.0.113.50"
    gateway.stop()


def test_public_peer_gate_can_still_be_closed(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.allow_public_peers = False
    with pytest.raises(InvalidAction) as blocked:
        gateway.dispatch("add_peer", {"name": "Wan", "host": "203.0.113.50",
                                      "port": 8766})
    assert "allow-public-peers" in str(blocked.value)
    gateway.stop()


def test_open_trust_flags_through_the_api(tmp_path):
    from fastapi.testclient import TestClient
    from radio_bridge.web.server import create_app
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        response = client.post("/api/v1/actions", headers=HEADERS,
                               json={"action": "add_peer",
                                     "payload": {"name": "Wan", "host": "203.0.113.50",
                                                 "port": 8766}})
        assert response.status_code == 200, response.text
        peers = response.json()["network"]["peers"]
        assert peers[0]["host"] == "203.0.113.50"
    # The parameter remains for tests and for builds that want the gate back.
    with TestClient(create_app(tmp_path, allow_public_peers=False),
                    base_url="http://127.0.0.1") as client:
        response = client.post("/api/v1/actions", headers=HEADERS,
                               json={"action": "add_peer",
                                     "payload": {"name": "Wan2", "host": "203.0.113.51",
                                                 "port": 8767}})
        assert response.status_code == 400, response.text
        assert "allow-public-peers" in response.json()["detail"]


def test_inbound_unknown_peer_is_adopted_unverified(tmp_path):
    from radio_bridge.net.manager import LinkManager

    async def scenario():
        a_dir, b_dir = tmp_path / "a", tmp_path / "b"
        a = LinkManager(a_dir)
        b = LinkManager(b_dir)
        for manager, station in ((a, "LOCAL-AAAA"), (b, "LOCAL-BBBB")):
            with manager.store.connect() as db:
                manager.store.set_setting(db, "station_id", station)
                manager.store.set_setting(db, "station_name", station[-4:])
        port_a = _free_port()
        with b.store.connect() as db:
            b.store.set_setting(db, "net_peers", [{
                "id": "PR-BBBB01", "name": "A", "host": "127.0.0.1", "port": port_a,
                "fingerprint": None, "verified": False, "enabled": True,
                "remote_id": None, "auto": False}])
        await a.start(port_a, bind="127.0.0.1")
        await b.start(_free_port(), bind="127.0.0.1")
        try:
            deadline = time.monotonic() + 15
            while time.monotonic() < deadline and not (a.links and b.links):
                await asyncio.sleep(0.1)
            assert a.links, "inbound link was not established"
            adopted = list(a.peers.values())
            assert len(adopted) == 1
            peer = adopted[0]
            assert peer["verified"] is False
            assert peer["inbound_only"] is True
            assert peer["fingerprint"] == b.identity[1]
            assert peer["remote_id"] == "LOCAL-BBBB"
            # Inbound-only peers are never dialled back.
            assert a._dialable(peer) is False
        finally:
            await b.stop()
            await a.stop()

    asyncio.run(scenario())


def test_stun_lookup_uses_configured_server(monkeypatch):
    import types
    from radio_bridge.net import manager as net_manager

    seen = {}

    def fake_get_ip_info(**kwargs):
        seen.update(kwargs)
        return ("Full Cone", "203.0.113.9", 54321)

    module = types.SimpleNamespace(get_ip_info=fake_get_ip_info)
    monkeypatch.setitem(sys.modules, "stun", module)
    result = net_manager._stun_lookup("stun.example.net", 3478)
    assert seen == {"stun_host": "stun.example.net", "stun_port": 3478, "source_port": 0}
    assert result["external_ip"] == "203.0.113.9"
    assert result["external_port"] == 54321
    assert result["nat_type"] == "Full Cone"
    assert result["server"] == "stun.example.net:3478"
    # Defaults stay unchanged when nothing is configured.
    net_manager._stun_lookup()
    assert seen["stun_host"] == net_manager.STUN_DEFAULT_HOST
    assert seen["stun_port"] == net_manager.STUN_DEFAULT_PORT


def test_stun_binding_fallback_with_rfc5389_server():
    import struct
    import threading
    from radio_bridge.net.manager import _stun_binding

    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    server.settimeout(5)
    port = server.getsockname()[1]

    def serve():
        try:
            data, addr = server.recvfrom(2048)
        except OSError:
            return
        transaction = data[8:20]
        value = (b"\x00\x01" + struct.pack("!H", 4242 ^ 0x2112)
                 + bytes(b ^ m for b, m in zip(socket.inet_aton("203.0.113.7"),
                                               b"\x21\x12\xa4\x42")))
        attribute = struct.pack("!HH", 0x0020, len(value)) + value
        response = (struct.pack("!HHI", 0x0101, len(attribute), 0x2112A442)
                    + transaction + attribute)
        server.sendto(response, addr)

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()
    try:
        assert _stun_binding("127.0.0.1", port) == ("203.0.113.7", 4242)
    finally:
        server.close()
        thread.join(timeout=5)


def test_stun_lookup_falls_back_when_pystun_is_refused(monkeypatch):
    import types
    from radio_bridge.net import manager as net_manager

    fake = types.SimpleNamespace(get_ip_info=lambda **kwargs: ("Blocked", None, None))
    monkeypatch.setitem(sys.modules, "stun", fake)
    monkeypatch.setattr(net_manager, "_stun_binding",
                        lambda host, port: ("203.0.113.7", 4242))
    result = net_manager._stun_lookup("192.0.2.10", 3478)
    assert result["external_ip"] == "203.0.113.7"
    assert result["external_port"] == 4242
    assert "binding only" in result["nat_type"]
    assert result["error"] is None
    assert result["server"] == "192.0.2.10:3478"


def test_stun_runs_at_startup_by_default(tmp_path, monkeypatch):
    from radio_bridge.net import manager as net_manager
    calls = []

    def fake_lookup(host, port):
        calls.append((host, port))
        return {"enabled": True, "external_ip": "203.0.113.9", "external_port": 4321,
                "nat_type": "Full Cone", "server": "%s:%s" % (host, port), "error": None}

    monkeypatch.setattr(net_manager, "_stun_lookup", fake_lookup)

    async def scenario():
        manager = net_manager.LinkManager(tmp_path)
        with manager.store.connect() as db:
            manager.store.set_setting(db, "station_id", "LOCAL-STUNT")
        await manager.start(_free_port(), bind="127.0.0.1", stun=True)
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline and not calls:
            await asyncio.sleep(0.05)
        await asyncio.sleep(0.1)
        assert calls == [(net_manager.STUN_DEFAULT_HOST, net_manager.STUN_DEFAULT_PORT)]
        assert manager._stun_status["external_ip"] == "203.0.113.9"
        assert manager._stun_status["enabled"] is True
        await manager.stop()

    asyncio.run(scenario())


def test_stun_skipped_when_disabled(tmp_path, monkeypatch):
    from radio_bridge.net import manager as net_manager
    calls = []
    monkeypatch.setattr(net_manager, "_stun_lookup",
                        lambda host, port: calls.append((host, port)) or {})

    async def scenario():
        manager = net_manager.LinkManager(tmp_path)
        with manager.store.connect() as db:
            manager.store.set_setting(db, "station_id", "LOCAL-NOSTUN")
        await manager.start(_free_port(), bind="127.0.0.1")
        await asyncio.sleep(0.3)
        assert calls == []
        assert manager._stun_status["enabled"] is False
        await manager.stop()

    asyncio.run(scenario())


def test_protocol_stations_and_relay_fields():
    good = {"type": "STATIONS", "seq": 0, "session": "s",
            "stations": [{"id": "LOCAL-1", "name": "one"}]}
    assert protocol.validate(good) is None
    bad = dict(good, stations=[{"id": "", "name": "x"}])
    assert protocol.validate(bad) == "invalid station id"
    assert protocol.validate(dict(good, stations=[{"name": "x"}])) == "invalid station id"
    relay = {"type": "MSG", "seq": 1, "session": "s", "msg_id": "a" * 32,
             "body": "hi", "to": "LOCAL-2", "hops": 0}
    assert protocol.validate(relay) is None
    assert protocol.validate(dict(relay, hops=protocol.MAX_RELAY_HOPS)) is None
    assert protocol.validate(dict(relay, hops=protocol.MAX_RELAY_HOPS + 1)) == "invalid hop count"
    assert protocol.validate(dict(relay, to="")) == "invalid destination"


def test_hub_advertises_and_relays_between_stations(tmp_path):
    import sqlite3
    from radio_bridge.net.manager import LinkManager

    async def scenario():
        dirs = {name: tmp_path / name for name in ("hub", "b", "c")}
        hub, b, c = (LinkManager(dirs["hub"]), LinkManager(dirs["b"]), LinkManager(dirs["c"]))
        for manager, station in ((hub, "LOCAL-HUB0"), (b, "LOCAL-BBBB"), (c, "LOCAL-CCCC")):
            with manager.store.connect() as db:
                manager.store.set_setting(db, "station_id", station)
                manager.store.set_setting(db, "station_name", station[-4:])
        port = _free_port()
        for manager, peer_id in ((b, "PR-BBBB01"), (c, "PR-CCCC01")):
            with manager.store.connect() as db:
                manager.store.set_setting(db, "net_peers", [{
                    "id": peer_id, "name": "HUB", "host": "127.0.0.1", "port": port,
                    "fingerprint": None, "verified": False, "enabled": True,
                    "remote_id": None, "auto": False}])
        await hub.start(port, bind="127.0.0.1")
        await b.start(_free_port(), bind="127.0.0.1")
        await c.start(_free_port(), bind="127.0.0.1")
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and len(hub.links) < 2:
                await asyncio.sleep(0.1)
            assert len(hub.links) == 2, "hub did not accept both stations"
            # Peer-list sharing is consent-gated (issue #23): the hub only
            # advertises to verified peers, so verify both first.
            with hub.store.connect() as db:
                peers = hub.store.setting(db, "net_peers", []) or []
                for peer in peers:
                    peer["verified"] = True
                    peer["share_peers"] = True
                hub.store.set_setting(db, "net_peers", peers)
            hub._load_config()
            hub.publish_peers()
            assert b._observed and b._observed["ip"] == "127.0.0.1", \
                "dialer did not learn its observed address"
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline and not any(
                    entry["id"] == "LOCAL-CCCC" for entry in b._via_view()):
                await asyncio.sleep(0.1)
            assert any(entry["id"] == "LOCAL-CCCC" for entry in b._via_view()), \
                "hub did not advertise C to B"
            peer = next(iter(b.peers.values()))
            b.send_peer_message(peer["id"], "relay hello", to="LOCAL-CCCC")
            deadline = time.monotonic() + 10
            received = []
            while time.monotonic() < deadline and not received:
                await asyncio.sleep(0.1)
                con = sqlite3.connect(str(dirs["c"] / "radio_bridge.db"))
                try:
                    rows = con.execute(
                        "select data from records where category='messages'").fetchall()
                finally:
                    con.close()
                received = [json.loads(row[0]) for row in rows]
            assert received, "message was not relayed to C"
            assert received[-1]["text"] == "relay hello"
            assert received[-1]["from_id"] == "LOCAL-BBBB"
        finally:
            await c.stop()
            await b.stop()
            await hub.stop()

    asyncio.run(scenario())


def test_udp_path_opens_between_two_endpoints():
    from radio_bridge.net.udp_path import open_path

    async def scenario():
        opened = {}
        states = []

        def on_open(peer, addr, rtt):
            opened[peer] = (addr, rtt)

        def on_state(peer, state, rtt):
            states.append((peer, state))

        p1, i1 = await open_path("PR-1", None, 0, on_open, on_state, interval=0.05)
        p2, i2 = await open_path("PR-2", None, 0, on_open, on_state, interval=0.05)
        port1 = p1.transport.get_extra_info("sockname")[1]
        port2 = p2.transport.get_extra_info("sockname")[1]
        try:
            p1.connect_to("127.0.0.1", port2, i2["token"])
            p2.connect_to("127.0.0.1", port1, i1["token"])
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not ("PR-1" in opened and "PR-2" in opened):
                await asyncio.sleep(0.02)
            assert p1.state == "open" and p2.state == "open"
            assert p1.rtt_ms is not None and p2.rtt_ms is not None
            assert opened["PR-1"][0][0] == "127.0.0.1"
        finally:
            p1.close()
            p2.close()

    asyncio.run(scenario())


def test_udp_path_ignores_wrong_token():
    from radio_bridge.net.udp_path import open_path

    async def scenario():
        states = []
        path, info = await open_path("PR-1", None, 0, lambda *a: None,
                                     lambda p, s, r: states.append(s), interval=0.05)
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            try:
                bogus = json.dumps({"t": "probe", "token": "0" * 32, "seq": 1}).encode()
                sock.sendto(bogus, ("127.0.0.1", path.transport.get_extra_info("sockname")[1]))
                await asyncio.sleep(0.2)
                assert path.state == "waiting"
            finally:
                sock.close()
        finally:
            path.close()

    asyncio.run(scenario())


def test_challenge_signature_roundtrip_and_tamper(tmp_path):
    pem, fingerprint = load_or_create(tmp_path / "id", "LOCAL-SIG")
    cert = load_certificate(certificate_pem(pem))
    payload = protocol.auth_payload("session-1", "ab" * 32, "LOCAL-SIG", fingerprint)
    signature = sign_payload(pem, payload)
    assert len(signature) == 512  # RSA-2048 PSS
    assert verify_payload(cert, payload, signature) is True
    assert verify_payload(cert, payload + b"x", signature) is False
    assert verify_payload(cert, payload, "zz") is False
    other_pem, _ = load_or_create(tmp_path / "other", "LOCAL-OTHER")
    other_cert = load_certificate(certificate_pem(other_pem))
    assert verify_payload(other_cert, payload, signature) is False


# ---------------------------------------------------------------------------
# Peer actions (snapshot layer, networking disabled)
# ---------------------------------------------------------------------------

def test_peer_actions_and_validation(tmp_path):
    gateway = Gateway(tmp_path)
    assert gateway.snapshot()["network"]["state"] == "Disabled"
    assert gateway.snapshot()["network"]["wan"]["enabled"] is False
    snapshot = gateway.dispatch("add_peer", {"name": "Alpha", "host": "127.0.0.1", "port": 19001})
    peer = snapshot["network"]["peers"][0]
    assert peer["name"] == "Alpha" and peer["status"] == "offline"
    assert peer["fingerprint"] is None and peer["enabled"] is True

    with pytest.raises(InvalidAction):
        gateway.dispatch("add_peer", {"name": "Dup", "host": "127.0.0.1", "port": 19001})
    # Public hosts are allowed by default in development builds (open trust).
    public = gateway.dispatch("add_peer", {"name": "Wan", "host": "203.0.113.9",
                                           "port": 19002})["network"]["peers"][-1]
    assert public["host"] == "203.0.113.9"
    gateway.dispatch("remove_peer", {"peer_id": public["id"]})
    lan = gateway.dispatch("add_peer", {"name": "Lan", "host": "192.168.1.50",
                                        "port": 19009})["network"]["peers"][-1]
    assert lan["host"] == "192.168.1.50"
    gateway.dispatch("remove_peer", {"peer_id": lan["id"]})
    pinned = gateway.dispatch("add_peer", {"name": "Pinned", "host": "127.0.0.1",
                                           "port": 19010,
                                           "fingerprint": "ab" * 32})["network"]["peers"][-1]
    assert pinned["verified"] is False  # verification requires verify_peer
    gateway.dispatch("verify_peer", {"peer_id": pinned["id"]})
    assert gateway.snapshot()["network"]["peers"][-1]["verified"] is True
    gateway.dispatch("remove_peer", {"peer_id": pinned["id"]})
    with pytest.raises(InvalidAction):
        gateway.dispatch("add_peer", {"name": "Low", "host": "127.0.0.1", "port": 80})
    with pytest.raises(InvalidAction):
        gateway.dispatch("add_peer", {"name": "Fp", "host": "127.0.0.1", "port": 19003,
                                      "fingerprint": "zz"})
    with pytest.raises(InvalidAction):
        gateway.dispatch("add_peer", {"name": "", "host": "127.0.0.1", "port": 19004})

    gateway.dispatch("set_peer_enabled", {"peer_id": peer["id"], "enabled": False})
    assert gateway.snapshot()["network"]["peers"][0]["status"] == "disabled"
    gateway.dispatch("set_peer_enabled", {"peer_id": peer["id"], "enabled": True})
    with pytest.raises(InvalidAction):  # nothing pinned yet to verify
        gateway.dispatch("verify_peer", {"peer_id": peer["id"]})
    with pytest.raises(InvalidAction):  # networking not attached in this instance
        gateway.dispatch("send_peer_message", {"peer_id": peer["id"], "body": "hi"})
    with pytest.raises(InvalidAction):
        gateway.dispatch("send_peer_message", {"peer_id": "PR-missing", "body": "hi"})

    for offset in range(1, 20):
        gateway.dispatch("add_peer", {"name": "P%d" % offset, "host": "127.0.0.1",
                                      "port": 20000 + offset})
    with pytest.raises(InvalidAction):  # peer limit
        gateway.dispatch("add_peer", {"name": "Overflow", "host": "127.0.0.1", "port": 21000})
    gateway.dispatch("remove_peer", {"peer_id": peer["id"]})
    gateway.stop()

    fresh = Gateway(tmp_path)
    assert len(fresh.snapshot()["network"]["peers"]) == 19  # persisted
    fresh.stop()


# ---------------------------------------------------------------------------
# Two-process integration
# ---------------------------------------------------------------------------

def _free_port():
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _free_udp_port():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _peer(snapshot):
    return snapshot["network"]["peers"][0] if snapshot["network"]["peers"] else {}


class Instance:
    def __init__(self, data_dir, ui_port, net_port, protocol_version=None,
                 discovery_port=None):
        self.data_dir = Path(data_dir)
        self.ui_port = ui_port
        self.net_port = net_port
        self.protocol_version = protocol_version
        self.discovery_port = discovery_port or _free_udp_port()
        self.proc = None
        self.base = "http://127.0.0.1:%d" % ui_port

    def command(self):
        return [sys.executable, "-m", "radio_bridge", "--port", str(self.ui_port),
                "--net-port", str(self.net_port), "--net-bind", "127.0.0.1",
                "--no-upnp", "--no-udp-path"]

    def start(self):
        env = dict(os.environ)
        env["RADIO_BRIDGE_DATA_DIR"] = str(self.data_dir)
        env["RADIO_BRIDGE_DISCOVERY_PORT"] = str(self.discovery_port)
        env["PYTHONUNBUFFERED"] = "1"
        env["PYTHONPATH"] = str(ROOT / "src") + (
            os.pathsep + env["PYTHONPATH"] if env.get("PYTHONPATH") else "")
        if self.protocol_version is not None:
            env["RADIO_BRIDGE_NET_PROTOCOL"] = str(self.protocol_version)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.proc = subprocess.Popen(
            self.command(),
            cwd=str(ROOT), env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self._wait_ready()

    def _wait_ready(self, timeout=45):
        deadline = time.monotonic() + timeout
        last = None
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise RuntimeError("instance exited with code %s" % self.proc.returncode)
            try:
                response = httpx.get(self.base + "/api/v1/status", timeout=1.0)
                if response.status_code == 200 and response.json().get("mode") == "simulation":
                    return
            except Exception as exc:  # not up yet
                last = exc
            time.sleep(0.2)
        raise RuntimeError("instance did not start: %r" % last)

    def status(self):
        return httpx.get(self.base + "/api/v1/status", timeout=2.0).json()

    def action(self, action, payload=None):
        response = httpx.post(self.base + "/api/v1/actions",
                              json={"action": action, "payload": payload or {}},
                              headers=HEADERS, timeout=5.0)
        if response.status_code != 200:
            raise AssertionError("action %s failed: %s %s" % (action, response.status_code,
                                                             response.text))
        return response.json()

    def kill(self):
        if self.proc is not None and self.proc.poll() is None:
            self.proc.kill()
            self.proc.wait(timeout=10)
        self.proc = None


def wait_status(instance, predicate, timeout=45, label=""):
    deadline = time.monotonic() + timeout
    last = None
    while time.monotonic() < deadline:
        try:
            snapshot = instance.status()
        except Exception as exc:
            last = exc
            time.sleep(0.25)
            continue
        if predicate(snapshot):
            return snapshot
        last = snapshot
        time.sleep(0.25)
    raise AssertionError("condition not met (%s); last=%r" % (label, last))


def _connected(snapshot):
    return (snapshot["network"]["state"] == "Listening"
            and any(p["status"] == "connected" for p in snapshot["network"]["peers"]))


@pytest.fixture()
def pair(tmp_path):
    a = Instance(tmp_path / "a", _free_port(), _free_port())
    b = Instance(tmp_path / "b", _free_port(), _free_port())
    try:
        a.start()
        b.start()
        b.action("rename", {"name": "BETA"})
        a.action("add_peer", {"name": "Bravo", "host": "127.0.0.1", "port": b.net_port})
        b.action("add_peer", {"name": "Alpha", "host": "127.0.0.1", "port": a.net_port})
        yield a, b
    finally:
        for instance in (a, b):
            instance.kill()


def test_two_instances_connect_with_authenticated_status(pair):
    a, b = pair
    snap_a = wait_status(a, lambda s: _connected(s) and _peer(s).get("remote_name") == "BETA",
                         label="A sees BETA")
    wait_status(b, _connected, label="B connected")
    assert snap_a["network"]["bind"] == "127.0.0.1"
    assert snap_a["network"]["wan"]["enabled"] is False
    peer_a = _peer(snap_a)
    peer_b = _peer(b.status())
    assert peer_a["remote_id"] == b.status()["station"]["id"]
    assert peer_b["remote_id"] == a.status()["station"]["id"]
    # TOFU: fingerprint pinned on first contact, awaiting operator verification.
    assert len(peer_a["fingerprint"]) == 64 and peer_a["verified"] is False
    assert peer_a["remote_version"] == protocol.PROTOCOL_VERSION
    # Heartbeat produces a latency measurement.
    snap_latency = wait_status(a, lambda s: _peer(s).get("latency_ms") is not None,
                               label="heartbeat latency")
    assert snap_latency["network"]["peers"][0]["latency_ms"] >= 0
    # Simulation and RF safety invariants hold while linked.
    for snapshot in (a.status(), b.status()):
        assert snapshot["mode"] == "simulation"
        assert snapshot["transmitter"]["enabled"] is False
    # Operator can confirm the pinned fingerprint.
    verified = a.action("verify_peer", {"peer_id": peer_a["id"]})
    assert verified["network"]["peers"][0]["verified"] is True


def test_disconnect_marks_offline_and_reconnects(pair):
    a, b = pair
    wait_status(a, _connected, label="initial connection")
    b.kill()
    wait_status(a, lambda s: _peer(s).get("status") == "offline", timeout=15,
                label="A sees B offline")
    b.start()
    wait_status(a, lambda s: _connected(s), label="A reconnects")
    wait_status(b, _connected, label="B reconnects")
    # Reconnect must not enable TX or resume anything.
    assert a.status()["transmitter"]["enabled"] is False


def test_peer_text_message_roundtrip(pair):
    """Temporary smoke messaging (CR-20261130-peer-text-smoke)."""
    a, b = pair
    wait_status(a, _connected, label="A connected")
    wait_status(b, _connected, label="B connected")
    peer_a = _peer(a.status())
    a.action("send_peer_message", {"peer_id": peer_a["id"], "body": "ping from A"})
    inbox_b = wait_status(b, lambda s: any(m.get("text") == "ping from A" for m in s["messages"]),
                          label="B inbox")
    message = next(m for m in inbox_b["messages"] if m["text"] == "ping from A")
    assert message["from"] == "Alpha"  # B's configured label for A
    assert message.get("transport") == "peer (test)"
    assert "Queued" in a.status()["outbox"][0]["status"]
    # Reply direction.
    peer_b = _peer(b.status())
    b.action("send_peer_message", {"peer_id": peer_b["id"], "body": "pong from B"})
    wait_status(a, lambda s: any(m.get("text") == "pong from B" for m in s["messages"]),
                label="A inbox")
    # Overlong body is rejected before sending.
    response = httpx.post(a.base + "/api/v1/actions",
                          json={"action": "send_peer_message",
                                "payload": {"peer_id": peer_a["id"], "body": "x" * 501}},
                          headers=HEADERS, timeout=5.0)
    assert response.status_code == 400
    # Offline peer is refused, not silently queued.
    b.kill()
    wait_status(a, lambda s: _peer(s).get("status") == "offline", timeout=15,
                label="B offline")
    response = httpx.post(a.base + "/api/v1/actions",
                          json={"action": "send_peer_message",
                                "payload": {"peer_id": peer_a["id"], "body": "nope"}},
                          headers=HEADERS, timeout=5.0)
    assert response.status_code == 400
    assert "not connected" in response.json()["detail"]


def test_untrusted_fingerprint_is_refused_without_retry(tmp_path):
    a = Instance(tmp_path / "a", _free_port(), _free_port())
    d = Instance(tmp_path / "d", _free_port(), _free_port())
    try:
        a.start()
        d.start()
        a.action("add_peer", {"name": "Delta", "host": "127.0.0.1", "port": d.net_port,
                              "fingerprint": "ab" * 32})
        snapshot = wait_status(a, lambda s: _peer(s).get("status") == "refused",
                               label="fingerprint refused")
        assert "fingerprint_mismatch" in (_peer(snapshot).get("detail") or "")
        # Deterministic failure: it must never become connected, and it must
        # end refused. Polling (rather than one sleep) tolerates a slow host.
        deadline = time.monotonic() + 3.0
        while time.monotonic() < deadline:
            assert _peer(a.status())["status"] != "connected"
            time.sleep(0.25)
        assert _peer(a.status())["status"] == "refused"
    finally:
        a.kill()
        d.kill()


def test_protocol_version_mismatch_is_refused(tmp_path):
    a = Instance(tmp_path / "a", _free_port(), _free_port())
    c = Instance(tmp_path / "c", _free_port(), _free_port(), protocol_version=999)
    try:
        a.start()
        c.start()
        a.action("add_peer", {"name": "Charlie", "host": "127.0.0.1", "port": c.net_port})
        c.action("add_peer", {"name": "Alpha", "host": "127.0.0.1", "port": a.net_port})
        snapshot = wait_status(a, lambda s: _peer(s).get("status") == "refused",
                               label="version refused")
        assert "version_mismatch" in (_peer(snapshot).get("detail") or "")
    finally:
        a.kill()
        c.kill()


def test_listener_survives_garbage_and_oversized_frames(tmp_path):
    a = Instance(tmp_path / "a", _free_port(), _free_port())
    try:
        a.start()
        # Plain TCP garbage: TLS handshake fails, listener must survive.
        with socket.create_connection(("127.0.0.1", a.net_port), timeout=5) as sock:
            sock.sendall(b"not-a-tls-handshake\x00" * 20)
        time.sleep(1.0)
        assert a.status()["network"]["state"] == "Listening"
        # Oversized frame on a mutual-TLS connection: rejected, listener alive.
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        context.check_hostname = False
        context.verify_mode = ssl.CERT_NONE
        context.load_cert_chain(a.data_dir / "net_identity.pem")
        with socket.create_connection(("127.0.0.1", a.net_port), timeout=5) as raw:
            with context.wrap_socket(raw) as tls:
                tls.sendall(struct.pack(">I", protocol.MAX_FRAME_BYTES + 1) + b"x" * 32)
                tls.settimeout(5)
                try:
                    while tls.recv(4096):
                        pass
                except (ssl.SSLError, OSError):
                    pass
        time.sleep(1.0)
        snapshot = a.status()
        assert snapshot["network"]["state"] == "Listening"
        assert snapshot["transmitter"]["enabled"] is False
    finally:
        a.kill()

def test_presence_survives_a_restart(pair):
    """Issue #23 acceptance: presence converges and timestamps survive restart."""
    a, b = pair
    wait_status(a, _connected, label="connected")
    first = _peer(a.status())
    assert first["link"] == "direct" and first["hops"] == 0
    assert first.get("since"), "connected peer must record since"
    b.kill()
    offline = wait_status(a, lambda s: _peer(s).get("status") == "offline"
                          and _peer(s).get("last_seen_at"),
                          label="offline with timestamp")
    assert _peer(offline)["last_seen_at"]
    b.start()
    wait_status(a, _connected, label="reconnected")
    again = _peer(a.status())
    assert again["link"] == "direct" and again["hops"] == 0
    assert again.get("since") and again.get("last_seen_at")

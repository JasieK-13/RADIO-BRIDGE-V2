"""Real TLS between isolated test stations, with no browser required for PCM."""
import sys
import time
from pathlib import Path

import httpx
import pytest
from websockets.exceptions import InvalidStatus
from websockets.sync.client import connect

from radio_bridge.audio.endpoints import ToneSource
from test_net_net1 import Instance, _connected, _free_port, _peer, wait_status


class NativeStation(Instance):
    def command(self):
        return [sys.executable, str(Path(__file__).with_name("native_voice_station.py")),
                str(self.data_dir), str(self.ui_port), str(self.net_port)]

    def native(self, command, peer="", **options):
        response = httpx.post(self.base + "/_test/native",
                              params={"command": command, "peer": peer, **options}, timeout=3)
        response.raise_for_status()
        return response.json()


def wait_native(station, command, predicate, timeout=6):
    deadline = time.monotonic() + timeout
    value = None
    while time.monotonic() < deadline:
        value = station.native(command)
        if predicate(value):
            return value
        time.sleep(.01)
    raise AssertionError(f"Native {command} did not reach expected state: {value!r}")


def test_native_voice_and_reconnect_with_both_browsers_closed(tmp_path):
    a = NativeStation(tmp_path / "a", _free_port(), _free_port())
    b = NativeStation(tmp_path / "b", _free_port(), _free_port())
    expected = [frame.data.hex() for frame in ToneSource(2).open("expected", lambda: 0.0)]
    try:
        a.start()
        b.start()
        # One dial avoids racing two independently configured aliases.
        a.action("add_peer", {"name": "B", "host": "127.0.0.1", "port": b.net_port})
        pa, pb = (_peer(wait_status(station, _connected))["id"] for station in (a, b))
        a.action("verify_peer", {"peer_id": pa})
        b.action("verify_peer", {"peer_id": pb})
        for station, peer in ((a, pa), (b, pb)):
            wait_native(station, "status", lambda s: any(r["peer"] == peer for r in s["routes"]))
            assert station.native("open", peer) == {"ok": True}
        assert a.native("open", pa) == {"error": "RuntimeError"}
        assert a.native("tone") == {"ok": True}
        assert wait_native(b, "poll", bool) == expected
        with pytest.raises(InvalidStatus) as rejected:
            connect(a.base.replace("http:", "ws:") + "/api/v1/voice",
                    origin=a.base, open_timeout=3)
        assert rejected.value.response.status_code == 403

        b.kill()
        wait_native(a, "status", lambda s: not s["selected"] and not s["tx"])
        assert a.native("poll") == {"error": "ConnectionError"}
        b.start()
        # The existing reconnect backoff can outlast a short audio-poll deadline.
        wait_native(a, "status", lambda s: any(r["peer"] == pa for r in s["routes"]), 25)
        wait_native(b, "status", lambda s: any(r["peer"] == pb for r in s["routes"]), 25)
        assert not a.native("status")["tx"]
        assert a.native("open", pa) == {"ok": True}
        assert b.native("open", pb) == {"ok": True}
        assert b.native("poll") == []
        assert a.native("tone") == {"ok": True}
        assert wait_native(b, "poll", bool) == expected
        a.native("end")
        for station in (a, b):
            stopped = station.native("stop")
            assert stopped["state"] == "stopped" and stopped["queued"] == 0
            assert not station.status()["transmitter"]["enabled"]
    finally:
        a.kill()
        b.kill()


class DeviceStation(NativeStation):
    def command(self):
        return super().command() + [str(self.rate)]

    def gateway(self, action=None, **payload):
        url = self.base + "/api/v1/native-audio"
        if action is None:
            response = httpx.get(url, params=payload, timeout=3)
        else:
            response = httpx.post(url, json={"action": action, "payload": payload},
                                  headers={"x-radio-bridge": "local-ui"}, timeout=3)
        response.raise_for_status()
        return response.json()

    def wait_gateway(self, predicate, timeout=8):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            session = self.gateway()["session"]
            if predicate(session):
                return session
            time.sleep(.03)
        raise AssertionError(f"Gateway did not reach expected state: {session!r}")


@pytest.mark.parametrize("receiver_rate", [16000, 48000])
def test_48k_stereo_device_crosses_production_broker_without_browsers(tmp_path, receiver_rate):
    a = DeviceStation(tmp_path / "tx", _free_port(), _free_port())
    b = DeviceStation(tmp_path / "rx", _free_port(), _free_port())
    a.rate, b.rate = 48000, receiver_rate
    try:
        a.start()
        b.start()
        a.action("add_peer", {"name": "Receiver", "host": "127.0.0.1", "port": b.net_port})
        pa, pb = (_peer(wait_status(station, _connected))["id"] for station in (a, b))
        for station, peer, slot in ((a, pa, "input"), (b, pb, "output")):
            station.action("verify_peer", {"peer_id": peer})
            wait_native(station, "status", lambda s: any(r["peer"] == peer for r in s["routes"]))
            formats = station.gateway(refresh=True)["formats"][slot]
            station.gateway("save", direction=slot, device=formats[-1])
        b.gateway("start", direction="listen", peer=pb, seconds=10)
        a.gateway("start", direction="send", peer=pa, seconds=10)
        with pytest.raises(httpx.HTTPStatusError) as refused:
            a.gateway("start", direction="send", peer=pa)
        assert refused.value.response.status_code == 400
        heard = wait_native(b, "device_stats", lambda s: s["played"] >= 4)
        assert 5300 <= heard["peak"] <= 6900
        assert a.gateway()["session"]["captured"] >= 4
        a.kill()
        wait_native(b, "status", lambda s: s["selected"] is None)
        assert b.gateway("stop")["session"]["state"] == "fault"
        assert b.native("device_stats")["closed"] == 1
        assert b.gateway()["session"]["error"]
    finally:
        a.kill()
        b.kill()


def test_armed_gateway_bursts_voice_contention_removal_and_disconnect(tmp_path):
    a = DeviceStation(tmp_path / "sender", _free_port(), _free_port())
    b = DeviceStation(tmp_path / "receiver", _free_port(), _free_port())
    a.rate, b.rate = 48000, 16000
    try:
        a.start()
        b.start()
        a.action("add_peer", {"name": "Receiver", "host": "127.0.0.1", "port": b.net_port})
        pa, pb = (_peer(wait_status(station, _connected))["id"] for station in (a, b))
        with pytest.raises(httpx.HTTPStatusError):
            a.gateway("arm", direction="forward", peer=pa)
        for station, peer, slot in ((a, pa, "input"), (b, pb, "output")):
            station.action("verify_peer", {"peer_id": peer})
            wait_native(station, "status", lambda s: any(r["peer"] == peer for r in s["routes"]))
            device = station.gateway(refresh=True)["devices"][slot][0]["recommended"]
            station.gateway("save", direction=slot, device=device)
        a.native("gain", gain=0)
        gate = {"maximum_seconds": 1}
        assert a.gateway("save_gate", settings=gate)["settings"]["gate"]["maximum_seconds"] == 1
        b.gateway("arm", direction="receive", peer=pb)
        with connect(a.base.replace("http:", "ws:") + "/api/v1/voice",
                     origin=a.base, open_timeout=3):
            a.gateway("arm", direction="forward", peer=pa)
            a.wait_gateway(lambda s: s["captured"] >= 5 and s["state"] == "monitoring")
            a.native("gain", gain=30)
            a.wait_gateway(lambda s: s["captured"] >= 18 and s["state"] == "monitoring")
            assert b.native("device_stats")["played"] == 0
            a.native("gain", gain=10000)
            a.wait_gateway(lambda s: s["state"] == "busy")
            assert b.native("device_stats")["played"] == 0
        # No browser or client voice socket is open on either station now.
        a.wait_gateway(lambda s: s["state"] == "forwarding")
        b.wait_gateway(lambda s: s["state"] == "receiving" and s["played"] >= 4)
        a.native("gain", gain=0)
        a.wait_gateway(lambda s: s["state"] == "monitoring")
        b.wait_gateway(lambda s: s["state"] == "monitoring")
        heard = b.native("device_stats")["played"]
        a.native("gain", gain=10000)
        b.wait_gateway(lambda s: s["state"] == "receiving")
        wait_native(b, "device_stats", lambda s: s["played"] >= heard + 4)
        # Sustained input must stop at the cap and wait for actual quiet.
        capped = a.wait_gateway(lambda s: s["state"] == "monitoring")["captured"]
        a.wait_gateway(lambda s: s["captured"] >= capped + 15 and s["state"] == "monitoring")
        assert not a.native("status")["tx"]
        a.native("remove")
        fault = a.wait_gateway(lambda s: s["state"] == "fault" and not s["active"])
        assert "Synthetic device removed" in fault["error"]
        assert not a.native("status")["tx"]
        assert a.native("device_stats")["closed"] == 1
        a.kill()
        b.wait_gateway(lambda s: s["state"] == "fault" and not s["active"])
        assert b.native("device_stats")["closed"] == 1
        a.start()
        assert a.gateway()["session"]["state"] == "idle"
        assert a.gateway()["settings"]["input"]
        assert not b.status()["transmitter"]["enabled"]
    finally:
        a.kill()
        b.kill()

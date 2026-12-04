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

    def native(self, command, peer=""):
        response = httpx.post(self.base + "/_test/native",
                              params={"command": command, "peer": peer}, timeout=3)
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

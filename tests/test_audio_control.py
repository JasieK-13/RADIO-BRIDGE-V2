from threading import Event
import time
import pytest
from fastapi.testclient import TestClient
from radio_bridge.audio.control import AudioControl
from radio_bridge.web.server import create_app

class FakeAudio:
    def query_hostapis(self):
        return [{"name":"Fake API"}]
    def query_devices(self):
        return [
            {"name":"Microphone","hostapi":0,"max_input_channels":1,"max_output_channels":0},
            {"name":"CABLE Output","hostapi":0,"max_input_channels":2,"max_output_channels":0},
            {"name":"Speakers","hostapi":0,"max_input_channels":0,"max_output_channels":2},
            {"name":"Virtual Cable","hostapi":0,"max_input_channels":0,"max_output_channels":2},
        ]

def test_device_filter():
    c=AudioControl(backend=FakeAudio)
    assert c.devices()=={"inputs":[{"id":1,"label":"CABLE Output — Fake API"}],
                         "outputs":[{"id":2,"label":"Speakers — Fake API"}]}

def test_requires_confirmation():
    c=AudioControl(backend=FakeAudio)
    with pytest.raises(ValueError):
        c.start(1,2,30,False)
    assert c.status()["state"]=="idle"

def test_start_stop_duplicate():
    entered=Event()
    def run(sd,i,o,seconds,*,confirmed,stop_event,report):
        assert confirmed
        report({"captured":1})
        entered.set()
        assert stop_event.wait(2)
    c=AudioControl(backend=FakeAudio,runner=run)
    try:
        c.start(1,2,30,True)
        assert entered.wait(1)
        assert c.status()["state"]=="running"
        with pytest.raises(RuntimeError):
            c.start(1,2,30,True)
        c.stop()
    finally:
        c.close()
    assert c.status()["state"]=="stopped"

def test_fault():
    def run(*args,**kwargs):
        raise RuntimeError("fake failure")
    c=AudioControl(backend=FakeAudio,runner=run)
    c.start(1,2,30,True)
    deadline=time.monotonic()+2
    while c.status()["state"]=="starting" and time.monotonic()<deadline:
        time.sleep(.01)
    assert c.status()["state"]=="fault"
    assert c.status()["error"]=="fake failure"
    c.close()

def test_local_api(tmp_path):
    with TestClient(create_app(tmp_path),base_url="http://127.0.0.1") as client:
        assert client.get("/audio-monitor.html").status_code==200
        assert client.get("/api/v1/audio/status").json()["rf_enabled"] is False
        assert client.post("/api/v1/audio/stop").status_code==403
        headers={"X-Radio-Bridge":"local-ui"}
        data={"input_id":1,"output_id":2,"seconds":30,"confirmed":False}
        assert client.post("/api/v1/audio/start",json=data,headers=headers).status_code==400
        assert client.post("/api/v1/audio/stop",headers={**headers,"Origin":"https://example.com"}).status_code==403
        assert client.post("/api/v1/audio/stop",headers=headers).status_code==200

from fastapi.testclient import TestClient
from radio_bridge.core.state import Gateway, InvalidAction
from radio_bridge.web.server import create_app
import pytest

def test_state_and_persistence(tmp_path):
    gateway = Gateway(tmp_path)
    station_id = gateway.snapshot()["station"]["id"]
    gateway.dispatch("rename", {"name": "HOME"})
    gateway.dispatch("simulate_sms", {})
    gateway.dispatch("add_station", {"name": "Alpha", "latitude": 1.0, "longitude": 1.0})
    peer = gateway.snapshot()["stations"][-1]["id"]
    gateway.dispatch("compose_message", {"to": peer, "body": "test"})
    gateway.dispatch("simulate_rx", {})
    gateway.stop()
    fresh = Gateway(tmp_path).snapshot()
    assert fresh["station"] == {"id": station_id, "name": "HOME"}
    assert fresh["receiver"]["state"] == "Idle"
    assert fresh["messages"][0]["text"] == "!weather"
    assert fresh["outbox"][0]["status"] == "Local draft — not sent"
    assert fresh["outbox"][0]["to"] == peer
    assert fresh["transmitter"]["enabled"] is False

def test_fault_and_invalid_actions(tmp_path):
    g = Gateway(tmp_path)
    g.dispatch("simulate_fault", {})
    with pytest.raises(InvalidAction):
        g.dispatch("simulate_rx", {})
    for action, payload in [("enable_tx", {}), ("rename", {"name": " "}), ("compose_message", {"to": "unknown", "body": "test"})]:
        with pytest.raises(InvalidAction):
            g.dispatch(action, payload)
    assert not g.snapshot()["transmitter"]["enabled"]
    assert g.dispatch("reset_rx", {})["receiver"]["state"] == "Idle"

def test_api(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        assert client.get("/").status_code == 200
        assert client.get("/api/v1/status").json()["mode"] == "simulation"
        body = {"action": "simulate_gps"}
        headers = {"x-radio-bridge": "local-ui"}
        assert client.post("/api/v1/actions", json=body).status_code == 403
        assert client.post("/api/v1/actions", json=body, headers={**headers, "origin": "https://external.invalid"}).status_code == 403
        r = client.post("/api/v1/actions", json=body, headers=headers)
        assert r.status_code == 200
        assert r.json()["positions"][0]["radio"] == "TEST-100"
        assert client.post("/api/v1/actions", json={"action": "enable_tx"}, headers=headers).status_code == 400
        assert client.get("/api/v1/status", headers={"host": "external.invalid"}).status_code == 400

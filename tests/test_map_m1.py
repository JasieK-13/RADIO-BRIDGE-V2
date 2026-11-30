import pytest
from fastapi.testclient import TestClient
from radio_bridge.core.state import Gateway, InvalidAction
from radio_bridge.mapping.geodesy import haversine_km
from radio_bridge.web.server import create_app


def test_default_stations_and_links(tmp_path):
    gateway = Gateway(tmp_path)
    snap = gateway.snapshot()
    assert len(snap["stations"]) == 3
    assert snap["stations"][0]["id"] == snap["station"]["id"]
    assert snap["stations"][0]["name"] == "BASE-01"
    assert snap["stations"][0]["source"] == "synthetic"
    assert [s["id"] for s in snap["stations"][1:]] == ["DEMO-02", "DEMO-03"]
    assert len(snap["links"]) == 2
    link = snap["links"][0]
    assert link["from"] == snap["station"]["id"]
    assert link["to"] == "DEMO-02"
    assert len(link["path"]) == 25
    assert link["distance_km"] == pytest.approx(
        round(haversine_km(51.5, -0.12, 52.9, -1.1), 1))
    assert 0 <= link["bearing_deg"] <= 360
    gateway.stop()


def test_set_position_recomputes_links_and_persists(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("set_station_position", {"station_id": "local", "latitude": 10.0, "longitude": 20.0})
    gateway.dispatch("set_station_position", {"station_id": "DEMO-03", "latitude": -30.0, "longitude": 140.0})
    snap = gateway.snapshot()
    assert snap["stations"][0]["latitude"] == 10.0
    assert snap["stations"][0]["longitude"] == 20.0
    assert snap["stations"][0]["source"] == "manual"
    assert snap["stations"][2]["id"] == "DEMO-03"
    assert snap["stations"][2]["name"] == "Station 03"
    assert snap["stations"][2]["latitude"] == -30.0
    assert snap["stations"][2]["source"] == "manual"
    assert snap["links"][0]["distance_km"] == pytest.approx(
        round(haversine_km(10.0, 20.0, 52.9, -1.1), 1))
    assert snap["links"][1]["distance_km"] == pytest.approx(
        round(haversine_km(10.0, 20.0, -30.0, 140.0), 1))
    gateway.stop()
    again = Gateway(tmp_path).snapshot()
    assert again["stations"][0]["latitude"] == 10.0
    assert again["stations"][2]["longitude"] == 140.0


@pytest.mark.parametrize("payload", [
    {"station_id": "NOPE", "latitude": 1, "longitude": 1},
    {"station_id": "local", "latitude": 91, "longitude": 0},
    {"station_id": "local", "latitude": 0, "longitude": 181},
    {"station_id": "local", "latitude": True, "longitude": 0},
    {"station_id": "local", "latitude": "51", "longitude": 0},
    {"station_id": "local", "latitude": 0, "longitude": None},
])
def test_position_validation_rejects(tmp_path, payload):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("set_station_position", payload)
    snap = gateway.snapshot()
    assert snap["stations"][0]["latitude"] == 51.5
    assert snap["stations"][0]["source"] == "synthetic"
    gateway.stop()


def test_device_source_accuracy_and_updated_at(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("set_station_position", {"station_id": "local", "latitude": 48.1,
                                              "longitude": 11.5, "source": "device", "accuracy_m": 25.4})
    snap = gateway.snapshot()
    station = snap["stations"][0]
    assert station["source"] == "device"
    assert station["accuracy_m"] == 25.4
    assert station["updated_at"]
    gateway.stop()
    again = Gateway(tmp_path).snapshot()
    assert again["stations"][0]["source"] == "device"
    assert again["stations"][0]["accuracy_m"] == 25.4


@pytest.mark.parametrize("payload", [
    {"station_id": "local", "latitude": 1, "longitude": 1, "source": "robot"},
    {"station_id": "local", "latitude": 1, "longitude": 1, "accuracy_m": -1},
    {"station_id": "local", "latitude": 1, "longitude": 1, "accuracy_m": "25"},
    {"station_id": "local", "latitude": 1, "longitude": 1, "accuracy_m": True},
    {"station_id": "local", "latitude": 1, "longitude": 1, "accuracy_m": float("inf")},
])
def test_device_payload_validation(tmp_path, payload):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("set_station_position", payload)
    assert gateway.snapshot()["stations"][0]["source"] == "synthetic"
    gateway.stop()


def test_auto_location_default_persist_and_api(tmp_path):
    gateway = Gateway(tmp_path)
    assert gateway.snapshot()["settings"]["autoLocation"] == {"enabled": False, "interval_minutes": 5}
    gateway.dispatch("set_auto_location", {"enabled": True, "interval_minutes": 3})
    assert gateway.snapshot()["settings"]["autoLocation"] == {"enabled": True, "interval_minutes": 3}
    gateway.stop()
    assert Gateway(tmp_path).snapshot()["settings"]["autoLocation"] == {"enabled": True, "interval_minutes": 3}


@pytest.mark.parametrize("payload", [
    {},
    {"enabled": "yes", "interval_minutes": 5},
    {"enabled": True, "interval_minutes": 0},
    {"enabled": True, "interval_minutes": 61},
    {"enabled": True, "interval_minutes": 3.5},
    {"enabled": True, "interval_minutes": True},
])
def test_auto_location_validation(tmp_path, payload):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("set_auto_location", payload)
    assert gateway.snapshot()["settings"]["autoLocation"] == {"enabled": False, "interval_minutes": 5}
    gateway.stop()


def test_auto_location_api(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        headers = {"x-radio-bridge": "local-ui"}
        ok = client.post("/api/v1/actions", json={
            "action": "set_auto_location", "payload": {"enabled": True, "interval_minutes": 10}},
            headers=headers)
        assert ok.status_code == 200
        assert ok.json()["settings"]["autoLocation"] == {"enabled": True, "interval_minutes": 10}
        bad = client.post("/api/v1/actions", json={
            "action": "set_auto_location", "payload": {"enabled": True, "interval_minutes": 99}},
            headers=headers)
        assert bad.status_code == 400


def test_position_api(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        headers = {"x-radio-bridge": "local-ui"}
        response = client.post("/api/v1/actions", json={
            "action": "set_station_position",
            "payload": {"station_id": "local", "latitude": 1.5, "longitude": -2.5}},
            headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert body["stations"][0]["latitude"] == 1.5
        assert body["links"][0]["path"]
        bad = client.post("/api/v1/actions", json={
            "action": "set_station_position",
            "payload": {"station_id": "local", "latitude": 999, "longitude": 0}},
            headers=headers)
        assert bad.status_code == 400

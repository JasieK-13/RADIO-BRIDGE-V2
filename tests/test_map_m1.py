import pytest
from fastapi.testclient import TestClient
from radio_bridge.core.state import Gateway, InvalidAction
from radio_bridge.mapping.geodesy import haversine_km
from radio_bridge.web.server import create_app


def add_station(gateway, name, lat, lon):
    gateway.dispatch("add_station", {"name": name, "latitude": lat, "longitude": lon})
    return gateway.snapshot()["stations"][-1]["id"]


def test_no_seeded_stations(tmp_path):
    """Nothing location-related is seeded or committed; the list starts empty."""
    gateway = Gateway(tmp_path)
    snap = gateway.snapshot()
    assert len(snap["stations"]) == 1
    local = snap["stations"][0]
    assert local["id"] == snap["station"]["id"]
    assert local["source"] == "none"
    assert "latitude" not in local and "longitude" not in local
    assert snap["links"] == []
    gateway.stop()


def test_add_station_and_links(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("set_station_position", {"station_id": "local", "latitude": 51.5, "longitude": -0.12})
    sid_a = add_station(gateway, "Alpha", 52.9, -1.1)
    sid_b = add_station(gateway, "Beta", 50.7, 3.0)
    snap = gateway.snapshot()
    assert [s["id"] for s in snap["stations"]] == [snap["station"]["id"], sid_a, sid_b]
    assert [s["name"] for s in snap["stations"][1:]] == ["Alpha", "Beta"]
    assert all(s["source"] == "manual" for s in snap["stations"][1:])
    assert len(snap["links"]) == 2
    link = snap["links"][0]
    assert link["from"] == snap["station"]["id"] and link["to"] == sid_a
    assert link["distance_km"] == pytest.approx(round(haversine_km(51.5, -0.12, 52.9, -1.1), 1))
    assert len(link["path"]) == 25
    assert 0 <= link["bearing_deg"] <= 360


def test_links_require_local_position(tmp_path):
    gateway = Gateway(tmp_path)
    add_station(gateway, "Alpha", 52.9, -1.1)
    assert gateway.snapshot()["links"] == []
    gateway.stop()


def test_add_station_validation(tmp_path):
    gateway = Gateway(tmp_path)
    for payload in ({"name": "", "latitude": 1, "longitude": 1},
                    {"name": "x" * 33, "latitude": 1, "longitude": 1},
                    {"name": "bad\nname", "latitude": 1, "longitude": 1},
                    {"name": "Alpha", "latitude": 91, "longitude": 0},
                    {"name": "Alpha", "latitude": 0, "longitude": 181},
                    {"name": "Alpha", "latitude": True, "longitude": 0},
                    {"name": 42, "latitude": 1, "longitude": 1},
                    {"name": "Alpha", "latitude": 1, "longitude": 1, "source": "robot"}):
        with pytest.raises(InvalidAction):
            gateway.dispatch("add_station", payload)
    assert len(gateway.snapshot()["stations"]) == 1
    gateway.stop()


def test_fake_station_marked(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("set_station_position", {"station_id": "local", "latitude": 51.5, "longitude": -0.12})
    gateway.dispatch("add_station", {"name": "Real one", "latitude": 52.9, "longitude": -1.1})
    sid = add_station(gateway, "Ghost", 53.4, -2.2)
    gateway.dispatch("remove_station", {"station_id": sid})
    gateway.dispatch("add_station", {"name": "Ghost", "latitude": 53.4, "longitude": -2.2, "source": "fake"})
    snap = gateway.snapshot()
    fake = [s for s in snap["stations"] if s["name"] == "Ghost"][0]
    real = [s for s in snap["stations"] if s["name"] == "Real one"][0]
    assert fake["source"] == "fake"
    assert real["source"] == "manual"
    # fake stations still get links and can receive drafts
    gateway.dispatch("compose_message", {"to": fake["id"], "body": "test"})
    assert gateway.snapshot()["outbox"][0]["to_name"] == "Ghost"
    gateway.stop()


def test_remove_station(tmp_path):
    gateway = Gateway(tmp_path)
    sid = add_station(gateway, "Alpha", 52.9, -1.1)
    gateway.dispatch("remove_station", {"station_id": sid})
    assert [s["id"] for s in gateway.snapshot()["stations"]] == [gateway.snapshot()["station"]["id"]]
    for payload in ({"station_id": "local"}, {"station_id": "missing"}):
        with pytest.raises(InvalidAction):
            gateway.dispatch("remove_station", payload)
    gateway.stop()


def test_set_position_requires_known_station(tmp_path):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("set_station_position", {"station_id": "NOPE", "latitude": 1, "longitude": 1})
    sid = add_station(gateway, "Alpha", 52.9, -1.1)
    gateway.dispatch("set_station_position", {"station_id": sid, "latitude": 10.0, "longitude": 20.0})
    snap = gateway.snapshot()
    moved = [s for s in snap["stations"] if s["id"] == sid][0]
    assert moved["latitude"] == 10.0 and moved["source"] == "manual"
    gateway.stop()


def test_station_persistence(tmp_path):
    gateway = Gateway(tmp_path)
    gateway.dispatch("set_station_position", {"station_id": "local", "latitude": 48.1, "longitude": 11.5})
    sid = add_station(gateway, "Alpha", 52.9, -1.1)
    gateway.stop()
    again = Gateway(tmp_path).snapshot()
    assert again["stations"][0]["latitude"] == 48.1
    assert [s["name"] for s in again["stations"] if s["id"] == sid] == ["Alpha"]
    assert len(again["links"]) == 1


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
    {"station_id": "local", "latitude": 91, "longitude": 0},
])
def test_device_payload_validation(tmp_path, payload):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("set_station_position", payload)
    assert gateway.snapshot()["stations"][0]["source"] == "none"
    gateway.stop()


def test_compose_requires_configured_station(tmp_path):
    gateway = Gateway(tmp_path)
    with pytest.raises(InvalidAction):
        gateway.dispatch("compose_message", {"to": "DEMO-02", "body": "test"})
    with pytest.raises(InvalidAction):
        gateway.dispatch("compose_message", {"to": "local", "body": "test"})
    sid = add_station(gateway, "Alpha", 52.9, -1.1)
    gateway.dispatch("compose_message", {"to": sid, "body": "hello"})
    outbox = gateway.snapshot()["outbox"]
    assert outbox[0]["to"] == sid and outbox[0]["to_name"] == "Alpha"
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


def test_map_api(tmp_path):
    with TestClient(create_app(tmp_path), base_url="http://127.0.0.1") as client:
        headers = {"x-radio-bridge": "local-ui"}
        ok = client.post("/api/v1/actions", json={
            "action": "add_station", "payload": {"name": "Alpha", "latitude": 1.5, "longitude": -2.5}},
            headers=headers)
        assert ok.status_code == 200
        sid = ok.json()["stations"][-1]["id"]
        bad = client.post("/api/v1/actions", json={
            "action": "set_station_position",
            "payload": {"station_id": "NOPE", "latitude": 1, "longitude": 1}},
            headers=headers)
        assert bad.status_code == 400
        removed = client.post("/api/v1/actions", json={"action": "remove_station", "payload": {"station_id": sid}},
                              headers=headers)
        assert removed.status_code == 200
        assert len(removed.json()["stations"]) == 1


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

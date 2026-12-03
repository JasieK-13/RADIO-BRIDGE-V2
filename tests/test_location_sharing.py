"""Location sharing frame validation (opt-in map sharing)."""
from radio_bridge.net.protocol import validate


def message(**overrides):
    base = {
        "type": "LOCATION", "seq": 0, "session": "s",
        "station_id": "LOCAL-test", "name": "station",
        "latitude": 51.507, "longitude": -0.087,
    }
    base.update(overrides)
    return base


def test_valid_location():
    assert validate(message()) is None


def test_latitude_out_of_range():
    assert validate(message(latitude=91)) == "invalid position"
    assert validate(message(latitude=-91)) == "invalid position"


def test_longitude_out_of_range():
    assert validate(message(longitude=181)) == "invalid position"
    assert validate(message(longitude=-181)) == "invalid position"


def test_boolean_coordinates_are_rejected():
    assert validate(message(latitude=True)) == "invalid position"


def test_empty_station_id_and_name_are_rejected():
    assert validate(message(station_id="")) == "invalid station id"
    assert validate(message(name="")) == "invalid station name"

def test_accuracy_field_bounds():
    assert validate(message(accuracy_m=500)) is None
    assert validate(message(accuracy_m=0)) is None
    assert validate(message(accuracy_m=-1)) == "invalid accuracy"
    assert validate(message(accuracy_m=100001)) == "invalid accuracy"
    assert validate(message(accuracy_m="500")) == "invalid accuracy"


def test_coarsen_position_snaps_to_the_requested_grid():
    from radio_bridge.net.manager import _coarsen_position
    lat, lon = 51.5074, -0.1278
    fine = _coarsen_position(lat, lon, 10)
    coarse = _coarsen_position(lat, lon, 1000)
    assert abs(fine[0] - lat) < 0.0002
    assert abs(coarse[0] - lat) < 0.01
    assert coarse != fine
    assert -90 <= coarse[0] <= 90 and -180 <= coarse[1] <= 180

def test_share_policy_only_verified_and_opt_in():
    from radio_bridge.net.manager import LinkManager
    class Stub:
        def __init__(self, peers):
            self.peers = peers
    stub = Stub({
        "PR-1": {"verified": True},
        "PR-2": {"verified": False, "share_location": True},
        "PR-3": {"verified": True, "share_location": True},
    })
    assert LinkManager._peer_allows_share(stub, "PR-1") is False  # explicit opt-in required
    assert LinkManager._peer_allows_share(stub, "PR-2") is False  # unverified
    assert LinkManager._peer_allows_share(stub, "PR-3") is True


def test_stale_shared_entries_expire():
    from datetime import datetime, timedelta, timezone
    from radio_bridge.net.manager import LinkManager
    now = datetime.now(timezone.utc)
    class Stub:
        def __init__(self, shared):
            self._shared = shared
    stub = Stub({
        "OLD": {"updated_at": (now - timedelta(minutes=30)).isoformat()},
        "NEW": {"updated_at": now.isoformat()},
    })
    LinkManager._expire_shared(stub)
    assert "OLD" not in stub._shared
    assert "NEW" in stub._shared

def test_peer_list_consent():
    from radio_bridge.net.manager import LinkManager
    class Stub:
        def __init__(self, peers):
            self.peers = peers
    stub = Stub({"PR-1": {}, "PR-2": {"verified": True}})
    assert LinkManager._peer_allows_share_peers(stub, "PR-1") is False
    assert LinkManager._peer_allows_share_peers(stub, "PR-2") is False

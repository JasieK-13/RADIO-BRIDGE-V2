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

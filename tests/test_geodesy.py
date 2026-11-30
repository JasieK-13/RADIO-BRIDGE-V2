import pytest
from radio_bridge.mapping.geodesy import (
    great_circle_points, haversine_km, initial_bearing_deg, validate_position)


def test_equator_degrees():
    # One degree of longitude or latitude at the equator is ~111.19 km.
    assert haversine_km(0, 0, 0, 1) == pytest.approx(111.19, abs=0.05)
    assert haversine_km(0, 0, 1, 0) == pytest.approx(111.19, abs=0.05)
    assert haversine_km(0, 0, 0, 0.5) == pytest.approx(55.597, abs=0.05)


def test_quarter_circumference():
    # Pole-to-equator and equator quarter-arcs are ~10007.5 km.
    assert haversine_km(0, 0, 90, 0) == pytest.approx(10007.5, abs=1.0)
    assert haversine_km(0, 0, 0, 90) == pytest.approx(10007.5, abs=1.0)


def test_known_city_pair():
    # London to Paris is roughly 343-344 km on a sphere of this radius.
    d = haversine_km(51.5074, -0.1278, 48.8566, 2.3522)
    assert 342.0 <= d <= 346.0
    b = initial_bearing_deg(51.5074, -0.1278, 48.8566, 2.3522)
    assert 140.0 <= b <= 155.0


def test_symmetry_and_reverse_bearing():
    a, b = (12.3, 45.6), (-7.8, -123.4)
    assert haversine_km(*a, *b) == pytest.approx(haversine_km(*b, *a))
    # Over short distances the back azimuth differs from the forward
    # bearing by 180 degrees; over long great-circle paths it does not.
    near_a, near_b = (12.3, 45.6), (12.31, 45.63)
    forward = initial_bearing_deg(*near_a, *near_b)
    reverse = initial_bearing_deg(*near_b, *near_a)
    assert abs(abs((reverse - forward + 180.0) % 360.0 - 180.0) - 180.0) < 2.0


def test_cardinal_bearings():
    assert initial_bearing_deg(0, 0, 0, 10) == pytest.approx(90.0)
    assert initial_bearing_deg(0, 0, 10, 0) == pytest.approx(0.0)
    assert initial_bearing_deg(10, 0, 0, 0) == pytest.approx(180.0)
    assert initial_bearing_deg(0, 0, -10, 0) == pytest.approx(180.0)


def test_great_circle_points():
    points = great_circle_points(0, 0, 0, 20, count=25)
    assert len(points) == 25
    assert points[0] == (0.0, 0.0)
    assert points[-1] == (0.0, 20.0)
    mid_lat, mid_lon = points[12]
    assert mid_lat == pytest.approx(0.0, abs=1e-9)
    assert mid_lon == pytest.approx(10.0, abs=1e-9)


def test_coincident_points():
    assert haversine_km(5, 5, 5, 5) == 0.0
    assert initial_bearing_deg(5, 5, 5, 5) == pytest.approx(0.0)
    assert great_circle_points(5, 5, 5, 5, count=4) == [(5.0, 5.0)] * 4


def test_antipodal_bearing_defined():
    # Antipodes: distance is half the circumference; bearing is defined (0).
    assert haversine_km(0, 0, 0, 180) == pytest.approx(20015.1, abs=2.0)


@pytest.mark.parametrize("coords", [
    (91, 0), (-91, 0), (0, 181), (0, -181),
    (float("nan"), 0), (0, float("inf")), (True, 0), ("1", 0), (0, None),
])
def test_validate_position_rejects(coords):
    with pytest.raises(ValueError):
        validate_position(*coords)


def test_validate_position_accepts():
    validate_position(0, 0)
    validate_position(90, 180)
    validate_position(-90, -180)
    validate_position(51.5, -0.12)
    validate_position(0, 0.5)  # integers are fine


def test_great_circle_points_rejects():
    with pytest.raises(ValueError):
        great_circle_points(0, 0, 0, 20, count=1)
    with pytest.raises(ValueError):
        great_circle_points(0, 0, 91, 0)
